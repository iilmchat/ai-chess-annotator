"""Планировщик retention/агрегации (T-141, KI-048/049/054).

Отдельный процесс в том же образе, что `app`, поэтому видит БД, Redis и
`EXPORT_DIR` без docker.sock и без root-привилегий. Расписание — UTC:
03:15 prune llm_calls, 03:45 prune export_jobs, 1-е число 04:00 — месячная
агрегация usage_daily за предыдущий месяц.

Запуск: ``python -m app.scheduler``. ``SCHEDULER_DRY_RUN=true`` добавляет
``--dry-run`` к prune/aggregate (первый запуск без удаления данных).
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import structlog

from app.config import Settings, get_settings

__all__ = ["JOBS", "Job", "due_jobs", "main", "run_job"]

logger = structlog.get_logger(__name__)

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
#: Как часто проверять расписание (секунды).
POLL_INTERVAL_S = 30
#: Потолок одного прогона.
JOB_TIMEOUT_S = 30 * 60


@dataclass(frozen=True, slots=True)
class Job:
    """Одна периодическая задача."""

    name: str
    script: str
    hour: int
    minute: int
    day_of_month: int | None = None

    def due(self, now: datetime, last_run: date | None) -> bool:
        """Пора ли запускать: время наступило и сегодня ещё не запускали."""
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        if self.day_of_month is not None and now.day != self.day_of_month:
            return False
        if (now.hour, now.minute) < (self.hour, self.minute):
            return False
        return last_run != now.date()


JOBS: tuple[Job, ...] = (
    Job("prune_llm_calls", "prune_llm_calls.py", 3, 15),
    Job("prune_export_jobs", "prune_export_jobs.py", 3, 45),
    Job("aggregate_usage", "aggregate_usage.py", 4, 0, day_of_month=1),
)


def due_jobs(
    now: datetime, last_runs: Mapping[str, date | None]
) -> list[Job]:
    """Задачи, которые пора запустить (чистая функция для тестов)."""
    return [job for job in JOBS if job.due(now, last_runs.get(job.name))]


def _command(job: Job, settings: Settings, now: datetime) -> list[str]:
    """Команда запуска скрипта; месяц для агрегации — предыдущий."""
    command = [sys.executable, str(_SCRIPTS_DIR / job.script), "--json"]
    if job.name == "aggregate_usage":
        first = now.replace(day=1)
        previous = first - timedelta(days=1)
        command.extend(["--month", previous.strftime("%Y-%m")])
    if settings.scheduler_dry_run:
        command.append("--dry-run")
    return command


async def _notify(settings: Settings, message: str) -> None:
    """Best-effort webhook (Slack-совместимый текст), ошибки не валят цикл."""
    url = settings.scheduler_alert_webhook_url
    if not url:
        return
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(url, json={"text": message})
    except Exception as exc:
        logger.warning("scheduler_alert_failed", error=str(exc))


async def run_job(job: Job, settings: Settings, now: datetime) -> bool:
    """Запустить скрипт; вернуть успех и отправить heartbeat/алерт."""
    process = await asyncio.create_subprocess_exec(
        *_command(job, settings, now),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(), timeout=JOB_TIMEOUT_S
        )
    except TimeoutError:
        process.kill()
        await process.wait()
        logger.error("scheduler_job_timeout", job=job.name)
        await _notify(settings, f"ChessAnnotator cron timeout: {job.name}")
        return False

    output = (stdout or b"").decode("utf-8", "replace").strip()
    errors = (stderr or b"").decode("utf-8", "replace").strip()
    if process.returncode != 0:
        logger.error(
            "scheduler_job_failed",
            job=job.name,
            code=process.returncode,
            stderr=errors[-1000:],
        )
        await _notify(
            settings,
            f"ChessAnnotator cron failed: {job.name} rc={process.returncode}",
        )
        return False

    logger.info("scheduler_job_done", job=job.name, output=output[-1000:])
    heartbeat = settings.scheduler_heartbeat_url
    if heartbeat:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.get(heartbeat)
        except Exception as exc:
            logger.warning("scheduler_heartbeat_failed", error=str(exc))
    return True


async def _loop(settings: Settings) -> None:
    """Основной цикл: раз в POLL_INTERVAL_S проверяет расписание."""
    last_runs: dict[str, date] = {}
    while True:
        now = datetime.now(UTC)
        for job in due_jobs(now, last_runs):
            if await run_job(job, settings, now):
                last_runs[job.name] = now.date()
            else:
                # Не долбим БД каждые 30 секунд: следующий запуск — завтра.
                # Алерт уже отправлен, оператор разберётся по логам.
                last_runs[job.name] = now.date()
        await asyncio.sleep(POLL_INTERVAL_S)


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа `python -m app.scheduler`."""
    settings = get_settings()
    try:
        asyncio.run(_loop(settings))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
