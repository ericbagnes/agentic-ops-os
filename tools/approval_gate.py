#!/usr/bin/env python3
"""Deterministic risk-rule routing — the "permissions" layer from the case
study narrative. The model never makes this call.

A case needs human approval if any of:
  - classification risk_level is "high"
  - classification confidence is below RISK_CONFIDENCE_THRESHOLD
  - no system-of-record match was found for the sender
  - the category is inherently high-stakes/irreversible (cancellation, refund)
    regardless of how the model scored risk — this mirrors cancellations.md /
    billing_and_refunds.md, which require approval unconditionally.

Everything else auto-resolves.
"""
from config import get

ALWAYS_APPROVAL_CATEGORIES = {"cancellation_request", "refund_request"}


def needs_approval(classification, record):
    threshold = float(get("RISK_CONFIDENCE_THRESHOLD", 0.7))

    if classification["category"] in ALWAYS_APPROVAL_CATEGORIES:
        return True, "category requires approval unconditionally"
    if classification["risk_level"] == "high":
        return True, "risk_level=high"
    if classification["confidence"] < threshold:
        return True, f"confidence {classification['confidence']} below threshold {threshold}"
    if record is None:
        return True, "no system-of-record match for sender"
    return False, "auto-resolve"
