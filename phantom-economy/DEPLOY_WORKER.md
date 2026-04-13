# Deploy phantom-worker — Quick Guide

phantom-api is live. Now deploy the worker to process queued jobs.

---

## Deployment Steps

1. **In Zeabur project** → Click **"Add Service"** → **"Git Repository"**
2. Select: **PhantomCapAI/phoeb** (same repo as API)
3. Configure:
   - **Service Name:** `phantom-worker`
   - **Root Directory:** `phantom-economy`
   - **Branch:** `main`
4. **Deploy** (auto-detects Dockerfile)
5. **Set Environment Variables:**
   - Copy ALL env vars from `phantom-api` service
   - Or paste from `.env.zeabur` (same 15 variables)
6. **Override Start Command:**
   - Go to **Settings** → **Command**
   - Set: `python -m workers.worker`
7. **Redeploy**
8. **Check Logs** → Should see:
   ```
   [Worker] Starting Phantom Economy worker...
   [Worker] Connected to Redis
   [Worker] Listening for jobs on queue: phantom_economy:jobs
   ```

---

## Verification

Worker logs should show:
- ✅ Redis connection established
- ✅ Listening for jobs
- ✅ Processing jobs as they arrive (lead_gen, outreach, etc.)

If jobs are queued but not processing:
- Check worker logs for errors
- Verify REDIS_URL matches API exactly
- Restart worker service

---

## Success = Jobs Flow

```
phantom-api (scheduler) → Redis queue → phantom-worker (processor)
```

Once worker is running, agents will execute on schedule and populate the database.
