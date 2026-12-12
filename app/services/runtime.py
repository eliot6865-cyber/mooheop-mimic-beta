"""Container supervisor for the API and periodic save-validation sidecar.

The validator runs as a separate Python process against the same persistent
SQLite volume. This module supervises one Uvicorn worker and never treats a
failed sidecar pass as permission to activate an unverified save.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Sequence


DEFAULT_INTERVAL_SECONDS = 300
MIN_INTERVAL_SECONDS = 60
MAX_INTERVAL_SECONDS = 86_400
VALIDATOR_TIMEOUT_SECONDS = 120


def validator_command(database_path: str | Path) -> list[str]:
    """Build the exact separate-process validator command for the shared DB."""
    return [
        sys.executable,
        "-m",
        "app.services.save_validator",
        "--database",
        str(database_path),
        "--all-latest",
    ]


def interval_seconds(value: str | None) -> int:
    """Validate the sidecar cadence; avoid accidental busy loops."""
    if value is None or not value.strip():
        return DEFAULT_INTERVAL_SECONDS
    try:
        interval = int(value)
    except ValueError as exc:
        raise ValueError("WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS must be an integer") from exc
    if not MIN_INTERVAL_SECONDS <= interval <= MAX_INTERVAL_SECONDS:
        raise ValueError(
            "WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS must be between "
            f"{MIN_INTERVAL_SECONDS} and {MAX_INTERVAL_SECONDS}"
        )
    return interval


def run_validator(database_path: str | Path) -> int:
    """Run one isolated validation pass; failures leave saves gated and retryable."""
    command = validator_command(database_path)
    try:
        result = subprocess.run(
            command,
            check=False,
            timeout=VALIDATOR_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"save-validator sidecar execution failed: {exc}", file=sys.stderr, flush=True)
        return 1
    if result.returncode != 0:
        print(
            f"save-validator sidecar exited with status {result.returncode}; "
            "unverified saves remain inactive",
            file=sys.stderr,
            flush=True,
        )
    return result.returncode


def server_command() -> list[str]:
    """Run exactly one API worker so in-memory account sessions stay coherent."""
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        os.getenv("PORT", "8000"),
        "--workers",
        "1",
    ]


def main() -> int:
    """Run an initial validation pass, then supervise API and periodic passes."""
    database_path = os.getenv("WUXIA_SAVE_DB_PATH", "/data/wuxia_saves.sqlite3")
    interval = interval_seconds(os.getenv("WUXIA_SAVE_VALIDATOR_INTERVAL_SECONDS"))

    # Run before the API accepts traffic so a valid latest snapshot can be
    # attested before AccountSessionRegistry attempts restart activation.
    run_validator(database_path)

    server = subprocess.Popen(server_command())
    previous_handlers = {}

    def terminate_server(_signum, _frame) -> None:
        if server.poll() is None:
            server.terminate()

    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.signal(signum, terminate_server)

        while True:
            try:
                return server.wait(timeout=interval)
            except subprocess.TimeoutExpired:
                # A failed pass is logged but does not stop the API or bypass
                # the verified-save gate. The next scheduled pass retries it.
                run_validator(database_path)
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DEFAULT_INTERVAL_SECONDS",
    "MAX_INTERVAL_SECONDS",
    "MIN_INTERVAL_SECONDS",
    "interval_seconds",
    "main",
    "run_validator",
    "server_command",
    "validator_command",
]
