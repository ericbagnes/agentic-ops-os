#!/usr/bin/env python3
"""Deterministic escalation — same rule-engine philosophy as approval_gate.py.

Two triggers:
  1. Immediate: risk_level=="high" AND urgency=="high" — escalate the moment
     the case is classified, in parallel with (not instead of) the approval
     queue.
  2. SLA sweep: any case sitting in pending_approval longer than SLA_HOURS.
     Run standalone via `--sweep-sla` (e.g. from a scheduled job).

Escalating creates a row in `tasks` — the stand-in for a real task platform
(Asana/Linear/ClickUp in production) — and logs the reason.

Usage:
    python tools/escalation.py --sweep-sla
"""
import argparse
from datetime import datetime, timedelta, timezone

from audit_log import log
from config import get
from db import get_conn
from slack_notify import notify
from status_tracker import set_status


def create_task(case_id, title):
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    conn.execute(
        "INSERT INTO tasks (case_id, title, status, created_at) VALUES (?, ?, 'open', ?)",
        (case_id, title, now),
    )
    conn.commit()
    conn.close()


def immediate_escalation_needed(classification):
    return classification["risk_level"] == "high" and classification["urgency"] == "high"


def escalate(case_id, reason):
    create_task(case_id, f"Escalated case #{case_id}: {reason}")
    set_status(case_id, "escalated", note=reason)
    log(case_id, "escalation", reason=reason)
    notify(f"Case #{case_id} ESCALATED: {reason}")


def sweep_sla():
    sla_hours = float(get("SLA_HOURS", 4))
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=sla_hours)).isoformat()
    conn = get_conn()
    stale = conn.execute(
        "SELECT id FROM cases WHERE status = 'pending_approval' AND updated_at < ?", (cutoff,)
    ).fetchall()
    conn.close()
    for row in stale:
        escalate(row["id"], f"SLA breach: pending_approval longer than {sla_hours}h")
    return len(stale)


def main():
    parser = argparse.ArgumentParser(description="Escalation sweep")
    parser.add_argument("--sweep-sla", action="store_true")
    args = parser.parse_args()
    if args.sweep_sla:
        count = sweep_sla()
        print(f"Escalated {count} case(s) for SLA breach")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
