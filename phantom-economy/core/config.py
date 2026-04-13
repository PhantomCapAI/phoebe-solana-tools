"""
core/config.py
Phantom Economy — Config Validation

All environment variables are read and validated here at startup.
Import this module first in main.py and worker.py.
Missing required vars print a clear error and exit — no cryptic KeyErrors.
"""

import os
import sys
import logging

log = logging.getLogger("config")


def _require(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if not val:
        print(f"[FATAL] Required environment variable not set: {key}", file=sys.stderr)
        sys.exit(1)
    return val


def _optional(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


# ─── Required ────────────────────────────────────────────────────────────────

DATABASE_URL      = _require("DATABASE_URL")
ANTHROPIC_API_KEY = _require("ANTHROPIC_API_KEY")

# ─── Required for outreach to actually send ───────────────────────────────────

RESEND_KEY    = _optional("RESEND_KEY")
FROM_EMAIL    = _optional("FROM_EMAIL", "outreach@yourdomain.com")
FROM_NAME     = _optional("FROM_NAME", "Alex")
CALENDAR_LINK = _optional("CALENDAR_LINK", "https://cal.com/yourname/15min")

# ─── Optional — system degrades gracefully without these ─────────────────────

REDIS_URL          = _optional("REDIS_URL", "redis://localhost:6379")
FIRECRAWL_API_KEY  = _optional("FIRECRAWL_API_KEY")
SERPAPI_KEY        = _optional("SERPAPI_KEY")
TELEGRAM_BOT_TOKEN = _optional("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID   = _optional("TELEGRAM_CHAT_ID")
WP_API_URL         = _optional("WP_API_URL", "https://yourblog.com/wp-json/wp/v2")
WP_USERNAME        = _optional("WP_USERNAME")
WP_APP_PASSWORD    = _optional("WP_APP_PASSWORD")
API_SECRET         = _optional("API_SECRET", "change_me_in_production")

# ─── External integrations ────────────────────────────────────────────────────

GUMROAD_ACCESS_TOKEN = _optional("GUMROAD_ACCESS_TOKEN")
PHANTOM_API_URL      = _optional("PHANTOM_API_URL")  # e.g. https://phantom-api.zeabur.app
PHANTOM_API_KEY      = _optional("PHANTOM_API_KEY")   # auth key for phantom-api proxy
SKILLS_API_URL       = _optional("SKILLS_API_URL")    # e.g. https://phantomcapital.live

# ─── Tunable ─────────────────────────────────────────────────────────────────

DAILY_SEND_LIMIT     = int(_optional("DAILY_SEND_LIMIT", "40"))
MIN_LEAD_PAIN_SCORE  = int(_optional("MIN_LEAD_PAIN_SCORE", "45"))
MRR_TARGET_USD       = float(_optional("MRR_TARGET_USD", "5000"))

LEAD_GEN_INTERVAL_S  = int(_optional("LEAD_GEN_INTERVAL",  str(4 * 3600)))
CONTENT_INTERVAL_S   = int(_optional("CONTENT_INTERVAL",   str(6 * 3600)))
OUTREACH_INTERVAL_S  = int(_optional("OUTREACH_INTERVAL",  str(3600)))
ANALYTICS_INTERVAL_S = int(_optional("ANALYTICS_INTERVAL", str(24 * 3600)))

# Claude model — centralized so one change updates everywhere
CLAUDE_MODEL = _optional("CLAUDE_MODEL", "claude-sonnet-4-6")

# ─── Warnings for optional-but-important vars ────────────────────────────────

def warn_missing():
    warnings = []
    if not RESEND_KEY:
        warnings.append("RESEND_KEY not set — outreach emails will be skipped (dry run mode)")
    if not SERPAPI_KEY:
        warnings.append("SERPAPI_KEY not set — lead scraping disabled, manual leads only")
    if not FIRECRAWL_API_KEY:
        warnings.append("FIRECRAWL_API_KEY not set — website analysis disabled")
    if not TELEGRAM_BOT_TOKEN:
        warnings.append("TELEGRAM_BOT_TOKEN not set — daily reports will log only, not send")
    if API_SECRET == "change_me_in_production":
        warnings.append("API_SECRET is default — change before exposing publicly")
    for w in warnings:
        log.warning("CONFIG: %s", w)
    return warnings


def summary() -> dict:
    return {
        "database_url":         DATABASE_URL[:30] + "...",
        "redis_url":            REDIS_URL,
        "resend_configured":    bool(RESEND_KEY),
        "serpapi_configured":   bool(SERPAPI_KEY),
        "firecrawl_configured": bool(FIRECRAWL_API_KEY),
        "telegram_configured":  bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID),
        "wordpress_configured": bool(WP_USERNAME and WP_APP_PASSWORD),
        "daily_send_limit":     DAILY_SEND_LIMIT,
        "mrr_target":           MRR_TARGET_USD,
        "claude_model":         CLAUDE_MODEL,
    }
