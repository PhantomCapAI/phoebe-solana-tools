"""
agents/analytics/agent.py
Analytics + Optimizer Agent
"""

import logging
from datetime import datetime, timezone, date

import httpx

from core.orchestrator import (
    get_db, get_revenue_snapshot, dispatch, snapshot_daily, claude_complete
)
from core import config

log = logging.getLogger("analytics")


async def _telegram(message: str):
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        log.info("[Telegram dry-run] %s", message[:120])
        return
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            await client.post(
                f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
                json={
                    "chat_id":    config.TELEGRAM_CHAT_ID,
                    "text":       message,
                    "parse_mode": "Markdown",
                },
            )
    except Exception as e:
        log.warning("Telegram send failed: %s", e)


async def _already_reported_today() -> bool:
    db = await get_db()
    # Use UTC date to avoid timezone mismatch near midnight
    today_utc = datetime.now(timezone.utc).date()
    row = await db.fetchval(
        "SELECT 1 FROM daily_snapshots WHERE date = $1", today_utc
    )
    return row is not None


async def send_daily_report() -> dict:
    snap = await get_revenue_snapshot()
    pct  = snap["mrr_progress_pct"]
    bar  = "█" * int(pct / 10) + "░" * (10 - int(pct / 10))

    report = (
        f"📊 *PHANTOM ECONOMY — DAILY*\n"
        f"_{datetime.now(timezone.utc).strftime('%b %d, %Y UTC')}_\n\n"
        f"💰 *REVENUE*\n"
        f"MRR: ${snap['mrr']:,.0f} / ${snap['mrr_target']:,.0f}\n"
        f"[{bar}] {pct}%\n"
        f"Gap: ${snap['mrr_gap']:,.0f} ({snap['clients_needed']:.1f} clients at $2k avg)\n"
        f"Affiliate (30d): ${snap['affiliate_rev_30d']:,.2f}\n\n"
        f"🎯 *PIPELINE*\n"
        f"Active clients: {snap['client_count']}\n"
        f"Leads total: {snap['leads']['total']} | Qualified: {snap['leads']['qualified']}\n"
        f"Contacted: {snap['leads']['contacted']} | Replied: {snap['leads']['replied']} | Closed: {snap['leads']['closed']}\n\n"
        f"📧 *OUTREACH (7d)*\n"
        f"Sent: {snap['outreach_7d']['sent']} | Replied: {snap['outreach_7d']['replied']}\n"
        f"Reply rate: {snap['outreach_7d']['reply_rate']}%\n\n"
        f"📝 Published articles: {snap['content_published']}\n"
        f"⚠️ Failed jobs (24h): {snap['failed_jobs_24h']}"
    )

    await _telegram(report)
    return snap


async def run_optimizer() -> dict:
    snap    = await get_revenue_snapshot()
    actions: list[str] = []

    if snap["leads"]["qualified"] < 50:
        await dispatch("lead_gen", "target_run", {"vertical": "hvac", "city": "Houston TX"})
        await dispatch("lead_gen", "target_run", {"vertical": "dental", "city": "Atlanta GA"})
        actions.append("triggered_lead_gen_2x")

    rr = snap["outreach_7d"]["reply_rate"]
    if rr < 1.5 and snap["outreach_7d"]["sent"] > 20:
        await _telegram(
            f"⚠️ *Optimizer Alert*\n"
            f"Reply rate is {rr}% on {snap['outreach_7d']['sent']} emails.\n"
        )
        actions.append(f"alerted_low_reply_rate_{rr}pct")

    if snap["content_published"] < 10:
        await dispatch("content", "scheduled_run", {"count": 2})
        actions.append("triggered_content_catch_up")

    if snap["leads"]["replied"] > 0 and snap["mrr_progress_pct"] < 50:
        await dispatch("outreach", "send_followups_only")
        actions.append("triggered_followup_push")

    if snap["outreach_7d"]["sent"] > 30:
        try:
            advice = await claude_complete(
                system="You are a revenue growth advisor. Be concrete and brief.",
                agent_id="optimizer",
                user=(
                    f"Agency metrics: MRR ${snap['mrr']:.0f}/{snap['mrr_target']:.0f}, "
                    f"reply rate {rr}%, close rate {snap['close_rate_pct']}%, "
                    f"{snap['leads']['contacted']} leads in pipeline. "
                    f"Give ONE specific action this week to accelerate MRR. Max 2 sentences."
                ),
                max_tokens=150,
            )
            await _telegram(f"🧠 *Weekly Optimizer Recommendation*\n\n{advice}")
            actions.append("generated_recommendation")
        except Exception as e:
            log.warning("Optimizer Claude call failed: %s", e)

    return {"actions": actions, "mrr": snap["mrr"], "mrr_progress_pct": snap["mrr_progress_pct"]}


async def run(job: dict) -> dict:
    job_type = job.get("job_type", "scheduled_run")

    if job_type == "daily_report":
        if await _already_reported_today():
            log.info("Daily report already sent today — skipping")
            return {"reported": False, "reason": "already_sent_today"}
        snap = await send_daily_report()
        await snapshot_daily()
        return {"reported": True, "mrr": snap["mrr"]}

    elif job_type == "optimize":
        return await run_optimizer()

    else:
        if await _already_reported_today():
            log.info("Daily report already sent today — optimizer only")
            result = await run_optimizer()
            return {"reported": False, "actions": result["actions"]}
        snap   = await send_daily_report()
        await snapshot_daily()
        result = await run_optimizer()
        return {
            "reported": True,
            "mrr":      snap["mrr"],
            "actions":  result["actions"],
        }
