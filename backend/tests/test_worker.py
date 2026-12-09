from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.engine import worker


def test_run_check_subprocess_returns_child_check_id(monkeypatch) -> None:
    monitor_id = uuid4()
    check_id = uuid4()
    called: dict[str, object] = {}

    def run(command, **kwargs):
        called["command"] = command
        called["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout=str(check_id), stderr="")

    monkeypatch.setattr(worker.subprocess, "run", run)
    assert worker.run_check_subprocess(monitor_id) == check_id
    assert called["command"] == [
        worker.sys.executable,
        "-m",
        "app.engine.worker",
        str(monitor_id),
    ]
    assert called["kwargs"]["cwd"] == worker._BACKEND_ROOT
    assert called["kwargs"]["capture_output"] is True


def test_run_check_subprocess_surfaces_child_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        worker.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1,
            stdout="",
            stderr="internal details",
        ),
    )
    with pytest.raises(worker.CheckWorkerError, match="worker failed"):
        worker.run_check_subprocess(uuid4())


def test_worker_main_loads_monitor_and_runs_pipeline(monkeypatch, capsys) -> None:
    monitor_id = uuid4()
    check_id = uuid4()
    monitor = SimpleNamespace(id=monitor_id)

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def scalar(self, statement):
            return monitor

    monkeypatch.setattr(worker, "SessionLocal", lambda: FakeSession())

    from app.engine import pipeline

    monkeypatch.setattr(
        pipeline,
        "run_check",
        lambda loaded_monitor: SimpleNamespace(id=check_id),
    )
    assert worker.main([str(monitor_id)]) == 0
    assert capsys.readouterr().out.strip() == str(check_id)
