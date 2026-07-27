#!/usr/bin/env python3
"""Generates synthetic demo data: system-of-record entries, inbound messages
across channels, and knowledge-base docs.

Deliberately hand-authored rather than randomly generated, so the demo is
reproducible and every edge case (unknown sender, ambiguous message, high-risk
complaint) is intentional and inspectable.

The scenario is a generic subscription-service business ("Meridian") handling
billing, plan, technical, and cancellation inquiries — swap the records/
messages/KB for any other vertical (property management, healthcare
scheduling, etc.) without touching the pipeline code.

Usage:
    python tools/seed_data.py            # wipes and reseeds data/ops.db + writes data/kb/*.md
"""
import json
from datetime import datetime, timedelta

from db import get_conn, reset_db, DB_PATH

RECORDS = [
    {"identifier": "jbennett@caldera-co.com", "name": "Jordan Bennett", "tier": "Growth",
     "attributes": {"signup_date": "2025-02-14", "mrr": 149, "billing_status": "active"}},
    {"identifier": "priya.nair@outlook.com", "name": "Priya Nair", "tier": "Starter",
     "attributes": {"signup_date": "2026-05-01", "mrr": 39, "billing_status": "active"}},
    {"identifier": "+14155550142", "name": "Marcus Webb", "tier": "Pro",
     "attributes": {"signup_date": "2024-11-03", "mrr": 399, "billing_status": "past_due"}},
    {"identifier": "d.oconnor@fieldstonellp.com", "name": "Dana O'Connor", "tier": "Pro",
     "attributes": {"signup_date": "2025-08-22", "mrr": 399, "billing_status": "active"}},
    {"identifier": "+16465550118", "name": "Terri Alvarado", "tier": "Growth",
     "attributes": {"signup_date": "2026-01-09", "mrr": 149, "billing_status": "active"}},
    {"identifier": "sam.kwon@kwonstudio.io", "name": "Sam Kwon", "tier": "Starter",
     "attributes": {"signup_date": "2026-06-30", "mrr": 39, "billing_status": "active"}},
    {"identifier": "l.hartman@hartmanandco.com", "name": "Lena Hartman", "tier": "Pro",
     "attributes": {"signup_date": "2023-09-17", "mrr": 399, "billing_status": "active"}},
    {"identifier": "+13105550199", "name": "Andre Fields", "tier": "Growth",
     "attributes": {"signup_date": "2025-12-01", "mrr": 149, "billing_status": "past_due"}},
    {"identifier": "chen.wei@weiconsulting.net", "name": "Wei Chen", "tier": "Starter",
     "attributes": {"signup_date": "2026-07-02", "mrr": 39, "billing_status": "active"}},
    {"identifier": "r.delacruz@delacruzdesign.com", "name": "Rosa De La Cruz", "tier": "Pro",
     "attributes": {"signup_date": "2024-04-11", "mrr": 399, "billing_status": "active"}},
    {"identifier": "+17205550163", "name": "Owen Malick", "tier": "Growth",
     "attributes": {"signup_date": "2025-10-05", "mrr": 149, "billing_status": "active"}},
    {"identifier": "k.suzuki@suzukiventures.com", "name": "Kenji Suzuki", "tier": "Pro",
     "attributes": {"signup_date": "2023-01-20", "mrr": 399, "billing_status": "active"}},
    {"identifier": "amanda.reyes@reyesgroup.co", "name": "Amanda Reyes", "tier": "Starter",
     "attributes": {"signup_date": "2026-04-18", "mrr": 39, "billing_status": "active"}},
    {"identifier": "+19175550187", "name": "Felix Turner", "tier": "Growth",
     "attributes": {"signup_date": "2025-06-27", "mrr": 149, "billing_status": "active"}},
    {"identifier": "n.patel@patelpartners.com", "name": "Nina Patel", "tier": "Pro",
     "attributes": {"signup_date": "2024-08-09", "mrr": 399, "billing_status": "active"}},
]

# (channel, sender, days_ago, text). sender doubles as the system-of-record
# lookup key — two are deliberately unknown senders to exercise the
# record-not-found -> approval-required path.
MESSAGES = [
    ("email", "jbennett@caldera-co.com", 6,
     "Hi, I was charged $149 twice this month — once on the 1st and again on the 3rd. "
     "Can you refund the duplicate charge? This is the second time this has happened."),
    ("chat", "priya.nair@outlook.com", 5,
     "hey does the starter plan include the api access or do i need to upgrade"),
    ("sms", "+14155550142", 5,
     "Your system has been down for our whole team since 9am. We are on Pro and paying for uptime. Need this fixed NOW."),
    ("email", "d.oconnor@fieldstonellp.com", 5,
     "I'd like to cancel my subscription at the end of this billing cycle. Please confirm the cancellation date and whether I'll be refunded for the unused days."),
    ("chat", "+16465550118", 4,
     "quick q - where do i download last month's invoice for my accountant"),
    ("email", "sam.kwon@kwonstudio.io", 4,
     "Getting a 502 error every time I try to export my project. Tried three times, same error. Can someone look into this?"),
    ("email", "l.hartman@hartmanandco.com", 4,
     "This is the third time I've had to email about being billed the wrong amount. I was quoted $349 and you're charging $399. I'm extremely frustrated and considering leaving."),
    ("sms", "+13105550199", 4,
     "can i switch from growth to starter to save money, when would that take effect"),
    ("email", "chen.wei@weiconsulting.net", 3,
     "hi there just wondering what the difference is between the plans, thanks"),
    ("email", "r.delacruz@delacruzdesign.com", 3,
     "My card on file expired and I got a past-due notice — can you send me the link to update payment info?"),
    ("chat", "+17205550163", 3,
     "not happy. cancel my account today and refund this month, the product doesn't do what your sales rep said it would."),
    ("email", "k.suzuki@suzukiventures.com", 3,
     "Just upgraded to Pro — can you confirm the new features are active on my account?"),
    ("sms", "+19995551234", 2,
     "who do i talk to about a billing issue on my account"),
    ("email", "amanda.reyes@reyesgroup.co", 2,
     "Is there a way to add a second team member to my Starter plan, or do I need Growth?"),
    ("email", "unknown.former.customer@gmail.com", 2,
     "I cancelled 4 months ago and you just charged my card $399. This is unacceptable and I want a full refund immediately or I'm disputing the charge with my bank."),
    ("chat", "+19175550187", 2,
     "thx"),
    ("email", "n.patel@patelpartners.com", 1,
     "Following up on my ticket from last week about the export bug — any update?"),
    ("sms", "+14155550142", 1,
     "still down. this is unacceptable for a paying customer, we are losing business"),
    ("email", "jbennett@caldera-co.com", 1,
     "Did you see my email about the duplicate charge? Please advise."),
    ("chat", "priya.nair@outlook.com", 0,
     "never mind, found the api docs, thanks!"),
]

KB_DOCS = {
    "billing_and_refunds.md": """# Billing & Refunds

- Duplicate charges: verified duplicate charges are refunded in full within 5 business days. No approval needed to confirm a refund is *owed*; the actual refund transaction requires human approval before it's issued.
- Billing disputes (customer says amount is wrong): check the plan's list price against what was charged. Quoted-price mismatches from a sales conversation should be escalated to a human — the agent cannot verify verbal quotes.
- Past-due accounts: send the self-serve payment-update link. Do not waive past-due fees without approval.
- Cancelled-but-still-charged: highest priority — treat as a possible billing system bug, always requires human approval, do not promise a specific outcome to the customer before it's investigated.
""",
    "plans_and_pricing.md": """# Plans & Pricing

| Plan    | Price/mo | Seats | API access | Support        |
|---------|----------|-------|------------|----------------|
| Starter | $39      | 1     | No         | Email, 48h SLA |
| Growth  | $149     | 5     | Yes        | Email, 24h SLA |
| Pro     | $399     | 20    | Yes        | Priority, 4h SLA |

- Adding a second seat requires Growth or higher — Starter is single-seat only.
- Plan changes (upgrade or downgrade) take effect at the start of the next billing cycle unless the customer asks for immediate upgrade, which can be applied same-day.
- API access is Growth and Pro only.
""",
    "cancellations.md": """# Cancellations

- Cancellation requests always require human approval before being finalized — this is an irreversible, revenue-affecting action regardless of stated risk level.
- Standard policy: cancellation takes effect at the end of the current billing cycle; no partial-month refund unless the cancellation is due to a service failure on our side.
- If a customer requests cancellation *and* cites a service failure or billing error as the reason, flag both issues — don't resolve the cancellation without addressing the underlying complaint.
""",
    "technical_issues.md": """# Technical Issues

- Export 502 errors: known intermittent issue tied to large project exports; ask for a project ID and file a bug ticket. Not an outage.
- Full outage / "system is down" reports: treat as high urgency. If more than one customer reports it in the same window, escalate immediately regardless of individual account risk score.
- Do not promise a fix timeline the agent cannot verify; direct to status updates via support ticket instead.
""",
    "escalation_and_tone.md": """# Escalation & Tone Guidelines

- Customers who mention "third time," "considering leaving," "unacceptable," or "disputing the charge" are showing churn/chargeback risk — treat as high risk even if the underlying request seems routine.
- Draft replies in a direct, warm, non-defensive tone. Acknowledge the specific issue before proposing next steps. Never argue with the customer about whether their complaint is valid — that's a human judgment call.
""",
}


def seed():
    reset_db()
    conn = get_conn()

    record_id_by_identifier = {}
    for r in RECORDS:
        cur = conn.execute(
            "INSERT INTO records (identifier, name, tier, attributes) VALUES (?, ?, ?, ?)",
            (r["identifier"], r["name"], r["tier"], json.dumps(r["attributes"])),
        )
        record_id_by_identifier[r["identifier"]] = cur.lastrowid

    now = datetime.utcnow()
    for channel, sender, days_ago, text in MESSAGES:
        received_at = (now - timedelta(days=days_ago)).isoformat()
        conn.execute(
            "INSERT INTO messages (channel, sender, received_at, raw_text) VALUES (?, ?, ?, ?)",
            (channel, sender, received_at, text),
        )

    conn.commit()
    conn.close()

    kb_dir = DB_PATH.parent / "kb"
    kb_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in KB_DOCS.items():
        (kb_dir / filename).write_text(content)

    known = sum(1 for _, sender, _, _ in MESSAGES if sender in record_id_by_identifier)
    print(f"Seeded {len(RECORDS)} records, {len(MESSAGES)} messages "
          f"({known} from known senders, {len(MESSAGES) - known} unknown), "
          f"{len(KB_DOCS)} KB docs.")
    print(f"DB: {DB_PATH}")


if __name__ == "__main__":
    seed()
