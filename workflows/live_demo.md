# Live Demo Workflow

Objective: drive this system live in front of a prospect — screen-share, real (or improvised) messages, real pipeline, narrated as it runs.

Tool: `tools/demo.py`. It's a thin wrapper around the real pipeline (`intake.py` + `orchestrator.py` with narration turned on) — nothing about the demo is faked or scripted; it's the same DB, same audit log, same rules as `run_batch.py`.

## Before the call

```bash
python tools/seed_data.py       # fresh, known-good sample data
python tools/run_batch.py       # populate the dashboard with some baseline volume
python tools/dashboard_build.py # and publish it (Artifact tool) if you want a leave-behind link
```

Do this once beforehand so the dashboard isn't showing an empty state, and so you're not troubleshooting `pip install` live.

## During the call

Ask the prospect for a real (anonymized is fine) example of a message their team gets — a billing question, a cancellation, a complaint, whatever's representative. Then, screen-sharing a terminal:

```bash
python tools/demo.py
```

It prompts for channel/sender/message text interactively, then narrates every stage as it runs: classification (with category/urgency/risk/confidence), the KB snippets it pulled and why, whether it matched an account, the drafted reply, and the approval-gate decision with its reason. If the case lands in the approval queue, it tells you the exact `approve.py` commands to show what a reviewer does next — run one live (approve, reject, or edit) so they see the human-in-the-loop step, not just the AI step.

If you'd rather not type live, `--channel`/`--sender`/`--text` flags skip the prompts — useful for a quick rehearsal beforehand.

## Talking points while it runs

- **"The model only does two things here — classify and draft. Everything else — the approval rule, the escalation, the audit trail — is regular code, not the AI guessing."** This is the core pitch: reliability comes from *not* trusting the model with decisions it shouldn't make.
- If a case is high-risk or high-confidence-threshold-miss, point out it required approval automatically — this is `approval_gate.py`'s risk rule, not something a human had to remember to check.
- The audit log (`data/audit_log.jsonl`) has one line per step for this exact case — open it and grep for the case ID if they ask "how do I know what it did."

## Currently mock or real?

Check `.env`'s `MOCK_LLM` before the call. `true` means classification/drafting are keyword heuristics (see `tools/mock_llm.py`) — the pipeline mechanics are real, but the AI-quality "wow" isn't there yet. Once `ANTHROPIC_API_KEY` has credits, set `MOCK_LLM=false` and re-run a rehearsal pass before the real call — the draft text and classification reasoning are the actual selling point, so don't show mock output as if it were the model's.

## Related

[[README]] · [[intake_and_triage]] · [[analytics_dashboard]]
