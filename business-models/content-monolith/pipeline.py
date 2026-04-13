#!/usr/bin/env python3
"""
content-monolith/pipeline.py — Automated Publishing Pipeline

Orchestrates the full content lifecycle:
  1. Source selection (public-domain works)
  2. PD verification
  3. Script generation with original commentary
  4. Attribution check
  5. Content moderation
  6. Platform-specific formatting
  7. Publishing queue management
  8. Post-publish monitoring

Integrates with phoebe_ops.py for all safety/compliance checks.
Reads rules from content_rules.json.

Dependencies: Python 3.10+ stdlib + phoebe_ops (workspace root)
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional

# ── Path setup ──
WORKSPACE = Path(__file__).resolve().parent.parent.parent  # up from content-monolith/ -> workspace/
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

# ── Imports from phoebe_ops ──
try:
    from phoebe_ops import (
        pd_verify,
        check_attribution,
        moderate_topic,
        handle_tos_incident,
        pii_sanitizer,
        log_audit,
    )
    OPS_AVAILABLE = True
except ImportError as e:
    print(f"[pipeline] WARNING: phoebe_ops not available: {e}")
    OPS_AVAILABLE = False

# ── Load content rules ──
CONTENT_RULES_PATH = WORKSPACE / "content_rules.json"
try:
    with open(CONTENT_RULES_PATH, "r", encoding="utf-8") as f:
        CONTENT_RULES = json.load(f)
except (FileNotFoundError, json.JSONDecodeError) as e:
    print(f"[pipeline] WARNING: content_rules.json not loaded: {e}")
    CONTENT_RULES = {}

# ── Load publishing queue ──
QUEUE_PATH = Path(__file__).parent / "publish_queue.json"
PUBLISHED_LOG_PATH = Path(__file__).parent / "published_log.jsonl"


# ─────────────────────────────────────────────────────────────────────────────
# DATA MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ContentItem:
    """A single piece of content moving through the pipeline."""
    content_id: str = ""
    title: str = ""
    niche: str = ""
    source_title: str = ""
    source_author: str = ""
    source_url: str = ""
    source_year: Optional[int] = None
    source_licence: str = ""
    script: str = ""
    original_commentary: str = ""
    commentary_percentage: float = 0.0
    platforms: list[str] = field(default_factory=list)
    affiliate_links: list[dict] = field(default_factory=list)
    status: str = "draft"  # draft | verified | scripted | moderated | queued | published | failed
    failure_reason: str = ""
    created_at: str = ""
    correlation_id: str = ""

    def __post_init__(self):
        if not self.content_id:
            self.content_id = f"cm-{uuid.uuid4().hex[:12]}"
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        if not self.correlation_id:
            self.correlation_id = str(uuid.uuid4())


# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE STAGES
# ─────────────────────────────────────────────────────────────────────────────

class PublishingPipeline:
    """
    Orchestrates content from idea → published.
    Each stage returns (success: bool, item: ContentItem).
    Pipeline halts on first failure (fail-closed).
    """

    def __init__(self):
        self.rules = CONTENT_RULES
        self.frequency_limits = self.rules.get("post_frequency_limits", {}).get("platforms", {})
        self.approved_niches = {
            n["id"] for n in self.rules.get("approved_niches", {}).get("niches", [])
        }

    # ── Stage 1: Validate Niche ──

    def validate_niche(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """Check that the content niche is approved."""
        if item.niche not in self.approved_niches:
            item.status = "failed"
            item.failure_reason = f"Niche '{item.niche}' not in approved list: {sorted(self.approved_niches)}"
            _log("content_moderation", "block", item, details={"reason": item.failure_reason})
            return False, item

        _log("content_moderation", "pass", item, details={"niche": item.niche})
        return True, item

    # ── Stage 2: Verify Public Domain ──

    def verify_public_domain(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """Run pd_verify on the source material."""
        if not OPS_AVAILABLE:
            item.status = "failed"
            item.failure_reason = "phoebe_ops unavailable — cannot verify PD status"
            return False, item

        verdict = pd_verify(
            item.source_title,
            source_url=item.source_url,
            publication_year=item.source_year,
            licence_tag=item.source_licence,
        )

        if not verdict["is_public_domain"]:
            item.status = "failed"
            item.failure_reason = f"Source not verified as public domain. Warnings: {verdict['warnings']}"
            return False, item

        if verdict["confidence"] == "low":
            item.status = "failed"
            item.failure_reason = f"PD confidence too low. Needs human review. Warnings: {verdict['warnings']}"
            return False, item

        item.status = "verified"
        return True, item

    # ── Stage 3: Validate Script ──

    def validate_script(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """
        Check that the script has required attribution and sufficient original commentary.
        """
        if not item.script:
            item.status = "failed"
            item.failure_reason = "No script provided"
            return False, item

        # Check commentary percentage
        min_pct = self.rules.get("dubbing_rules", {}).get("original_commentary_requirements", {}).get("minimum_percentage", 20)
        if item.commentary_percentage < min_pct:
            item.status = "failed"
            item.failure_reason = f"Original commentary is {item.commentary_percentage}% — minimum is {min_pct}%"
            _log("content_moderation", "block", item, details={"reason": item.failure_reason})
            return False, item

        # Check attribution
        if OPS_AVAILABLE:
            required_credits = [
                {"field": "title", "value": item.source_title},
                {"field": "author", "value": item.source_author},
            ]
            if item.source_url:
                required_credits.append({"field": "source", "value": item.source_url})

            attr_result = check_attribution(item.script, required_credits=required_credits)
            if not attr_result["all_present"]:
                missing = [m["field"] for m in attr_result["missing"]]
                item.status = "failed"
                item.failure_reason = f"Missing attribution in script: {missing}"
                return False, item

        item.status = "scripted"
        return True, item

    # ── Stage 4: Content Moderation ──

    def moderate_content(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """Screen the script for blocked topics."""
        if not OPS_AVAILABLE:
            item.status = "failed"
            item.failure_reason = "phoebe_ops unavailable — cannot moderate"
            return False, item

        result = moderate_topic(item.script)
        if not result["allowed"]:
            item.status = "failed"
            item.failure_reason = f"Content moderation blocked: {result['matched_patterns']} (severity: {result['severity']})"
            return False, item

        # Also sanitize any accidental PII in the script
        pii_result = pii_sanitizer(item.script)
        if pii_result["categories_hit"]:
            item.script = pii_result["sanitized_text"]
            _log("pii_sanitization", "pass", item, details={"categories_hit": pii_result["categories_hit"]})

        item.status = "moderated"
        return True, item

    # ── Stage 5: Check Affiliate Disclosure ──

    def check_affiliate_disclosure(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """If affiliate links are present, verify disclosure exists in script."""
        if not item.affiliate_links:
            return True, item  # No affiliates, no disclosure needed

        disclosure_keywords = ["affiliate", "commission", "paid", "sponsored", "disclosure"]
        script_lower = item.script.lower()
        has_disclosure = any(kw in script_lower for kw in disclosure_keywords)

        if not has_disclosure:
            item.status = "failed"
            item.failure_reason = "Affiliate links present but no disclosure found in script. FTC requires disclosure before first affiliate mention."
            _log("affiliate_disclosure_check", "block", item)
            return False, item

        _log("affiliate_disclosure_check", "pass", item)
        return True, item

    # ── Stage 6: Check Frequency Limits ──

    def check_frequency_limits(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """Check if publishing this item would exceed platform frequency limits."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        today_count = _count_published_today(today)

        global_max = self.rules.get("post_frequency_limits", {}).get("global_limits", {}).get(
            "max_total_posts_per_day_all_platforms", 10
        )

        if today_count >= global_max:
            item.status = "failed"
            item.failure_reason = f"Global daily limit reached ({today_count}/{global_max}). Try again tomorrow."
            _log("content_publish", "block", item, details={"reason": "frequency_limit", "count": today_count})
            return False, item

        # Per-platform check
        for platform in item.platforms:
            plat_limits = self.frequency_limits.get(platform, {})
            max_per_day = plat_limits.get("max_per_day", 99)
            plat_count = _count_published_today(today, platform=platform)
            if plat_count >= max_per_day:
                item.status = "failed"
                item.failure_reason = f"{platform} daily limit reached ({plat_count}/{max_per_day})"
                _log("content_publish", "block", item, details={"platform": platform, "reason": "platform_frequency_limit"})
                return False, item

        return True, item

    # ── Stage 7: Add to Publish Queue ──

    def enqueue(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """Add item to the publish queue."""
        item.status = "queued"

        queue = _load_queue()
        queue.append(asdict(item))
        _save_queue(queue)

        _log("content_publish", "pass", item, details={"action": "enqueued", "platforms": item.platforms})
        return True, item

    # ── Full Pipeline Run ──

    def run(self, item: ContentItem) -> tuple[bool, ContentItem]:
        """
        Execute the full pipeline. Stops at first failure.
        Returns (success, item) — item.status reflects final state.
        """
        stages = [
            ("validate_niche", self.validate_niche),
            ("verify_public_domain", self.verify_public_domain),
            ("validate_script", self.validate_script),
            ("moderate_content", self.moderate_content),
            ("check_affiliate_disclosure", self.check_affiliate_disclosure),
            ("check_frequency_limits", self.check_frequency_limits),
            ("enqueue", self.enqueue),
        ]

        for stage_name, stage_fn in stages:
            try:
                success, item = stage_fn(item)
                if not success:
                    print(f"[pipeline] ❌ Failed at stage '{stage_name}': {item.failure_reason}")
                    return False, item
                print(f"[pipeline] ✅ Passed stage '{stage_name}'")
            except Exception as e:
                item.status = "failed"
                item.failure_reason = f"Exception in stage '{stage_name}': {str(e)}"
                _log("system_error", "error", item, severity="error", details={"stage": stage_name, "error": str(e)})
                print(f"[pipeline] ❌ Error at stage '{stage_name}': {e}")
                return False, item

        return True, item


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _log(event_type: str, outcome: str, item: ContentItem, *, severity: str = "info", details: dict = None):
    """Log a pipeline event to audit_log.jsonl via phoebe_ops."""
    if not OPS_AVAILABLE:
        return
    full_details = {
        "content_id": item.content_id,
        "title": item.title,
        "niche": item.niche,
        **(details or {}),
    }
    log_audit(
        event_type,
        outcome,
        agent_id="content_monolith",
        severity=severity,
        correlation_id=item.correlation_id,
        details=full_details,
    )


def _load_queue() -> list[dict]:
    """Load the publish queue from disk."""
    if QUEUE_PATH.exists():
        try:
            with open(QUEUE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _save_queue(queue: list[dict]):
    """Save the publish queue to disk."""
    with open(QUEUE_PATH, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, default=str)


def _count_published_today(date_str: str, *, platform: str = None) -> int:
    """Count how many items were published today (reads published_log.jsonl)."""
    count = 0
    if not PUBLISHED_LOG_PATH.exists():
        return 0
    try:
        with open(PUBLISHED_LOG_PATH, "r", encoding="utf-8") as f:
            for line in f:
                entry = json.loads(line)
                if entry.get("published_date", "")[:10] == date_str:
                    if platform is None or platform in entry.get("platforms", []):
                        count += 1
    except (json.JSONDecodeError, OSError):
        pass
    return count


# ─────────────────────────────────────────────────────────────────────────────
# SELF-TEST
# ─────────────────────────────────────────────────────────────────────────────

def _self_test():
    """Smoke test: run a valid item and a failing item through the pipeline."""
    print("=" * 60)
    print("CONTENT MONOLITH PIPELINE — SELF-TEST")
    print("=" * 60)

    pipeline = PublishingPipeline()

    # ── Test 1: Valid item should pass all stages ──
    print("\n── Test 1: Valid public-domain content ──")
    good_item = ContentItem(
        title="The Tell-Tale Heart — Narrated with Analysis",
        niche="educational",
        source_title="The Tell-Tale Heart",
        source_author="Edgar Allan Poe",
        source_url="https://gutenberg.org/ebooks/2148",
        source_year=1843,
        source_licence="public domain",
        script=(
            "Welcome to today's deep dive into one of literature's greatest short stories. "
            "Original work: \"The Tell-Tale Heart\" by Edgar Allan Poe. "
            "Source: https://gutenberg.org/ebooks/2148. "
            "This work is in the public domain. "
            "Poe wrote this masterpiece in 1843, and its exploration of guilt and paranoia "
            "remains startlingly relevant today. Let me share my analysis of why this story "
            "still haunts readers nearly two centuries later. The narrator's insistence on "
            "their own sanity is perhaps the most chilling aspect — a technique Poe pioneered "
            "that would influence countless psychological thrillers. "
            "Now let's hear the story itself, followed by my breakdown of its literary devices."
        ),
        original_commentary="Analysis of guilt, paranoia, and Poe's narrative technique",
        commentary_percentage=35.0,
        platforms=["youtube", "tiktok"],
    )

    success, result = pipeline.run(good_item)
    t1_pass = success and result.status == "queued"
    print(f"Result: {'✅ PASS' if t1_pass else '❌ FAIL'} — status: {result.status}")
    if not t1_pass and result.failure_reason:
        print(f"  Reason: {result.failure_reason}")

    # ── Test 2: Blocked niche should fail ──
    print("\n── Test 2: Blocked niche ──")
    bad_niche = ContentItem(
        title="Get Rich Quick Crypto Secrets",
        niche="crypto_pump",
        source_title="N/A",
        source_author="N/A",
        script="Buy this coin now!",
    )
    success2, result2 = pipeline.run(bad_niche)
    t2_pass = not success2 and result2.status == "failed"
    print(f"Result: {'✅ PASS' if t2_pass else '❌ FAIL'} — correctly blocked: {result2.failure_reason[:80]}")

    # ── Test 3: Low commentary should fail ──
    print("\n── Test 3: Insufficient original commentary ──")
    low_commentary = ContentItem(
        title="Frankenstein Read-Aloud",
        niche="educational",
        source_title="Frankenstein",
        source_author="Mary Shelley",
        source_url="https://gutenberg.org/ebooks/84",
        source_year=1818,
        source_licence="public domain",
        script=(
            "Original work: \"Frankenstein\" by Mary Shelley. "
            "Source: https://gutenberg.org/ebooks/84. "
            "Chapter one. I am by birth a Genevese..."
        ),
        commentary_percentage=5.0,
        platforms=["youtube"],
    )
    success3, result3 = pipeline.run(low_commentary)
    t3_pass = not success3 and "commentary" in result3.failure_reason.lower()
    print(f"Result: {'✅ PASS' if t3_pass else '❌ FAIL'} — correctly blocked: {result3.failure_reason[:80]}")

    # ── Summary ──
    total = sum([t1_pass, t2_pass, t3_pass])
    print(f"\n{'=' * 60}")
    print(f"Pipeline self-test: {total}/3 passed")
    print("=" * 60)

    # Clean up test queue entry
    queue = _load_queue()
    queue = [q for q in queue if q.get("content_id") != good_item.content_id]
    _save_queue(queue)


if __name__ == "__main__":
    _self_test()
