#!/usr/bin/env python3
"""Opens a case for every seeded message that doesn't have one, then runs
the full pipeline on every case still in `new`. Simulates a shift's worth of
inbound messages landing at once.

Usage:
    python tools/run_batch.py
"""
from collections import Counter

from db import get_conn
from intake import open_cases_for_unprocessed_messages
from orchestrator import run_case


def main():
    opened = open_cases_for_unprocessed_messages()
    if opened:
        print(f"Opened {len(opened)} new case(s) from unprocessed messages")

    conn = get_conn()
    pending = [r["id"] for r in conn.execute("SELECT id FROM cases WHERE status = 'new'").fetchall()]
    conn.close()

    outcomes = Counter()
    for case_id in pending:
        outcome = run_case(case_id)
        outcomes[outcome] += 1
        print(f"Case #{case_id}: {outcome}")

    print("\nSummary:")
    for outcome, count in outcomes.most_common():
        print(f"  {outcome}: {count}")


if __name__ == "__main__":
    main()
