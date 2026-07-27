# Agent Instructions

This is the **Agentic AI Operations OS** — a portfolio demo built on the **WAT framework** (Workflows, Agents, Tools). Same operating model as the sibling `FIRST AGENTIC WORKFLOW` project: probabilistic reasoning (the model) is scoped narrowly to classification and drafting; everything else — permissions, record updates, workflow state, routing — is deterministic Python.

## What this system is

A self-contained, vertical-agnostic demo of an agentic ops pipeline: an inbound message gets classified, checked against a knowledge base and a system-of-record, drafted a reply, routed through a deterministic risk gate (auto-resolve or human approval), tracked through a status state machine, and logged to an audit trail. It ships with synthetic data (`tools/seed_data.py`) so it runs end-to-end with no real integrations — see `README.md` for how each mock piece maps to a real production system.

## Layers

- **Workflows** (`workflows/`) — SOPs for running the pipeline, the KB, evaluations, and the dashboard.
- **Agent** (you) — read the relevant workflow, run the right tool in the right order, handle failures without fabricating data, ask before anything destructive (resetting the DB, publishing the dashboard).
- **Tools** (`tools/`) — deterministic scripts; the two exceptions that call the model are `classify.py` and `draft_response.py`, both schema-enforced with retries via `llm_client.py`.

## Operating rules

- Never let the model make the approval-gate or escalation decision — those are rule-based in `approval_gate.py` / `escalation.py` on purpose (this is the whole point of the case study: model for judgment-under-ambiguity, code for policy enforcement).
- Every pipeline step writes to `data/audit_log.jsonl`. Don't skip a step's log line even when debugging manually.
- `data/ops.db` and `data/audit_log.jsonl` are disposable — regenerate with `python tools/seed_data.py`. `data/eval_cases.jsonl` and `data/kb/*.md` are checked-in fixtures, not disposable.
- If you find a better prompt, schema, or risk rule, update the relevant `tools/*.py` and the matching `workflows/*.md` together — don't let the doc drift from the code.

## Related

[[README]] · [[SETUP]]
