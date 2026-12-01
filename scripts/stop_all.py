"""Остановка микросервисов, запущенных через run_all.py."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
PID_FILE = LOG_DIR / "pids.json"
RUNNER_FILE = LOG_DIR / "runner.pid"


def kill(pid: int) -> None:
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"],
        capture_output=True,
        text=True,
    )


def main() -> None:
    pids: dict[str, int] = {}
    if PID_FILE.exists():
        try:
            pids = json.loads(PID_FILE.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pids = {}

    for name, pid in pids.items():
        kill(pid)
        print(f"Остановлен {name} (PID {pid})")
    PID_FILE.unlink(missing_ok=True)

    if RUNNER_FILE.exists():
        try:
            runner_pid = int(RUNNER_FILE.read_text(encoding="utf-8").strip())
        except (ValueError, OSError):
            runner_pid = None
        if runner_pid:
            kill(runner_pid)
            print(f"Остановлен координатор запуска (PID {runner_pid})")
        RUNNER_FILE.unlink(missing_ok=True)

    if not pids and not RUNNER_FILE.exists():
        print("Запущенные сервисы не найдены.")


if __name__ == "__main__":
    main()
