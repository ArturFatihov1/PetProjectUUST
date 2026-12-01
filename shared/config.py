"""Общие настройки микросервисов PetCare."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("PETCARE_DATA_DIR", ROOT_DIR / "data"))
UPLOAD_DIR = Path(os.getenv("PETCARE_UPLOAD_DIR", DATA_DIR / "uploads"))

SERVICE_PORTS = {
    "identity": 8001,
    "catalog": 8002,
    "orders": 8003,
    "payments": 8004,
    "reviews": 8005,
    "support": 8006,
    "notifications": 8007,
    "audit": 8008,
    "gateway": 8080,
}

SERVICE_URLS = {
    name: os.getenv(f"PETCARE_{name.upper()}_URL", f"http://127.0.0.1:{port}")
    for name, port in SERVICE_PORTS.items()
}

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
