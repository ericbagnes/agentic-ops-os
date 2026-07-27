#!/usr/bin/env python3
"""Runs one case end-to-end through the full pipeline.

intake (already done) -> classify (model) -> kb_retrieval (deterministic)
-> record_lookup (deterministic) -> draft_response (model)
-> approval_gate (deterministic) -> auto-resolve | pending_approval
-> escalation check (deterministic, may fire in parallel with approval)

Every step writes to status_history (via status_tracker) and audit_log.jsonl.
A model step that exhausts its retries (llm_client returns None) routes the
case to needs_human_review + escalates — it never fabricates a classification
or draft to keep the pipeline moving.

Usage:
    python tools/orchestrator.py --case-id 3
"""
import argparse
import json

from approval_gate import needs_approval
from audit_log import log
from classify import classify_message
from db import get_conn
from draft_response import draft_reply
from escalation import escalate, immediate_escalation_needed
from kb_retrieval import retrieve as kb_retrieve
from record_lookup import lookup as record_lookup
from slack_notify import notify
from status_tracker import set_status


def _get_message(message_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    conn.close()
    return dict(row)


def _save_case_fields(case_id, **fields):
    conn = get_conn()
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE cases SET {set_clause} WHERE id = ?", (*fields.values(), case_id))
    conn.commit()
    conn.close()


def _say(narrate, text):
    if narrate:
        print(text)


def run_case(case_id, narrate=False):
    conn = get_conn()
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    conn.close()
    if case is None:
        raise ValueError(f"No case #{case_id}")
    message = _get_message(case["message_id"])

    # --- classify (model) ---
    _say(narrate, "\n→ Classifying message (model call)...")
    classification = classify_message(message["raw_text"], message["channel"])
    log(case_id, "classify", input=message["raw_text"], output=classification)
    if classification is None:
        set_status(case_id, "needs_human_review", note="classification failed after retries")
        escalate(case_id, "classification failed after retries")
        _say(narrate, "  classification failed after retries — routed to a human, not guessed.")
        return "needs_human_review"

    _save_case_fields(
        case_id,
        category=classification["category"],
        intent=classification["requested_action"],
        urgency=classification["urgency"],
        risk_level=classification["risk_level"],
        confidence=classification["confidence"],
    )
    set_status(case_id, "classified")
    _say(narrate, f"  category: {classification['category']}   urgency: {classification['urgency']}   "
                  f"risk: {classification['risk_level']}   confidence: {classification['confidence']:.2f}")
    _say(narrate, f"  requested action: {classification['requested_action']}")

    # --- kb retrieval (deterministic) ---
    _say(narrate, "\n→ Retrieving relevant policy (deterministic keyword search, no model call)...")
    query = " ".join([
        classification["category"],
        classification["requested_action"],
        " ".join(classification["key_facts"]),
        message["raw_text"],
    ])
    kb_snippets = kb_retrieve(query)
    _save_case_fields(case_id, kb_snippets=json.dumps(kb_snippets))
    set_status(case_id, "kb_retrieved")
    log(case_id, "kb_retrieval", query=query, results=kb_snippets)
    if narrate:
        if kb_snippets:
            for s in kb_snippets:
                print(f"  [{s['title']}] {s['text'][:90]}...")
        else:
            print("  no matching KB snippet found")

    # --- record lookup (deterministic) ---
    _say(narrate, "\n→ Looking up the account (deterministic match on sender, no model call)...")
    record = record_lookup(message["sender"])
    _save_case_fields(case_id, record_id=(record["id"] if record else None))
    set_status(case_id, "looked_up", note="record found" if record else "no record match")
    log(case_id, "record_lookup", sender=message["sender"], found=bool(record))
    _say(narrate, f"  {'matched: ' + record['name'] + ' (' + record['tier'] + ')' if record else 'no account match for ' + message['sender']}")

    # --- immediate escalation check (deterministic, parallel to approval) ---
    if immediate_escalation_needed(classification):
        escalate(case_id, "risk_level=high and urgency=high")
        _say(narrate, "\n⚠ Escalated immediately (risk=high and urgency=high) — task created, alert sent.")

    # --- draft response (model) ---
    _say(narrate, "\n→ Drafting a suggested reply (model call, grounded in the KB + account above)...")
    draft = draft_reply(message["raw_text"], classification, kb_snippets, record)
    log(case_id, "draft_response", output=draft)
    if draft is None:
        set_status(case_id, "needs_human_review", note="drafting failed after retries")
        escalate(case_id, "drafting failed after retries")
        _say(narrate, "  drafting failed after retries — routed to a human, not guessed.")
        return "needs_human_review"

    _save_case_fields(case_id, draft_text=draft["reply_text"])
    set_status(case_id, "drafted")
    _say(narrate, f'  "{draft["reply_text"]}"')

    # --- approval gate (deterministic) ---
    _say(narrate, "\n→ Approval gate (deterministic risk rule, no model call)...")
    approval_required, reason = needs_approval(classification, record)
    log(case_id, "approval_gate", required=approval_required, reason=reason)
    if approval_required:
        _save_case_fields(case_id, needs_approval=1)
        set_status(case_id, "pending_approval", note=reason)
        notify(f"Case #{case_id} needs approval ({classification['category']}, risk={classification['risk_level']}): {reason}")
        _say(narrate, f"  requires human approval ({reason}) → case #{case_id} is now in the queue.")
        return "pending_approval"
    else:
        set_status(case_id, "auto_approved", note=reason)
        set_status(case_id, "resolved", note="auto-resolved, no approval required")
        _say(narrate, f"  auto-resolved ({reason}) — no human needed.")
        return "resolved"


def main():
    parser = argparse.ArgumentParser(description="Run one case through the pipeline")
    parser.add_argument("--case-id", type=int, required=True)
    args = parser.parse_args()
    outcome = run_case(args.case_id)
    print(f"Case #{args.case_id}: {outcome}")


if __name__ == "__main__":
    main()
