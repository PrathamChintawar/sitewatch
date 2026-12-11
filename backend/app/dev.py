from __future__ import annotations

import subprocess
import sys
import time

from app.core.config import settings


def main() -> int:
    commands = [
        ("scheduler", [sys.executable, "-m", "app.workers.scheduler"]),
        ("http worker", [sys.executable, "-m", "app.workers.http_worker"]),
        ("browser worker", [sys.executable, "-m", "app.workers.browser_worker"]),
        ("web API", [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8001", "--no-server-header"]),
    ]
    smtp_password = settings.smtp_password.get_secret_value() if settings.smtp_password else ""
    smtp_auth_is_complete = bool(settings.smtp_username) == bool(smtp_password)
    if settings.smtp_host and settings.smtp_from_email and settings.app_base_url and smtp_auth_is_complete:
        commands.append(("email worker", [sys.executable, "-m", "app.workers.email_worker"]))

    processes: list[tuple[str, subprocess.Popen[bytes]]] = []
    try:
        for label, command in commands:
            print(f"Starting {label}…", flush=True)
            processes.append((label, subprocess.Popen(command)))
        print("Sitewatch is running. Press Ctrl+C to stop the full stack.", flush=True)
        while True:
            for label, process in processes:
                exit_code = process.poll()
                if exit_code is not None:
                    raise RuntimeError(f"{label} stopped with exit code {exit_code}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Stopping Sitewatch…", flush=True)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr, flush=True)
        return_code = 1
    else:
        return_code = 0
    finally:
        for _, process in processes:
            if process.poll() is None:
                process.terminate()
        for _, process in processes:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
