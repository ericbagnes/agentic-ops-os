#!/usr/bin/env python3
"""Optional Slack alert on new pending-approval/escalation. No-ops silently
if SLACK_WEBHOOK_OPS isn't set — this integration is off by default.
"""
import json
import urllib.error
import urllib.request

from config import get


def notify(text):
    webhook = get("SLACK_WEBHOOK_OPS")
    if not webhook:
        return
    body = json.dumps({"text": text}).encode()
    req = urllib.request.Request(webhook, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
    except urllib.error.URLError as exc:
        print(f"slack_notify: failed to post ({exc})")
