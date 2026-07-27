#!/usr/bin/env python3
"""Case state machine.

new -> classified -> kb_retrieved -> looked_up -> drafted
    -> auto_approved -> resolved
    -> pending_approval -> approved | rejected | escalated -> resolved
    -> needs_human_review (a model step exhausted retries) -> escalated -> resolved

Every transition is timestamped in status_history so the dashboard can compute
time-in-stage.
"""
from datetime import datetime, timezone

from db import get_conn

TERMINAL_STATUSES = {"resolved"}


def set_status(case_id, status, note=None):
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    conn.execute("UPDATE cases SET status = ?, updated_at = ? WHERE id = ?", (status, now, case_id))
    conn.execute(
        "INSERT INTO status_history (case_id, status, note, at) VALUES (?, ?, ?, ?)",
        (case_id, status, note, now),
    )
    conn.commit()
    conn.close()


def get_case(case_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def history(case_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM status_history WHERE case_id = ? ORDER BY at", (case_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
