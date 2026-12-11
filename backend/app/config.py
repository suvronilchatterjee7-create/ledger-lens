"""Paths and configuration loading."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("LL_DATA_DIR", BACKEND_DIR / "data" / "raw"))
LABELS_DIR = Path(os.environ.get("LL_LABELS_DIR", BACKEND_DIR / "data" / "labels"))
DB_PATH = Path(os.environ.get("LL_DB_PATH", BACKEND_DIR / "data" / "ledger_lens.db"))
RULES_PATH = Path(os.environ.get("LL_RULES_PATH", BACKEND_DIR / "config" / "rules.yaml"))
EXPLAIN_MODE = os.environ.get("EXPLAIN_MODE", "template")  # template | llm
CORS_ORIGINS = [o.strip() for o in os.environ.get(
    "LL_CORS_ORIGINS",
    "http://localhost:8090,http://127.0.0.1:8090,https://tame-diversity-123377.framer.app",
).split(",") if o.strip()]


@lru_cache(maxsize=4)
def load_rules(path: str | None = None) -> dict:
    with open(path or RULES_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)
