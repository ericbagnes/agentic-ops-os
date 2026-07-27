#!/usr/bin/env python3
"""Drafting — the second of two model calls in the pipeline.

Takes the classification, the KB snippets kb_retrieval.py already picked
deterministically, and the record record_lookup.py already matched
deterministically, and drafts a suggested reply. The model never decides
what's true (KB policy, account facts) — it only writes the reply using what
the deterministic steps already established.

Usage: see orchestrator.py — this module has no useful standalone CLI beyond
a quick manual smoke test.
"""
import json

from config import get
from llm_client import structured_call
from mock_llm import mock_draft

SCHEMA = {
    "type": "object",
    "properties": {
        "reply_text": {"type": "string"},
        "kb_sources_used": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["reply_text", "kb_sources_used"],
    "additionalProperties": False,
}

SYSTEM = """You draft suggested customer-support replies for a subscription-service \
business. A human reviews every reply before (or instead of) it being sent — you are \
drafting a suggestion, not sending anything.

Rules:
- Use a direct, warm, non-defensive tone. Acknowledge the specific issue before \
proposing next steps.
- Only state policy facts that appear in the provided KB snippets. If the KB doesn't \
cover something, say the team will follow up rather than inventing an answer.
- If no account record was found, say you couldn't locate their account by the \
contact info they used, and ask for the email/phone on file — do not guess at \
account details.
- Never promise a refund, cancellation, or fee waiver has been processed — those \
require human approval. You may say the request has been received and is being \
reviewed.
- kb_sources_used should list the KB doc titles you actually drew on (empty list if \
none applied)."""


def draft_reply(message_text, classification, kb_snippets, record):
    if get("MOCK_LLM", "").lower() == "true":
        return mock_draft(message_text, classification, kb_snippets, record)
    model = get("DRAFT_MODEL", "claude-sonnet-5")
    kb_text = "\n".join(f"- [{s['title']}] {s['text']}" for s in kb_snippets) or "(no relevant KB snippets found)"
    if record:
        record_text = f"Name: {record['name']}, Tier: {record['tier']}, Attributes: {record['attributes']}"
    else:
        record_text = "(no matching account record found)"

    user = (
        f"Customer message:\n{message_text}\n\n"
        f"Classification: category={classification['category']}, "
        f"urgency={classification['urgency']}, risk_level={classification['risk_level']}\n"
        f"Requested action: {classification['requested_action']}\n\n"
        f"Account record:\n{record_text}\n\n"
        f"Relevant KB snippets:\n{kb_text}\n\n"
        "Draft the suggested reply."
    )
    return structured_call(model, SYSTEM, user, SCHEMA, max_tokens=1024)


if __name__ == "__main__":
    print(json.dumps(SCHEMA, indent=2))
