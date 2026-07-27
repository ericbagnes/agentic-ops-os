#!/usr/bin/env python3
"""Central intake — normalizes an inbound message into a case row.

Two entry points:
  - ingest_message(channel, sender, text): records a brand-new inbound
    message (what a real Twilio/Gmail/Front webhook would call) and opens a
    case for it.
  - open_cases_for_unprocessed_messages(): back-fills a case for any seeded
    message that doesn't have one yet — what run_batch.py uses to process
    the demo data.

Usage:
    python tools/intake.py --channel email --sender jane@example.com --text "..."
"""
import argparse
from datetime import datetime, timezone

from audit_log import log
from db import get_conn
from status_tracker import set_status


def ingest_message(channel, sender, text):
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO messages (channel, sender, received_at, raw_text) VALUES (?, ?, ?, ?)",
        (channel, sender, now, text),
    )
    message_id = cur.lastrowid
    conn.commit()
    conn.close()
    return open_case(message_id)


def open_case(message_id):
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO cases (message_id, status, created_at, updated_at) VALUES (?, 'new', ?, ?)",
        (message_id, now, now),
    )
    case_id = cur.lastrowid
    conn.commit()
    conn.close()
    set_status(case_id, "new", note="intake")
    log(case_id, "intake", message_id=message_id)
    return case_id


def open_cases_for_unprocessed_messages():
    conn = get_conn()
    rows = conn.execute(
        "SELECT m.id FROM messages m LEFT JOIN cases c ON c.message_id = m.id WHERE c.id IS NULL"
    ).fetchall()
    conn.close()
    return [open_case(row["id"]) for row in rows]


def main():
    parser = argparse.ArgumentParser(description="Ingest one inbound message")
    parser.add_argument("--channel", required=True, choices=["email", "sms", "chat"])
    parser.add_argument("--sender", required=True)
    parser.add_argument("--text", required=True)
    args = parser.parse_args()
    case_id = ingest_message(args.channel, args.sender, args.text)
    print(f"Opened case #{case_id}")


if __name__ == "__main__":
    main()
