"""
agents/outreach/agent.py
Outreach Automation Agent

Fixes vs v1:
  - send_followups step2 query now selects l.email explicitly
  - _send_email guards against None to_name
  - Resend calls use retry wrapper
  - RESEND_KEY / FROM_EMAIL etc. read from core.config
  - reply tracking: marks lead status='replied' when webhook fires
  - import re moved to module level
"""

import re
import json
import logging
import asyncio
from datetime import datetime, timezone
from html import escape as html_escape

import httpx

from core.orchestrator import get_db, claude_complete, dispatch
from core import config

log = logging.getLogger("outreach")

VERTICAL_OFFERS = {
    "hvac": {
        "headline":  "AI answering service for HVAC companies",
        "guarantee": "10+ additional booked jobs in your first 30 days or you pay nothing.",
        "stat":      "HVAC companies recapture an average of $4,200/month in missed after-hours calls.",
    },
    "dental": {
        "headline":  "AI patient communication for dental offices",
        "guarantee": "30% reduction in no-shows within 60 days or you pay nothing.",
        "stat":      "Dental offices recover an average of $6,800/month in lost appointments.",
    },
    "real_estate": {
        "headline":  "AI lead response system for real estate agents",
        "guarantee": "15+ qualified buyer/seller conversations in your first 30 days.",
        "stat":      "Agents close 2.3x more deals by responding to leads within 60 seconds.",
    },
    "legal": {
        "headline":  "AI intake system for law firms",
        "guarantee": "20+ qualified intake conversations in your first 30 days.",
        "stat":      "Law firms see 40% higher intake conversion with automated follow-up.",
    },
    "plumbing": {
        "headline":  "AI dispatch and answering for plumbers",
        "guarantee": "8+ additional booked jobs in your first 30 days or you pay nothing.",
        "stat":      "Plumbers recapture an average of $3,100/month from after-hours missed calls.",
    },
}


async def _resend_post(payload: dict) -> str | None:
    """POST to Resend with 3 retries. Returns email ID or None."""
    if not config.RESEND_KEY:
        log.warning("RESEND_KEY not set — email dry-run for: %s", payload.get("to"))
        return None

    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {config.RESEND_KEY}",
                        "Content-Type":  "application/json",
                    },
                    json=payload,
                )
                if resp.is_success:
                    return resp.json().get("id")
                elif resp.status_code in (429, 500, 502, 503):
                    wait = 5 * (2 ** attempt)
                    log.warning("Resend %d, retrying in %ds", resp.status_code, wait)
                    await asyncio.sleep(wait)
                else:
                    log.error("Resend %d for %s: %s",
                              resp.status_code, payload.get("to"), resp.text[:200])
                    return None
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == 2:
                log.error("Resend connection failed after 3 attempts: %s", e)
                return None
            await asyncio.sleep(3 * (2 ** attempt))

    return None


async def _send_email(to_email: str, to_name: str | None,
                       subject: str, body: str) -> str | None:
    # Guard None to_name — prevents "None <email@>" in header
    to_header = f"{to_name} <{to_email}>" if to_name else to_email
    # Escape HTML entities so Claude output doesn't break email rendering
    safe_body = html_escape(body, quote=False)
    html_body = "<br>\n".join(safe_body.replace("\n\n", "\n").split("\n"))

    email_id = await _resend_post({
        "from":    f"{config.FROM_NAME} <{config.FROM_EMAIL}>",
        "to":      [to_header],
        "subject": subject,
        "html":    f"<p style='font-family:sans-serif;line-height:1.6'>{html_body}</p>",
        "text":    body,
    })
    if email_id:
        log.info("Email sent → %s | %s [%s]", to_email, subject[:50], email_id)
    return email_id


async def _generate_cold_email(lead: dict) -> tuple[str, str]:
    offer = VERTICAL_OFFERS.get(lead["vertical"], VERTICAL_OFFERS["hvac"])

    context_parts = []
    reviews = lead.get("review_count", 0)
    if reviews < 50:
        context_parts.append(f"only {reviews} Google reviews")
    if not lead.get("has_chatbot"):
        context_parts.append("no live chat on website")
    if not lead.get("has_booking"):
        context_parts.append("no online booking")
    context = ", ".join(context_parts) or "growing local business"

    prompt = f"""Write a cold outreach email for this local business.

Business: {lead['business_name']}
Location: {lead.get('city','')}, {lead.get('state','')}
What I noticed: {context}
Vertical: {lead['vertical']}
Offer: {offer['headline']}
Guarantee: {offer['guarantee']}
Proof: {offer['stat']}
Calendar: {config.CALENDAR_LINK}
From: {config.FROM_NAME}

Rules:
- Subject: specific, under 8 words, no exclamation marks, no "quick question"
- Body: 4-5 sentences. Reference ONE specific observation. Human, peer-to-peer tone.
- End with ONE low-commitment CTA: the calendar link, labeled "15 minutes"
- AVOID: "I hope this finds you well", "I came across", "synergy", "leverage", "touch base"

Return ONLY valid JSON: {{"subject": "...", "body": "..."}}"""

    raw = await claude_complete(
        system="You write concise cold B2B emails that sound human. Return only valid JSON.",
        user=prompt,
        max_tokens=600,
        agent_id="outreach",
    )
    match = re.search(r'\{[^{}]*"subject"[^{}]*"body"[^{}]*\}', raw, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return data.get("subject", "Quick question"), data.get("body", raw)
        except json.JSONDecodeError:
            pass
    return "Question about your business", raw


async def _generate_followup_email(lead: dict, original_subject: str,
                                    step: int) -> tuple[str, str]:
    is_breakup = step >= 3
    prompt = f"""Write a follow-up #{step-1} for a {lead['vertical']} business that hasn't replied.

Business: {lead['business_name']}
Original subject: {original_subject}
{'This is the final breakup email — make it 2-3 sentences, give them an easy out, leave door open.' if is_breakup else 'Follow-up: 2-3 sentences. Add one new data point. Same calendar CTA.'}
Calendar: {config.CALENDAR_LINK}

Return ONLY valid JSON: {{"subject": "Re: {original_subject}", "body": "..."}}"""

    raw = await claude_complete(
        system="You write short effective follow-up emails. Return only valid JSON.",
        user=prompt,
        max_tokens=400,
        agent_id="outreach",
    )
    match = re.search(r'\{[^{}]*"subject"[^{}]*"body"[^{}]*\}', raw, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return data.get("subject", f"Re: {original_subject}"), data.get("body", raw)
        except json.JSONDecodeError:
            pass
    return f"Re: {original_subject}", raw


async def send_cold_sequences(vertical: str | None = None,
                               limit: int = config.DAILY_SEND_LIMIT) -> int:
    db = await get_db()

    today_sent = int(await db.fetchval(
        """SELECT COUNT(*) FROM outreach_sequences
           WHERE date_trunc('day', sent_at AT TIME ZONE 'UTC') = CURRENT_DATE
             AND step_number = 1"""
    ) or 0)

    remaining = limit - today_sent
    if remaining <= 0:
        log.info("Daily send limit reached (%d)", limit)
        return 0

    query  = """
        SELECT l.id, l.business_name, l.email, l.owner_name, l.vertical,
               l.city, l.state, l.review_count, l.has_chatbot, l.has_booking,
               l.pain_score
        FROM leads l
        WHERE l.status = 'qualified'
          AND l.email IS NOT NULL AND l.email != ''
          AND NOT EXISTS (
              SELECT 1 FROM outreach_sequences o WHERE o.lead_id = l.id
          )
    """
    params: list = []
    if vertical:
        params.append(vertical)
        query += f" AND l.vertical = ${len(params)}"
    query += f" ORDER BY l.pain_score DESC LIMIT {remaining}"

    leads      = await db.fetch(query, *params)
    sent_count = 0

    for lead in leads:
        lead = dict(lead)
        try:
            subject, body = await _generate_cold_email(lead)
            seq_id = await db.fetchval(
                """INSERT INTO outreach_sequences
                   (lead_id, sequence_type, step_number, subject, body, status)
                   VALUES ($1, 'cold_email', 1, $2, $3, 'pending')
                   RETURNING id""",
                lead["id"], subject, body
            )

            email_id = await _send_email(lead["email"], lead.get("owner_name"), subject, body)

            if email_id:
                await db.execute(
                    """UPDATE outreach_sequences
                       SET status='sent', sent_at=NOW(), resend_email_id=$1
                       WHERE id=$2""",
                    email_id, seq_id
                )
                await db.execute(
                    "UPDATE leads SET status='contacted', updated_at=NOW() WHERE id=$1",
                    lead["id"]
                )
                sent_count += 1
            else:
                await db.execute(
                    "UPDATE outreach_sequences SET status='failed' WHERE id=$1", seq_id
                )
        except Exception as e:
            log.error("Error sending to lead %d (%s): %s", lead["id"], lead.get("email"), e)

        await asyncio.sleep(2)

    log.info("Cold emails sent: %d/%d", sent_count, len(leads))
    return sent_count


async def send_followups() -> int:
    db         = await get_db()
    sent_count = 0

    # ── Step 2: 3+ days since step 1, no reply yet ─────────────────────────
    step2_leads = await db.fetch(
        """SELECT l.id, l.business_name, l.email, l.owner_name, l.vertical,
                  l.city, l.state, l.review_count, l.has_chatbot, l.has_booking,
                  os.subject AS original_subject
           FROM leads l
           JOIN outreach_sequences os ON os.lead_id = l.id AND os.step_number = 1
           WHERE l.status = 'contacted'
             AND os.status = 'sent'
             AND os.replied_at IS NULL
             AND os.sent_at < NOW() - INTERVAL '3 days'
             AND NOT EXISTS (
                 SELECT 1 FROM outreach_sequences os2
                 WHERE os2.lead_id = l.id AND os2.step_number = 2
             )
           LIMIT 30"""
    )

    for row in step2_leads:
        row = dict(row)
        try:
            subject, body = await _generate_followup_email(row, row["original_subject"], step=2)
            seq_id = await db.fetchval(
                """INSERT INTO outreach_sequences
                   (lead_id, sequence_type, step_number, subject, body, status)
                   VALUES ($1, 'follow_up', 2, $2, $3, 'pending')
                   RETURNING id""",
                row["id"], subject, body
            )
            email_id = await _send_email(row["email"], row.get("owner_name"), subject, body)
            if email_id:
                await db.execute(
                    "UPDATE outreach_sequences SET status='sent', sent_at=NOW(), resend_email_id=$1 WHERE id=$2",
                    email_id, seq_id
                )
                sent_count += 1
            else:
                await db.execute(
                    "UPDATE outreach_sequences SET status='failed' WHERE id=$1", seq_id
                )
        except Exception as e:
            log.error("Follow-up step2 error for lead %d: %s", row["id"], e)
        await asyncio.sleep(2)

    # ── Step 3 (breakup): 4+ days since step 2, no reply ───────────────────
    step3_leads = await db.fetch(
        """SELECT l.id, l.business_name, l.email, l.owner_name, l.vertical,
                  l.city, l.state,
                  os1.subject AS original_subject
           FROM leads l
           JOIN outreach_sequences os1 ON os1.lead_id = l.id AND os1.step_number = 1
           JOIN outreach_sequences os2 ON os2.lead_id = l.id AND os2.step_number = 2
           WHERE l.status = 'contacted'
             AND os2.replied_at IS NULL
             AND os2.sent_at < NOW() - INTERVAL '4 days'
             AND NOT EXISTS (
                 SELECT 1 FROM outreach_sequences os3
                 WHERE os3.lead_id = l.id AND os3.step_number = 3
             )
           LIMIT 20"""
    )

    for row in step3_leads:
        row = dict(row)
        try:
            subject, body = await _generate_followup_email(row, row["original_subject"], step=3)
            seq_id = await db.fetchval(
                """INSERT INTO outreach_sequences
                   (lead_id, sequence_type, step_number, subject, body, status)
                   VALUES ($1, 'breakup', 3, $2, $3, 'pending')
                   RETURNING id""",
                row["id"], subject, body
            )
            email_id = await _send_email(row["email"], row.get("owner_name"), subject, body)
            if email_id:
                await db.execute(
                    "UPDATE outreach_sequences SET status='sent', sent_at=NOW(), resend_email_id=$1 WHERE id=$2",
                    email_id, seq_id
                )
                await db.execute(
                    "UPDATE leads SET status='dead', updated_at=NOW() WHERE id=$1", row["id"]
                )
                sent_count += 1
            else:
                await db.execute(
                    "UPDATE outreach_sequences SET status='failed' WHERE id=$1", seq_id
                )
        except Exception as e:
            log.error("Breakup email error for lead %d: %s", row["id"], e)
        await asyncio.sleep(2)

    log.info("Follow-ups sent: %d", sent_count)
    return sent_count


async def mark_replied(resend_email_id: str):
    """Called from webhook when a lead replies. Updates lead + sequence status."""
    db = await get_db()
    seq = await db.fetchrow(
        "SELECT id, lead_id FROM outreach_sequences WHERE resend_email_id=$1",
        resend_email_id
    )
    if not seq:
        return
    await db.execute(
        "UPDATE outreach_sequences SET replied_at=NOW(), status='replied' WHERE id=$1",
        seq["id"]
    )
    await db.execute(
        "UPDATE leads SET status='replied', updated_at=NOW() WHERE id=$1",
        seq["lead_id"]
    )
    log.info("Lead %d marked as replied (email %s)", seq["lead_id"], resend_email_id)


async def run(job: dict) -> dict:
    payload  = job.get("payload", {})
    job_type = job.get("job_type", "send_sequence")

    if job_type in ("send_sequence", "scheduled_run"):
        cold = await send_cold_sequences(vertical=payload.get("vertical"))
        fu   = await send_followups()
        return {"cold_sent": cold, "followups_sent": fu}
    elif job_type == "send_followups_only":
        return {"followups_sent": await send_followups()}
    elif job_type == "send_cold_only":
        return {"cold_sent": await send_cold_sequences(vertical=payload.get("vertical"))}
    return {"status": "unknown_job_type", "job_type": job_type}
