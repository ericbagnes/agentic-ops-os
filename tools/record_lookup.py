#!/usr/bin/env python3
"""Deterministic system-of-record lookup.

Identity resolution is intentionally NOT a model decision — the message's
`sender` (email or phone, captured at intake from the channel metadata) is
matched exactly against records.identifier. This is a stand-in for whatever
real CRM/property/account API a production deployment would call.

Usage:
    python tools/record_lookup.py jbennett@caldera-co.com
"""
import json
import sys

from db import get_conn


def lookup(identifier):
    conn = get_conn()
    row = conn.execute("SELECT * FROM records WHERE identifier = ?", (identifier,)).fetchone()
    conn.close()
    if row is None:
        return None
    record = dict(row)
    record["attributes"] = json.loads(record["attributes"] or "{}")
    return record


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/record_lookup.py <identifier>", file=sys.stderr)
        sys.exit(1)
    result = lookup(sys.argv[1])
    print(json.dumps(result, indent=2) if result else "null")


if __name__ == "__main__":
    main()
