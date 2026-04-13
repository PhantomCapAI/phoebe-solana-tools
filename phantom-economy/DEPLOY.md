# Phantom Economy — Deployment Guide

## Prerequisites

- Zeabur account (zeabur.com)
- Neon Postgres account (neon.tech) — free tier works for MVP
- Upstash Redis account (upstash.com) — free tier works
- Anthropic API key (console.anthropic.com)
- Resend account (resend.com) — for outreach emails
- Domain verified in Resend (required before sending)

---

## Step 1 — Database Setup (Neon)

1. Create a new Neon project → copy the connection string
2. Run the schema:

```bash
psql "your-neon-connection-string" -f db/schema.sql
```

Verify tables:
```bash
psql "your-neon-connection-string" -c "\dt"
```

Expected: 8 tables — leads, clients, outreach_sequences, revenue_events,
content_pieces, agent_jobs, daily_snapshots, dead_letter_jobs

---

## Step 2 — Redis Setup (Upstash)

1. Create a Redis database in Upstash
2. Copy the `REDIS_URL` (format: `redis://default:password@host:port`)

---

## Step 3 — Environment Variables

Set these in Zeabur → Service → Variables:

### Required (system won't start without these)
```
DATABASE_URL        postgresql://user:pass@host/dbname?sslmode=require
ANTHROPIC_API_KEY   sk-ant-...
```

### Required for outreach to actually send
```
RESEND_KEY          re_...
FROM_EMAIL          yourname@yourdomain.com   # must be verified in Resend
FROM_NAME           Alex                       # sender first name
CALENDAR_LINK       https://cal.com/yourname/15min
```

### Required for lead generation
```
SERPAPI_KEY         ...   # serpapi.com — $50/mo for 5,000 searches
FIRECRAWL_API_KEY   ...   # firecrawl.dev — free tier: 500 pages/mo
```

### Optional but recommended
```
TELEGRAM_BOT_TOKEN  ...   # daily revenue reports
TELEGRAM_CHAT_ID    ...   # your personal or group chat ID
API_SECRET          ...   # change from default, used for /stats /leads etc.
```

### WordPress (for content publishing)
```
WP_API_URL          https://yourblog.com/wp-json/wp/v2
WP_USERNAME         your-wp-username
WP_APP_PASSWORD     xxxx xxxx xxxx xxxx   # WordPress → Users → App Passwords
```

### Tuning (optional, defaults shown)
```
DAILY_SEND_LIMIT    40          # max cold emails per day
MIN_LEAD_PAIN_SCORE 45          # minimum score to qualify a lead (0-100)
MRR_TARGET_USD      5000        # target for progress bar in reports
LEAD_GEN_INTERVAL   14400       # seconds between lead gen runs (4h)
OUTREACH_INTERVAL   3600        # seconds between outreach runs (1h)
CONTENT_INTERVAL    21600       # seconds between content runs (6h)
ANALYTICS_INTERVAL  86400       # seconds between analytics runs (24h)
REDIS_URL           redis://... # defaults to localhost:6379
```

---

## Step 4 — Deploy on Zeabur

### Service 1: API

1. New Project → Deploy from GitHub (or upload zip)
2. Service name: `phantom-api`
3. Start command: `uvicorn api.main:app --host 0.0.0.0 --port 8000`
4. Port: `8000`
5. Health check path: `/health`
6. Add all environment variables from Step 3

### Service 2: Worker

1. Same project → Add Service → Deploy same repo
2. Service name: `phantom-worker`
3. Start command: `python -m workers.worker`
4. No port needed (background process)
5. Same environment variables as API

Both services share the same Postgres and Redis.

---

## Step 5 — Verify Deployment

```bash
# Health check
curl https://your-api-domain.zeabur.app/health

# Should return:
# {"status":"ok","mrr_usd":0.0,"timestamp":"...","config":{...}}
```

If config shows `"resend_configured": false` or other missing keys,
add the corresponding env vars in Zeabur.

---

## Step 6 — Run Seed Script

On your local machine (with DATABASE_URL set):

```bash
DATABASE_URL="..." ANTHROPIC_API_KEY="sk-ant-..." python -m tests.seed
```

This:
- Verifies DB schema
- Inserts 3 test leads
- Generates a sample email via Claude
- Inserts a test client ($2,000 MRR)
- Queues a test outreach job

---

## Step 7 — Trigger First Lead Gen Run

```bash
curl -X POST https://your-api.zeabur.app/agents/lead_gen/run \
  -H "Authorization: Bearer your-api-secret" \
  -H "Content-Type: application/json" \
  -d '{"job_type": "target_run", "payload": {"vertical": "hvac", "city": "Miami FL"}}'
```

---

## MVP Verification Checklist

- [ ] `GET /health` returns `{"status": "ok"}`
- [ ] `GET /health` shows `"resend_configured": true`
- [ ] `GET /health` shows `"serpapi_configured": true`
- [ ] `python -m tests.seed` completes with no ❌ errors
- [ ] `GET /leads` returns the 3 seed leads
- [ ] `GET /stats` shows MRR, lead counts
- [ ] `POST /agents/lead_gen/run` returns a job_id
- [ ] `GET /jobs` shows the queued job
- [ ] Worker logs show the job being picked up and processed
- [ ] Telegram receives a test message (if configured)
- [ ] `GET /revenue` shows the seed revenue events

---

## Docker (local dev)

```bash
cp .env.example .env
# Edit .env with your keys

docker-compose up --build
```

Then run seed:
```bash
docker-compose exec api python -m tests.seed
```

---

## Architecture Overview

```
Zeabur
├── phantom-api (FastAPI)
│   ├── GET  /health         — liveness + config status
│   ├── GET  /stats          — revenue snapshot
│   ├── POST /agents/{a}/run — manual trigger
│   ├── GET  /leads          — lead list + filters
│   ├── POST /clients        — onboard a paying client
│   ├── GET  /revenue        — revenue event log
│   ├── GET  /jobs           — job queue status
│   ├── GET  /jobs/failed    — failed jobs
│   ├── GET  /jobs/dead-letter — permanently failed
│   ├── POST /webhook/stripe  — payment received
│   └── POST /webhook/resend  — email opened/clicked/replied
│
├── phantom-worker (Background)
│   └── Pulls jobs from Redis → runs agents → logs results
│
├── Neon Postgres
│   └── All state: leads, clients, outreach, revenue, jobs
│
└── Upstash Redis
    └── Job queues: q:lead_gen, q:outreach, q:content, q:analytics, q:optimizer
```

## Revenue Loop

```
[Scheduler] every 4h
  → dispatch(lead_gen, scheduled_run)
    → SerpAPI → score leads → save to DB
      → dispatch(outreach, send_sequence)
        → Claude generates personalized email
          → Resend sends email
            → Resend webhook → mark opened/clicked/replied
              → Lead status = replied
                → You close the call manually
                  → POST /clients (onboard)
                    → record_revenue()
                      → GET /stats shows MRR increase
                        → Telegram daily report at 8am UTC
```

## Scaling

Once profitable:
1. Add 2nd worker container — doubles throughput
2. Increase `DAILY_SEND_LIMIT` to 80 → 100 → 150 as domain warms
3. Add `SERPAPI_KEY` more cities via `/agents/lead_gen/run` endpoint
4. Build `agents/closer/agent.py` — auto-responds to email replies, books calls
