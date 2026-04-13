"""
agents/content/agent.py
Affiliate Content Agent

Generates SEO-optimized articles targeting high-intent keywords
for AI/SaaS tools with affiliate programs. Content published to
DailyWisdomHub.com (WordPress) via REST API.

Revenue model: Affiliate commissions from:
  - Make.com (20% recurring)
  - Zapier ($0.50-2/signup)
  - GoHighLevel ($40/mo recurring per referral)
  - Jasper AI (30% recurring)
  - HubSpot ($500-$1000 per customer)

Target: 50 published articles → 5,000 organic visits/mo → 100 clicks → 5 conversions
= ~$200-400/mo passive. Compounds monthly as content ages.
"""

import os
import json
import logging
import re
import httpx
from datetime import datetime, timezone

from core.orchestrator import get_db, claude_complete, record_revenue

log = logging.getLogger("content")

WP_API_URL      = os.environ.get("WP_API_URL", "https://dailywisdomhub.com/wp-json/wp/v2")
WP_USERNAME     = os.environ.get("WP_USERNAME", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")  # WordPress Application Password

# Affiliate programs with tracked links
AFFILIATE_PROGRAMS = {
    "make": {
        "name":        "Make.com",
        "url":         "https://www.make.com/en/register?pc=phantomcapital",
        "commission":  "20% recurring",
        "category":    "automation",
    },
    "gohighlevel": {
        "name":        "GoHighLevel",
        "url":         "https://www.gohighlevel.com/?fp_ref=phantom",
        "commission":  "$40/mo recurring",
        "category":    "crm",
    },
    "jasper": {
        "name":        "Jasper AI",
        "url":         "https://www.jasper.ai/?fpr=phantom",
        "commission":  "30% recurring",
        "category":    "ai_writing",
    },
    "zapier": {
        "name":        "Zapier",
        "url":         "https://zapier.com/?utm_source=phantom",
        "commission":  "$0.50 per signup",
        "category":    "automation",
    },
}

# Content calendar — high-intent keyword clusters
CONTENT_TOPICS = [
    {
        "keyword":    "best AI tools for small business 2025",
        "intent":     "commercial",
        "affiliates": ["make", "jasper", "zapier"],
        "vertical":   "general",
        "word_count": 2000,
    },
    {
        "keyword":    "GoHighLevel vs HubSpot for local business",
        "intent":     "commercial",
        "affiliates": ["gohighlevel"],
        "vertical":   "general",
        "word_count": 2500,
    },
    {
        "keyword":    "how to automate HVAC business scheduling",
        "intent":     "informational",
        "affiliates": ["make", "zapier"],
        "vertical":   "hvac",
        "word_count": 1800,
    },
    {
        "keyword":    "AI chatbot for dental office cost",
        "intent":     "commercial",
        "affiliates": ["gohighlevel"],
        "vertical":   "dental",
        "word_count": 1500,
    },
    {
        "keyword":    "Make.com automation examples for agencies",
        "intent":     "informational",
        "affiliates": ["make"],
        "vertical":   "general",
        "word_count": 2000,
    },
    {
        "keyword":    "how to use AI to generate leads for local business",
        "intent":     "informational",
        "affiliates": ["jasper", "make"],
        "vertical":   "general",
        "word_count": 1800,
    },
    {
        "keyword":    "best CRM for real estate agents 2025",
        "intent":     "commercial",
        "affiliates": ["gohighlevel"],
        "vertical":   "real_estate",
        "word_count": 2000,
    },
    {
        "keyword":    "Zapier alternatives free automation tools",
        "intent":     "commercial",
        "affiliates": ["make", "zapier"],
        "vertical":   "general",
        "word_count": 1800,
    },
]


async def _generate_article(topic: dict) -> dict:
    """
    Generate a full SEO article using Claude.
    Returns { title, slug, body, meta_description, affiliate_links }
    """
    affiliate_context = "\n".join([
        f"- {AFFILIATE_PROGRAMS[aff]['name']}: {AFFILIATE_PROGRAMS[aff]['url']} ({AFFILIATE_PROGRAMS[aff]['commission']})"
        for aff in topic.get("affiliates", [])
        if aff in AFFILIATE_PROGRAMS
    ])

    prompt = f"""Write a comprehensive, SEO-optimized article.

Target keyword: {topic['keyword']}
Search intent: {topic['intent']}
Target word count: {topic['word_count']} words
Industry focus: {topic.get('vertical', 'general')}

Affiliate products to mention naturally (do NOT force them — only where genuinely relevant):
{affiliate_context}

Requirements:
1. H1 title optimized for the keyword
2. Introduction that hooks immediately with a relatable problem
3. 4-6 H2 sections with substantive content
4. Include affiliate links only where they provide genuine value to the reader
5. Practical, actionable advice throughout
6. Natural conclusion with clear next steps
7. Meta description (155 chars max)

Format your response as JSON:
{{
  "title": "...",
  "slug": "url-friendly-slug",
  "meta_description": "...",
  "body": "full article HTML content with proper h2/h3/p/ul tags",
  "affiliate_links": [
    {{"anchor": "link text", "url": "affiliate url", "program": "program name"}}
  ]
}}

Return ONLY valid JSON. No markdown code blocks."""

    raw = await claude_complete(
        system="You are an expert SEO content writer specializing in AI tools and business automation. Write authoritative, helpful content. Return only valid JSON.",
        user=prompt,
        max_tokens=4000,
        agent_id="content",
    )

    # Clean and parse — strip markdown code fences
    raw = raw.strip()
    if raw.startswith("```"):
        raw = "\n".join(raw.split("\n")[1:])
        if "```" in raw:
            raw = raw[:raw.rfind("```")]
    raw = raw.strip()

    # Try direct parse first
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Try to find a JSON object inside the response
    json_match = re.search(r'\{[\s\S]*"title"[\s\S]*"body"[\s\S]*\}', raw)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    # Final fallback: use raw text as article body
    log.warning("Claude returned non-JSON for topic '%s' — using raw text", topic["keyword"])
    return {
        "title":            topic["keyword"].title(),
        "slug":             re.sub(r"[^a-z0-9-]", "", topic["keyword"].lower().replace(" ", "-")),
        "meta_description": f"Complete guide to {topic['keyword']}. Expert tips and recommendations.",
        "body":             raw,
        "affiliate_links":  [],
    }


async def _publish_to_wordpress(article: dict) -> str | None:
    """Publish article to WordPress via REST API. Returns published URL."""
    if not WP_USERNAME or not WP_APP_PASSWORD:
        log.warning("WordPress credentials not set — skipping publish")
        return None

    import base64
    credentials = base64.b64encode(f"{WP_USERNAME}:{WP_APP_PASSWORD}".encode()).decode()

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{WP_API_URL}/posts",
                headers={
                    "Authorization": f"Basic {credentials}",
                    "Content-Type": "application/json",
                },
                json={
                    "title":   article["title"],
                    "content": article["body"],
                    "slug":    article.get("slug", ""),
                    "status":  "publish",
                    "excerpt": article.get("meta_description", ""),
                    "meta": {
                        "_yoast_wpseo_metadesc":  article.get("meta_description", ""),
                        "_yoast_wpseo_focuskw":   article.get("focus_keyword", ""),
                    },
                },
            )

            if resp.is_success:
                post_data = resp.json()
                url = post_data.get("link", "")
                log.info("Published: %s → %s", article["title"], url)
                return url
            else:
                log.error("WordPress publish failed %d: %s", resp.status_code, resp.text[:200])
                return None

    except Exception as e:
        log.error("WordPress publish exception: %s", e)
        return None


async def _save_content(article: dict, topic: dict, published_url: str | None) -> int:
    """Save content piece to database."""
    db = await get_db()

    content_id = await db.fetchval(
        """INSERT INTO content_pieces
           (title, slug, content_type, vertical, target_keyword, word_count,
            body, meta_description, status, platform, published_url, affiliate_links, published_at)
           VALUES ($1,$2,'seo_article',$3,$4,$5,$6,$7,$8,'blog',$9,$10,$11)
           ON CONFLICT (slug) DO UPDATE SET
             body=$6, updated_at=NOW()
           RETURNING id""",
        article["title"],
        article.get("slug", ""),
        topic.get("vertical", "general"),
        topic["keyword"],
        topic.get("word_count", 0),
        article.get("body", ""),
        article.get("meta_description", ""),
        "published" if published_url else "draft",
        published_url,
        json.dumps(article.get("affiliate_links", [])),
        datetime.now(timezone.utc) if published_url else None,
    )
    return content_id


async def generate_batch(count: int = 3) -> dict:
    """
    Generate and publish `count` articles from the content calendar.
    Picks topics not yet written (by keyword match).
    """
    db = await get_db()

    # Find topics not yet published
    existing_keywords = await db.fetch(
        "SELECT target_keyword FROM content_pieces WHERE status='published'"
    )
    existing_set = {r["target_keyword"] for r in existing_keywords}
    pending_topics = [t for t in CONTENT_TOPICS if t["keyword"] not in existing_set]

    if not pending_topics:
        log.info("All content calendar topics published — extending calendar")
        pending_topics = CONTENT_TOPICS  # Re-run with updated content

    to_process = pending_topics[:count]
    published = 0
    drafted   = 0

    for topic in to_process:
        log.info("Generating article: %s", topic["keyword"])
        article = await _generate_article(topic)
        url     = await _publish_to_wordpress(article)

        content_id = await _save_content(article, topic, url)

        if url:
            published += 1
            # Affiliate content can generate revenue — track potential
            # Real tracking comes via click/conversion webhooks
        else:
            drafted += 1

        log.info("Article %s: %s", "published" if url else "drafted", article["title"])

    return {"published": published, "drafted": drafted}


async def run(job: dict) -> dict:
    payload  = job.get("payload", {})
    job_type = job.get("job_type", "scheduled_run")

    if job_type == "generate_article":
        # Single article from payload
        keyword  = payload.get("keyword", "AI tools for small business")
        vertical = payload.get("vertical", "general")
        topic    = {
            "keyword":    keyword,
            "intent":     payload.get("intent", "informational"),
            "affiliates": payload.get("affiliates", ["make", "zapier"]),
            "vertical":   vertical,
            "word_count": payload.get("word_count", 1800),
        }
        article     = await _generate_article(topic)
        url         = await _publish_to_wordpress(article)
        content_id  = await _save_content(article, topic, url)
        return {"published": bool(url), "content_id": content_id, "url": url}

    else:  # scheduled_run
        count  = payload.get("count", 2)
        result = await generate_batch(count=count)
        return result
