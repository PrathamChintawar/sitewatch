from __future__ import annotations

import argparse
from typing import Sequence

from app.core.config import settings
from app.workers.supervisor import run_supervisor


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    run_supervisor(
        "browser",
        concurrency=settings.browser_worker_concurrency,
        use_browser=True,
        once=args.once,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
