# Phoebe Ops API - Deployment Guide

## Overview
RESTful API for Phoebe Revenue OS dashboard stats.

## Endpoints

### `GET /health`
Health check (no auth required)

**Response:**
```json
{
  "status": "healthy",
  "service": "phoebe_ops",
  "timestamp": "2026-03-06T02:00:00.000Z"
}
```

### `GET /stats`
Revenue dashboard statistics (requires bearer token)

**Headers:**
```
Authorization: Bearer <PH_SECRET_TOKEN>
```

**Response:**
```json
{
  "total_revenue": 206.99,
  "daily_growth": 0.0,
  "top_performer": {
    "engine": "Daily Wisdom Hub",
    "revenue": 206.99,
    "source": "Gumroad"
  },
  "trend": [...],
  "engines": [...],
  "tasks": {...},
  "telegram_sync": {...},
  "generated_at": "2026-03-06T02:00:00.000Z"
}
```

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export PH_SECRET_TOKEN="your-secret-token-here"
export PORT=8080

# Run server
python3 phoebe_ops.py serve

# Test endpoints
curl http://localhost:8080/health
curl -H "Authorization: Bearer your-secret-token-here" http://localhost:8080/stats
```

## Zeabur Deployment

### Method 1: CLI

```bash
cd /home/node/.openclaw/workspace

# Install Zeabur CLI (if not installed)
npm install -g @zeabur/cli

# Login
zeabur auth login

# Deploy
zeabur deploy
```

### Method 2: GitHub Integration

1. Push this directory to a GitHub repository
2. Connect Zeabur to your GitHub account
3. Import the repository in Zeabur dashboard
4. Set environment variable: `PH_SECRET_TOKEN`
5. Zeabur will auto-detect Python + requirements.txt + Procfile

### Environment Variables

Set in Zeabur dashboard:

- `PH_SECRET_TOKEN` (required) - Bearer token for /stats endpoint
- `PORT` (auto-set by Zeabur) - Server port

## Files

- `phoebe_ops.py` - Main service with ops functions + Flask API
- `requirements.txt` - Python dependencies
- `Procfile` - Zeabur/Heroku deployment config
- `audit_log.jsonl` - Structured audit logs (auto-created)

## Security

- `/stats` endpoint requires bearer token authentication
- Token must be passed as: `Authorization: Bearer <token>`
- All API requests are logged to `audit_log.jsonl`

## Next Steps

1. ✅ `/stats` endpoint added with bearer token auth
2. ✅ Mock data structure in place
3. 🔲 Connect to actual revenue data sources
4. 🔲 Connect to Telegram sync status
5. 🔲 Deploy to Zeabur
