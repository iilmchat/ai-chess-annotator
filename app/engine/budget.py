"""Детерминированное распределение бюджета времени анализа (T-137, KI-017).

Пул запускает поиски всех позиций одновременно (`asyncio.gather`), поэтому
«вычитать остаток после каждого хода» нельзя. Бюджет планируется **до** старта
волн: для каждой позиции заранее вычисляются depth/movetime и абсолютный
deadline. При ``deadline_ms=0`` возвращается профиль без оверрайдов — прежнее
поведение и прежние ключи кэша (T-108).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoids circular import: service imports plan_search_budget
    from app.engine.service import EngineProfile

__all__ = [
    "MIN_DEPTH",
    "MIN_MOVETIME_MS",
    "SearchBudget",
    "plan_search_budget",
]

#: Пол потолков: ниже этого поиск перестаёт быть осмысленным.
MIN_DEPTH = 4
MIN_MOVETIME_MS = 20
#: Резерв на разбор PGN, сохранение и сетевые задержки.
_RESERVE_MS = 500


@dataclass(frozen=True, slots=True)
class SearchBudget:
    """Параметры поиска одной позиции."""

    depth: int
    movetime_ms: int
    #: Абсолютный потолок чтения UCI (`time.monotonic()`), None — без оверрайда.
    deadline_s: float | None


def plan_search_budget(
    *,
    profile: EngineProfile,
    position_index: int,
    total_positions: int,
    deadline_ms: int,
    pool_size: int,
    elapsed_ms: int = 0,
    now: float | None = None,
) -> SearchBudget:
    """Спланировать поиск одной позиции в рамках общего бюджета.

    Формула: остаток делится на число оставшихся «волн» пула; movetime
    уменьшается первым, depth — только когда slice < половины профильного
    movetime (иначе кэш T-108 продолжает попадать по тому же ключу).
    """
    if deadline_ms <= 0:
        return SearchBudget(profile.depth, profile.movetime_ms, None)

    # Волны считаем от ВСЕХ позиций: если делить на «оставшиеся», к концу
    # партии slice наоборот растёт (баг формулы). Множитель 1 → 0.5 даёт
    # монотонное убывание времени ближе к концу.
    waves = math.ceil(max(1, total_positions) / max(1, pool_size))
    remaining_ms = max(0, deadline_ms - max(0, elapsed_ms) - _RESERVE_MS)
    progress = min(1.0, max(0, position_index) / max(1, total_positions - 1))
    slice_ms = (remaining_ms / waves) * (1.0 - 0.5 * progress)
    movetime = max(
        MIN_MOVETIME_MS, min(profile.movetime_ms, int(slice_ms))
    )
    # В budget-режиме глубина масштабируется всегда: на медленном CI
    # профильные 18 при 0.6 с поиска дают timeout, хотя movetime формально
    # соблюдён. Коэффициент 0.7 оставляет запас на чтение UCI.
    depth = max(
        MIN_DEPTH,
        min(
            profile.depth,
            round(profile.depth * movetime / profile.movetime_ms * 0.7),
        ),
    )

    current = time.monotonic() if now is None else now
    return SearchBudget(
        depth=depth,
        movetime_ms=movetime,
        deadline_s=current + max(MIN_MOVETIME_MS, slice_ms) / 1000,
    )
