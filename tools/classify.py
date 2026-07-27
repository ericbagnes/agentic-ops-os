#!/usr/bin/env python3
"""Classification — the first of two model calls in the pipeline.

One structured call returns category/urgency/risk/confidence plus a short
list of key facts and the customer's requested action. It deliberately does
NOT resolve identity — record_lookup.py does that deterministically from the
message's `sender` field, so the model is never in the critical path for
matching a message to an account.

Usage:
    python tools/classify.py "I was charged twice, please refund me"
"""
import json
import sys

from config import get
from llm_client import structured_call
from mock_llm import mock_classify

CATEGORIES = [
    "billing_question",
    "cancellation_request",
    "plan_change",
    "technical_issue",
    "complaint",
    "refund_request",
    "general_inquiry",
]

SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": CATEGORIES},
        "urgency": {"type": "string", "enum": ["low", "medium", "high"]},
        "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
        "confidence": {"type": "number", "description": "0.0-1.0"},
        "key_facts": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "requested_action": {"type": "string"},
    },
    "required": ["category", "urgency", "risk_level", "confidence", "key_facts", "requested_action"],
    "additionalProperties": False,
}

SYSTEM = """You triage inbound customer support messages for a subscription-service \
business. Classify the message and extract the facts a human reviewer would need.

Categories: billing_question, cancellation_request, plan_change, technical_issue, \
complaint, refund_request, general_inquiry.

risk_level should be "high" when the message shows churn or chargeback risk — \
phrases like "third time", "considering leaving", "unacceptable", "disputing the \
charge", or any claim of being charged after cancellation. It should also be \
"high" for any cancellation or refund request, since those are revenue-affecting \
and hard to reverse.

confidence is your own confidence in this classification, 0.0-1.0 — be honest; \
a vague or ambiguous message should get a low score, not a confident guess.

key_facts: up to 5 short factual statements pulled from the message (not \
interpretation) — e.g. "customer says charged twice", "mentions a 502 error".

requested_action: one short phrase for what the customer wants done."""


def classify_message(text, channel):
    if get("MOCK_LLM", "").lower() == "true":
        return mock_classify(text, channel)
    model = get("CLASSIFY_MODEL", "claude-haiku-4-5-20251001")
    user = f"Channel: {channel}\nMessage:\n{text}"
    return structured_call(model, SYSTEM, user, SCHEMA, max_tokens=512)


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/classify.py <message text> [channel]", file=sys.stderr)
        sys.exit(1)
    text = sys.argv[1]
    channel = sys.argv[2] if len(sys.argv) > 2 else "email"
    result = classify_message(text, channel)
    print(json.dumps(result, indent=2) if result else "null")


if __name__ == "__main__":
    main()
