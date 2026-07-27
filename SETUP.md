# Setup — Agentic AI Operations OS

## 1. Prerequisites

- Python 3.10+ (uses `match`-free but f-string/typing features common to modern Python; 3.10+ is safe)
- An Anthropic API key with a positive credit balance — **or** skip this entirely and set `MOCK_LLM=true` to run the full pipeline with heuristic stand-ins for the two model calls (no key, no spend)
- (Optional) A Slack workspace + Incoming Webhook, if you want approval/escalation alerts

## 2. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Configure `.env`

```bash
cp .env.example .env
```

Fill in:

```
ANTHROPIC_API_KEY=<your key>       # skip if MOCK_LLM=true
CLASSIFY_MODEL=claude-haiku-4-5-20251001
DRAFT_MODEL=claude-sonnet-5
JUDGE_MODEL=claude-haiku-4-5-20251001
RISK_CONFIDENCE_THRESHOLD=0.7      # below this, a case needs approval
SLA_HOURS=4                        # pending_approval older than this gets escalated
SLACK_WEBHOOK_OPS=                 # optional — leave blank to disable
MOCK_LLM=false                     # true = no API key/spend needed
```

## 4. Seed the demo data

```bash
python tools/seed_data.py
```

This wipes and recreates `data/ops.db` with 15 synthetic accounts and 20 synthetic inbound messages across email/SMS/chat, and writes `data/kb/*.md`. Safe to re-run any time — it's meant to be regenerated, not hand-edited (edit the source lists in `tools/seed_data.py` instead).

## 5. Run the pipeline

```bash
python tools/run_batch.py
```

Watch the outcome summary — you should see a mix of `resolved` (auto-approved) and `pending_approval` cases, and (with the seeded data as-is) two `escalated` cases. If every case lands in the same bucket, the risk-rule thresholds in `tools/approval_gate.py` / `.env`'s `RISK_CONFIDENCE_THRESHOLD` need tuning.

## 6. Work the approval queue

```bash
python tools/approve.py list
python tools/approve.py show <case_id>
python tools/approve.py approve <case_id>
python tools/approve.py reject <case_id> --reason "..."
python tools/approve.py edit <case_id> --text "..."
```

## 7. Run evals and build the dashboard

```bash
python tools/evaluations.py
python tools/dashboard_build.py
```

From inside a Claude Code session in this project: publish `data/dashboard.html` with the `Artifact` tool and share the URL. Re-run `dashboard_build.py` + re-publish whenever you want the shared link to reflect fresh data.

## 8. Optional: Slack alerts

1. [api.slack.com/apps](https://api.slack.com/apps) → **Create New App → From scratch**.
2. **Incoming Webhooks** → activate → **Add New Webhook to Workspace**.
3. Put the URL in `.env` as `SLACK_WEBHOOK_OPS`. Leave blank to keep this off — the pipeline works identically either way.

## What to customize for a different vertical

- [ ] `tools/seed_data.py` — replace the `RECORDS` / `MESSAGES` / `KB_DOCS` with your vertical's data
- [ ] `tools/classify.py` — `CATEGORIES` list and the `SYSTEM` prompt's category descriptions
- [ ] `tools/approval_gate.py` — `ALWAYS_APPROVAL_CATEGORIES` (which categories require approval unconditionally)
- [ ] `data/eval_cases.jsonl` — eval fixtures matched to the new categories
- [ ] `README.md`'s scenario section

## Related

[[README]] · [[intake_and_triage]] · [[knowledge_base]] · [[evaluations]] · [[analytics_dashboard]]
