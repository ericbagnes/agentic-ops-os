#!/usr/bin/env python3
"""Live-demo entry point — for driving this in front of a prospect.

Takes one message (typed live, or passed as flags), runs it through the real
pipeline with narrated output at every stage, and tells you where to look
next (the approval queue, the dashboard). Everything it does is the real
system — same DB, same audit log, same rules — just with commentary turned
on. See workflows/live_demo.md for how to run a call.

Usage:
    python tools/demo.py                                    # interactive prompts
    python tools/demo.py --channel email --sender jane@acme.com \\
        --text "I was charged twice this month, can you refund me?"
"""
import argparse

from intake import ingest_message
from orchestrator import run_case

DIVIDER = "=" * 72


def prompt_for_message():
    print("Enter a sample inbound message (or use --channel/--sender/--text flags to skip this).\n")
    channel = ""
    while channel not in ("email", "sms", "chat"):
        channel = input("Channel [email/sms/chat]: ").strip().lower()
    sender = input("Sender (email or phone, doesn't need to be a real account): ").strip()
    text = input("Message text: ").strip()
    return channel, sender, text


def main():
    parser = argparse.ArgumentParser(description="Run one message through the pipeline, narrated, for a live demo")
    parser.add_argument("--channel", choices=["email", "sms", "chat"])
    parser.add_argument("--sender")
    parser.add_argument("--text")
    args = parser.parse_args()

    if args.channel and args.sender and args.text:
        channel, sender, text = args.channel, args.sender, args.text
    else:
        channel, sender, text = prompt_for_message()

    print(f"\n{DIVIDER}")
    print(f"INTAKE — {channel} from {sender}")
    print(DIVIDER)
    print(f'"{text}"')

    case_id = ingest_message(channel, sender, text)
    print(f"\nOpened case #{case_id}. Running the pipeline...")

    print(f"\n{DIVIDER}")
    print(f"PIPELINE — case #{case_id}")
    print(DIVIDER)
    outcome = run_case(case_id, narrate=True)

    print(f"\n{DIVIDER}")
    print("RESULT")
    print(DIVIDER)
    if outcome == "pending_approval":
        print(f"This case is now sitting in the human approval queue — this is what a reviewer sees:\n")
        print(f"  python tools/approve.py show {case_id}")
        print(f"\nApprove, reject, or edit it live with:")
        print(f"  python tools/approve.py approve {case_id}")
        print(f"  python tools/approve.py reject {case_id} --reason \"...\"")
        print(f"  python tools/approve.py edit {case_id} --text \"...\"")
    elif outcome == "resolved":
        print("This case auto-resolved — no human needed, per the risk rules shown above.")
    else:
        print(f"This case needs human review ({outcome}) — the model couldn't produce a confident, "
              f"schema-valid result after retries, so it stopped rather than guess.")

    print(f"\nTo see this reflected in the analytics dashboard:")
    print(f"  python tools/dashboard_build.py")


if __name__ == "__main__":
    main()
