"""Семантическая валидация комментариев LLM (KI-023, итерация 37).

SAN-валидатор (:mod:`app.engine.validator`) проверяет только **легальность
ходов**. Утверждения о позиции он пропускает, если ходы в них легальны или
отсутствуют: «слон на e6», когда слона там нет, «связка пешки f7», которой
не существует. Этот модуль добавляет второй, семантический слой:

1. :func:`extract_semantic_claims` регулярными выражениями (RU + EN)
   извлекает утверждения двух видов:

   * ``piece_on_square`` — «слон на e6», «чёрный конь на d4»,
     «the white rook on a1»;
   * ``pin`` — «связка пешки f7», «связка коня на d2»,
     «pin of the f7 pawn».

   :func:`extract_evaluation_claims` извлекает числовые оценки
   («оценка +5.0») и маты («мат в 3»); они сверяются с `MoveAnalysis`
   с допуском :data:`EVAL_TOLERANCE_PAWNS` (KI-023, итерация 64).

2. :func:`validate_semantic_claims` строит множество позиций партии
   (`mainline_san`) и PV-линий движка (`extra_fens`) — так же, как это делает
   SAN-валидатор, — и отбраковывает утверждение, если описанной в нём фигуры
   **нет на указанном поле ни в одной** известной позиции. Требовать
   совпадения во всех позициях нельзя: комментарий описывает конкретный
   момент партии, и такая проверка давала бы массовые ложные срабатывания.
   Оценки/маты сверяются с `MoveAnalysis`, если они переданы.

3. На последней попытке генерации (:mod:`app.commentary.service`) вместо
   ошибки offending-предложения вырезаются
   :func:`strip_invalid_claims`, а :func:`semantic_retry_prompt` формулирует
   подсказку для повтора.

4. KI-060 (итерация 49): отдельный языковой слой. Мультиязычные модели
   (Qwen2.5) иногда подмешивают китайские иероглифы в русский текст.
   :func:`has_cjk` находит символы CJK Unified Ideographs (U+4E00–U+9FFF),
   :func:`cjk_warning` даёт подсказку для одного retry, а
   :func:`sanitize_cjk` на повторной ошибке вырезает предложения с
   иероглифами или отклоняет ответ, если их слишком много.

Границы проверки (важно для ревью): проверяется **существование** фигуры на
поле и **числовая близость** оценки к любой оценке из `MoveAnalysis`
(±0.5 пешки) либо совпадение количества ходов до мата. Геометрия связки (кто
кого связывает и куда направлен удар), мотивы, «лучший ход» и атрибуция
вариантов по-прежнему не сверяются с пакетом фактов — см. KI-023.
Извлечение эвристическое: один паттерн на предложение даёт не более одного
утверждения своего вида. Десятичные точки («+0.20») не считаются концом
предложения, но сокращения и инициалы по-прежнему могут разрезаться неверно.
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import chess
from opentelemetry.trace import Status, StatusCode

from app.engine.validator import SAN_PATTERN
from app.ingestion.parser import parse_fen
from app.observability import get_tracer

if TYPE_CHECKING:
    from app.engine.models import MoveAnalysis

__all__ = [
    "CJK_MAX_SHARE",
    "CJK_PATTERN",
    "EVAL_TOLERANCE_PAWNS",
    "AttributionClaim",
    "CjkSanitizeResult",
    "EvaluationClaim",
    "SemanticClaim",
    "cjk_share",
    "cjk_warning",
    "count_cjk",
    "extract_attribution_claims",
    "extract_evaluation_claims",
    "extract_semantic_claims",
    "has_cjk",
    "sanitize_cjk",
    "semantic_retry_prompt",
    "semantic_warning",
    "strip_cjk_sentences",
    "strip_invalid_claims",
    "validate_semantic_claims",
]

#: Вид семантического утверждения: фигура на поле или связка.
ClaimKind = Literal["piece_on_square", "pin"]

#: Вид числового утверждения: оценка в пешках или мат в N ходов.
EvaluationKind = Literal["evaluation", "mate"]

#: Допуск при сверке оценки из текста с фактами — ±0.5 пешки (KI-023).
EVAL_TOLERANCE_PAWNS = 0.5
_EVAL_TOLERANCE_CP = 50

#: Стемы названий фигур для RU-паттернов: «слона», «конём», «пешки» и т. п.
_RU_PIECES: tuple[tuple[str, chess.PieceType], ...] = (
    ("слон", chess.BISHOP),
    ("кон", chess.KNIGHT),
    ("ладь", chess.ROOK),
    ("ферз", chess.QUEEN),
    ("корол", chess.KING),
    ("пешк", chess.PAWN),
)

#: Названия фигур для EN-паттернов.
_EN_PIECES: tuple[tuple[str, chess.PieceType], ...] = (
    ("bishop", chess.BISHOP),
    ("knight", chess.KNIGHT),
    ("rook", chess.ROOK),
    ("queen", chess.QUEEN),
    ("king", chess.KING),
    ("pawn", chess.PAWN),
)

_RU_PIECE_ALT = "|".join(stem for stem, _ in _RU_PIECES)
_EN_PIECE_ALT = "|".join(name for name, _ in _EN_PIECES)

#: Границы предложения: тело до терминатора/перевода строки + сами
#: терминаторы. Перевод строки — тоже граница, поэтому утверждение не
#: «переползает» из одного предложения в другое. Точка между цифрами —
#: десятичный разделитель («+0.20»), а не конец предложения. Китайские
#: терминаторы (``。！？``) добавлены для вырезания CJK-предложений (KI-060).
_SENTENCE_TOKEN = re.compile(
    r"(?:[^.!?…。！？\n]|(?<=\d)\.(?=\d))+[.!?…。！？]*"
)

#: Разделитель абзацев: пустая строка (возможно, с пробелами).
_PARAGRAPH_SPLIT = re.compile(r"(?:[ \t]*\r?\n){2,}")

#: CJK Unified Ideographs (U+4E00–U+9FFF): китайские иероглифы. В диапазон
#: попадают и японские кандзи — для русского комментария это такой же дрейф.
CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")

#: Доля иероглифов среди непустых символов, после которой ответ отклоняется
#: целиком (вырезать почти весь комментарий бессмысленно). Один случайный
#: иероглиф в длинном тексте порог не превышает — вырезается одно предложение.
CJK_MAX_SHARE = 0.10

#: «Фигура на поле»: «слон на e6», «чёрный конь на d4»,
#: «the white rook on a1». Требуется предлог «на/on» — иначе фразу
#: «слон e6» невозможно отличить от обрывка хода/нотации.
_RU_ON_SQUARE = re.compile(
    r"(?:(?P<color>бел\w*|чёрн\w*|черн\w*)[ \t]+)?"
    r"(?P<piece>" + _RU_PIECE_ALT + r")\w*[ \t]+"
    r"(?:(?:стоит|стоят|находится|находятся|расположен\w*)[ \t]+)?"
    r"на[ \t]+(?P<square>[a-h][1-8])",
    re.IGNORECASE,
)

#: «Связка [цвета] [фигуры] [на] поле»: «связка пешки f7»,
#: «связка коня на d2», «связка на d2».
_RU_PIN = re.compile(
    r"связк\w*[ \t]+"
    r"(?:(?P<color>бел\w*|чёрн\w*|черн\w*)[ \t]+)?"
    r"(?:(?P<piece>" + _RU_PIECE_ALT + r")\w*[ \t]+)?"
    r"(?:на[ \t]+)?"
    r"(?P<square>[a-h][1-8])",
    re.IGNORECASE,
)

#: EN «bishop on e6», «the white rook on a1», «bishop is on e6».
_EN_ON_SQUARE = re.compile(
    r"\b(?:the[ \t]+)?(?:(?P<color>white|black)[ \t]+)?"
    r"(?P<piece>" + _EN_PIECE_ALT + r")s?[ \t]+"
    r"(?:(?:is|stands|sits|lies)[ \t]+)?on[ \t]+"
    r"(?P<square>[a-h][1-8])\b",
    re.IGNORECASE,
)

#: EN «pin of the f7 pawn»: поле идёт перед фигурой.
_EN_PIN_SQUARE_FIRST = re.compile(
    r"\bpin\w*[ \t]+(?:of[ \t]+|on[ \t]+)?(?:the[ \t]+)?"
    r"(?P<square>[a-h][1-8])[ \t]+"
    r"(?:(?P<color>white|black)[ \t]+)?"
    r"(?P<piece>" + _EN_PIECE_ALT + r")s?\b",
    re.IGNORECASE,
)

#: EN «pin of the knight on d2»: фигура идёт перед полем.
_EN_PIN_PIECE_FIRST = re.compile(
    r"\bpin\w*[ \t]+(?:of[ \t]+|on[ \t]+)?(?:the[ \t]+)?"
    r"(?:(?P<color>white|black)[ \t]+)?"
    r"(?:(?P<piece>" + _EN_PIECE_ALT + r")s?[ \t]+(?:on[ \t]+)?)?"
    r"(?P<square>[a-h][1-8])\b",
    re.IGNORECASE,
)

#: EN «the e6 bishop is pinned»: поле перед фигурой.
_EN_PIN_PASSIVE_SQUARE_FIRST = re.compile(
    r"\b(?:the[ \t]+)?(?:(?P<color>white|black)[ \t]+)?"
    r"(?P<square>[a-h][1-8])[ \t]+"
    r"(?P<piece>" + _EN_PIECE_ALT + r")s?[ \t]+"
    r"(?:is|was|are|were)[ \t]+pinned\b",
    re.IGNORECASE,
)

#: EN «the bishop on e6 is pinned»: фигура перед полем.
_EN_PIN_PASSIVE_PIECE_FIRST = re.compile(
    r"\b(?:the[ \t]+)?(?:(?P<color>white|black)[ \t]+)?"
    r"(?P<piece>" + _EN_PIECE_ALT + r")s?[ \t]+"
    r"(?:on[ \t]+)?(?P<square>[a-h][1-8])[ \t]+"
    r"(?:is|was|are|were)[ \t]+pinned\b",
    re.IGNORECASE,
)

#: Паттерны в порядке приоритета: при совпадении с одного места выигрывает
#: более специфичный (ранний) паттерн.
_CLAIM_PATTERNS: tuple[tuple[re.Pattern[str], ClaimKind], ...] = (
    (_RU_ON_SQUARE, "piece_on_square"),
    (_EN_ON_SQUARE, "piece_on_square"),
    (_RU_PIN, "pin"),
    (_EN_PIN_SQUARE_FIRST, "pin"),
    (_EN_PIN_PIECE_FIRST, "pin"),
    (_EN_PIN_PASSIVE_SQUARE_FIRST, "pin"),
    (_EN_PIN_PASSIVE_PIECE_FIRST, "pin"),
)

#: Оценка в тексте: «+0.50», «-1.2», «−0.3» (unicode minus из некоторых
#: моделей). Знак обязателен: это отсекает номера ходов и версии.
_EVAL_TEXT = re.compile(r"[+\-−]\d+\.\d+")

#: Мат в тексте: «мат в 3», «mate in 3».
_MATE_TEXT = re.compile(r"\b(?:мат\s+в|mate\s+in)\s+(\d+)\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class SemanticClaim:
    """Извлечённое из текста утверждение о позиции.

    Attributes:
        sentence: предложение, из которого взято утверждение (целиком).
        piece: тип фигуры или ``None``, если фигура в тексте не названа
            (например, «связка на d2»).
        color: цвет фигуры или ``None``, если он не назван.
        square: поле, о котором утверждает текст (``chess.Square`` — int 0..63).
        kind: ``piece_on_square`` или ``pin``.
        text: совпавший фрагмент текста (используется в сообщениях об ошибке).
    """

    sentence: str
    piece: chess.PieceType | None
    color: chess.Color | None
    square: chess.Square
    kind: ClaimKind
    text: str


@dataclass(frozen=True, slots=True)
class EvaluationClaim:
    """Извлечённое из текста числовое утверждение (KI-023).

    Ровно одно из полей ``pawns`` / ``mate_in`` заполнено.

    Attributes:
        sentence: предложение, из которого взято утверждение.
        text: совпавший фрагмент («+5.0», «мат в 3»).
        kind: ``evaluation`` (оценка в пешках) или ``mate`` (мат в N).
        pawns: оценка в пешках (знак сохраняется), если ``kind=evaluation``.
        mate_in: число ходов до мата, если ``kind=mate``.
    """

    sentence: str
    text: str
    kind: EvaluationKind
    pawns: float | None = None
    mate_in: int | None = None


#: Вид атрибуции: мотив или «лучший ход» (T-135).
AttributionKind = Literal["motif", "best_move"]


@dataclass(frozen=True, slots=True)
class AttributionClaim:
    """Утверждение «мотив/лучший ход относится к ходу N» (KI-023)."""

    sentence: str
    text: str
    kind: AttributionKind
    plies: tuple[int, ...]
    motif_type: str | None = None
    san: str | None = None


#: Мотивы, для которых проверяется атрибуция в v1 (T-135).
_ATTRIBUTABLE_MOTIFS: frozenset[str] = frozenset(
    {"fork", "pin", "hanging_piece"}
)

_RU_MOTIF_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bвилк\w*", re.IGNORECASE), "fork"),
    (re.compile(r"\bсвязк\w*", re.IGNORECASE), "pin"),
    (
        re.compile(
            r"\bвисящ\w*|\bвисит\b|\bвисят\b|\bпод[ \t]+боем\b",
            re.IGNORECASE,
        ),
        "hanging_piece",
    ),
)
_EN_MOTIF_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bfork\w*", re.IGNORECASE), "fork"),
    (re.compile(r"\bpin(?:s|ned|ning)?\b", re.IGNORECASE), "pin"),
    (
        re.compile(r"\bhanging[ \t]+piece\b|\bhang(?:s|ing)\b", re.IGNORECASE),
        "hanging_piece",
    ),
)

#: «12-й ход», «на 12-м ходу», «12-м полуходе», «ход 12».
_RU_MOVE_REF = re.compile(
    r"(?:(?P<side_before>бел\w*|чёрн\w*|черн\w*)[ \t]+)?"
    r"(?:"
    r"(?P<ply>\d{1,3})[ \t]*(?:-?(?:й|м|ом|ем))?[ \t]*полуход[а-я]*"
    r"|(?P<num>\d{1,3})[ \t]*(?:-?(?:й|м|ом|ем))?[ \t]*ход\w*"
    r"|ход\w*[ \t]*(?P<num2>\d{1,3})\b"
    r")"
    r"(?:[ \t]+(?P<side_after>бел\w*|чёрн\w*|черн\w*))?",
    re.IGNORECASE,
)
_RU_ELLIPSIS_REF = re.compile(r"(?P<num>\d{1,3})\s*(?:\.\.\.|…)", re.IGNORECASE)
_EN_MOVE_REF = re.compile(
    r"(?:(?P<side_before>white|black)[ \t]+)?"
    r"(?:move[ \t]+(?P<num>\d{1,3})|(?P<num2>\d{1,3})(?:st|nd|rd|th)?[ \t]+move)"
    r"(?:[ \t]+(?P<side_after>white|black))?",
    re.IGNORECASE,
)

_RU_BEST_PHRASES = re.compile(
    r"(?:лучш\w*[ \t]+ход\w*|"
    r"лучше[ \t]+(?:было[ \t]+)?(?:сыграть[ \t]+|пойти[ \t]+)?|"
    r"движок[ \t]+(?:предпочит\w*|предлаг\w*|считает[ \t]+лучшим))",
    re.IGNORECASE,
)
_EN_BEST_PHRASES = re.compile(
    r"(?:\bbest[ \t]+move\b|\bbetter[ \t]+(?:was|is)\b|"
    r"\bengine(?:'s)?[ \t]+best\b|\bengine[ \t]+preferred\b)",
    re.IGNORECASE,
)


def _move_ref_plies(sentence: str) -> tuple[int, ...]:
    """Полуходы, на которые ссылается предложение (пусто — ссылки нет)."""
    plies: set[int] = set()
    for pattern in (_RU_MOVE_REF, _EN_MOVE_REF):
        for match in pattern.finditer(sentence):
            groups = match.groupdict()
            side_raw = groups.get("side_before") or groups.get("side_after")
            side = _parse_color(side_raw)
            if groups.get("ply"):
                plies.add(int(groups["ply"]))
                continue
            number_raw = groups.get("num") or groups.get("num2")
            if not number_raw:
                continue
            number = int(number_raw)
            if side == chess.WHITE:
                plies.add(2 * number - 1)
            elif side == chess.BLACK:
                plies.add(2 * number)
            else:
                plies.add(2 * number - 1)
                plies.add(2 * number)
    for match in _RU_ELLIPSIS_REF.finditer(sentence):
        number = int(match.group("num"))
        plies.add(2 * number)
    return tuple(sorted(plies))


def _sentence_pairs(text: str) -> list[tuple[int, str, str]]:
    """(start, sentence, previous_sentence) для каждого предложения."""
    spans = _sentence_spans(text)
    result: list[tuple[int, str, str]] = []
    for index, (start, end) in enumerate(spans):
        sentence = text[start:end].strip()
        previous = ""
        if index > 0:
            prev_start, prev_end = spans[index - 1]
            between = text[prev_end:start]
            if "\n\n" not in between:
                previous = text[prev_start:prev_end].strip()
        result.append((start, sentence, previous))
    return result


def extract_attribution_claims(text: str) -> list[AttributionClaim]:
    """Извлечь утверждения «мотив/лучший ход на ходу N» (RU/EN).

    Если в предложении нет ссылки на ход, берётся ссылка из предыдущего
    предложения того же абзаца. Без ссылки утверждение не проверяется —
    это главный предохранитель от ложных срабатываний.
    """
    if not text or not text.strip():
        return []
    claims: list[AttributionClaim] = []
    seen: set[tuple[object, ...]] = set()
    for _start, sentence, previous in _sentence_pairs(text):
        plies = _move_ref_plies(sentence) or _move_ref_plies(previous)
        if not plies:
            continue
        for pattern, motif_type in (*_RU_MOTIF_PATTERNS, *_EN_MOTIF_PATTERNS):
            for match in pattern.finditer(sentence):
                motif_key = ("motif", motif_type, plies, _normalize_text(sentence))
                if motif_key in seen:
                    continue
                seen.add(motif_key)
                claims.append(
                    AttributionClaim(
                        sentence=sentence,
                        text=" ".join(match.group(0).split()),
                        kind="motif",
                        plies=plies,
                        motif_type=motif_type,
                    )
                )
        for phrase_pattern in (_RU_BEST_PHRASES, _EN_BEST_PHRASES):
            for phrase in phrase_pattern.finditer(sentence):
                tail = sentence[phrase.end() : phrase.end() + 80]
                san_match = SAN_PATTERN.search(tail)
                if san_match is None:
                    continue
                best_key = ("best_move", plies, _normalize_text(sentence))
                if best_key in seen:
                    continue
                seen.add(best_key)
                claims.append(
                    AttributionClaim(
                        sentence=sentence,
                        text=" ".join(
                            sentence[phrase.start() : phrase.end() + san_match.end()].split()
                        ),
                        kind="best_move",
                        plies=plies,
                        san=san_match.group(0),
                    )
                )
    return claims


def extract_semantic_claims(text: str) -> list[SemanticClaim]:
    """Извлечь семантические утверждения из текста комментария.

    Быстрый путь: текст без утверждений (обычный разбор ходов, «ход на e4»,
    голая клетка) даёт пустой список. Утверждения «фигура на поле»,
    попавшие внутрь фразы о связке, не дублируются.

    Args:
        text: текст ответа LLM.

    Returns:
        Утверждения в порядке появления в тексте.
    """
    if not text or not text.strip():
        return []
    spans = _sentence_spans(text)
    if not spans:
        return []
    starts = [start for start, _ in spans]

    candidates: list[tuple[int, int, int, SemanticClaim]] = []
    for priority, (pattern, kind) in enumerate(_CLAIM_PATTERNS):
        for match in pattern.finditer(text):
            sentence = _sentence_for_match(match.start(), text, spans, starts)
            if sentence is None:
                continue
            claim = _build_claim(match, kind, sentence)
            if claim is not None:
                candidates.append((match.start(), match.end(), priority, claim))
    if not candidates:
        return []

    pin_spans = [
        (start, end)
        for start, end, _, claim in candidates
        if claim.kind == "pin"
    ]
    claims: list[SemanticClaim] = []
    seen: set[tuple[object, ...]] = set()
    for start, end, _, claim in sorted(
        candidates, key=lambda item: (item[0], item[2])
    ):
        # «Связка коня на d2» содержит ещё и «конь на d2»: это одно
        # утверждение, а не два.
        if claim.kind == "piece_on_square" and _inside_any(start, end, pin_spans):
            continue
        if claim.kind == "pin":
            # Для связки одного поля в одном предложении достаточно: разные
            # EN-паттерны описывают одну и ту же фразу.
            key: tuple[object, ...] = (
                "pin",
                claim.square,
                _normalize_text(claim.sentence),
            )
        else:
            key = ("piece_on_square", claim.square, claim.piece, claim.color)
        if key in seen:
            continue
        seen.add(key)
        claims.append(claim)
    return claims


def extract_evaluation_claims(text: str) -> list[EvaluationClaim]:
    """Извлечь из текста оценки («+0.50») и маты («мат в 3»).

    Оценка должна быть записана как знаковое число с десятичной точкой —
    это формат пакета фактов (`+0.20`, `-1.50`). «+5» без дробной части не
    считается оценкой: так модель может писать номер хода/варианта.

    Args:
        text: текст ответа LLM.

    Returns:
        Утверждения в порядке появления; дубликаты в одном предложении
        схлопываются.
    """
    if not text or not text.strip():
        return []
    spans = _sentence_spans(text)
    if not spans:
        return []
    starts = [start for start, _ in spans]

    candidates: list[tuple[int, EvaluationClaim]] = []
    for match in _EVAL_TEXT.finditer(text):
        sentence = _sentence_for_match(match.start(), text, spans, starts)
        if sentence is None:
            continue
        raw = match.group(0).replace("−", "-")
        try:
            pawns = float(raw)
        except ValueError:  # pragma: no cover - regex гарантирует число
            continue
        candidates.append(
            (
                match.start(),
                EvaluationClaim(
                    sentence=sentence,
                    text=" ".join(match.group(0).split()),
                    kind="evaluation",
                    pawns=pawns,
                ),
            )
        )

    for match in _MATE_TEXT.finditer(text):
        sentence = _sentence_for_match(match.start(), text, spans, starts)
        if sentence is None:
            continue
        mate_in = int(match.group(1))
        candidates.append(
            (
                match.start(),
                EvaluationClaim(
                    sentence=sentence,
                    text=" ".join(match.group(0).split()),
                    kind="mate",
                    mate_in=mate_in,
                ),
            )
        )

    claims: list[EvaluationClaim] = []
    seen: set[tuple[object, ...]] = set()
    for _, claim in sorted(candidates, key=lambda item: item[0]):
        key: tuple[object, ...] = (
            claim.kind,
            claim.pawns,
            claim.mate_in,
            _normalize_text(claim.sentence),
        )
        if key in seen:
            continue
        seen.add(key)
        claims.append(claim)
    return claims


def validate_semantic_claims(
    text: str,
    initial_fen: str,
    *,
    mainline_san: Sequence[str] | None = None,
    extra_fens: Sequence[str] | None = None,
    analyses: Sequence[MoveAnalysis] | None = None,
) -> tuple[bool, list[str]]:
    """Проверить, что утверждения текста согласуются с позициями и фактами.

    Утверждение о фигуре считается корректным, если описанная в нём фигура
    стоит на указанном поле **хотя бы в одной** известной позиции (стартовая,
    позиции после ходов mainline, позиции PV-линий движка). Для связок
    проверяется только наличие фигуры на поле — геометрия связки не
    проверяется.

    Оценка из текста корректна, если она отличается от любой оценки
    `MoveAnalysis` не более чем на :data:`EVAL_TOLERANCE_PAWNS` (0.5 пешки);
    «мат в N» — если в анализе есть мат в N ходов (сторона не важна).
    Если ``analyses`` не переданы, числовые утверждения не проверяются
    (обратная совместимость одиночных вызовов).

    Args:
        text: текст ответа LLM.
        initial_fen: стартовая позиция партии.
        mainline_san: ходы партии (SAN) — по ним строятся позиции.
        extra_fens: дополнительные позиции (PV-линии движка).
        analyses: анализы ходов — источник оценок и матов; None — не
            проверять числовые утверждения.

    Returns:
        ``(все_корректны, список_проблем)``: проблемы — короткие фрагменты
        текста («слон на e6», «+5.0»), без повторов, в порядке появления.

    Raises:
        InvalidFenError: `initial_fen` или один из `extra_fens` некорректен.
    """
    claims = extract_semantic_claims(text)
    evaluation_claims = (
        extract_evaluation_claims(text) if analyses else []
    )
    attribution_claims = extract_attribution_claims(text) if analyses else []
    if not claims and not evaluation_claims and not attribution_claims:
        return (True, [])

    tracer = get_tracer()
    with tracer.start_as_current_span("semantic.validate") as span:
        # Атрибуты — только счётчики, без текста LLM и FEN (без PII).
        span.set_attribute("semantic.claims", len(claims))
        span.set_attribute(
            "semantic.evaluation_claims", len(evaluation_claims)
        )
        span.set_attribute(
            "semantic.attribution_claims", len(attribution_claims)
        )
        if mainline_san is not None:
            span.set_attribute("semantic.mainline_moves", len(mainline_san))
        if extra_fens is not None:
            span.set_attribute("semantic.extra_fens", len(extra_fens))
        try:
            positions = _known_positions(
                initial_fen, mainline_san, extra_fens
            )
            known_cp, known_mates = _known_evaluations(analyses or ())
            problems: list[str] = []
            seen: set[str] = set()
            for claim in claims:
                if _claim_holds(claim, positions):
                    continue
                label = _problem_label(claim)
                if label and label not in seen:
                    seen.add(label)
                    problems.append(label)
            for evaluation in evaluation_claims:
                if _evaluation_holds(evaluation, known_cp, known_mates):
                    continue
                label = _normalize_text(evaluation.text)
                if label and label not in seen:
                    seen.add(label)
                    problems.append(label)
            analyses_by_ply = {analysis.ply: analysis for analysis in analyses or ()}
            for attribution in attribution_claims:
                if _attribution_holds(attribution, analyses_by_ply, positions):
                    continue
                label = _normalize_text(attribution.text)
                if label and label not in seen:
                    seen.add(label)
                    problems.append(label)
        except Exception as exc:
            span.record_exception(exc)
            span.set_status(Status(StatusCode.ERROR, type(exc).__name__))
            raise
        span.set_attribute("semantic.problems", len(problems))
        span.set_attribute("semantic.valid", not problems)
        span.set_status(Status(StatusCode.OK))
        return (not problems, problems)


def strip_invalid_claims(text: str, problems: Sequence[str]) -> str:
    """Вырезать предложения с невалидными утверждениями.

    Предложения с проблемными фрагментами удаляются целиком (сравнение без
    учёта регистра и лишних пробелов, ``ё``/``е`` не различаются), остальные
    сохраняются. Абзацы (пустые строки) сохраняются, одиночные переводы
    строк внутри абзаца схлопываются в пробел, двойные пробелы убираются.

    Если после вырезания не осталось текста (все предложения оказались
    невалидны или `problems` не встречаются в тексте), возвращается исходный
    текст: функция не имеет права вернуть пустую строку вместо комментария.

    Args:
        text: исходный текст.
        problems: короткие фрагменты из :func:`validate_semantic_claims`.

    Returns:
        Очищенный текст или исходный, если удалять нечего.
    """
    if not text or not problems:
        return text
    needles = [
        normalized
        for normalized in (_normalize_text(problem) for problem in problems)
        if normalized
    ]
    if not needles:
        return text

    removed_any = False
    paragraphs: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT.split(text):
        kept: list[str] = []
        for match in _SENTENCE_TOKEN.finditer(paragraph):
            sentence = " ".join(match.group(0).split())
            if not sentence:
                continue
            haystack = _normalize_text(sentence)
            if any(needle in haystack for needle in needles):
                removed_any = True
                continue
            kept.append(sentence)
        if kept:
            paragraphs.append(" ".join(kept))
    if not removed_any or not paragraphs:
        return text
    return "\n\n".join(paragraphs)


def semantic_warning(problems: Sequence[str], language: str = "ru") -> str:
    """Короткое предупреждение для повторной генерации (без пакета фактов).

    Args:
        problems: фрагменты невалидных утверждений (фигуры, оценки, маты).
        language: ``ru`` или ``en`` — язык подсказки.

    Returns:
        Текст предупреждения без пакета фактов.
    """
    bad = ", ".join(problems)
    if language == "en":
        return (
            "WARNING: the previous answer contained claims that do not match "
            f"the game facts: {bad}. Rewrite the commentary using only moves, "
            "pieces and evaluations from the fact package."
        )
    return (
        "ВНИМАНИЕ: в предыдущем ответе были утверждения, которые не "
        f"согласуются с фактами партии: {bad}. Перепиши комментарий, "
        "используя только ходы, фигуры и оценки из пакета фактов."
    )


def semantic_retry_prompt(
    package: str, problems: Sequence[str], language: str = "ru"
) -> str:
    """Пакет фактов + подсказка переписать комментарий без «чужих» фигур.

    Стиль повторяет :func:`app.commentary.service._moves_warning` для
    нелегальных ходов: сначала пакет фактов, затем предупреждение с
    перечислением проблем.

    Args:
        package: пакет фактов (или любой исходный промпт).
        problems: фрагменты невалидных утверждений.
        language: ``ru`` или ``en`` — язык подсказки.

    Returns:
        Промпт для повторного запроса к LLM.
    """
    return f"{package}\n\n{semantic_warning(problems, language)}"


@dataclass(frozen=True, slots=True)
class CjkSanitizeResult:
    """Итог очистки текста от CJK-иероглифов (KI-060).

    Attributes:
        text: очищенный текст; пустая строка, если ответ отклонён.
        cjk_chars: сколько иероглифов было в исходном тексте.
        removed_sentences: сколько предложений вырезано.
        share: доля иероглифов среди непустых символов исходного текста.
        rejected: ответ отклонён целиком (иероглифов слишком много или после
            вырезания не осталось текста).
    """

    text: str
    cjk_chars: int
    removed_sentences: int
    share: float
    rejected: bool


def count_cjk(text: str) -> int:
    """Число символов CJK Unified Ideographs в тексте."""
    return len(CJK_PATTERN.findall(text))


def has_cjk(text: str) -> bool:
    """Есть ли в тексте хотя бы один китайский иероглиф."""
    return CJK_PATTERN.search(text) is not None


def cjk_share(text: str) -> float:
    """Доля иероглифов среди непустых символов (0.0 для пустого текста)."""
    meaningful = sum(1 for char in text if not char.isspace())
    if meaningful == 0:
        return 0.0
    return count_cjk(text) / meaningful


def strip_cjk_sentences(text: str) -> tuple[str, int]:
    """Вырезать предложения, содержащие иероглифы.

    Абзацы (пустые строки) сохраняются; одиночные переводы строк внутри
    абзаца схлопываются в пробел. Если иероглифов нет или вырезать нечего,
    возвращается исходный текст и ``0``.

    Args:
        text: текст ответа LLM.

    Returns:
        ``(очищенный_текст, число_вырезанных_предложений)``; пустая строка,
        если все предложения оказались с иероглифами.
    """
    if not has_cjk(text):
        return text, 0
    removed = 0
    paragraphs: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT.split(text):
        kept: list[str] = []
        for match in _SENTENCE_TOKEN.finditer(paragraph):
            sentence = match.group(0).strip()
            if not sentence:
                continue
            if has_cjk(sentence):
                removed += 1
                continue
            kept.append(sentence)
        if kept:
            paragraphs.append(" ".join(kept))
    if removed == 0:
        return text, 0
    return "\n\n".join(paragraphs), removed


def sanitize_cjk(
    text: str, *, max_share: float = CJK_MAX_SHARE
) -> CjkSanitizeResult:
    """Очистить ответ LLM от иероглифов или отклонить его.

    Логика повторной ошибки после одного retry (KI-060):

    * иероглифов нет — текст возвращается без изменений;
    * доля иероглифов выше ``max_share`` — ответ отклоняется целиком
      (``rejected=True``), потому что вырезание оставит бессмысленный
      огрызок;
    * иначе вырезаются предложения с иероглифами; если текста не осталось,
      ответ тоже отклоняется.

    Args:
        text: текст ответа LLM.
        max_share: максимальная допустимая доля иероглифов (0..1).

    Returns:
        :class:`CjkSanitizeResult` с очищенным текстом и счётчиками.

    Raises:
        ValueError: ``max_share`` вне диапазона 0..1.
    """
    if not 0.0 <= max_share <= 1.0:
        raise ValueError(f"max_share должен быть в 0..1, получено {max_share}")
    cjk_chars = count_cjk(text)
    share = cjk_share(text)
    if cjk_chars == 0:
        return CjkSanitizeResult(text, 0, 0, 0.0, False)
    if share > max_share:
        return CjkSanitizeResult("", cjk_chars, 0, share, True)
    stripped, removed = strip_cjk_sentences(text)
    if not stripped.strip():
        return CjkSanitizeResult("", cjk_chars, removed, share, True)
    return CjkSanitizeResult(stripped, cjk_chars, removed, share, False)


def cjk_warning(language: str = "ru") -> str:
    """Подсказка для одного retry без китайских иероглифов.

    Args:
        language: ``ru`` или ``en`` — язык подсказки.

    Returns:
        Короткое предупреждение без пакета фактов.
    """
    if language == "en":
        return (
            "WARNING: the previous answer contained Chinese characters. "
            "Answer in English only. Remove all Chinese characters."
        )
    return (
        "ВНИМАНИЕ: в предыдущем ответе были китайские иероглифы. "
        "Отвечай только на русском языке. Убери китайские иероглифы."
    )


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """Границы предложений (без переводов строк) в исходном тексте."""
    return [
        (match.start(), match.end()) for match in _SENTENCE_TOKEN.finditer(text)
    ]


def _sentence_for_match(
    start: int,
    text: str,
    spans: Sequence[tuple[int, int]],
    starts: Sequence[int],
) -> str | None:
    """Предложение, содержащее позицию `start`, или ``None``."""
    index = bisect.bisect_right(starts, start) - 1
    if index < 0:
        return None
    span_start, span_end = spans[index]
    if not span_start <= start < span_end:
        return None
    return text[span_start:span_end].strip()


def _build_claim(
    match: re.Match[str], kind: ClaimKind, sentence: str
) -> SemanticClaim | None:
    """Собрать :class:`SemanticClaim` из совпадения регулярного выражения."""
    square_raw = match.group("square")
    if not square_raw:
        return None
    try:
        square = chess.parse_square(square_raw.lower())
    except ValueError:
        return None
    return SemanticClaim(
        sentence=sentence,
        piece=_parse_piece(match.groupdict().get("piece")),
        color=_parse_color(match.groupdict().get("color")),
        square=square,
        kind=kind,
        text=" ".join(match.group(0).split()),
    )


def _parse_piece(raw: str | None) -> chess.PieceType | None:
    """Название фигуры (RU/EN, любой падеж) → ``chess.PieceType``."""
    if not raw:
        return None
    word = raw.strip().lower()
    for stem, piece in _RU_PIECES:
        if word.startswith(stem):
            return piece
    for name, piece in _EN_PIECES:
        if word.startswith(name):
            return piece
    return None


def _parse_color(raw: str | None) -> chess.Color | None:
    """Название цвета (RU/EN) → ``chess.Color``."""
    if not raw:
        return None
    word = raw.strip().lower()
    if word.startswith("бел") or word.startswith("white"):
        return chess.WHITE
    if word.startswith(("чёрн", "черн", "black")):
        return chess.BLACK
    return None


def _known_positions(
    initial_fen: str,
    mainline_san: Sequence[str] | None,
    extra_fens: Sequence[str] | None,
) -> list[chess.Board]:
    """Позиции для сверки: старт + mainline + PV-линии движка.

    Повторяет подход :func:`app.engine.validator._mainline_positions`
    (валидатор не модифицируем): стартовая позиция, затем каждая позиция
    после легального хода mainline; ход, который не парсится, обрывает
    построение. Дополнительные FEN добавляются как есть.
    """
    start = parse_fen(initial_fen)
    positions = [start.copy()]
    if mainline_san:
        board = chess.Board(start.fen())
        for san in mainline_san:
            try:
                move = board.parse_san(san)
            except ValueError:
                break
            board.push(move)
            positions.append(board.copy())
    for fen in extra_fens or ():
        positions.append(parse_fen(fen))
    return positions


def _claim_holds(claim: SemanticClaim, positions: Sequence[chess.Board]) -> bool:
    """Верно ли утверждение хотя бы в одной из известных позиций."""
    for board in positions:
        piece = board.piece_at(claim.square)
        if piece is None:
            continue
        if claim.piece is not None and piece.piece_type != claim.piece:
            continue
        if claim.color is not None and piece.color != claim.color:
            continue
        return True
    return False


def _normalize_san(san: str) -> str:
    """Нормализовать SAN для сравнения (без +/#/!, 0→O)."""
    cleaned = san.strip().replace("0", "O")
    return "".join(char for char in cleaned if char not in "+#!? ")


def _attribution_holds(
    claim: AttributionClaim,
    analyses_by_ply: dict[int, MoveAnalysis],
    positions: Sequence[chess.Board],
) -> bool:
    """Согласуется ли атрибуция мотива/лучшего хода с `MoveAnalysis`."""
    plies = [ply for ply in claim.plies if ply in analyses_by_ply]
    if not plies:
        return True  # ссылка вне выборки — не наказываем

    if claim.kind == "motif":
        if claim.motif_type not in _ATTRIBUTABLE_MOTIFS:
            return True
        if not any(analysis.motifs for analysis in analyses_by_ply.values()):
            return True  # разметки нет (stub/усечённый анализ) — skip
        return any(
            motif.type == claim.motif_type
            for ply in plies
            for motif in analyses_by_ply[ply].motifs
        )

    san = claim.san or ""
    verifiable = False
    normalized = _normalize_san(san)
    for ply in plies:
        analysis = analyses_by_ply[ply]
        if analysis.best_move_known:
            verifiable = True
            if _normalize_san(analysis.best_move_san) == normalized:
                return True
        if analysis.lines:
            verifiable = True
            before_index = ply - 1
            if 0 <= before_index < len(positions):
                try:
                    move = positions[before_index].parse_san(san)
                except ValueError:
                    move = None
                if (
                    move is not None
                    and analysis.lines[0].pv
                    and move.uci() == analysis.lines[0].pv[0]
                ):
                    return True
    if not verifiable:
        return True  # нельзя ни подтвердить, ни опровергнуть
    return False


def _known_evaluations(
    analyses: Sequence[MoveAnalysis],
) -> tuple[set[int], set[int]]:
    """Оценки (сантипешки за белых) и маты из анализа партии.

    `MoveAnalysis.eval_before`/`eval_after` хранятся с точки зрения
    сделавшего ход, а пакет фактов печатает оценку за белых. Знак
    восстанавливается по чётности полухода — так же, как в
    `scripts/evaluate_llm._report` и `app.llm.prompts._format_eval`.

    Returns:
        ``(оценки_cp_за_белых, абсолютные_мат_в_N)``.
    """
    cp_values: set[int] = set()
    mate_values: set[int] = set()
    for analysis in analyses:
        sign = 1 if analysis.ply % 2 == 1 else -1
        cp_values.add(analysis.eval_before * sign)
        cp_values.add(analysis.eval_after * sign)
        if analysis.mate_after is not None:
            mate_values.add(abs(analysis.mate_after))
        for line in analysis.lines:
            if line.score_cp is not None:
                cp_values.add(line.score_cp * sign)
            if line.mate is not None:
                mate_values.add(abs(line.mate))
    return cp_values, mate_values


def _evaluation_holds(
    claim: EvaluationClaim,
    known_cp: set[int],
    known_mates: set[int],
) -> bool:
    """Согласуется ли числовое утверждение с фактами анализа."""
    if claim.kind == "mate":
        return claim.mate_in is not None and claim.mate_in in known_mates
    if claim.pawns is None:
        return False
    text_cp = round(claim.pawns * 100)
    return any(
        abs(text_cp - known) <= _EVAL_TOLERANCE_CP for known in known_cp
    )


def _problem_label(claim: SemanticClaim) -> str:
    """Короткая подпись проблемы для ответа/подсказки (без повторов)."""
    return _normalize_text(claim.text)


def _normalize_text(value: str) -> str:
    """Lowercase + схлопывание пробелов, ``ё`` → ``е`` (устойчивое сравнение)."""
    lowered = value.lower().replace("ё", "е")
    return " ".join(lowered.split())


def _inside_any(
    start: int, end: int, spans: Sequence[tuple[int, int]]
) -> bool:
    """Полностью ли диапазон ``[start, end)`` внутри одного из `spans`."""
    return any(span_start <= start and end <= span_end for span_start, span_end in spans)
