# Zeabur Deployment — Phantom Economy

## Deploy phantom-api (FastAPI service)

1. **Go to Zeabur:** https://zeabur.com/dashboard
2. **Create new project:** "phantom-economy"
3. **Add service → Git:**
   - Connect GitHub: `PhantomCapAI/phoeb`
   - Root directory: `phantom-economy`
   - Service name: `phantom-api`
4. **Set environment variables:**
   - Copy all from `.env.zeabur`
   - Replace `ANTHROPIC_API_KEY` with your real key
5. **Configure build:**
   - Build command: (leave empty, Dockerfile auto-detected)
   - Start command: `uvicorn api.main:app --host 0.0.0.0 --port 8000`
   - Port: `8000`
6. **Deploy** → wait for build to complete

---

## Deploy phantom-worker (Background job processor)

1. **In same project → Add service → Git:**
   - Same repo: `PhantomCapAI/phoeb`
   - Root directory: `phantom-economy`
   - Service name: `phantom-worker`
2. **Set environment variables:**
   - Copy all from `.env.zeabur` (same as API)
3. **Configure build:**
   - Build command: (leave empty, Dockerfile auto-detected)
   - Start command: `python -m workers.worker`
   - Port: (leave empty, worker has no HTTP port)
4. **Deploy** → wait for build to complete

---

## Verify Health Check

Once `phantom-api` is deployed:

1. **Get the deployment URL** (e.g., `phantom-api.zeabur.app`)
2. **Test health endpoint:**
   ```bash
   curl https://phantom-api.zeabur.app/health
   ```
3. **Expected response:**
   ```json
   {
     "status": "ok",
     "timestamp": "2026-03-06T14:15:00.000Z",
     "database": "connected",
     "redis": "connected"
   }
   ```

---

## Troubleshooting

**Build fails:**
- Check logs in Zeabur dashboard
- Verify root directory is `phantom-economy`
- Ensure Dockerfile exists in root

**Health check fails:**
- Check DATABASE_URL is set correctly
- Check REDIS_URL uses `rediss://` (double s)
- Check ANTHROPIC_API_KEY is valid

**Worker not processing jobs:**
- Check worker logs in Zeabur dashboard
- Verify Redis connection in logs
- Try restarting worker service

---

## Next Steps After Deployment

1. ✅ Verify `/health` returns 200
2. ✅ Check worker logs show "Worker started"
3. ✅ Run seed test: `python -m tests.seed` (from local)
4. ⏸️  Wait for Resend domain verification before enabling outreach
5. ⏸️  Add SERPAPI and Firecrawl keys when ready to run lead gen
