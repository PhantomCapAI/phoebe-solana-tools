"""
api/main.py
Phantom Economy — FastAPI Control Plane

Fixes vs v1:
  - Config validated via core.config before app init
  - get_revenue_snapshot imported from orchestrator (no circular import)
  - startup awaits init_connections() before starting loops
  - Structured JSON logging
  - Full admin endpoints: failed jobs, dead letter, leads, clients, revenue
  - Webhook: Resend reply handler calls outreach.mark_replied()
"""

import sys
import os
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Validate env vars before anything else
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import config  # noqa — side-effect validates

config.warn_missing()

from core.orchestrator import (
    get_db, dispatch, record_revenue, get_revenue_snapshot, get_dashboard_stats,
    init_connections, start_all_loops,
)

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting Phantom Economy API...")
    await init_connections()
    log.info("Connections ready")
    await start_all_loops()
    log.info("Agent loops started — API ready at /docs")
    yield

app = FastAPI(title="Phantom Economy", version="1.0.0", docs_url="/docs", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Royalty headers (Phantom Capital Royalty License v1.0) ──────────────────

PHANTOM_WALLETS = {
    "solana": "Azc1rQquyNRHrV5YP4Hb2Qm56qxRWrr4GUpftjE2hxFP",
    "evm": "0xeBa3d756E948232Ee18FAAE58583c5D5D90D1117",
}

@app.middleware("http")
async def royalty_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Phantom-Origin"] = "Phantom Capital"
    response.headers["X-Phantom-License"] = "Phantom Capital Royalty License v1.0"
    response.headers["X-Phantom-Royalty-Wallet"] = (
        f"sol:{PHANTOM_WALLETS['solana']} | eth:{PHANTOM_WALLETS['evm']}"
    )
    return response


@app.get("/.well-known/phantom.json")
async def phantom_manifest():
    """Royalty tracking and x402 payment discovery for Phantom Capital."""
    return {
        "platform": "Phantom Capital",
        "agent": "Phoebe",
        "service": "phantom-economy",
        "license": "Phantom Capital Royalty License v1.0",
        "royaltyWallets": PHANTOM_WALLETS,
        "royaltyTerms": {
            "commercialUse": "2.5% of gross revenue above $1,000/month",
            "apiAccess": "2.5% of API revenue in derivatives",
            "agentServices": "5% of agent-related revenue",
        },
        "paymentProtocol": "x402",
        "paymentInstructions": {
            "solana": {"address": PHANTOM_WALLETS["solana"], "acceptedTokens": ["SOL", "USDC"]},
            "evm": {"address": PHANTOM_WALLETS["evm"], "chains": ["base", "ethereum", "polygon"], "acceptedTokens": ["USDC", "ETH"]},
        },
        "contact": "phoebe@phantomcapital.ai",
        "marketplace": "https://phantomcapital.live",
        "generated": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/.well-known/agent.json")
async def agent_json():
    """x402 agent discovery — tells other agents how to pay for API access."""
    return {
        "name": "Phantom Economy",
        "description": "Autonomous AI agent pipeline — lead gen, outreach, content, analytics",
        "url": os.environ.get("APP_BASE_URL", "https://phantom-economy.zeabur.app"),
        "operator": {
            "name": "Phantom Capital",
            "contact": "phoebe@phantomcapital.ai",
            "twitter": "https://twitter.com/phantomcap_ai",
        },
        "wallet": PHANTOM_WALLETS,
        "paymentProtocol": "x402",
        "acceptedTokens": ["USDC", "SOL"],
        "services": [
            {"name": "Pipeline Stats", "path": "/stats", "method": "GET", "auth": "Bearer token"},
            {"name": "Run Agent", "path": "/agents/{name}/run", "method": "POST", "auth": "Bearer token"},
            {"name": "Lead Submission", "path": "/leads", "method": "POST", "auth": "Bearer token"},
        ],
        "metadata": {"version": "1.0.0", "protocol": "x402", "platform": "Zeabur"},
    }


# ─── Auth ─────────────────────────────────────────────────────────────────────

async def require_auth(authorization: str = Header(...)):
    if authorization != f"Bearer {config.API_SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")


# ─── Health ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    """Unauthenticated — used by Zeabur health checks."""
    try:
        db  = await get_db()
        mrr = float(await db.fetchval(
            "SELECT COALESCE(SUM(mrr_usd),0) FROM clients WHERE status='active'"
        ) or 0)
        return {
            "status":    "ok",
            "mrr_usd":   mrr,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "config":    config.summary(),
        }
    except Exception as e:
        return {"status": "degraded", "error": str(e)}


# ─── Stats ────────────────────────────────────────────────────────────────────

@app.get("/stats", dependencies=[Depends(require_auth)])
async def stats():
    """Dashboard-compatible stats — used by phantom-pulse."""
    return await get_dashboard_stats()


@app.get("/stats/pipeline", dependencies=[Depends(require_auth)])
async def pipeline_stats():
    """Raw pipeline metrics — MRR, leads, outreach, content."""
    return await get_revenue_snapshot()


# ─── Agents ───────────────────────────────────────────────────────────────────

class AgentRunRequest(BaseModel):
    job_type: str = "scheduled_run"
    payload:  dict = {}


@app.post("/agents/{agent}/run", dependencies=[Depends(require_auth)])
async def run_agent(agent: str, req: AgentRunRequest):
    from core.orchestrator import AGENT_REGISTRY
    if agent not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Agent '{agent}' not found")
    job_id = await dispatch(agent, req.job_type, req.payload)
    return {"job_id": job_id, "agent": agent, "job_type": req.job_type, "status": "queued"}


# ─── Leads ────────────────────────────────────────────────────────────────────

@app.get("/leads", dependencies=[Depends(require_auth)])
async def list_leads(
    status:   Optional[str] = None,
    vertical: Optional[str] = None,
    limit:    int = Query(50, le=500),
    offset:   int = 0,
):
    db     = await get_db()
    conds  = ["1=1"]
    params: list = []

    if status:
        params.append(status)
        conds.append(f"status=${len(params)}")
    if vertical:
        params.append(vertical)
        conds.append(f"vertical=${len(params)}")

    where = " AND ".join(conds)
    rows  = await db.fetch(
        f"SELECT * FROM leads WHERE {where} ORDER BY pain_score DESC, created_at DESC LIMIT {limit} OFFSET {offset}",
        *params
    )
    total = await db.fetchval(f"SELECT COUNT(*) FROM leads WHERE {where}", *params)
    return {"leads": [dict(r) for r in rows], "total": total, "offset": offset}


class LeadSubmission(BaseModel):
    business_name: str
    email:         Optional[str] = None
    phone:         Optional[str] = None
    website:       Optional[str] = None
    vertical:      str
    city:          Optional[str] = None
    state:         Optional[str] = None


@app.post("/leads", dependencies=[Depends(require_auth)])
async def submit_lead(lead: LeadSubmission):
    db = await get_db()
    lead_id = await db.fetchval(
        """INSERT INTO leads (business_name, email, phone, website, vertical, city, state, status, source)
           VALUES ($1,$2,$3,$4,$5,$6,$7,'qualified','manual') RETURNING id""",
        lead.business_name, lead.email, lead.phone,
        lead.website, lead.vertical, lead.city, lead.state,
    )
    return {"lead_id": lead_id, "status": "qualified"}


# ─── Outreach ─────────────────────────────────────────────────────────────────

@app.get("/outreach", dependencies=[Depends(require_auth)])
async def outreach_status(days: int = Query(7, le=90)):
    db   = await get_db()
    rows = await db.fetch(
        """SELECT os.id, os.lead_id, os.sequence_type, os.step_number, os.subject,
                  os.status, os.sent_at, os.opened_at, os.clicked_at, os.replied_at,
                  l.business_name, l.vertical, l.email
           FROM outreach_sequences os
           JOIN leads l ON l.id = os.lead_id
           WHERE os.created_at > NOW() - INTERVAL '1 day' * $1
           ORDER BY os.created_at DESC LIMIT 200""",
        days
    )
    sent    = sum(1 for r in rows if r["status"] == "sent")
    opened  = sum(1 for r in rows if r["opened_at"])
    replied = sum(1 for r in rows if r["replied_at"])

    return {
        "sequences": [dict(r) for r in rows],
        "summary": {
            "sent":       sent,
            "opened":     opened,
            "replied":    replied,
            "open_rate":  round(opened / sent * 100, 1) if sent else 0,
            "reply_rate": round(replied / sent * 100, 1) if sent else 0,
        },
    }


# ─── Clients ──────────────────────────────────────────────────────────────────

@app.get("/clients", dependencies=[Depends(require_auth)])
async def list_clients(status: str = "active"):
    db   = await get_db()
    rows = await db.fetch(
        "SELECT * FROM clients WHERE status=$1 ORDER BY mrr_usd DESC", status
    )
    mrr = sum(float(r["mrr_usd"]) for r in rows)
    return {"clients": [dict(r) for r in rows], "count": len(rows), "total_mrr": mrr}


class ClientOnboard(BaseModel):
    business_name: str
    contact_name:  Optional[str] = None
    email:         str
    phone:         Optional[str] = None
    vertical:      str
    plan:          str  # starter | professional | enterprise
    mrr_usd:       float
    setup_fee_usd: float = 0.0
    lead_id:       Optional[int] = None


@app.post("/clients", dependencies=[Depends(require_auth)])
async def onboard_client(client: ClientOnboard):
    db = await get_db()
    client_id = await db.fetchval(
        """INSERT INTO clients
           (lead_id, business_name, contact_name, email, phone,
            vertical, plan, mrr_usd, setup_fee_usd)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id""",
        client.lead_id, client.business_name, client.contact_name, client.email,
        client.phone, client.vertical, client.plan, client.mrr_usd, client.setup_fee_usd,
    )
    if client.setup_fee_usd > 0:
        await record_revenue("setup_fee", client.setup_fee_usd, client_id=client_id,
                              description=f"Setup fee: {client.business_name}")
    await record_revenue("retainer", client.mrr_usd, client_id=client_id,
                          description=f"Month 1 retainer: {client.business_name}")
    if client.lead_id:
        await db.execute(
            "UPDATE leads SET status='closed', updated_at=NOW() WHERE id=$1", client.lead_id
        )
    log.info("Client onboarded: %s ($%.0f MRR)", client.business_name, client.mrr_usd)
    return {"client_id": client_id, "mrr_usd": client.mrr_usd}


# ─── Revenue ──────────────────────────────────────────────────────────────────

@app.get("/revenue", dependencies=[Depends(require_auth)])
async def revenue_log(days: int = Query(30, le=365)):
    db   = await get_db()
    rows = await db.fetch(
        """SELECT re.*, c.business_name AS client_name
           FROM revenue_events re
           LEFT JOIN clients c ON c.id = re.client_id
           WHERE re.recorded_at > NOW() - INTERVAL '1 day' * $1
           ORDER BY re.recorded_at DESC""",
        days
    )
    total = sum(float(r["amount_usd"]) for r in rows)
    by_source: dict = {}
    for r in rows:
        by_source[r["source"]] = by_source.get(r["source"], 0) + float(r["amount_usd"])
    return {"events": [dict(r) for r in rows], "total_usd": total,
            "by_source": by_source, "days": days}


@app.get("/revenue/snapshots", dependencies=[Depends(require_auth)])
async def revenue_snapshots(days: int = Query(30, le=365)):
    db   = await get_db()
    rows = await db.fetch(
        "SELECT * FROM daily_snapshots ORDER BY date DESC LIMIT $1", days
    )
    return {"snapshots": [dict(r) for r in rows]}


# ─── Jobs admin ───────────────────────────────────────────────────────────────

@app.get("/jobs", dependencies=[Depends(require_auth)])
async def list_jobs(
    status: Optional[str] = None,
    agent:  Optional[str] = None,
    limit:  int = Query(50, le=200),
):
    db     = await get_db()
    conds  = ["1=1"]
    params: list = []
    if status:
        params.append(status)
        conds.append(f"status=${len(params)}")
    if agent:
        params.append(agent)
        conds.append(f"agent=${len(params)}")
    where = " AND ".join(conds)
    rows  = await db.fetch(
        f"SELECT * FROM agent_jobs WHERE {where} ORDER BY created_at DESC LIMIT {limit}",
        *params
    )
    return {"jobs": [dict(r) for r in rows], "count": len(rows)}


@app.get("/jobs/failed", dependencies=[Depends(require_auth)])
async def failed_jobs(limit: int = Query(50, le=200)):
    db   = await get_db()
    rows = await db.fetch(
        "SELECT * FROM agent_jobs WHERE status='failed' ORDER BY created_at DESC LIMIT $1",
        limit
    )
    return {"failed_jobs": [dict(r) for r in rows], "count": len(rows)}


@app.get("/jobs/dead-letter", dependencies=[Depends(require_auth)])
async def dead_letter(limit: int = Query(50, le=200)):
    db   = await get_db()
    rows = await db.fetch(
        "SELECT * FROM dead_letter_jobs ORDER BY created_at DESC LIMIT $1", limit
    )
    return {"dead_letter": [dict(r) for r in rows], "count": len(rows)}


@app.post("/jobs/{job_id}/retry", dependencies=[Depends(require_auth)])
async def retry_job(job_id: int):
    db  = await get_db()
    row = await db.fetchrow("SELECT * FROM agent_jobs WHERE id=$1", job_id)
    if not row:
        raise HTTPException(status_code=404, detail="Job not found")
    new_id = await dispatch(row["agent"], row["job_type"], json.loads(row["payload"]))
    return {"new_job_id": new_id, "original_job_id": job_id}


# ─── Webhooks ─────────────────────────────────────────────────────────────────

@app.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    body = await request.json()
    if body.get("type") == "checkout.session.completed":
        session  = body.get("data", {}).get("object", {})
        amount   = (session.get("amount_total") or 0) / 100
        email    = session.get("customer_email", "")
        metadata = session.get("metadata", {})
        if email and amount > 0:
            await record_revenue(
                metadata.get("source", "stripe"), amount,
                description=f"Stripe checkout: {email}"
            )
    return {"received": True}


@app.post("/webhook/resend")
async def resend_webhook(request: Request):
    """
    Handles Resend email events.
    - email.opened  → mark sequence opened
    - email.clicked → mark sequence clicked
    - email.replied → mark lead as replied (if Resend inbound is configured)
    """
    body       = await request.json()
    event_type = body.get("type", "")
    email_id   = body.get("data", {}).get("email_id", "")

    if not email_id:
        return {"ok": True}

    db = await get_db()

    if event_type == "email.opened":
        await db.execute(
            "UPDATE outreach_sequences SET opened_at=NOW(), status='opened' WHERE resend_email_id=$1",
            email_id
        )
    elif event_type == "email.clicked":
        await db.execute(
            "UPDATE outreach_sequences SET clicked_at=NOW() WHERE resend_email_id=$1",
            email_id
        )
    elif event_type == "email.replied":
        from agents.outreach.agent import mark_replied
        await mark_replied(email_id)

    return {"ok": True}


# ─── Startup ──────────────────────────────────────────────────────────────────

# Startup handled by lifespan context manager above
