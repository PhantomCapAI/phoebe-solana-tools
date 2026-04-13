# Phantom Capital — Unified System Architecture

## Services (5 total, all on Zeabur)

```
phantom-economy (FastAPI)  ← Central brain: agents, pipeline, dashboard API
    ↕ Claude calls
phantom-api (FastAPI)      ← API proxy: logs per-agent Claude costs to Postgres
    ↕
Anthropic API              ← Claude Sonnet 4.6

phantom-skills (Express)   ← Skill marketplace: 46 endpoints, x402, Stripe
phantom-pulse (Next.js)    ← Dashboard UI: reads from phantom-economy /stats
phoebe_ops (Flask)         ← Safety ops (standalone, legacy — being merged)
```

## Data Flow

```
1. Scheduler triggers agent jobs every N hours
2. phantom-economy dispatches job → Redis queue
3. Worker picks up job, runs agent logic:
   - lead_gen: scrapes Google Maps → qualifies → saves to DB
   - outreach: generates cold email via Claude → sends via Resend
   - content:  generates article via Claude → publishes to WordPress
   - analytics: sends daily Telegram report + runs optimizer
4. Claude calls route through phantom-api → logged with agent_id + cost
5. phantom-pulse dashboard polls /stats every 30s → shows live metrics
6. phantom-skills marketplace runs independently → Stripe revenue
```

## Environment Variables (phantom-economy)

### Required
- `DATABASE_URL` — Neon Postgres connection string
- `ANTHROPIC_API_KEY` — Anthropic API key (direct fallback)

### Integration (connect the services)
- `PHANTOM_API_URL` — phantom-api URL (e.g. https://phantom-api.zeabur.app)
- `PHANTOM_API_KEY` — phantom-api auth token
- `SKILLS_API_URL` — phantom-skills URL (e.g. https://phantomcapital.live)

### Pipeline
- `REDIS_URL` — Upstash Redis
- `RESEND_KEY` — Resend email API
- `SERPAPI_KEY` — Google Maps scraping
- `FIRECRAWL_API_KEY` — Website analysis
- `TELEGRAM_BOT_TOKEN` — Telegram reports
- `TELEGRAM_CHAT_ID` — Chat ID for reports
- `API_SECRET` — Auth token for /stats and admin endpoints

### Tunable
- `DAILY_SEND_LIMIT` — Max cold emails/day (default: 40)
- `MRR_TARGET_USD` — MRR goal (default: 5000)
- `CLAUDE_MODEL` — Model for all agents (default: claude-sonnet-4-6)

## Environment Variables (phantom-pulse)
- `NEXT_PUBLIC_PHOEBE_INTERNAL_URL` — phantom-economy URL
- `NEXT_PUBLIC_PHOEBE_SECRET_TOKEN` — matches API_SECRET above
- `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` — Clerk auth
- `CLERK_SECRET_KEY` — Clerk auth

## Environment Variables (phantom-api)
- `DATABASE_URL` — Same Neon Postgres (or separate)
- `ANTHROPIC_API_KEY` — Real Anthropic key
- `PHANTOM_API_KEY` — Auth token agents use to call proxy

## Deployment Order

1. **phantom-api** — Deploy first (agents need it for cost tracking)
2. **phantom-economy** — Deploy with PHANTOM_API_URL pointing at phantom-api
3. **phantom-pulse** — Deploy with NEXT_PUBLIC_PHOEBE_INTERNAL_URL pointing at phantom-economy
4. **phantom-skills** — Already deployed at phantomcapital.live

## API Endpoints (phantom-economy)

| Endpoint | Auth | Purpose |
|----------|------|---------|
| GET /health | No | Zeabur health check |
| GET /stats | Bearer | Dashboard stats (phantom-pulse reads this) |
| GET /stats/pipeline | Bearer | Raw pipeline metrics |
| POST /agents/{name}/run | Bearer | Trigger agent job |
| GET /leads | Bearer | List leads |
| POST /leads | Bearer | Submit lead |
| GET /outreach | Bearer | Email sequence status |
| GET /clients | Bearer | List clients |
| POST /clients | Bearer | Onboard client |
| GET /revenue | Bearer | Revenue event log |
| GET /jobs | Bearer | Job queue status |
| POST /webhook/stripe | No | Stripe payment events |
| POST /webhook/resend | No | Email open/click/reply events |
