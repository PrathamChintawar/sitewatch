from __future__ import annotations

import logging
import multiprocessing
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from multiprocessing.connection import Connection
from multiprocessing.context import BaseContext
from multiprocessing.process import BaseProcess
from typing import Literal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.database import SessionLocal
from app.engine.fetcher import BrowserSession
from app.engine.jobs import (
    JobLeaseLostError,
    JobQueue,
    claim_jobs,
    complete_job,
    fail_job,
    requeue_job,
)
from app.engine.pipeline import run_check
from app.models import Check, Job, Monitor, Notification
from app.workers.domain_rate_limit import wait_for_url_slot

_logger = logging.getLogger(__name__)
_URL_IN_ERROR = re.compile(r"https?://\S+", re.IGNORECASE)
_HTTP_STATUS_IN_ERROR = re.compile(r"HTTP response returned status (\d{3})")
_FailureKind = Literal["blocked", "permanent", "retryable"]


@dataclass(frozen=True)
class _JobLease:
    job_id: UUID
    monitor_id: UUID
    locked_at: datetime
    attempts: int
    started_at: datetime


@dataclass
class _WorkerSlot:
    process: BaseProcess
    connection: Connection
    ready: bool
    ready_since: float
    lease: _JobLease | None = None
    started_at: float | None = None


def _safe_error(message: str) -> str:
    safe_message = _URL_IN_ERROR.sub("[URL]", message).strip() or "Job failed"
    return safe_message[:1000]


def _same_timestamp(left: datetime, right: datetime) -> bool:
    if left.tzinfo is None and right.tzinfo is not None:
        left = left.replace(tzinfo=timezone.utc)
    elif right.tzinfo is None and left.tzinfo is not None:
        right = right.replace(tzinfo=timezone.utc)
    return left == right


def _failure_kind(error: str) -> _FailureKind:
    if "CAPTCHA challenge detected" in error:
        return "blocked"
    match = _HTTP_STATUS_IN_ERROR.search(error)
    if match is None:
        return "retryable"
    status_code = int(match.group(1))
    if status_code in {403, 429}:
        return "blocked"
    if 400 <= status_code < 500:
        return "permanent"
    return "retryable"


def retry_delay_seconds(attempts: int) -> float:
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    return min(
        settings.job_retry_base_seconds * (2 ** (attempts - 1)),
        settings.job_retry_max_seconds,
    )


def _worker_process(connection: Connection, *, use_browser: bool) -> None:
    browser: BrowserSession | None = None
    try:
        if use_browser:
            browser = BrowserSession(
                restart_after_checks=settings.browser_restart_after_checks
            )
        connection.send(("ready", None))
        while True:
            try:
                task_data = connection.recv()
            except EOFError:
                return
            if task_data is None:
                return
            task = _JobLease(
                job_id=task_data["job_id"],
                monitor_id=task_data["monitor_id"],
                locked_at=task_data["locked_at"],
                attempts=task_data["attempts"],
                started_at=task_data["started_at"],
            )
            try:
                with SessionLocal() as session:
                    monitor = session.get(Monitor, task.monitor_id)
                    if monitor is None:
                        result = {
                            "status": "failed",
                            "error": "Job monitor no longer exists",
                            "check_recorded": False,
                        }
                    else:
                        check = run_check(
                            monitor,
                            job_id=task.job_id,
                            browser_session=browser,
                            before_request=wait_for_url_slot,
                        )
                        result = {
                            "status": check.status,
                            "error": check.error,
                            "check_recorded": True,
                        }
            except Exception as exc:
                result = {
                    "status": "failed",
                    "error": _safe_error(f"{type(exc).__name__}: {exc}"),
                    "check_recorded": False,
                }

            connection.send(("result", result))
            if browser is not None:
                try:
                    browser.check_completed()
                except Exception:
                    return
            connection.send(("ready", None))
    except Exception as exc:
        try:
            connection.send(
                ("fatal", _safe_error(f"{type(exc).__name__}: {exc}"))
            )
        except (BrokenPipeError, EOFError, OSError):
            pass
        raise
    finally:
        if browser is not None:
            browser.close()
        connection.close()


def _start_slot(context: BaseContext, *, use_browser: bool) -> _WorkerSlot:
    parent_connection, child_connection = context.Pipe()
    process = context.Process(
        target=_worker_process,
        args=(child_connection,),
        kwargs={"use_browser": use_browser},
    )
    process.start()
    child_connection.close()
    return _WorkerSlot(
        process=process,
        connection=parent_connection,
        ready=False,
        ready_since=time.monotonic(),
    )


def _stop_slot(slot: _WorkerSlot) -> None:
    if slot.process.is_alive():
        try:
            if slot.lease is None:
                slot.connection.send(None)
                slot.process.join(timeout=2)
            if slot.process.is_alive():
                slot.process.terminate()
                slot.process.join(timeout=2)
            if slot.process.is_alive():
                slot.process.kill()
                slot.process.join(timeout=2)
        except (BrokenPipeError, EOFError, OSError):
            slot.process.terminate()
            slot.process.join(timeout=2)
    slot.process.join(timeout=2)
    slot.connection.close()


def _claim_jobs(
    queue: JobQueue,
    *,
    limit: int,
    session_factory: sessionmaker[Session] | None = None,
) -> list[_JobLease]:
    if session_factory is None:
        session_factory = SessionLocal
    leases: list[_JobLease] = []
    with session_factory.begin() as session:
        jobs = claim_jobs(session, queue=queue, limit=limit)
        for job in jobs:
            if job.locked_at is None:
                raise RuntimeError("Claimed job is missing its lock timestamp")
            monitor = session.get(Monitor, job.monitor_id)
            if monitor is None:
                fail_job(
                    session,
                    job.id,
                    locked_at=job.locked_at,
                    error="Job monitor no longer exists",
                )
            elif ("browser" if monitor.use_js else "http") != queue:
                requeue_job(
                    session,
                    job.id,
                    locked_at=job.locked_at,
                    queue="browser" if monitor.use_js else "http",
                )
            elif monitor.status in {"blocked", "broken"}:
                fail_job(
                    session,
                    job.id,
                    locked_at=job.locked_at,
                    error=f"Monitor is {monitor.status}",
                )
            else:
                leases.append(
                    _JobLease(
                        job_id=job.id,
                        monitor_id=job.monitor_id,
                        locked_at=job.locked_at,
                        attempts=job.attempts,
                        started_at=datetime.now(timezone.utc),
                    )
                )
    return leases


def _transition_monitor(
    session: Session,
    monitor_id: UUID,
    *,
    new_status: Literal["blocked", "broken"],
    reason: str,
) -> None:
    result = session.execute(
        update(Monitor)
        .where(
            Monitor.id == monitor_id,
            Monitor.status == "active",
        )
        .values(status=new_status)
    )
    if result.rowcount == 1:
        payload = {
            "type": "monitor_status_changed",
            "monitor_id": str(monitor_id),
            "previous_status": "active",
            "new_status": new_status,
            "reason": _safe_error(reason),
        }
        created_at = datetime.now(timezone.utc)
        session.add_all(
            [
                Notification(
                    monitor_id=monitor_id,
                    change_event_id=None,
                    channel="in_app",
                    status="pending",
                    created_at=created_at,
                    payload=payload,
                ),
                Notification(
                    monitor_id=monitor_id,
                    change_event_id=None,
                    channel="email",
                    status="pending",
                    created_at=created_at,
                    payload=payload,
                ),
            ]
        )


def _record_worker_failure(
    session: Session,
    lease: _JobLease,
    *,
    error: str,
) -> bool:
    check = session.scalar(
        select(Check)
        .where(
            Check.job_id == lease.job_id,
            Check.started_at >= lease.started_at,
        )
        .order_by(Check.started_at.desc(), Check.id.desc())
        .limit(1)
        .with_for_update()
    )
    if check is not None and check.status == "succeeded":
        return True
    now = datetime.now(timezone.utc)
    if check is None:
        check = Check(
            monitor_id=lease.monitor_id,
            job_id=lease.job_id,
            started_at=lease.started_at,
            status="failed",
            error=error,
        )
        session.add(check)
    elif check.status == "running":
        check.status = "failed"
        check.error = error
    elif check.status == "failed":
        check.error = error
    monitor = session.get(Monitor, lease.monitor_id)
    if monitor is not None:
        monitor.last_checked_at = now
    return False


def _finalize_task(
    lease: _JobLease,
    *,
    outcome: dict[str, object] | None = None,
    worker_error: str | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    if session_factory is None:
        session_factory = SessionLocal
    error = _safe_error(
        worker_error
        or str((outcome or {}).get("error") or "Monitor check failed")
    )
    with session_factory.begin() as session:
        job = session.get(Job, lease.job_id)
        if (
            job is None
            or job.status != "running"
            or job.locked_at is None
            or not _same_timestamp(job.locked_at, lease.locked_at)
        ):
            return

        if worker_error is not None or not (outcome or {}).get("check_recorded"):
            if _record_worker_failure(session, lease, error=error):
                complete_job(session, lease.job_id, locked_at=lease.locked_at)
                return

        if outcome is not None and outcome.get("status") == "succeeded":
            complete_job(session, lease.job_id, locked_at=lease.locked_at)
            return

        monitor = session.get(Monitor, lease.monitor_id)
        if monitor is not None and monitor.status in {"blocked", "broken"}:
            fail_job(
                session,
                lease.job_id,
                locked_at=lease.locked_at,
                error=f"Monitor is {monitor.status}",
            )
            return

        kind = _failure_kind(error)
        if kind == "blocked":
            fail_job(
                session,
                lease.job_id,
                locked_at=lease.locked_at,
                error=error,
            )
            _transition_monitor(
                session,
                lease.monitor_id,
                new_status="blocked",
                reason=error,
            )
        elif kind == "retryable" and lease.attempts < settings.job_max_attempts:
            retry_at = datetime.now(timezone.utc) + timedelta(
                seconds=retry_delay_seconds(lease.attempts)
            )
            requeue_job(
                session,
                lease.job_id,
                locked_at=lease.locked_at,
                queue=job.queue,
                run_at=retry_at,
                error=error,
            )
        else:
            fail_job(
                session,
                lease.job_id,
                locked_at=lease.locked_at,
                error=error,
            )
            _transition_monitor(
                session,
                lease.monitor_id,
                new_status="broken",
                reason=error,
            )


def _replace_slot(
    context: BaseContext,
    slot: _WorkerSlot,
    *,
    use_browser: bool,
) -> _WorkerSlot:
    _stop_slot(slot)
    time.sleep(0.1)
    return _start_slot(context, use_browser=use_browser)


def run_supervisor(
    queue: JobQueue,
    *,
    concurrency: int = 1,
    use_browser: bool = False,
    once: bool = False,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    if session_factory is None:
        session_factory = SessionLocal
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    context = multiprocessing.get_context("spawn")
    slots = [
        _start_slot(context, use_browser=use_browser)
        for _ in range(concurrency)
    ]
    claimed_once = False
    try:
        while True:
            for index, slot in enumerate(slots):
                if slot.connection.poll():
                    try:
                        message_type, payload = slot.connection.recv()
                    except (EOFError, OSError):
                        message_type, payload = "closed", None
                    if message_type == "ready":
                        slot.ready = True
                    elif message_type == "result":
                        if slot.lease is not None:
                            try:
                                _finalize_task(
                                    slot.lease,
                                    outcome=payload,
                                    session_factory=session_factory,
                                )
                            except JobLeaseLostError:
                                _logger.info(
                                    "Discarded stale worker result for job %s",
                                    slot.lease.job_id,
                                )
                            slot.lease = None
                            slot.started_at = None
                        slot.ready = False
                        slot.ready_since = time.monotonic()
                    elif message_type in {"fatal", "closed"}:
                        if payload:
                            _logger.error("Worker process failed: %s", payload)
                        if slot.lease is not None:
                            lease = slot.lease
                            _stop_slot(slot)
                            try:
                                _finalize_task(
                                    lease,
                                    worker_error=(
                                        str(payload)
                                        if payload
                                        else "Worker process exited unexpectedly"
                                    ),
                                    session_factory=session_factory,
                                )
                            except JobLeaseLostError:
                                _logger.info(
                                    "Failed worker lease was already reclaimed: %s",
                                    lease.job_id,
                                )
                        slots[index] = _replace_slot(
                            context,
                            slot,
                            use_browser=use_browser,
                        )

            now = time.monotonic()
            for index, slot in enumerate(slots):
                if slot.lease is not None and slot.started_at is not None:
                    if now - slot.started_at >= settings.worker_job_timeout_seconds:
                        lease = slot.lease
                        _logger.warning(
                            "Worker job timed out: job_id=%s",
                            lease.job_id,
                        )
                        _stop_slot(slot)
                        try:
                            _finalize_task(
                                lease,
                                worker_error=(
                                    "Job exceeded the configured "
                                    f"{settings.worker_job_timeout_seconds}-second timeout"
                                ),
                                session_factory=session_factory,
                            )
                        except JobLeaseLostError:
                            _logger.info(
                                "Timed-out job lease was already reclaimed: %s",
                                lease.job_id,
                            )
                        slots[index] = _replace_slot(
                            context,
                            slot,
                            use_browser=use_browser,
                        )
                        continue

                if not slot.process.is_alive():
                    if slot.lease is not None:
                        lease = slot.lease
                        try:
                            _finalize_task(
                                lease,
                                worker_error="Worker process exited unexpectedly",
                                session_factory=session_factory,
                            )
                        except JobLeaseLostError:
                            _logger.info(
                                "Exited worker job lease was already reclaimed: %s",
                                lease.job_id,
                            )
                    slots[index] = _replace_slot(
                        context,
                        slot,
                        use_browser=use_browser,
                    )
                    continue

                if (
                    not slot.ready
                    and slot.lease is None
                    and now - slot.ready_since >= settings.worker_job_timeout_seconds
                ):
                    _logger.error("Worker process did not become ready in time")
                    slots[index] = _replace_slot(
                        context,
                        slot,
                        use_browser=use_browser,
                    )

            if once and claimed_once and not any(slot.lease for slot in slots):
                return

            free_slots = [
                slot for slot in slots if slot.ready and slot.lease is None
            ]
            if free_slots and (not once or not claimed_once):
                leases = _claim_jobs(
                    queue,
                    limit=len(free_slots),
                    session_factory=session_factory,
                )
                claimed_once = True
                for slot, lease in zip(free_slots, leases):
                    slot.connection.send(
                        {
                            "job_id": lease.job_id,
                            "monitor_id": lease.monitor_id,
                            "locked_at": lease.locked_at,
                            "attempts": lease.attempts,
                            "started_at": lease.started_at,
                        }
                    )
                    slot.lease = lease
                    slot.started_at = time.monotonic()
                    slot.ready = False
                if once and not leases:
                    return

            time.sleep(0.05)
    finally:
        for slot in slots:
            if slot.lease is not None:
                lease = slot.lease
                _stop_slot(slot)
                try:
                    _finalize_task(
                        lease,
                        worker_error="Worker supervisor stopped",
                        session_factory=session_factory,
                    )
                except JobLeaseLostError:
                    _logger.info(
                        "Stopped worker job lease was already reclaimed: %s",
                        lease.job_id,
                    )
            else:
                _stop_slot(slot)
