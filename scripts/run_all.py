"""Запуск всех микросервисов PetCare и API-шлюза.

Пример: python scripts/run_all.py
Остановка: Ctrl+C или python scripts/stop_all.py
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.config import SERVICE_PORTS  # noqa: E402

LOG_DIR = ROOT / "logs"
PID_FILE = LOG_DIR / "pids.json"
RUNNER_FILE = LOG_DIR / "runner.pid"

ORDER = (
    "identity",
    "catalog",
    "orders",
    "payments",
    "reviews",
    "support",
    "notifications",
    "audit",
    "gateway",
)


def stop_pids() -> None:
    if RUNNER_FILE.exists():
        try:
            runner_pid = int(RUNNER_FILE.read_text(encoding="utf-8").strip())
        except (ValueError, OSError):
            runner_pid = None
        if runner_pid and runner_pid != os.getpid():
            subprocess.run(
                ["taskkill", "/PID", str(runner_pid), "/T", "/F"],
                capture_output=True,
                text=True,
            )

    if not PID_FILE.exists():
        RUNNER_FILE.unlink(missing_ok=True)
        return
    try:
        pids = json.loads(PID_FILE.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        pids = {}
    for pid in pids.values():
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
        )
    PID_FILE.unlink(missing_ok=True)
    RUNNER_FILE.unlink(missing_ok=True)


def busy_ports() -> list[str]:
    """Проверяет, заняты ли порты сервисов другим запуском."""
    busy = []
    for name, port in SERVICE_PORTS.items():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.4)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                busy.append(f"{name}:{port}")
    return busy


def wait_ready(url: str, timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=1.0)
            if response.status_code < 500:
                return True
        except requests.RequestException:
            pass
        time.sleep(0.4)
    return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-gateway", action="store_true")
    parser.add_argument("--stop", action="store_true", help="остановить ранее запущенные сервисы")
    args = parser.parse_args()

    if args.stop:
        stop_pids()
        print("Сервисы остановлены.")
        return

    busy = busy_ports()
    if busy:
        print("Порты уже заняты: " + ", ".join(busy))
        print("Остановите прежний запуск командой: python scripts/stop_all.py")
        raise SystemExit(1)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    RUNNER_FILE.write_text(str(os.getpid()), encoding="utf-8")
    names = [name for name in ORDER if not (args.no_gateway and name == "gateway")]
    processes: dict[str, subprocess.Popen] = {}
    pids: dict[str, int] = {}

    try:
        for name in names:
            log_path = LOG_DIR / f"{name}.log"
            log_file = log_path.open("w", encoding="utf-8")
            command = [
                sys.executable,
                "-m",
                "uvicorn",
                f"services.{name}.main:app" if name != "gateway" else "gateway.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(SERVICE_PORTS[name]),
            ]
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT)
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                env=env,
            )
            processes[name] = process
            pids[name] = process.pid
            PID_FILE.write_text(json.dumps(pids, ensure_ascii=False, indent=2), encoding="utf-8")

            health_url = (
                f"http://127.0.0.1:{SERVICE_PORTS[name]}/health"
                if name != "gateway"
                else f"http://127.0.0.1:{SERVICE_PORTS[name]}/docs"
            )
            if not wait_ready(health_url):
                print(f"Сервис {name} не ответил, смотрите logs/{name}.log")
                raise SystemExit(1)
            print(f"{name:14} http://127.0.0.1:{SERVICE_PORTS[name]}  OK")

        print("\nSwagger:  http://127.0.0.1:8080/docs")
        print("Интерфейс: http://127.0.0.1:8080/")
        print("Для остановки нажмите Ctrl+C.")

        while True:
            for name, process in processes.items():
                if process.poll() is not None:
                    print(f"Сервис {name} завершился с кодом {process.returncode}")
                    raise SystemExit(1)
            time.sleep(1.5)
    except KeyboardInterrupt:
        print("\nОстановка сервисов...")
    finally:
        stop_pids()
        for process in processes.values():
            if process.poll() is None:
                process.terminate()


if __name__ == "__main__":
    main()
