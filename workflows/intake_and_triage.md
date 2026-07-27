# Intake & Triage Workflow

Objective: take one inbound customer message and turn it into either an auto-resolved reply or a human-reviewed one, with a full audit trail — no step skipped, no fact fabricated.

Required inputs: `ANTHROPIC_API_KEY` in `.env` (or `MOCK_LLM=true` to run without one — see `README.md`), a seeded/reachable `data/ops.db`.

Tools to use, in order — the agent's job is to run them and handle failures, not to reimplement any of this logic inline:

1. `tools/intake.py` — normalizes an inbound message into a `messages` row + a `cases` row (`status=new`). For the demo, `tools/run_batch.py` calls this for every seeded message that doesn't have a case yet.
2. `tools/orchestrator.py --case-id N` — runs one case through the full pipeline: `classify.py` (model) → `kb_retrieval.py` (deterministic) → `record_lookup.py` (deterministic) → `draft_response.py` (model) → `approval_gate.py` (deterministic) → `escalation.py` (deterministic, may fire in parallel with approval).
3. `tools/run_batch.py` — runs step 2 over every case still in `new`. This is what "processing a shift's worth of messages" looks like in the demo.

```bash
python tools/seed_data.py     # (re)generate the synthetic records/messages/KB — wipes ops.db
python tools/run_batch.py     # process every seeded message end-to-end
python tools/approve.py list  # see what landed in the human queue
```

Expected outputs: every case ends in one of `resolved` (auto-approved), `pending_approval` (awaiting a human), or `escalated` (task created, Slack-notified if configured) — never left in an intermediate state. `data/audit_log.jsonl` gets one line per pipeline step per case.

Edge cases and notes:
- A model call (`classify.py` or `draft_response.py`) that fails schema validation or the API after retries returns `None` from `llm_client.structured_call` — the case is routed to `needs_human_review` and escalated. Never guess a classification or draft to keep the pipeline moving.
- Identity resolution (`record_lookup.py`) is **never** a model decision — it's an exact match on `records.identifier` against the message's `sender` (captured at intake from channel metadata). A model hallucinating an account match is exactly the failure mode this is designed to avoid.
- The approval gate (`approval_gate.py`) and escalation rules (`escalation.py`) are plain Python rule engines, not model calls — see the "operating rules" note in `CLAUDE.md`. If you find yourself wanting the model to decide whether something needs approval, that's a sign the rule table needs a new clause, not a prompt change.
- `cancellation_request` and `refund_request` require approval unconditionally, regardless of the model's risk score — this mirrors `data/kb/cancellations.md` and `data/kb/billing_and_refunds.md`.
- SLA sweep (`python tools/escalation.py --sweep-sla`) escalates any case that's sat in `pending_approval` longer than `SLA_HOURS` (default 4h in `.env`). Run it on a schedule in a real deployment; for the demo it's a manual/on-request command since the seeded data doesn't age in real time.

## Related

[[README]] · [[knowledge_base]] · [[evaluations]] · [[analytics_dashboard]]
