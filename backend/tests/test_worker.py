from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.engine import worker
from app.models import Monitor


class _FakeSession:
    def __init__(self, monitor) -> None:
        self.monitor = monitor

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        pass

    @contextmanager
    def begin(self):
        yield self

    def get(self, model, monitor_id):
        assert model is Monitor
        assert monitor_id == self.monitor.id
        return self.monitor


class _FakeSessionFactory:
    def __init__(self, monitor) -> None:
        self.monitor = monitor

    def __call__(self):
        return _FakeSession(self.monitor)

    @contextmanager
    def begin(self):
        yield _FakeSession(self.monitor)


def _stub_claim(monitor, *, queue: str = "http"):
    return SimpleNamespace(
        id=uuid4(),
        monitor_id=monitor.id,
        queue=queue,
        locked_at=datetime.now(timezone.utc),
    )


def test_worker_completes_successful_job(monkeypatch) -> None:
    monitor = SimpleNamespace(id=uuid4(), use_js=False)
    job = _stub_claim(monitor)
    completed: list[tuple] = []
    monkeypatch.setattr(worker, "SessionLocal", _FakeSessionFactory(monitor))
    monkeypatch.setattr(
        worker,
        "claim_jobs",
        lambda session, **kwargs: [job],
    )
    monkeypatch.setattr(
        worker,
        "complete_job",
        lambda session, job_id, *, locked_at: completed.append(
            (job_id, locked_at)
        ),
    )

    from app.engine import pipeline

    monkeypatch.setattr(
        pipeline,
        "run_check",
        lambda loaded_monitor: SimpleNamespace(status="succeeded", error=None),
    )

    assert worker.run_worker_once("http") == job.id
    assert completed == [(job.id, job.locked_at)]


def test_worker_marks_failed_check_failed(monkeypatch) -> None:
    monitor = SimpleNamespace(id=uuid4(), use_js=False)
    job = _stub_claim(monitor)
    failed: list[tuple] = []
    monkeypatch.setattr(worker, "SessionLocal", _FakeSessionFactory(monitor))
    monkeypatch.setattr(
        worker,
        "claim_jobs",
        lambda session, **kwargs: [job],
    )
    monkeypatch.setattr(
        worker,
        "fail_job",
        lambda session, job_id, *, locked_at, error: failed.append(
            (job_id, locked_at, error)
        ),
    )
    from app.engine import pipeline

    monkeypatch.setattr(
        pipeline,
        "run_check",
        lambda loaded_monitor: SimpleNamespace(
            status="failed",
            error="HTTP response returned status 503",
        ),
    )

    assert worker.run_worker_once("http") == job.id
    assert failed == [
        (job.id, job.locked_at, "HTTP response returned status 503")
    ]


def test_worker_requeues_job_if_monitor_changes_queue(monkeypatch) -> None:
    monitor = SimpleNamespace(id=uuid4(), use_js=True)
    job = _stub_claim(monitor, queue="http")
    requeued: list[tuple] = []
    monkeypatch.setattr(worker, "SessionLocal", _FakeSessionFactory(monitor))
    monkeypatch.setattr(
        worker,
        "claim_jobs",
        lambda session, **kwargs: [job],
    )
    monkeypatch.setattr(
        worker,
        "requeue_job",
        lambda session, job_id, *, locked_at, queue: requeued.append(
            (job_id, locked_at, queue)
        ),
    )

    assert worker.run_worker_once("http") == job.id
    assert requeued == [(job.id, job.locked_at, "browser")]
