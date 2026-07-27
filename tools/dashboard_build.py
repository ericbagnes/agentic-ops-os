#!/usr/bin/env python3
"""Analytics dashboard — pure rendering, no network calls. Pulls case/status/
approval data from ops.db (+ data/eval_report.json if it exists) and produces
an HTML body fragment suitable for the Artifact tool, following this
workspace's existing dashboard pattern (see the sibling Jarvis-OS project's
tools/dashboard_build.py) and the dataviz skill's palette/mark conventions.

Usage:
    python tools/dashboard_build.py            # writes data/dashboard.html
"""
import html
import json
import statistics
from datetime import datetime

from config import get
from db import DB_PATH, get_conn

OUTPUT_PATH = DB_PATH.parent / "dashboard.html"
EVAL_REPORT_PATH = DB_PATH.parent / "eval_report.json"

# Fixed categorical order (dataviz skill palette.md) — never cycled/reassigned per filter.
CATEGORY_ORDER = [
    "billing_question", "refund_request", "cancellation_request", "plan_change",
    "technical_issue", "complaint", "general_inquiry",
]
CATEGORY_COLOR_VAR = {
    "billing_question": "--series-1", "refund_request": "--series-6",
    "cancellation_request": "--series-8", "plan_change": "--series-3",
    "technical_issue": "--series-5", "complaint": "--series-7",
    "general_inquiry": "--series-2",
}

STYLE = """
<style>
  .ops-dashboard {
    --surface-1: #fcfcfb; --page: #f9f9f7; --text-primary: #0b0b0b;
    --text-secondary: #52514e; --muted: #898781; --grid: #e1e0d9;
    --border: rgba(11,11,11,0.10);
    --series-1: #2a78d6; --series-2: #1baf7a; --series-3: #eda100; --series-4: #008300;
    --series-5: #4a3aa7; --series-6: #e34948; --series-7: #e87ba4; --series-8: #eb6834;
    --status-good: #0ca30c; --status-warning: #fab219; --status-serious: #ec835a; --status-critical: #d03b3b;
    background: var(--page); color: var(--text-primary);
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    padding: 24px; max-width: 980px; margin: 0 auto;
  }
  @media (prefers-color-scheme: dark) {
    .ops-dashboard {
      --surface-1: #1a1a19; --page: #0d0d0d; --text-primary: #ffffff;
      --text-secondary: #c3c2b7; --grid: #2c2c2a; --border: rgba(255,255,255,0.10);
      --series-1: #3987e5; --series-2: #199e70; --series-3: #c98500; --series-4: #008300;
      --series-5: #9085e9; --series-6: #e66767; --series-7: #d55181; --series-8: #d95926;
    }
  }
  :root[data-theme="dark"] .ops-dashboard {
    --surface-1: #1a1a19; --page: #0d0d0d; --text-primary: #ffffff;
    --text-secondary: #c3c2b7; --grid: #2c2c2a; --border: rgba(255,255,255,0.10);
    --series-1: #3987e5; --series-2: #199e70; --series-3: #c98500; --series-4: #008300;
    --series-5: #9085e9; --series-6: #e66767; --series-7: #d55181; --series-8: #d95926;
  }
  :root[data-theme="light"] .ops-dashboard {
    --surface-1: #fcfcfb; --page: #f9f9f7; --text-primary: #0b0b0b;
    --text-secondary: #52514e; --grid: #e1e0d9; --border: rgba(11,11,11,0.10);
    --series-1: #2a78d6; --series-2: #1baf7a; --series-3: #eda100; --series-4: #008300;
    --series-5: #4a3aa7; --series-6: #e34948; --series-7: #e87ba4; --series-8: #eb6834;
  }
  .ops-dashboard h1 { font-size: 20px; margin: 0 0 4px; }
  .ops-meta { font-size: 13px; color: var(--text-secondary); margin: 0 0 20px; }
  .ops-kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 20px; }
  @media (max-width: 640px) { .ops-kpi-row { grid-template-columns: repeat(2, 1fr); } }
  .ops-tile { background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
  .ops-tile + .ops-tile { margin-top: 16px; }
  .ops-label { font-size: 13px; color: var(--text-secondary); margin: 0 0 4px; }
  .ops-value { font-size: 26px; font-weight: 600; margin: 0; font-variant-numeric: tabular-nums; }
  .ops-sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .ops-bar-row { display: flex; align-items: center; gap: 10px; margin: 6px 0; font-size: 13px; }
  .ops-bar-name { width: 170px; flex-shrink: 0; color: var(--text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ops-bar-track { flex: 1; background: var(--grid); border-radius: 4px; height: 14px; }
  .ops-bar-fill { height: 14px; border-radius: 4px; }
  .ops-bar-count { width: 24px; text-align: right; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
  .ops-status-row { display: flex; gap: 8px; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--grid); font-size: 13px; }
  .ops-status-row:last-child { border-bottom: none; }
  .ops-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
  .ops-dot.good { background: var(--status-good); }
  .ops-dot.warning { background: var(--status-warning); }
  .ops-dot.serious { background: var(--status-serious); }
  .ops-dot.critical { background: var(--status-critical); }
  .ops-status-count { margin-left: auto; font-weight: 600; font-variant-numeric: tabular-nums; }
  .ops-table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
  .ops-table th, .ops-table td { text-align: left; padding: 4px 8px; border-bottom: 1px solid var(--grid); color: var(--text-secondary); }
  .ops-toggle { cursor: pointer; font-size: 12px; color: var(--text-secondary); text-decoration: underline; background: none; border: none; padding: 0; margin-top: 8px; }
  .ops-hidden { display: none; }
  .ops-empty { font-size: 13px; color: var(--muted); font-style: italic; }
</style>
"""


def _tile(label, value, sub=None):
    sub_html = f'<div class="ops-sub">{html.escape(sub)}</div>' if sub else ""
    return f"""
    <div class="ops-tile">
      <div class="ops-label">{html.escape(label)}</div>
      <div class="ops-value">{value}</div>
      {sub_html}
    </div>"""


def _category_bars(counts):
    if not counts:
        return '<div class="ops-empty">No cases processed yet.</div>'
    max_count = max(counts.values())
    rows = []
    for category in CATEGORY_ORDER:
        count = counts.get(category, 0)
        if count == 0:
            continue
        pct = round((count / max_count) * 100) if max_count else 0
        color_var = CATEGORY_COLOR_VAR[category]
        label = category.replace("_", " ")
        rows.append(f"""
        <div class="ops-bar-row" title="{html.escape(label)}: {count}">
          <div class="ops-bar-name">{html.escape(label)}</div>
          <div class="ops-bar-track"><div class="ops-bar-fill" style="width:{pct}%; background: var({color_var})"></div></div>
          <div class="ops-bar-count">{count}</div>
        </div>""")
    return "\n".join(rows)


def _outcome_section(outcome_counts):
    order = [
        ("auto_resolved", "good", "Auto-resolved"),
        ("approved", "good", "Approved by human"),
        ("pending_approval", "warning", "Pending approval"),
        ("rejected", "serious", "Rejected"),
        ("escalated", "critical", "Escalated"),
        ("needs_human_review", "critical", "Needs human review"),
    ]
    rows = []
    for key, status, label in order:
        count = outcome_counts.get(key, 0)
        if count == 0:
            continue
        rows.append(f"""
        <div class="ops-status-row">
          <span class="ops-dot {status}"></span>
          <span>{html.escape(label)}</span>
          <span class="ops-status-count">{count}</span>
        </div>""")
    return "\n".join(rows) if rows else '<div class="ops-empty">No cases processed yet.</div>'


def compute_metrics():
    conn = get_conn()
    total_cases = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]

    category_counts = dict(
        conn.execute(
            "SELECT category, COUNT(*) FROM cases WHERE category IS NOT NULL GROUP BY category"
        ).fetchall()
    )
    channel_counts = dict(
        conn.execute(
            "SELECT m.channel, COUNT(*) FROM cases c JOIN messages m ON m.id = c.message_id GROUP BY m.channel"
        ).fetchall()
    )

    escalated_case_ids = {
        r[0] for r in conn.execute(
            "SELECT DISTINCT case_id FROM status_history WHERE status = 'escalated'"
        ).fetchall()
    }
    needs_review_case_ids = {
        r[0] for r in conn.execute(
            "SELECT id FROM cases WHERE status = 'needs_human_review'"
        ).fetchall()
    }
    approval_actions = conn.execute(
        "SELECT case_id, action FROM approvals ORDER BY at"
    ).fetchall()
    approved_case_ids = {r["case_id"] for r in approval_actions if r["action"] in ("approve", "edit")}
    rejected_case_ids = {r["case_id"] for r in approval_actions if r["action"] == "reject"}

    pending_case_ids = {
        r[0] for r in conn.execute(
            "SELECT id FROM cases WHERE status = 'pending_approval'"
        ).fetchall()
    }
    resolved_no_approval_ids = {
        r[0] for r in conn.execute(
            "SELECT id FROM cases WHERE status = 'resolved' AND needs_approval = 0"
        ).fetchall()
    }

    outcome_counts = {
        "auto_resolved": len(resolved_no_approval_ids),
        "approved": len(approved_case_ids - escalated_case_ids),
        "pending_approval": len(pending_case_ids),
        "rejected": len(rejected_case_ids),
        "escalated": len(escalated_case_ids),
        "needs_human_review": len(needs_review_case_ids),
    }

    # time from intake ("new") to a ready draft ("drafted"), in minutes
    rows = conn.execute(
        "SELECT case_id, status, at FROM status_history WHERE status IN ('new', 'drafted') ORDER BY case_id, at"
    ).fetchall()
    starts = {}
    draft_minutes = []
    for r in rows:
        if r["status"] == "new" and r["case_id"] not in starts:
            starts[r["case_id"]] = r["at"]
        elif r["status"] == "drafted" and r["case_id"] in starts:
            start = datetime.fromisoformat(starts[r["case_id"]])
            end = datetime.fromisoformat(r["at"])
            draft_minutes.append((end - start).total_seconds() / 60)

    conn.close()

    eval_summary = None
    if EVAL_REPORT_PATH.exists():
        eval_summary = json.loads(EVAL_REPORT_PATH.read_text()).get("summary")

    return {
        "total_cases": total_cases,
        "category_counts": category_counts,
        "channel_counts": channel_counts,
        "outcome_counts": outcome_counts,
        "escalation_rate": (len(escalated_case_ids) / total_cases) if total_cases else None,
        "approval_required_rate": (
            (len(pending_case_ids) + len(approved_case_ids) + len(rejected_case_ids)) / total_cases
        ) if total_cases else None,
        "median_minutes_to_draft": statistics.median(draft_minutes) if draft_minutes else None,
        "approve_reject_edit": {
            "approve": sum(1 for r in approval_actions if r["action"] == "approve"),
            "edit": sum(1 for r in approval_actions if r["action"] == "edit"),
            "reject": sum(1 for r in approval_actions if r["action"] == "reject"),
        },
        "eval_summary": eval_summary,
    }


def render_dashboard_html(metrics):
    total = metrics["total_cases"]
    esc_rate = metrics["escalation_rate"]
    esc_text = f"{esc_rate:.0%}" if esc_rate is not None else "n/a"
    appr_rate = metrics["approval_required_rate"]
    appr_text = f"{appr_rate:.0%}" if appr_rate is not None else "n/a"
    median_min = metrics["median_minutes_to_draft"]
    median_text = f"{median_min:.1f} min" if median_min is not None else "n/a"

    ev = metrics.get("eval_summary")
    if ev:
        overall = ev["classification"]["overall_accuracy"]
        eval_text = f"{overall:.0%}" if overall is not None else "n/a"
        eval_sub = f"{ev['classification']['n_cases']} classification cases"
    else:
        eval_text = "n/a"
        eval_sub = "run tools/evaluations.py"

    arte = metrics["approve_reject_edit"]
    channel_line = ", ".join(f"{k}: {v}" for k, v in metrics["channel_counts"].items()) or "n/a"

    body = f"""
<div class="ops-dashboard">
  <h1>Agentic Ops OS — Analytics</h1>
  <p class="ops-meta">Portfolio demo pipeline · {total} case(s) processed · by channel — {html.escape(channel_line)}</p>

  <div class="ops-kpi-row">
    {_tile("Total cases", str(total))}
    {_tile("Escalation rate", esc_text)}
    {_tile("Approval-required rate", appr_text)}
    {_tile("Median time to draft", median_text)}
  </div>

  <div class="ops-tile">
    <div class="ops-label">Volume by category</div>
    {_category_bars(metrics["category_counts"])}
  </div>

  <div class="ops-tile">
    <div class="ops-label">Case outcomes</div>
    {_outcome_section(metrics["outcome_counts"])}
  </div>

  <div class="ops-tile">
    <div class="ops-label">Human review decisions</div>
    <div class="ops-status-row"><span>Approved</span><span class="ops-status-count">{arte['approve']}</span></div>
    <div class="ops-status-row"><span>Approved with edits</span><span class="ops-status-count">{arte['edit']}</span></div>
    <div class="ops-status-row"><span>Rejected</span><span class="ops-status-count">{arte['reject']}</span></div>
  </div>

  <div class="ops-tile">
    <div class="ops-label">Eval accuracy (classification, all fields)</div>
    <div class="ops-value">{eval_text}</div>
    <div class="ops-sub">{html.escape(eval_sub)}</div>
  </div>
</div>
"""
    return STYLE + body


def main():
    metrics = compute_metrics()
    html_out = render_dashboard_html(metrics)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(html_out)
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
