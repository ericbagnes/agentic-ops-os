#!/usr/bin/env python3
"""Heuristic stand-ins for the two model calls, used only when MOCK_LLM=true.

Exists so the full pipeline (seed -> run_batch -> approve -> dashboard) can
be demoed and verified with zero API spend and no ANTHROPIC_API_KEY credit
balance required — real classification/drafting quality comes from the real
model; this is a keyword-rule fallback for running the plumbing end-to-end.
"""
import re

CATEGORY_KEYWORDS = [
    ("cancellation_request", ["cancel"]),
    ("refund_request", [
        "refund", "charged twice", "duplicate charge", "double charge", "double-charge",
        "double bill", "double-bill", "billed twice", "charge my card", "overcharged",
    ]),
    ("technical_issue", ["error", "502", "down", "bug", "export", "not working", "broken", "crash"]),
    ("plan_change", ["upgrade", "downgrade", "switch to", "add a second", "seat"]),
    ("billing_question", [
        "invoice", "billing", "past-due", "past due", "payment", "charged", "quoted", "wrong amount",
    ]),
    ("complaint", [
        "unacceptable", "frustrated", "disputing", "not happy", "considering leaving",
        "hasn't responded", "no response", "third time",
    ]),
]

HIGH_RISK_PHRASES = [
    "third time", "considering leaving", "unacceptable", "disputing",
    "dispute", "cancelled 4 months ago", "extremely frustrated",
]

HIGH_URGENCY_PHRASES = ["down", "now", "immediately", "urgent", "losing business"]


def _classify_category(text_lower):
    for category, keywords in CATEGORY_KEYWORDS:
        if any(kw in text_lower for kw in keywords):
            return category
    return "general_inquiry"


def mock_classify(text, channel):
    text_lower = text.lower()
    category = _classify_category(text_lower)

    risk = "high" if any(p in text_lower for p in HIGH_RISK_PHRASES) else (
        "medium" if category in ("cancellation_request", "refund_request", "complaint") else "low"
    )
    urgency = "high" if any(p in text_lower for p in HIGH_URGENCY_PHRASES) else (
        "medium" if category in ("technical_issue", "complaint") else "low"
    )
    confidence = 0.55 if category == "general_inquiry" else 0.85

    sentences = [s.strip() for s in re.split(r"[.!?]", text) if s.strip()]
    key_facts = sentences[:3] or [text[:80]]

    action_by_category = {
        "cancellation_request": "cancel the subscription",
        "refund_request": "issue a refund",
        "technical_issue": "fix the reported issue",
        "plan_change": "change plan/seats",
        "billing_question": "clarify a billing detail",
        "complaint": "address the complaint",
        "general_inquiry": "answer a general question",
    }

    return {
        "category": category,
        "urgency": urgency,
        "risk_level": risk,
        "confidence": confidence,
        "key_facts": key_facts,
        "requested_action": action_by_category[category],
    }


def mock_draft(message_text, classification, kb_snippets, record):
    name = record["name"].split()[0] if record else "there"
    greeting = f"Hi {name},"

    if kb_snippets:
        policy_line = " ".join(f"{s['text']}" for s in kb_snippets[:2])
    else:
        policy_line = "I don't have a policy reference for this yet, so I've flagged it for the team."

    if record is None:
        body = (
            "I wasn't able to locate your account using the contact info on this message — "
            "could you confirm the email or phone number on file so I can look into this properly?"
        )
    else:
        body = f"Thanks for flagging this. {policy_line} We've logged your request and it's being reviewed."

    reply_text = f"{greeting} {body}"
    kb_sources_used = [s["title"] for s in kb_snippets]
    return {"reply_text": reply_text, "kb_sources_used": kb_sources_used}
