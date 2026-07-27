# Analytics Dashboard Workflow

Objective: give a one-page view of the operational metrics the case study narrative promises — volume, escalation rate, approval outcomes, eval accuracy — built from the same `ops.db` the pipeline writes to.

Tool: `tools/dashboard_build.py` (pure rendering — no network calls; reads `data/ops.db` and, if present, `data/eval_report.json`).

```bash
python tools/dashboard_build.py     # writes data/dashboard.html
```

Then, from inside a Claude Code session in this project, publish it with the `Artifact` tool and share the resulting URL. Re-run this step manually whenever you want the shared link to reflect fresh data — it does not auto-update from cron (same reasoning as the sibling Jarvis-OS project: publishing an Artifact requires an active session).

## What it shows

- Total cases processed, escalation rate, approval-required rate, median time from intake to a ready draft.
- Volume by category (categorical color, fixed hue order per `data/kb`'s categories — never reassigned).
- Case outcomes (auto-resolved / approved / pending / rejected / escalated / needs-human-review), using status color (good/warning/serious/critical) with a label, never color alone.
- Human review decisions (approve / approve-with-edits / reject counts).
- Eval accuracy, pulled from `data/eval_report.json` if `tools/evaluations.py` has been run.

## Notes

- Escalation rate is computed from `status_history` (any case that ever passed through `escalated`), not from final case status — a case can be escalated (task created, Slack-notified) and *also* continue through the normal approval flow so a draft is ready for whoever picks up the escalation. Don't "fix" this by reading final `cases.status` instead; that undercounts escalations.
- If the dashboard looks empty, you haven't run `tools/run_batch.py` yet (or you're pointed at a freshly reseeded `ops.db`).
- Palette and mark choices follow the `dataviz` skill's validated default palette (see `references/palette.md` in that skill) — if this project's colors are ever rebranded, swap the CSS custom properties in `dashboard_build.py`'s `STYLE` block, nothing else.

## Related

[[README]] · [[intake_and_triage]] · [[evaluations]]
