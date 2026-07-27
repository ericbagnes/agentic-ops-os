#!/usr/bin/env python3
"""CLI human-approval queue — the human-in-the-loop step for cases the
approval gate routed to pending_approval.

This stands in for a real approval UI in production (see README's
production swap-in map); it's deterministic, scriptable, and — as a CLI —
demoable via a plain terminal recording.

Usage:
    python tools/approve.py list
    python tools/approve.py show <case_id>
    python tools/approve.py approve <case_id> [--note "..."]
    python tools/approve.py reject <case_id> --reason "..."
    python tools/approve.py edit <case_id> --text "revised reply text"
"""
import argparse
import json
from datetime import datetime, timezone

from audit_log import log
from db import get_conn
from status_tracker import set_status


def _record_approval(case_id, action, final_text=None, note=None, reviewer="eric"):
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    conn.execute(
        "INSERT INTO approvals (case_id, action, reviewer, note, final_text, at) VALUES (?, ?, ?, ?, ?, ?)",
        (case_id, action, reviewer, note, final_text, now),
    )
    conn.commit()
    conn.close()


def list_pending():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, category, risk_level, urgency, confidence, draft_text "
        "FROM cases WHERE status = 'pending_approval' ORDER BY id"
    ).fetchall()
    conn.close()
    if not rows:
        print("No cases pending approval.")
        return
    for r in rows:
        snippet = (r["draft_text"] or "")[:70].replace("\n", " ")
        print(f"#{r['id']:<4} {r['category']:<22} risk={r['risk_level']:<6} "
              f"urgency={r['urgency']:<6} conf={r['confidence']:.2f}  \"{snippet}...\"")


def show(case_id):
    conn = get_conn()
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case is None:
        print(f"No case #{case_id}")
        return
    message = conn.execute("SELECT * FROM messages WHERE id = ?", (case["message_id"],)).fetchone()
    record = None
    if case["record_id"]:
        record = conn.execute("SELECT * FROM records WHERE id = ?", (case["record_id"],)).fetchone()
    conn.close()

    print(f"Case #{case['id']}  status={case['status']}")
    print(f"Channel/sender: {message['channel']} / {message['sender']}")
    print(f"Message:\n  {message['raw_text']}\n")
    print(f"Category: {case['category']}  Urgency: {case['urgency']}  "
          f"Risk: {case['risk_level']}  Confidence: {case['confidence']}")
    print(f"Account: {dict(record) if record else '(no match)'}")
    print(f"KB snippets: {json.loads(case['kb_snippets'] or '[]')}")
    print(f"\nDraft reply:\n  {case['draft_text']}\n")


def approve(case_id, note):
    conn = get_conn()
    case = conn.execute("SELECT draft_text FROM cases WHERE id = ?", (case_id,)).fetchone()
    conn.close()
    _record_approval(case_id, "approve", final_text=case["draft_text"], note=note)
    set_status(case_id, "approved", note=note)
    set_status(case_id, "resolved", note="approved and sent")
    log(case_id, "approve", note=note)
    print(f"Case #{case_id} approved.")


def reject(case_id, reason):
    _record_approval(case_id, "reject", note=reason)
    set_status(case_id, "rejected", note=reason)
    set_status(case_id, "resolved", note="rejected, not sent")
    log(case_id, "reject", reason=reason)
    print(f"Case #{case_id} rejected.")


def edit(case_id, text):
    _record_approval(case_id, "edit", final_text=text)
    set_status(case_id, "approved", note="approved with edits")
    set_status(case_id, "resolved", note="approved with edits and sent")
    log(case_id, "edit", final_text=text)
    print(f"Case #{case_id} approved with edits.")


def main():
    parser = argparse.ArgumentParser(description="Human approval queue")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list")

    p_show = sub.add_parser("show")
    p_show.add_argument("case_id", type=int)

    p_approve = sub.add_parser("approve")
    p_approve.add_argument("case_id", type=int)
    p_approve.add_argument("--note", default=None)

    p_reject = sub.add_parser("reject")
    p_reject.add_argument("case_id", type=int)
    p_reject.add_argument("--reason", required=True)

    p_edit = sub.add_parser("edit")
    p_edit.add_argument("case_id", type=int)
    p_edit.add_argument("--text", required=True)

    args = parser.parse_args()
    if args.command == "list":
        list_pending()
    elif args.command == "show":
        show(args.case_id)
    elif args.command == "approve":
        approve(args.case_id, args.note)
    elif args.command == "reject":
        reject(args.case_id, args.reason)
    elif args.command == "edit":
        edit(args.case_id, args.text)


if __name__ == "__main__":
    main()
