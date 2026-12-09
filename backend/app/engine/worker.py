from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Sequence
from uuid import UUID

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Monitor

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


class CheckWorkerError(RuntimeError):
    pass


def run_check_subprocess(monitor_id: UUID) -> UUID:
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "app.engine.worker",
                str(monitor_id),
            ],
            cwd=_BACKEND_ROOT,
            capture_output=True,
            check=False,
            text=True,
        )
    except OSError as exc:
        raise CheckWorkerError("Could not start the check worker") from exc

    if result.returncode != 0:
        raise CheckWorkerError("The check worker failed")
    try:
        return UUID(result.stdout.strip())
    except ValueError as exc:
        raise CheckWorkerError("The check worker returned an invalid result") from exc


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("monitor_id", type=UUID)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    with SessionLocal() as session:
        monitor = session.scalar(
            select(Monitor).where(Monitor.id == args.monitor_id)
        )
        if monitor is None:
            print("Monitor not found", file=sys.stderr)
            return 2

        from app.engine.pipeline import run_check

        check = run_check(monitor)
        check_id = check.id

    print(str(check_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
