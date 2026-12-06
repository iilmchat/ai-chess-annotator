"""`POST /v1/chat` — диалог по сохранённому анализу партии (T-022).

Принимает `analysis_id`, уровень и вопрос пользователя. Контекст — тот же
«пакет фактов», что у комментария (метаданные, ключевые ходы, мотивы,
оценки), но текст запроса приходит от пользователя. Ответ LLM проходит
через валидатор SAN-ходов; при нелегальных ходах — retry, после чего
возвращается `502 llm_invalid_output`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.audit import record_injection_attempt
from app.auth.access import get_accessible_game, normalize_game_ref
from app.auth.deps import get_current_user
from app.chat import answer_question
from app.chat.streaming import stream_chat
from app.config import Settings, get_settings
from app.db.models import User
from app.db.session import get_session
from app.errors import PromptInjectionError
from app.llm.calls import llm_call_context, stream_in_call_context
from app.prompts import resolve_language
from app.security.guardrails import inspect_user_input, sanitize_user_input

router = APIRouter(tags=["chat"])

#: Уровни ассистента.
LevelName = Literal["beginner", "club", "gm"]

#: Ограничение на вопрос пользователя (защита промпта от полотна).
MAX_MESSAGE_CHARS = 2_000


class ChatHistoryItem(BaseModel):
    """Одна предыдущая реплика чата."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatRequest(BaseModel):
    """Тело запроса `/v1/chat`."""

    analysis_id: int | str = Field(
        description="Публичный UUID партии из /v1/analyze (или legacy id)"
    )
    level: LevelName = Field(default="club", description="beginner | club | gm")
    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_CHARS,
        description="Вопрос по партии",
    )
    history: list[ChatHistoryItem] = Field(
        default_factory=list,
        max_length=20,
        description="Предыдущие реплики (для контекста)",
    )
    language: Literal["ru", "en"] | None = Field(
        default=None,
        description=(
            "Язык ответа (T-106/KI-058); None — Accept-Language или "
            "DEFAULT_LANGUAGE"
        ),
    )
    selected_ply: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Полуход, который пользователь сейчас смотрит на доске "
            "(T-072); 0 — стартовая позиция, None — контекста нет"
        ),
    )
    use_cache: bool = Field(
        default=True,
        description=(
            "Читать/писать semantic_cache (T-032b). false — обход кэша "
            "для отладки и eval"
        ),
    )

    @field_validator("analysis_id")
    @classmethod
    def _validate_analysis_id(cls, value: int | str) -> int | str:
        return normalize_game_ref(value)

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("message не может состоять из пробелов")
        return message


class ChatResponse(BaseModel):
    """Ответ `/v1/chat`."""

    reply: str
    tokens_used: int = Field(ge=0)


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> EventSourceResponse:
    """Стримить ответ чата через SSE (T-032).

    События: `meta` → `delta`* → `done` | `error`. Итоговый текст
    проверяется SAN-валидатором. Guardrails и история проверяются до
    обращения к БД за партией; доступ к партии — до LLM (KI-035).
    Язык ответа — `language` (T-106/KI-058): поле → `Accept-Language` →
    `DEFAULT_LANGUAGE`.
    """
    question = await _guard_message(request, payload.message)
    history = await _history(request, payload)
    game = await get_accessible_game(session, payload.analysis_id, user)
    language = _request_language(payload, request)
    # T-030: генератор исполняется после возврата ответа — контекст LLM
    # выставляется обёрткой вокруг итерации стрима.
    return EventSourceResponse(
        stream_in_call_context(
            stream_chat(
                session,
                game.id,
                payload.level,
                question,
                history=history,
                settings=getattr(request.app.state, "settings", None),
                language=language,
                selected_ply=payload.selected_ply,
                use_cache=payload.use_cache,
            ),
            operation="chat",
            actor_id=user.id,
            game_id=game.id,
            prompt_slug=payload.level,
        )
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ChatResponse:
    """Ответить на вопрос пользователя по анализу партии.

    Guardrails проверяются до обращения к БД за партией (как и раньше),
    доступ к партии — до любого обращения к LLM (KI-035). Язык ответа —
    `language` (T-106/KI-058): поле → `Accept-Language` → `DEFAULT_LANGUAGE`.

    Raises:
        NotFoundError: партия не найдена, чужая или для неё нет анализа (→ 404).
        LLMNotConfiguredError: для уровня gm не задан ключ (→ 503).
        LLMTimeoutError: провайдер не ответил (→ 504).
        LLMValidationError: нелегальные ходы даже после retry (→ 502).
    """
    question = await _guard_message(request, payload.message)
    history = await _history(request, payload)
    game = await get_accessible_game(session, payload.analysis_id, user)
    language = _request_language(payload, request)
    # T-030: метрики вызова LLM в llm_calls (операция + владелец + партия).
    with llm_call_context(
        operation="chat",
        actor_id=user.id,
        game_id=game.id,
        prompt_slug=payload.level,
    ):
        result = await answer_question(
            session,
            game.id,
            payload.level,
            question,
            history=history,
            settings=getattr(request.app.state, "settings", None),
            language=language,
            selected_ply=payload.selected_ply,
            use_cache=payload.use_cache,
        )
    return ChatResponse(
        reply=result.reply,
        tokens_used=result.usage.tokens_in + result.usage.tokens_out,
    )


async def _history(
    request: Request, payload: ChatRequest
) -> list[dict[str, str]]:
    """История для промпта: user-реплики проходят guardrails заново."""
    result: list[dict[str, str]] = []
    for item in payload.history:
        if item.role == "user":
            content = await _guard_message(request, item.content)
        else:
            content = sanitize_user_input(item.content)
        if content:
            result.append({"role": item.role, "content": content})
    return result


def _request_language(payload: ChatRequest, request: Request) -> str:
    """Язык ответа: поле запроса → Accept-Language → DEFAULT_LANGUAGE."""
    cfg = getattr(request.app.state, "settings", None)
    default = (
        cfg.default_language
        if isinstance(cfg, Settings)
        else get_settings().default_language
    )
    return resolve_language(
        payload.language,
        request.headers.get("accept-language"),
        default,
    )


async def _guard_message(request: Request, message: str) -> str:
    """Проверить вопрос и записать заблокированную инъекцию в аудит."""
    decision = inspect_user_input(message)
    if not decision.blocked:
        return decision.text
    await record_injection_attempt(
        request,
        rule_ids=decision.rule_ids,
        message_hash=decision.message_hash,
        message_len=decision.original_len,
    )
    raise PromptInjectionError(
        "Запрос заблокирован: обнаружена попытка prompt injection",
        rule_ids=decision.rule_ids,
    )
