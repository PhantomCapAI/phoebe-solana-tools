"""
tests/seed.py
Phantom Economy — MVP Seed & Verification Script

Inserts test data and runs the core loop end-to-end
without requiring live API keys (RESEND_KEY, SERPAPI_KEY, etc.).

Usage:
  DATABASE_URL=postgresql://... ANTHROPIC_API_KEY=sk-... python -m tests.seed

What it does:
  1. Verifies DB connection and schema
  2. Inserts 3 seed leads
  3. Manually triggers the outreach agent (dry-run if RESEND_KEY not set)
  4. Manually inserts a revenue event
  5. Generates a revenue snapshot and prints it
  6. Inserts a test client
  7. Prints final status summary
"""

import sys
import os
import asyncio
import json
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import config  # validates env vars
from core.orchestrator import get_db, init_connections, get_revenue_snapshot, record_revenue

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("seed")


SEED_LEADS = [
    {
        "business_name": "Miami Pro HVAC",
        "email":         "test+hvac@example.com",
        "phone":         "305-555-0101",
        "website":       "https://miamoprohvac.example.com",
        "vertical":      "hvac",
        "city":          "Miami",
        "state":         "FL",
        "review_count":  12,
        "has_booking":   False,
        "has_chatbot":   False,
        "pain_score":    85,
        "source":        "seed",
        "status":        "qualified",
    },
    {
        "business_name": "Sunshine Dental",
        "email":         "test+dental@example.com",
        "phone":         "305-555-0202",
        "website":       "https://sunshinedental.example.com",
        "vertical":      "dental",
        "city":          "Miami",
        "state":         "FL",
        "review_count":  34,
        "has_booking":   False,
        "has_chatbot":   False,
        "pain_score":    75,
        "source":        "seed",
        "status":        "qualified",
    },
    {
        "business_name": "Garcia Law Group",
        "email":         "test+legal@example.com",
        "phone":         "305-555-0303",
        "website":       "https://garcialawgroup.example.com",
        "vertical":      "legal",
        "city":          "Miami",
        "state":         "FL",
        "review_count":  8,
        "has_booking":   False,
        "has_chatbot":   False,
        "pain_score":    90,
        "source":        "seed",
        "status":        "qualified",
    },
]


async def run_seed():
    log.info("=== Phantom Economy MVP Seed ===")

    # 1. Connect
    log.info("1. Connecting to database...")
    await init_connections()
    db = await get_db()
    log.info("   ✅ Connected")

    # 2. Schema check
    log.info("2. Checking schema...")
    tables = await db.fetch(
        "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
    )
    table_names = [r["tablename"] for r in tables]
    required = ["leads", "outreach_sequences", "clients", "revenue_events",
                "agent_jobs", "daily_snapshots", "dead_letter_jobs"]
    missing = [t for t in required if t not in table_names]
    if missing:
        log.error("   ❌ Missing tables: %s", missing)
        log.error("   Run: psql $DATABASE_URL -f db/schema.sql")
        return
    log.info("   ✅ Schema OK (%d tables found)", len(table_names))

    # 3. Seed leads
    log.info("3. Seeding leads...")
    inserted = 0
    lead_ids = []
    for lead in SEED_LEADS:
        existing = await db.fetchval(
            "SELECT id FROM leads WHERE business_name=$1", lead["business_name"]
        )
        if existing:
            log.info("   Skipped (exists): %s [id=%d]", lead["business_name"], existing)
            lead_ids.append(existing)
            continue

        lead_id = await db.fetchval(
            """INSERT INTO leads
               (business_name, email, phone, website, vertical, city, state,
                review_count, has_booking, has_chatbot, pain_score, source, status)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
               RETURNING id""",
            lead["business_name"], lead["email"], lead["phone"],
            lead["website"], lead["vertical"], lead["city"], lead["state"],
            lead["review_count"], lead["has_booking"], lead["has_chatbot"],
            lead["pain_score"], lead["source"], lead["status"],
        )
        lead_ids.append(lead_id)
        inserted += 1
        log.info("   ✅ Inserted: %s [id=%d, score=%d]",
                 lead["business_name"], lead_id, lead["pain_score"])
    log.info("   Leads inserted: %d (skipped: %d)", inserted, len(SEED_LEADS) - inserted)

    # 4. Generate one email (dry-run)
    log.info("4. Testing email generation (Claude)...")
    try:
        from agents.outreach.agent import _generate_cold_email
        lead_row = dict(await db.fetchrow("SELECT * FROM leads WHERE id=$1", lead_ids[0]))
        subject, body = await _generate_cold_email(lead_row)
        log.info("   ✅ Email generated")
        log.info("   Subject: %s", subject)
        log.info("   Body preview: %s...", body[:120].replace("\n", " "))
    except Exception as e:
        log.error("   ❌ Email generation failed: %s", e)

    # 5. Insert test revenue event
    log.info("5. Inserting test revenue event...")
    await record_revenue("seed_test", 0.01, description="Seed verification event")
    log.info("   ✅ Revenue event recorded")

    # 6. Insert test client
    log.info("6. Inserting test client...")
    existing_client = await db.fetchval(
        "SELECT id FROM clients WHERE email='test+client@example.com'"
    )
    if not existing_client:
        client_id = await db.fetchval(
            """INSERT INTO clients
               (business_name, contact_name, email, vertical, plan, mrr_usd, setup_fee_usd)
               VALUES ('Test Client HVAC', 'John Test', 'test+client@example.com',
                       'hvac', 'professional', 2000, 1500)
               RETURNING id"""
        )
        await record_revenue("retainer", 2000, client_id=client_id,
                              description="Test client month 1")
        await record_revenue("setup_fee", 1500, client_id=client_id,
                              description="Test client setup fee")
        log.info("   ✅ Test client created [id=%d] — $2,000 MRR", client_id)
    else:
        log.info("   Skipped (exists): test client [id=%d]", existing_client)

    # 7. Revenue snapshot
    log.info("7. Generating revenue snapshot...")
    snap = await get_revenue_snapshot()
    log.info("   ✅ Snapshot:")
    log.info("      MRR:          $%.2f / $%.2f (%.1f%%)",
             snap["mrr"], snap["mrr_target"], snap["mrr_progress_pct"])
    log.info("      Clients:      %d active", snap["client_count"])
    log.info("      Leads:        %d total, %d qualified, %d contacted",
             snap["leads"]["total"], snap["leads"]["qualified"], snap["leads"]["contacted"])
    log.info("      Outreach 7d:  %d sent, %d replied (%.1f%%)",
             snap["outreach_7d"]["sent"], snap["outreach_7d"]["replied"],
             snap["outreach_7d"]["reply_rate"])
    log.info("      Content:      %d published", snap["content_published"])

    # 8. Dispatch test job
    log.info("8. Dispatching test outreach job to Redis queue...")
    try:
        from core.orchestrator import dispatch
        job_id = await dispatch("outreach", "send_cold_only", {"vertical": "hvac", "seed_test": True})
        log.info("   ✅ Job queued [id=%d] — worker will process when running", job_id)
    except Exception as e:
        log.error("   ❌ Dispatch failed: %s", e)

    log.info("")
    log.info("=== SEED COMPLETE ===")
    log.info("System is ready. Start services with:")
    log.info("  API:    uvicorn api.main:app --host 0.0.0.0 --port 8000")
    log.info("  Worker: python -m workers.worker")
    log.info("  Docs:   http://localhost:8000/docs")
    log.info("  Health: http://localhost:8000/health")


if __name__ == "__main__":
    asyncio.run(run_seed())
