#!/usr/bin/env python3
"""Append-only JSONL audit log — one line per pipeline step.

Kept separate from status_history (which is queryable state for the
dashboard); this is the raw trace for debugging and for proving the pipeline
actually did what the case study claims.
"""
import json
from datetime import datetime, timezone

from db import DB_PATH

LOG_PATH = DB_PATH.parent / "audit_log.jsonl"


def log(case_id, step, **fields):
    entry = {
        "at": datetime.now(timezone.utc).isoformat(),
        "case_id": case_id,
        "step": step,
        **fields,
    }
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry, default=str) + "\n")
