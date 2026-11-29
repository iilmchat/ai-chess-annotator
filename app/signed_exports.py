"""Подписанные ссылки на скачивание экспортов (T-139, KI-057).

Ссылка живёт ``EXPORT_LINK_TTL_MIN`` минут и несёт отдельный ``scope``
(``export:download``), поэтому её нельзя использовать как access-JWT или как
сессионную cookie админки: отдельный секрет/соль и явная проверка ``scope``.
Подпись — ``itsdangerous`` (уже в зависимостях проекта).

Время ``iat`` лежит в payload и проверяется вручную, а не через
``URLSafeTimedSerializer``: это позволяет инъецировать ``now`` в тестах
(аналог ``recover_stale_export_jobs(now=...)``) и не зависит от часов хоста.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Literal
from urllib.parse import quote

from itsdangerous import BadSignature, URLSafeSerializer

from app.config import Settings
from app.errors import ExportLinkInvalidError

__all__ = [
    "EXPORT_LINK_SCOPE",
    "ExportClaims",
    "sign_export_link",
    "verify_export_link",
]

#: Отдельный scope: подписанная ссылка не даёт прав API/админки.
EXPORT_LINK_SCOPE = "export:download"

_EXPORT_LINK_SALT = "export-link-v1"
_EXPORT_KINDS: frozenset[str] = frozenset({"gdpr", "dataset"})
_GDPR_FILE_RE = re.compile(r"^gdpr-\d+-[0-9a-f]{32}\.zip$")

ExportKind = Literal["gdpr", "dataset"]


@dataclass(frozen=True, slots=True)
class ExportClaims:
    """Проверенные утверждения подписанной ссылки."""

    kind: ExportKind
    resource: str
    scope: str
    issued_at: int

    @property
    def user_id(self) -> int:
        """id пользователя из имени gdpr-архива."""
        if self.kind != "gdpr" or not _GDPR_FILE_RE.fullmatch(self.resource):
            raise ExportLinkInvalidError("Некорректный ресурс ссылки")
        return int(self.resource.split("-")[1])


def _serializer(settings: Settings) -> URLSafeSerializer:
    """Отдельный секрет: по умолчанию «соль» от jwt_secret, но не сам токен."""
    secret = settings.export_link_secret or settings.jwt_secret
    return URLSafeSerializer(secret, salt=_EXPORT_LINK_SALT)


def sign_export_link(
    *,
    kind: ExportKind,
    resource: str,
    settings: Settings,
    now: float | None = None,
) -> str:
    """Вернуть относительный URL со подписанным токеном.

    Args:
        kind: ``gdpr`` (архив данных пользователя) или ``dataset`` (джоба).
        resource: имя gdpr-архива или id джобы датасета (строкой).
        settings: источник секрета, TTL и API-префикса.
        now: только для тестов; в проде — текущее время.
    """
    if kind not in _EXPORT_KINDS or not resource:
        raise ExportLinkInvalidError("Некорректные параметры ссылки")
    issued_at = int(time.time() if now is None else now)
    token = _serializer(settings).dumps(
        {
            "v": 1,
            "scope": EXPORT_LINK_SCOPE,
            "kind": kind,
            "resource": resource,
            "iat": issued_at,
        }
    )
    if kind == "gdpr":
        path = f"{settings.api_prefix}/users/me/export/download"
    else:
        path = f"{settings.api_prefix}/admin/exports/jobs/{resource}/download"
    return f"{path}?token={quote(token)}"


def verify_export_link(
    token: str,
    *,
    settings: Settings,
    now: float | None = None,
    expected_kind: ExportKind | None = None,
) -> ExportClaims:
    """Проверить подпись, TTL и scope.

    Raises:
        ExportLinkInvalidError: подпись б/у, строка истекла, чужой scope/тип
            или подмена ресурса (→ 401).
    """
    try:
        payload: object = _serializer(settings).loads(token)
    except BadSignature as exc:
        raise ExportLinkInvalidError("Ссылка на экспорт недействительна") from exc
    if not isinstance(payload, dict):
        raise ExportLinkInvalidError("Некорректная ссылка на экспорт")

    kind = payload.get("kind")
    resource = payload.get("resource")
    issued_at = payload.get("iat")
    if (
        payload.get("v") != 1
        or payload.get("scope") != EXPORT_LINK_SCOPE
        or kind not in _EXPORT_KINDS
        or not isinstance(resource, str)
        or not resource
        or not isinstance(issued_at, int)
    ):
        raise ExportLinkInvalidError("Некорректная ссылка на экспорт")
    if expected_kind is not None and kind != expected_kind:
        raise ExportLinkInvalidError("Ссылка другого типа экспорта")

    current = int(time.time() if now is None else now)
    ttl = max(1, settings.export_link_ttl_min) * 60
    if current < issued_at - 60 or current - issued_at > ttl:
        raise ExportLinkInvalidError("Ссылка на экспорт истекла")

    return ExportClaims(
        kind=kind,
        resource=resource,
        scope=EXPORT_LINK_SCOPE,
        issued_at=issued_at,
    )
