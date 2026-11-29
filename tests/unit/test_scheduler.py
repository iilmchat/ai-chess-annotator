"""T-141: расписание retention/агрегации (чистая логика)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.scheduler import JOBS, due_jobs


def _at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


def test_nothing_due_before_schedule() -> None:
    assert due_jobs(_at(2, 3, 14), {}) == []


def test_daily_prune_due_and_not_repeated_same_day() -> None:
    job = next(job for job in JOBS if job.name == "prune_llm_calls")
    assert job.due(_at(2, 3, 15), None) is True
    assert job.due(_at(2, 3, 15), date(2026, 12, 2)) is False
    assert job.due(_at(3, 3, 15), date(2026, 12, 2)) is True


def test_export_prune_is_separate_time() -> None:
    due = due_jobs(_at(2, 3, 15), {})
    assert [job.name for job in due] == ["prune_llm_calls"]
    done = {"prune_llm_calls": date(2026, 12, 2)}
    due = due_jobs(_at(2, 3, 45), done)
    assert [job.name for job in due] == ["prune_export_jobs"]


def test_monthly_aggregate_only_on_first_day() -> None:
    daily_done = {
        "prune_llm_calls": date(2026, 12, 1),
        "prune_export_jobs": date(2026, 12, 1),
    }
    assert [job.name for job in due_jobs(_at(1, 4, 0), daily_done)] == [
        "aggregate_usage"
    ]
    next_day = {
        "prune_llm_calls": date(2026, 12, 2),
        "prune_export_jobs": date(2026, 12, 2),
        "aggregate_usage": date(2026, 12, 1),
    }
    assert due_jobs(_at(2, 4, 0), next_day) == []


def test_failed_job_not_retried_same_day() -> None:
    # Реализация помечает день как обработанный и после ошибки; проверяем
    # контракт «не долбить БД каждые 30 секунд».
    job = next(job for job in JOBS if job.name == "prune_llm_calls")
    assert job.due(_at(2, 3, 15), date(2026, 12, 2)) is False
