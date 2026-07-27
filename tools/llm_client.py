#!/usr/bin/env python3
"""Thin Anthropic client wrapper — the only place in this project that talks
to the model.

Two call sites use it: classify.py and draft_response.py. Both get a
JSON-schema-constrained response (output_config.format) plus retry-with-
backoff on transient API failures or a refused/malformed response. A case
that exhausts retries gets None back — callers route that to
`needs_human_review` rather than fabricating a classification or draft.
"""
import json
import time

import anthropic
from jsonschema import ValidationError, validate

from config import get

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=get("ANTHROPIC_API_KEY", required=True))
    return _client


def structured_call(model, system, user, schema, max_tokens=1024, max_retries=2):
    """Returns a dict validated against `schema`, or None if every attempt failed."""
    client = _get_client()
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": schema}},
            )
        except (anthropic.RateLimitError, anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
            last_error = str(exc)
            time.sleep(min(2 ** attempt, 8))
            continue

        if response.stop_reason == "refusal":
            last_error = "model refused the request"
            continue

        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
            validate(instance=data, schema=schema)
            return data
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)
            continue

    print(f"llm_client: giving up after {max_retries + 1} attempts: {last_error}")
    return None
