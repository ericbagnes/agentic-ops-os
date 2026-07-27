# Evaluations Workflow

Objective: catch classification and drafting regressions before they reach a customer, using a fixed fixture set — not vibes.

Tool: `tools/evaluations.py`, fixtures at `data/eval_cases.jsonl`.

```bash
python tools/evaluations.py
```

## Two kinds of eval case

`data/eval_cases.jsonl` has a `type` field per line:

- **`classification`** — a message + expected `category`/`risk_level`/`urgency`. Scored by exact match, per field plus an overall "all fields match" rate. `category` is the load-bearing field (it drives routing to approval/escalation); `risk_level` and `urgency` are graded but treated as softer signals — real support messages are often genuinely ambiguous on those two, so don't chase 100% there.
- **`response_quality`** — a message + a rubric (list of pass/fail criteria). Runs the mini-pipeline (classify → kb_retrieve → draft) then a cheap `JUDGE_MODEL` call scores the draft against each criterion.

Output: `data/eval_report.json` (full per-case detail) plus a printed summary. The dashboard (`tools/dashboard_build.py`) reads the classification `overall_accuracy` from this file if it exists.

## Adding a case

Append a line to `data/eval_cases.jsonl`. For a classification case, pick `expected` values you'd defend if asked "why should the model say this" — not just what the current model happens to output. For a response-quality case, write rubric criteria as things a human reviewer would actually check, not restatements of the message ("mentions the refund" is checkable; "is good" is not).

## Notes

- With `MOCK_LLM=true`, both classification and judging fall back to the heuristics in `tools/mock_llm.py` — expect visibly lower accuracy than the real model, since the mock is a demo-plumbing stand-in, not a real classifier. Don't read mock-mode eval numbers as a claim about model quality.
- A classification or drafting failure (model exhausted retries) shows up as `{"id": ..., "error": "..."}` in the results rather than being silently skipped — check for these before trusting the accuracy percentage.

## Related

[[README]] · [[intake_and_triage]]
