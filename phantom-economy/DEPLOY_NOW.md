# DEPLOY NOW — Step-by-Step Checklist

All prerequisites complete. Ready to deploy to Zeabur.

---

## ✅ VERIFIED WORKING
- Database: Neon Postgres (8 tables created)
- Redis: Upstash (read/write/queue verified)
- Anthropic API key: Confirmed
- Code: Committed to main branch (fc79f95)

---

## 🚀 DEPLOYMENT STEPS

### Step 1: Deploy phantom-api

1. Go to https://zeabur.com/dashboard
2. Click **"New Project"** → Name: `phantom-economy`
3. Click **"Add Service"** → **"Git Repository"**
4. Select: **PhantomCapAI/phoeb**
5. Configure:
   - **Service Name:** `phantom-api`
   - **Root Directory:** `phantom-economy`
   - **Branch:** `main`
6. Click **"Deploy"**
7. Wait for "Detecting Dockerfile..." → auto-configures
8. Go to **"Variables"** tab
9. Paste these environment variables:

```
DATABASE_URL=<your-neon-postgres-connection-string>
REDIS_URL=<your-upstash-redis-url>
ANTHROPIC_API_KEY=<your-anthropic-api-key>
RESEND_KEY=<your-resend-key>
FROM_EMAIL=phoebe@phantomcapital.io
FROM_NAME=Phoebe
CALENDAR_LINK=https://cal.com/phantomcapital/15min
SERPAPI_KEY=<your-serpapi-key>
FIRECRAWL_API_KEY=<your-firecrawl-key>
TELEGRAM_BOT_TOKEN=<your-telegram-bot-token>
TELEGRAM_CHAT_ID=<your-telegram-chat-id>
API_SECRET=<generate-a-strong-random-secret>
DAILY_SEND_LIMIT=40
MRR_TARGET_USD=5000
```

10. Click **"Redeploy"**
11. Wait for deployment to complete
12. Go to **"Networking"** → Click **"Generate Domain"** → Copy URL (e.g., `phantom-api-xxx.zeabur.app`)

---

### Step 2: Verify Health Check

**Test the API:**
```bash
curl https://YOUR-DOMAIN.zeabur.app/health
```

**Expected response:**
```json
{
  "status": "ok",
  "timestamp": "2026-03-06T...",
  "database": "connected",
  "redis": "connected"
}
```

✅ If you see this → API is live and working
❌ If you get an error → check logs in Zeabur dashboard

---

### Step 3: Deploy phantom-worker

1. In same project → **"Add Service"** → **"Git Repository"**
2. Select: **PhantomCapAI/phoeb** (same repo)
3. Configure:
   - **Service Name:** `phantom-worker`
   - **Root Directory:** `phantom-economy`
   - **Branch:** `main`
4. Click **"Deploy"**
5. Go to **"Variables"** tab → Paste SAME env vars as phantom-api
6. Go to **"Service"** tab → Override command:
   - Click **"Command"** → Set to: `python -m workers.worker`
7. Click **"Redeploy"**
8. Check logs → Should see: `Worker started, listening for jobs...`

---

## ✅ SUCCESS CRITERIA

- [ ] phantom-api deployed and responding at /health
- [ ] phantom-worker deployed and logs show "Worker started"
- [ ] Database connection confirmed in health check
- [ ] Redis connection confirmed in health check

---

## 🎯 NEXT: Paste the health check response

Once deployed, run:
```bash
curl https://YOUR-DOMAIN.zeabur.app/health
```

Paste the response here and I'll verify everything is working correctly.
