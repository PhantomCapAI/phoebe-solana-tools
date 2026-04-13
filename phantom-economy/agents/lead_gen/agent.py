"""
agents/lead_gen/agent.py
Lead Generation Agent

Fixes vs v1:
  - Removed circular `from core.orchestrator import get_redis` inside run()
  - get_redis() used directly from orchestrator (already imported at top)
  - Added httpx retry wrapper for SerpAPI / Firecrawl calls
  - _score_lead is now sync (no need for async)
  - SERPAPI_KEY / FIRECRAWL_API_KEY read from core.config
  - Graceful degradation when APIs not configured
"""

import json
import logging
import asyncio
import re

import httpx

from core.orchestrator import get_db, get_redis, claude_json, dispatch
from core import config

log = logging.getLogger("lead_gen")

VERTICALS = {
    "hvac": {
        "queries":     ["HVAC contractor", "air conditioning repair"],
        "pain_points": "missing 30-40% of inbound calls after hours, no automated follow-up",
    },
    "dental": {
        "queries":     ["dental office", "dentist"],
        "pain_points": "staff answering phones instead of assisting patients, appointment no-shows",
    },
    "real_estate": {
        "queries":     ["real estate agent", "realtor"],
        "pain_points": "leads going cold while sleeping, no 24/7 property inquiry response",
    },
    "legal": {
        "queries":     ["personal injury attorney", "immigration lawyer"],
        "pain_points": "potential clients calling and hanging up, slow intake process",
    },
    "plumbing": {
        "queries":     ["plumber", "emergency plumber"],
        "pain_points": "emergency calls going to voicemail, losing jobs to faster competitors",
    },
}

TARGET_CITIES = [
    "Miami FL", "Houston TX", "Phoenix AZ", "Dallas TX", "Atlanta GA",
    "Orlando FL", "Tampa FL", "Las Vegas NV", "Denver CO", "Charlotte NC",
]


_http_client: httpx.AsyncClient | None = None


async def _get_http_client() -> httpx.AsyncClient:
    """Reuse a single httpx client across all requests (connection pooling)."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=20)
    return _http_client


async def _http_get(url: str, **kwargs) -> httpx.Response | None:
    """GET with 2 retries on connection errors."""
    client = await _get_http_client()
    for attempt in range(3):
        try:
            return await client.get(url, **kwargs)
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == 2:
                log.warning("HTTP GET failed after 3 attempts: %s — %s", url[:60], e)
                return None
            await asyncio.sleep(min(2 ** attempt, 10))
    return None


async def _http_post(url: str, **kwargs) -> httpx.Response | None:
    """POST with 2 retries on connection errors."""
    client = await _get_http_client()
    for attempt in range(3):
        try:
            return await client.post(url, **kwargs)
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == 2:
                log.warning("HTTP POST failed after 3 attempts: %s — %s", url[:60], e)
                return None
            await asyncio.sleep(min(2 ** attempt, 10))
    return None


async def _scrape_google_maps(query: str, city: str) -> list[dict]:
    if not config.SERPAPI_KEY:
        return []

    resp = await _http_get("https://serpapi.com/search", params={
        "engine":  "google_maps",
        "q":       f"{query} {city}",
        "api_key": config.SERPAPI_KEY,
        "num":     20,
    })
    if not resp or not resp.is_success:
        log.warning("SerpAPI error for '%s %s': %s",
                    query, city, resp.status_code if resp else "no response")
        return []

    results = resp.json().get("local_results", [])
    return [
        {
            "business_name": r.get("title", ""),
            "phone":         r.get("phone", ""),
            "website":       r.get("website", ""),
            "address":       r.get("address", ""),
            "review_count":  r.get("reviews", 0) or 0,
        }
        for r in results
        if r.get("title")
    ]


async def _analyze_website(url: str) -> dict:
    """Detect chatbot, booking system, contact form via Firecrawl."""
    default = {"has_chatbot": False, "has_booking": False, "has_contact_form": False}
    if not config.FIRECRAWL_API_KEY or not url:
        return default

    resp = await _http_post(
        "https://api.firecrawl.dev/v0/scrape",
        headers={"Authorization": f"Bearer {config.FIRECRAWL_API_KEY}"},
        json={"url": url, "pageOptions": {"onlyMainContent": False}},
    )
    if not resp or not resp.is_success:
        return default

    content = resp.json().get("data", {}).get("content", "").lower()
    return {
        "has_chatbot": any(w in content for w in [
            "chat with us", "live chat", "intercom", "drift", "tidio",
            "chatbot", "tawk.to", "crisp", "zendesk chat",
        ]),
        "has_booking": any(w in content for w in [
            "book online", "schedule online", "book appointment",
            "calendly", "acuity", "booksy", "vagaro", "housecall pro",
        ]),
        "has_contact_form": "contact" in content or "get a quote" in content,
    }


def _score_lead(business: dict, website_data: dict, vertical: str) -> int:
    score = 0
    if not website_data.get("has_chatbot"):   score += 30
    if not website_data.get("has_booking"):   score += 20
    reviews = business.get("review_count", 0)
    if reviews < 20:    score += 15
    elif reviews < 50:  score += 10
    elif reviews < 100: score += 5
    if business.get("website"): score += 15
    if business.get("phone"):   score += 10
    if vertical in ("legal", "real_estate"): score += 10
    return min(score, 100)


async def _extract_email(business_name: str, website: str) -> str | None:
    if not config.FIRECRAWL_API_KEY or not website:
        return None

    # Try /contact first, then root
    for path in ["/contact", ""]:
        url = website.rstrip("/") + path
        resp = await _http_post(
            "https://api.firecrawl.dev/v0/scrape",
            headers={"Authorization": f"Bearer {config.FIRECRAWL_API_KEY}"},
            json={"url": url, "pageOptions": {"onlyMainContent": True}},
        )
        if not resp or not resp.is_success:
            continue

        content = resp.json().get("data", {}).get("content", "")

        # Fast regex check before calling Claude
        email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Z|a-z]{2,}\b'
        )
        matches = email_pattern.findall(content)
        # Filter out obvious non-contact emails
        filtered = [
            m for m in matches
            if not any(x in m.lower() for x in ["noreply", "no-reply", "donotreply", "example"])
        ]
        if filtered:
            return filtered[0]

        # Fall back to Claude for complex pages
        if len(content) > 100:
            try:
                result = await claude_json(
                    system="Extract a contact email from this text. Return JSON: {\"email\": \"addr\"} or {\"email\": null}. ONLY JSON.",
                    user=f"Business: {business_name}\n\n{content[:1500]}",
                    max_tokens=80,
                    agent_id="lead_gen",
                )
                email = result.get("email")
                if email:
                    return email
            except Exception:
                pass

    return None


async def qualify_leads(vertical: str, city: str, limit: int = 20) -> list[dict]:
    config_v = VERTICALS.get(vertical, {})
    queries  = config_v.get("queries", [vertical])
    qualified: list[dict] = []

    for query in queries[:2]:
        raw = await _scrape_google_maps(query, city)

        for biz in raw[:limit]:
            if not biz.get("business_name"):
                continue

            website_data = await _analyze_website(biz.get("website", ""))
            score        = _score_lead(biz, website_data, vertical)

            if score < config.MIN_LEAD_PAIN_SCORE:
                continue

            email = await _extract_email(biz["business_name"], biz.get("website", ""))

            addr_parts  = biz.get("address", "").split(",")
            state_raw   = addr_parts[-1].strip() if addr_parts else ""
            state       = state_raw[:2] if state_raw else ""
            city_parsed = addr_parts[-2].strip() if len(addr_parts) > 2 else city.split()[0]

            qualified.append({
                "business_name": biz["business_name"],
                "email":         email,
                "phone":         biz.get("phone") or None,
                "website":       biz.get("website") or None,
                "vertical":      vertical,
                "city":          city_parsed,
                "state":         state,
                "review_count":  biz.get("review_count", 0),
                "has_booking":   website_data.get("has_booking", False),
                "has_chatbot":   website_data.get("has_chatbot", False),
                "pain_score":    score,
                "source":        "google_maps",
                "status":        "qualified",
            })

    log.info("Qualified %d leads for %s in %s", len(qualified), vertical, city)
    return qualified


async def save_leads(leads: list[dict]) -> int:
    if not leads:
        return 0

    db       = await get_db()
    inserted = 0

    for lead in leads:
        try:
            # Atomic upsert — no race condition between concurrent workers
            result = await db.execute(
                """INSERT INTO leads
                   (business_name, email, phone, website, vertical, city, state,
                    review_count, has_booking, has_chatbot, pain_score, source, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
                   ON CONFLICT (business_name, city) DO NOTHING""",
                lead["business_name"], lead.get("email"), lead.get("phone"),
                lead.get("website"), lead["vertical"], lead.get("city"),
                lead.get("state"), lead.get("review_count", 0),
                lead.get("has_booking", False), lead.get("has_chatbot", False),
                lead.get("pain_score", 0), lead.get("source", "unknown"),
                lead.get("status", "qualified"),
            )
            # asyncpg returns "INSERT 0 1" or "INSERT 0 0" for ON CONFLICT DO NOTHING
            if result and result.endswith("1"):
                inserted += 1
        except Exception as e:
            log.warning("Lead insert error for %s: %s", lead.get("business_name"), e)

    log.info("Saved %d/%d leads to DB", inserted, len(leads))
    return inserted


async def run(job: dict) -> dict:
    payload   = job.get("payload", {})
    job_type  = job.get("job_type", "scheduled_run")
    total_saved = 0

    if job_type == "target_run":
        vertical    = payload.get("vertical", "hvac")
        city        = payload.get("city", "Miami FL")
        leads       = await qualify_leads(vertical, city)
        total_saved = await save_leads(leads)
        if total_saved > 0:
            await dispatch("outreach", "send_sequence", {
                "trigger":  "new_leads",
                "vertical": vertical,
            })

    else:  # scheduled_run — round-robin
        r       = await get_redis()
        counter = int(await r.incr("lead_gen:cycle_counter") or 0)

        v_list   = list(VERTICALS.keys())
        vertical = v_list[counter % len(v_list)]
        city     = TARGET_CITIES[counter % len(TARGET_CITIES)]

        log.info("Scheduled run: %s in %s", vertical, city)
        leads       = await qualify_leads(vertical, city, limit=25)
        total_saved = await save_leads(leads)

        if total_saved > 0:
            await dispatch("outreach", "send_sequence", {
                "trigger":  "scheduled_new_leads",
                "vertical": vertical,
            })

    return {"leads_saved": total_saved}
