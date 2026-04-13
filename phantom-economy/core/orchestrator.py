"""
core/orchestrator.py
Phantom Economy — Central Orchestrator

Fixes applied vs v1:
  - Config validated via core.config (no KeyError on missing vars)
  - claude_complete uses correct model string from config
  - dispatch() mutable default arg fixed
  - get_revenue_snapshot() lives here — no circular import
  - claude_complete has exponential-backoff retry
  - snapshot_daily uses date_trunc (Postgres-correct)
  - All DB/Redis clients have explicit error handling
"""

import json
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Any

import httpx
import redis.asyncio as aioredis
import asyncpg
from anthropic import AsyncAnthropic, APIStatusError, APIConnectionError

from core import config

log = logging.getLogger("orchestrator")

# ─── Agent registry ───────────────────────────────────────────────────────────

AGENT_REGISTRY = {
    "lead_gen":  "q:lead_gen",
    "content":   "q:content",
    "outreach":  "q:outreach",
    "analytics": "q:analytics",
    "optimizer": "q:optimizer",
}

LOOP_SCHEDULE = {
    "lead_gen":  config.LEAD_GEN_INTERVAL_S,
    "content":   config.CONTENT_INTERVAL_S,
    "outreach":  config.OUTREACH_INTERVAL_S,
    "analytics": config.ANALYTICS_INTERVAL_S,
    "optimizer": config.ANALYTICS_INTERVAL_S,
}

# ─── Shared clients ───────────────────────────────────────────────────────────

_redis:    aioredis.Redis | None = None
_db_pool:  asyncpg.Pool   | None = None
_claude:   AsyncAnthropic | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = await aioredis.from_url(config.REDIS_URL, decode_responses=True)
    return _redis


async def get_db() -> asyncpg.Pool:
    global _db_pool
    if _db_pool is None:
        _db_pool = await asyncpg.create_pool(
            config.DATABASE_URL, min_size=2, max_size=10,
            command_timeout=30,
        )
    return _db_pool


def get_claude() -> AsyncAnthropic:
    global _claude
    if _claude is None:
        _claude = AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)
    return _claude


def _use_phantom_proxy() -> bool:
    """True if claude calls should route through phantom-api for cost tracking."""
    return bool(config.PHANTOM_API_URL and config.PHANTOM_API_KEY)


async def init_connections():
    """Eagerly initialize DB + Redis at startup. Fail fast with clear errors."""
    try:
        db = await get_db()
        await db.fetchval("SELECT 1")
        log.info("✅ Postgres connected")
    except Exception as e:
        log.error("❌ Postgres connection failed: %s", e)
        raise

    try:
        r = await get_redis()
        await r.ping()
        log.info("✅ Redis connected")
    except Exception as e:
        log.error("❌ Redis connection failed: %s", e)
        raise


# ─── Job dispatch ─────────────────────────────────────────────────────────────

async def dispatch(agent: str, job_type: str, payload: dict | None = None) -> int:
    """Push a job onto the agent's Redis queue. Returns the DB job ID."""
    if payload is None:
        payload = {}
    if agent not in AGENT_REGISTRY:
        raise ValueError(f"Unknown agent: {agent!r}. Valid: {list(AGENT_REGISTRY)}")

    db = await get_db()
    r  = await get_redis()

    job_id = await db.fetchval(
        """INSERT INTO agent_jobs (agent, job_type, payload, status)
           VALUES ($1, $2, $3, 'pending') RETURNING id""",
        agent, job_type, json.dumps(payload)
    )

    await r.rpush(AGENT_REGISTRY[agent], json.dumps({
        "job_id":   job_id,
        "job_type": job_type,
        "payload":  payload,
    }))

    log.info("Dispatched job %d → %s:%s", job_id, agent, job_type)
    return job_id


async def complete_job(job_id: int, result: dict):
    db = await get_db()
    await db.execute(
        """UPDATE agent_jobs SET status='done', result=$1, finished_at=NOW()
           WHERE id=$2""",
        json.dumps(result), job_id
    )


async def fail_job(job_id: int, error: str, retryable: bool = True):
    db = await get_db()
    # Increment attempt count; if < 3 and retryable, re-queue
    row = await db.fetchrow(
        "SELECT agent, job_type, payload, attempt FROM agent_jobs WHERE id=$1", job_id
    )
    attempt = (row["attempt"] if row else 0) + 1
    await db.execute(
        """UPDATE agent_jobs
           SET status='failed', error=$1, finished_at=NOW(), attempt=$2
           WHERE id=$3""",
        error[:2000], attempt, job_id
    )

    if retryable and row and attempt < 3:
        # Schedule retry without blocking the worker — fire and forget
        delay = 60 * (5 ** (attempt - 1))
        log.warning("Job %d failed (attempt %d/3), requeueing in %ds: %s",
                    job_id, attempt, delay, error[:120])

        async def _delayed_requeue():
            await asyncio.sleep(delay)
            await dispatch(row["agent"], row["job_type"], json.loads(row["payload"]))

        asyncio.create_task(_delayed_requeue())
    else:
        log.error("Job %d permanently failed after %d attempts: %s", job_id, attempt, error[:120])
        # Move to dead letter
        await db.execute(
            """INSERT INTO dead_letter_jobs (original_job_id, agent, job_type, payload, error)
               SELECT id, agent, job_type, payload, $1 FROM agent_jobs WHERE id=$2""",
            error[:2000], job_id
        )


# ─── Revenue ──────────────────────────────────────────────────────────────────

async def record_revenue(source: str, amount_usd: float,
                          client_id: int | None = None,
                          content_id: int | None = None,
                          description: str = ""):
    db = await get_db()
    await db.execute(
        """INSERT INTO revenue_events (source, amount_usd, client_id, content_id, description)
           VALUES ($1, $2, $3, $4, $5)""",
        source, amount_usd, client_id, content_id, description
    )
    log.info("💰 Revenue: $%.2f from %s", amount_usd, source)


# ─── Revenue snapshot (lives here — not in analytics agent, no circular import) ──

async def get_revenue_snapshot() -> dict:
    db = await get_db()

    # Single query replaces 12 sequential round-trips
    row = await db.fetchrow("""
        SELECT
            (SELECT COALESCE(SUM(mrr_usd),0) FROM clients WHERE status='active') AS mrr,
            (SELECT COUNT(*) FROM clients WHERE status='active') AS client_count,
            (SELECT COUNT(*) FROM leads) AS leads_total,
            (SELECT COUNT(*) FROM leads WHERE status='qualified') AS leads_qualified,
            (SELECT COUNT(*) FROM leads WHERE status='contacted') AS leads_contacted,
            (SELECT COUNT(*) FROM leads WHERE status='replied') AS leads_replied,
            (SELECT COUNT(*) FROM leads WHERE status='closed') AS leads_closed,
            (SELECT COUNT(*) FROM outreach_sequences WHERE sent_at > NOW() - INTERVAL '7 days') AS emails_sent_7d,
            (SELECT COUNT(*) FROM outreach_sequences WHERE replied_at > NOW() - INTERVAL '7 days') AS emails_replied_7d,
            (SELECT COALESCE(SUM(amount_usd),0) FROM revenue_events
             WHERE source='affiliate' AND recorded_at > NOW() - INTERVAL '30 days') AS affiliate_rev_30d,
            (SELECT COUNT(*) FROM content_pieces WHERE status='published') AS content_published,
            (SELECT COUNT(*) FROM agent_jobs WHERE status='failed' AND created_at > NOW() - INTERVAL '24 hours') AS failed_jobs_24h
    """)

    mrr              = float(row["mrr"] or 0)
    client_count     = int(row["client_count"] or 0)
    leads_total      = int(row["leads_total"] or 0)
    leads_qualified  = int(row["leads_qualified"] or 0)
    leads_contacted  = int(row["leads_contacted"] or 0)
    leads_replied    = int(row["leads_replied"] or 0)
    leads_closed     = int(row["leads_closed"] or 0)
    emails_sent_7d   = int(row["emails_sent_7d"] or 0)
    emails_replied_7d = int(row["emails_replied_7d"] or 0)
    affiliate_rev_30d = float(row["affiliate_rev_30d"] or 0)
    content_published = int(row["content_published"] or 0)
    failed_jobs_24h  = int(row["failed_jobs_24h"] or 0)

    mrr_target   = config.MRR_TARGET_USD
    mrr_gap      = mrr_target - mrr
    avg_deal     = 2000.0
    reply_rate   = round(emails_replied_7d / emails_sent_7d * 100, 1) if emails_sent_7d else 0
    close_rate   = round(leads_closed / leads_contacted * 100, 1) if leads_contacted else 0

    return {
        "mrr":               mrr,
        "mrr_target":        mrr_target,
        "mrr_gap":           mrr_gap,
        "mrr_progress_pct":  round(mrr / mrr_target * 100, 1),
        "client_count":      client_count,
        "clients_needed":    round(mrr_gap / avg_deal, 1),
        "leads": {
            "total":     leads_total,
            "qualified": leads_qualified,
            "contacted": leads_contacted,
            "replied":   leads_replied,
            "closed":    leads_closed,
        },
        "outreach_7d": {
            "sent":       emails_sent_7d,
            "replied":    emails_replied_7d,
            "reply_rate": reply_rate,
        },
        "affiliate_rev_30d": affiliate_rev_30d,
        "content_published": content_published,
        "close_rate_pct":    close_rate,
        "failed_jobs_24h":   failed_jobs_24h,
    }


async def get_dashboard_stats() -> dict:
    """
    Returns stats in the format phantom-pulse dashboard expects:
    total_revenue, daily_growth, top_performer, trend, engines, tasks, telegram.
    Merges pipeline data with revenue data into one response.
    """
    db = await get_db()
    snapshot = await get_revenue_snapshot()

    # Revenue from all sources in last 30 days
    total_rev_30d = float(await db.fetchval(
        "SELECT COALESCE(SUM(amount_usd),0) FROM revenue_events WHERE recorded_at > NOW() - INTERVAL '30 days'"
    ) or 0)

    # Revenue trend — last 10 days
    trend_rows = await db.fetch("""
        SELECT date_trunc('day', recorded_at AT TIME ZONE 'UTC')::date AS day,
               COALESCE(SUM(amount_usd),0) AS revenue
        FROM revenue_events
        WHERE recorded_at > NOW() - INTERVAL '10 days'
        GROUP BY day ORDER BY day
    """)
    today = datetime.now(timezone.utc).date()
    trend_map = {r["day"]: float(r["revenue"]) for r in trend_rows}
    trend = []
    for i in range(9, -1, -1):
        d = today - timedelta(days=i)
        trend.append({"date": d.isoformat(), "revenue": trend_map.get(d, 0.0)})

    # Daily growth
    daily_growth = 0.0
    if len(trend) >= 2:
        y = trend[-2]["revenue"]
        t = trend[-1]["revenue"]
        if y > 0:
            daily_growth = round(((t - y) / y) * 100, 2)

    # Revenue engines — group by source
    engine_rows = await db.fetch("""
        SELECT source, COALESCE(SUM(amount_usd),0) AS revenue, COUNT(*) AS txns
        FROM revenue_events
        WHERE recorded_at > NOW() - INTERVAL '30 days'
        GROUP BY source ORDER BY revenue DESC
    """)
    engines = [
        {"name": r["source"], "type": "revenue", "revenue": float(r["revenue"]),
         "affiliate_revenue": 0.0, "status": "active", "txns": r["txns"]}
        for r in engine_rows
    ]
    # Add pipeline engines
    engines.extend([
        {"name": "Outreach Pipeline", "type": "pipeline", "revenue": 0.0,
         "affiliate_revenue": 0.0, "status": "active",
         "leads_contacted": snapshot["leads"]["contacted"],
         "reply_rate": snapshot["outreach_7d"]["reply_rate"]},
        {"name": "Content Engine", "type": "content", "revenue": snapshot["affiliate_rev_30d"],
         "affiliate_revenue": snapshot["affiliate_rev_30d"],
         "status": "active", "articles": snapshot["content_published"]},
    ])

    # Top performer
    top = max(engines, key=lambda e: e["revenue"]) if engines else {"name": "None", "revenue": 0}

    # Pending jobs as tasks
    pending_jobs = await db.fetch(
        "SELECT agent, job_type, created_at FROM agent_jobs WHERE status='pending' ORDER BY created_at DESC LIMIT 10"
    )
    running_jobs = int(await db.fetchval(
        "SELECT COUNT(*) FROM agent_jobs WHERE status='running'"
    ) or 0)
    completed_today = int(await db.fetchval(
        "SELECT COUNT(*) FROM agent_jobs WHERE status='done' AND finished_at > NOW() - INTERVAL '24 hours'"
    ) or 0)

    # Telegram sync status
    telegram_connected = bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID)

    return {
        "total_revenue":  total_rev_30d + snapshot["mrr"],
        "daily_growth":   daily_growth,
        "top_performer":  {"engine": top["name"], "revenue": top["revenue"], "source": top.get("type", "")},
        "trend":          trend,
        "engines":        engines,
        "tasks": {
            "pending":         len(pending_jobs),
            "in_progress":     running_jobs,
            "completed_today": completed_today,
            "queue":           [f"{j['agent']}: {j['job_type']}" for j in pending_jobs],
        },
        "telegram_sync": {
            "status":               "connected" if telegram_connected else "offline",
            "last_sync":            datetime.now(timezone.utc).isoformat(),
            "messages_processed":   0,
            "pending_notifications": 0,
        },
        # Also include the full pipeline snapshot for detailed views
        "pipeline":       snapshot,
        "generated_at":   datetime.now(timezone.utc).isoformat(),
    }


# ─── Daily snapshot ───────────────────────────────────────────────────────────

async def snapshot_daily():
    db = await get_db()
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date()

    # Single query replaces 8 sequential round-trips
    row = await db.fetchrow("""
        SELECT
            (SELECT COALESCE(SUM(mrr_usd),0) FROM clients WHERE status='active') AS mrr,
            (SELECT COUNT(*) FROM leads
             WHERE date_trunc('day', created_at AT TIME ZONE 'UTC') = $1) AS new_leads,
            (SELECT COUNT(*) FROM outreach_sequences
             WHERE date_trunc('day', sent_at AT TIME ZONE 'UTC') = $1) AS emails_sent,
            (SELECT COUNT(*) FROM outreach_sequences
             WHERE date_trunc('day', replied_at AT TIME ZONE 'UTC') = $1) AS replies,
            (SELECT COUNT(*) FROM clients
             WHERE date_trunc('day', onboarded_at AT TIME ZONE 'UTC') = $1) AS new_clients,
            (SELECT COUNT(*) FROM clients
             WHERE date_trunc('day', churned_at AT TIME ZONE 'UTC') = $1) AS churned,
            (SELECT COALESCE(SUM(amount_usd),0) FROM revenue_events
             WHERE source='affiliate'
               AND date_trunc('day', recorded_at AT TIME ZONE 'UTC') = $1) AS aff_rev,
            (SELECT COUNT(*) FROM content_pieces
             WHERE date_trunc('day', created_at AT TIME ZONE 'UTC') = $1) AS content_count
    """, yesterday)

    await db.execute(
        """INSERT INTO daily_snapshots
           (date, mrr_usd, new_leads, emails_sent, replies,
            new_clients, churned_clients, affiliate_rev, content_pieces)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
           ON CONFLICT (date) DO UPDATE SET
             mrr_usd=$2, new_leads=$3, emails_sent=$4, replies=$5,
             new_clients=$6, churned_clients=$7, affiliate_rev=$8, content_pieces=$9""",
        yesterday, row["mrr"], row["new_leads"], row["emails_sent"], row["replies"],
        row["new_clients"], row["churned"], row["aff_rev"], row["content_count"]
    )
    log.info("Daily snapshot written for %s | MRR: $%.2f", yesterday, row["mrr"])


# ─── Claude helpers with retry ────────────────────────────────────────────────

async def claude_complete(system: str, user: str,
                           model: str | None = None,
                           max_tokens: int = 2000,
                           agent_id: str = "phoebe") -> str:
    use_model  = model or config.CLAUDE_MODEL
    last_error = None

    for attempt in range(3):
        try:
            if _use_phantom_proxy():
                # Route through phantom-api for cost tracking per agent
                return await _claude_via_proxy(
                    system, user, use_model, max_tokens, agent_id
                )
            else:
                client = get_claude()
                msg = await client.messages.create(
                    model=use_model,
                    max_tokens=max_tokens,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return msg.content[0].text
        except APIStatusError as e:
            if e.status_code in (429, 529):
                wait = 5 * (2 ** attempt)
                log.warning("Claude rate-limited (attempt %d), retrying in %ds", attempt + 1, wait)
                await asyncio.sleep(wait)
                last_error = e
            else:
                raise
        except (APIConnectionError, httpx.ConnectError, httpx.TimeoutException) as e:
            wait = 3 * (2 ** attempt)
            log.warning("Claude connection error (attempt %d), retrying in %ds: %s",
                        attempt + 1, wait, e)
            await asyncio.sleep(wait)
            last_error = e

    raise RuntimeError(f"Claude failed after 3 attempts: {last_error}")


async def _claude_via_proxy(system: str, user: str, model: str,
                             max_tokens: int, agent_id: str) -> str:
    """Call Claude through phantom-api proxy for per-agent cost tracking."""
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            f"{config.PHANTOM_API_URL}/v1/messages",
            headers={
                "Authorization": f"Bearer {config.PHANTOM_API_KEY}",
                "X-Agent-ID": agent_id,
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
        )
        if resp.status_code != 200:
            raise APIConnectionError(message=f"Proxy returned {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        return data["content"][0]["text"]


async def claude_json(system: str, user: str, max_tokens: int = 2000,
                       agent_id: str = "phoebe") -> Any:
    """Returns parsed JSON. Strips markdown code fences if present."""
    raw = await claude_complete(system, user, max_tokens=max_tokens, agent_id=agent_id)
    raw = raw.strip()
    # Strip ```json ... ``` or ``` ... ```
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw   = "\n".join(lines[1:])
        if raw.rstrip().endswith("```"):
            raw = raw.rstrip()[:-3]
    return json.loads(raw.strip())


# ─── Autonomous loop scheduler ────────────────────────────────────────────────

async def _run_loop(agent: str, interval_s: int):
    # Stagger starts to avoid thundering herd on boot
    stagger = {"lead_gen": 0, "outreach": 15, "content": 30, "analytics": 45, "optimizer": 60}
    await asyncio.sleep(stagger.get(agent, 0))

    log.info("Loop started: %s every %ds", agent, interval_s)
    while True:
        try:
            await dispatch(agent, "scheduled_run", {"triggered_by": "scheduler"})
        except Exception as e:
            log.error("Loop dispatch failed for %s: %s", agent, e)
        await asyncio.sleep(interval_s)


async def start_all_loops():
    for agent, interval in LOOP_SCHEDULE.items():
        asyncio.create_task(_run_loop(agent, interval))
    log.info("All %d agent loops started", len(LOOP_SCHEDULE))
