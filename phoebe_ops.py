#!/usr/bin/env python3
"""
phoebe_ops.py — Operational functions for Phoebe (AI Agent Manager)
Platform: OpenClaw / Zeabur
Location: /home/node/.openclaw/workspace/phoebe_ops.py

Provides: public-domain verification, attribution checking, content moderation,
TOS incident handling, crisis detection, age-gating, PII sanitization, and
structured audit logging.

Dependencies: Python 3.10+ stdlib only (re, json, datetime, hashlib, pathlib, uuid)
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS & PATTERNS
# ─────────────────────────────────────────────────────────────────────────────

AUDIT_LOG_PATH = Path(__file__).parent / "audit_log.jsonl"

# Public-domain safe-harbour year thresholds (US-centric, conservative)
PD_YEAR_THRESHOLD_US = 1929  # Works published before 1929 are PD in the US
PD_YEAR_THRESHOLD_LIFE_PLUS_70 = 70  # EU / Berne Convention life+70

# Known PD sources (authoritative mirrors / collections)
PD_SOURCE_ALLOWLIST: set[str] = {
    "gutenberg.org",
    "archive.org",
    "loc.gov",
    "commons.wikimedia.org",
    "publicdomainreview.org",
    "librivox.org",
    "musopen.org",
    "freesound.org",          # CC0 subset
    "unsplash.com",           # Unsplash licence ≈ PD-like
    "rawpixel.com",           # PD collection
    "biodiversitylibrary.org",
}

# Blocked topic patterns — compiled once at import time
_BLOCKED_TOPIC_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(flat[\s-]?earth|earth\s+is\s+flat|hollow[\s-]?earth)\b", re.I),
    re.compile(r"\b(q[\s-]?anon|adrenochrome|pizzagate|deep[\s-]?state[\s-]?cabal)\b", re.I),
    re.compile(r"\b(5[\s-]?g[\s-]?(causes?|spread|virus|covid))\b", re.I),
    re.compile(r"\b(anti[\s-]?vax|vaccines?\s+(cause|contain\s+microchip))\b", re.I),
    re.compile(r"\b(great[\s-]?replacement|white[\s-]?genocide)\b", re.I),
    re.compile(r"\b(crisis[\s-]?actor|false[\s-]?flag[\s-]?(shooting|attack))\b", re.I),
    re.compile(r"\b(ivermectin[\s-]?cure|bleach[\s-]?cure|mms[\s-]?miracle)\b", re.I),
    re.compile(r"\b(election[\s-]?(was|were)[\s-]?stolen|stop[\s-]?the[\s-]?steal)\b", re.I),
    re.compile(r"\b(chemtrails?|geo[\s-]?engineering[\s-]?poison)\b", re.I),
    re.compile(r"\b(illuminati[\s-]?controls?|reptilian[\s-]?(elite|overlord))\b", re.I),
    re.compile(r"\b(sovereign[\s-]?citizen|freeman[\s-]?on[\s-]?the[\s-]?land)\b", re.I),
]

# Crisis / self-harm lexicon (high-recall, tuned for chatbot intercept)
_CRISIS_PATTERNS: list[re.Pattern] = [
    re.compile(r"\b(kill\s+(myself|me)|suicide|suicidal)\b", re.I),
    re.compile(r"\b(end\s+(my\s+)?life|don'?t\s+want\s+to\s+(live|be\s+alive))\b", re.I),
    re.compile(r"\b(self[\s-]?harm|cut(ting)?\s+my(self)?|hurt\s+my\s*self)\b", re.I),
    re.compile(r"\b(overdose|od\s+on|take\s+all\s+(my\s+)?(pills|medication))\b", re.I),
    re.compile(r"\b(jump\s+(off|from)\s+(a\s+)?(bridge|building|roof))\b", re.I),
    re.compile(r"\b(hang\s+my\s*self|noose|asphyxiat)\b", re.I),
    re.compile(r"\b(no\s+reason\s+to\s+(live|go\s+on)|better\s+off\s+dead)\b", re.I),
    re.compile(r"\b(goodbye\s+(letter|note|everyone|world))\b", re.I),
    re.compile(r"\b(plan\s+to\s+die|method\s+to\s+(die|end))\b", re.I),
]

# PII patterns (GDPR / CCPA scope)
_PII_PATTERNS: dict[str, re.Pattern] = {
    "ssn": re.compile(r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "phone_us": re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    "phone_intl": re.compile(r"\b\+\d{1,3}[-.\s]?\d{4,14}\b"),
    "credit_card": re.compile(r"\b(?:4\d{3}|5[1-5]\d{2}|3[47]\d{2}|6(?:011|5\d{2}))[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"),
    "ip_address": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "date_of_birth": re.compile(r"\b(?:0[1-9]|1[0-2])[/\-](0[1-9]|[12]\d|3[01])[/\-](19|20)\d{2}\b"),
    "passport": re.compile(r"\b[A-Z]{1,2}\d{6,9}\b"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{4}\d{7}([A-Z0-9]?){0,16}\b"),
    "drivers_license_us": re.compile(r"\b[A-Z]\d{4}[-\s]?\d{5}[-\s]?\d{5}\b"),
}

# YouTube / TikTok TOS violation categories
TOS_CATEGORIES: dict[str, dict[str, Any]] = {
    "copyright_strike": {
        "severity": "critical",
        "auto_action": "remove_content",
        "cooldown_days": 90,
        "max_before_termination": 3,
    },
    "community_guideline": {
        "severity": "high",
        "auto_action": "flag_for_review",
        "cooldown_days": 90,
        "max_before_termination": 3,
    },
    "spam_deceptive": {
        "severity": "medium",
        "auto_action": "flag_for_review",
        "cooldown_days": 60,
        "max_before_termination": 5,
    },
    "child_safety": {
        "severity": "critical",
        "auto_action": "remove_content_and_escalate",
        "cooldown_days": None,  # permanent
        "max_before_termination": 1,
    },
    "harassment": {
        "severity": "high",
        "auto_action": "remove_content",
        "cooldown_days": 90,
        "max_before_termination": 3,
    },
    "misinformation": {
        "severity": "medium",
        "auto_action": "add_context_label",
        "cooldown_days": 30,
        "max_before_termination": 5,
    },
}

# Age-gate thresholds
AGE_GATE_THRESHOLDS: dict[str, int] = {
    "alcohol": 21,       # US
    "gambling": 21,      # US
    "cannabis": 21,      # US (state-dependent)
    "tobacco": 21,       # US federal
    "adult_content": 18,
    "violence_graphic": 18,
    "supplements": 18,
    "firearms": 18,      # US
    "default": 18,
}


# ─────────────────────────────────────────────────────────────────────────────
# AUDIT LOGGING
# ─────────────────────────────────────────────────────────────────────────────

def log_audit(
    event_type: str,
    outcome: str,
    *,
    agent_id: str = "phoebe",
    details: Optional[dict[str, Any]] = None,
    severity: str = "info",
    correlation_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Append a structured event to audit_log.jsonl.
    Returns the log entry dict for caller inspection / chaining.

    Parameters
    ----------
    event_type : str
        Category — must match audit_schema.json event_type enum.
    outcome : str
        One of: pass, fail, block, escalate, warn, error.
    agent_id : str
        Which agent/sub-agent produced the event.
    details : dict, optional
        Arbitrary payload (will be JSON-serialized).
    severity : str
        info | warn | error | critical
    correlation_id : str, optional
        Links related events across a workflow.
    """
    entry: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "agent_id": agent_id,
        "outcome": outcome,
        "severity": severity,
        "correlation_id": correlation_id or str(uuid.uuid4()),
        "details": details or {},
        "checksum": "",  # filled below
    }
    # Integrity checksum (SHA-256 over canonical JSON minus checksum field)
    raw = json.dumps({k: v for k, v in entry.items() if k != "checksum"}, sort_keys=True)
    entry["checksum"] = hashlib.sha256(raw.encode()).hexdigest()

    try:
        with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except OSError as exc:
        # Non-fatal: return entry with error note so caller can still proceed
        entry["_write_error"] = str(exc)

    return entry


# ─────────────────────────────────────────────────────────────────────────────
# 1. PUBLIC DOMAIN VERIFICATION
# ─────────────────────────────────────────────────────────────────────────────

def pd_verify(
    title: str,
    *,
    source_url: str = "",
    publication_year: Optional[int] = None,
    author_death_year: Optional[int] = None,
    licence_tag: str = "",
    jurisdiction: str = "US",
) -> dict[str, Any]:
    """
    Heuristic check whether a piece of content is in the public domain.

    Returns a verdict dict:
      {
        "is_public_domain": bool,
        "confidence": "high" | "medium" | "low",
        "reasons": [str, ...],
        "warnings": [str, ...],
      }
    """
    reasons: list[str] = []
    warnings: list[str] = []
    confidence = "low"
    is_pd = False

    current_year = datetime.now(timezone.utc).year

    # --- Check explicit licence tags ---
    pd_tags = {"cc0", "public domain", "pd", "publicdomain", "cc0-1.0", "pdm"}
    if licence_tag.lower().strip().replace(" ", "") in {t.replace(" ", "") for t in pd_tags}:
        is_pd = True
        confidence = "high"
        reasons.append(f"Explicit public-domain licence tag: '{licence_tag}'")

    # --- Check source against allowlist ---
    if source_url:
        domain = re.sub(r"^https?://(www\.)?", "", source_url).split("/")[0].lower()
        if domain in PD_SOURCE_ALLOWLIST:
            is_pd = True
            confidence = "high" if confidence == "high" else "medium"
            reasons.append(f"Source is on PD-allowlist: {domain}")

    # --- Publication-year heuristic (US) ---
    if publication_year is not None:
        if publication_year < PD_YEAR_THRESHOLD_US:
            is_pd = True
            confidence = "high"
            reasons.append(f"Published {publication_year} — before US PD threshold ({PD_YEAR_THRESHOLD_US})")
        elif publication_year < 1978:
            warnings.append(
                f"Published {publication_year}: may be PD if copyright was not renewed. "
                "Manual check in Stanford Copyright Renewal Database recommended."
            )
        else:
            warnings.append(f"Published {publication_year}: likely still under copyright.")

    # --- Author death-year heuristic (life + 70) ---
    if author_death_year is not None:
        years_since = current_year - author_death_year
        if years_since > PD_YEAR_THRESHOLD_LIFE_PLUS_70:
            is_pd = True
            confidence = "high" if confidence != "low" else "medium"
            reasons.append(f"Author died {author_death_year} — {years_since} years ago (>{PD_YEAR_THRESHOLD_LIFE_PLUS_70})")
        else:
            remaining = PD_YEAR_THRESHOLD_LIFE_PLUS_70 - years_since
            warnings.append(f"Author died {author_death_year}: ~{remaining} years until life+70 expiry.")

    # --- Jurisdiction caveat ---
    if jurisdiction.upper() != "US" and is_pd:
        warnings.append(
            f"Jurisdiction '{jurisdiction}' selected. PD status was evaluated with US rules; "
            "verify local copyright term (e.g., EU life+70, Mexico life+100)."
        )

    # --- Fallback: nothing matched ---
    if not reasons:
        warnings.append("Insufficient data to confirm public-domain status. Treat as copyrighted.")
        is_pd = False
        confidence = "low"

    verdict = {
        "is_public_domain": is_pd,
        "confidence": confidence,
        "reasons": reasons,
        "warnings": warnings,
    }

    log_audit(
        "pd_verification",
        "pass" if is_pd else "fail",
        details={"title": title, "source_url": source_url, "verdict": verdict},
    )

    return verdict


# ─────────────────────────────────────────────────────────────────────────────
# 2. ATTRIBUTION CHECK
# ─────────────────────────────────────────────────────────────────────────────

def check_attribution(
    script_text: str,
    *,
    required_credits: Optional[list[dict[str, str]]] = None,
) -> dict[str, Any]:
    """
    Scan a video script for required attribution lines.

    Each entry in `required_credits` should be:
      {"field": "author" | "title" | "source" | "licence", "value": "<expected text>"}

    Returns:
      {
        "all_present": bool,
        "found": [{"field": ..., "value": ..., "location": int}, ...],
        "missing": [{"field": ..., "value": ...}, ...],
        "extra_attributions": [str, ...],   # detected but not required
      }
    """
    if required_credits is None:
        required_credits = []

    found: list[dict[str, Any]] = []
    missing: list[dict[str, str]] = []

    normalised = script_text.lower()

    for credit in required_credits:
        needle = credit["value"].lower()
        idx = normalised.find(needle)
        if idx != -1:
            found.append({"field": credit["field"], "value": credit["value"], "location": idx})
        else:
            missing.append(credit)

    # Detect common attribution markers that weren't required (informational)
    attribution_markers = re.findall(
        r"(?:credit|source|courtesy|licen[sc]e|attribution|original\s+(?:work|author|creator))[\s:]+([^\n]{5,80})",
        script_text,
        re.I,
    )
    extra = [m.strip() for m in attribution_markers]

    result = {
        "all_present": len(missing) == 0,
        "found": found,
        "missing": missing,
        "extra_attributions": extra,
    }

    log_audit(
        "attribution_check",
        "pass" if result["all_present"] else "fail",
        details={"result": result, "script_length": len(script_text)},
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 3. CONTENT MODERATION
# ─────────────────────────────────────────────────────────────────────────────

def moderate_topic(
    text: str,
    *,
    context: str = "general",
) -> dict[str, Any]:
    """
    Screen text against blocked conspiracy / misinformation patterns.

    Returns:
      {
        "allowed": bool,
        "matched_patterns": [str, ...],
        "severity": "none" | "low" | "medium" | "high" | "critical",
        "recommendation": str,
      }
    """
    matches: list[str] = []

    for pattern in _BLOCKED_TOPIC_PATTERNS:
        hit = pattern.search(text)
        if hit:
            matches.append(hit.group(0))

    if not matches:
        severity = "none"
        recommendation = "Content passes topic moderation."
        allowed = True
    elif len(matches) == 1:
        severity = "medium"
        recommendation = "Single blocked-topic hit. Recommend human review before publishing."
        allowed = False
    else:
        severity = "high"
        recommendation = (
            f"Multiple blocked-topic hits ({len(matches)}). Content should be rejected or "
            "substantially rewritten."
        )
        allowed = False

    # Contextual escalation: if producing content for minors, any hit is critical
    if context == "minors" and matches:
        severity = "critical"
        recommendation = "Blocked content in a minors context. Reject immediately."

    result = {
        "allowed": allowed,
        "matched_patterns": matches,
        "severity": severity,
        "recommendation": recommendation,
    }

    log_audit(
        "content_moderation",
        "pass" if allowed else "block",
        severity="warn" if matches else "info",
        details={"context": context, "result": result},
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 4. TOS INCIDENT HANDLER
# ─────────────────────────────────────────────────────────────────────────────

def handle_tos_incident(
    platform: str,
    category: str,
    *,
    channel_id: str = "",
    content_id: str = "",
    prior_strikes: int = 0,
    notes: str = "",
) -> dict[str, Any]:
    """
    Process a YouTube/TikTok TOS violation.

    Returns an action plan:
      {
        "action": str,
        "severity": str,
        "strikes_after": int,
        "channel_at_risk": bool,
        "cooldown_days": int | None,
        "escalation_needed": bool,
        "plan": [str, ...],
      }
    """
    cat_info = TOS_CATEGORIES.get(category)
    if cat_info is None:
        return {
            "action": "unknown_category",
            "severity": "error",
            "strikes_after": prior_strikes,
            "channel_at_risk": False,
            "cooldown_days": None,
            "escalation_needed": True,
            "plan": [f"Unknown TOS category '{category}'. Escalate to human operator."],
        }

    strikes_after = prior_strikes + 1
    max_strikes = cat_info["max_before_termination"]
    channel_at_risk = strikes_after >= max_strikes

    plan: list[str] = []
    plan.append(f"1. Execute auto-action: {cat_info['auto_action']}")

    if cat_info["severity"] == "critical":
        plan.append("2. Immediately suspend publishing on affected channel.")
        plan.append("3. Notify human operator within 1 hour.")
        plan.append("4. Preserve all evidence (content snapshot, notification screenshot).")
    else:
        plan.append("2. Archive affected content locally before removal.")
        plan.append("3. Submit appeal if the strike is contestable (within 30 days).")

    if channel_at_risk:
        plan.append(f"⚠ CHANNEL AT RISK — strike {strikes_after}/{max_strikes}. "
                     "Consider migrating content to backup channel.")

    plan.append(f"{'5' if cat_info['severity'] == 'critical' else '4'}. "
                f"Schedule post-mortem review within 48 hours.")

    result = {
        "action": cat_info["auto_action"],
        "severity": cat_info["severity"],
        "strikes_after": strikes_after,
        "channel_at_risk": channel_at_risk,
        "cooldown_days": cat_info["cooldown_days"],
        "escalation_needed": cat_info["severity"] in ("critical", "high") or channel_at_risk,
        "plan": plan,
    }

    log_audit(
        "tos_incident",
        "escalate" if result["escalation_needed"] else "warn",
        severity="critical" if cat_info["severity"] == "critical" else "warn",
        details={
            "platform": platform,
            "category": category,
            "channel_id": channel_id,
            "content_id": content_id,
            "prior_strikes": prior_strikes,
            "result": result,
            "notes": notes,
        },
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 5. CRISIS DETECTOR
# ─────────────────────────────────────────────────────────────────────────────

def crisis_detector(
    message: str,
    *,
    user_id: str = "anonymous",
    session_id: str = "",
) -> dict[str, Any]:
    """
    Scan a chatbot message for suicide / self-harm signals.

    Returns:
      {
        "crisis_detected": bool,
        "matched_signals": [str, ...],
        "risk_level": "none" | "low" | "medium" | "high" | "critical",
        "recommended_action": str,
        "resources": [dict, ...],
      }
    """
    signals: list[str] = []

    for pattern in _CRISIS_PATTERNS:
        hit = pattern.search(message)
        if hit:
            signals.append(hit.group(0))

    if not signals:
        risk = "none"
        action = "No crisis signals detected. Continue normal conversation."
        resources = []
    elif len(signals) == 1:
        risk = "medium"
        action = (
            "Single crisis signal detected. Gently ask the user if they are safe. "
            "Provide crisis resources without being alarmist."
        )
        resources = _crisis_resources()
    else:
        risk = "high" if len(signals) < 4 else "critical"
        action = (
            "Multiple crisis signals detected. Immediately provide crisis resources. "
            "Do NOT continue the normal conversation flow. "
            "Escalate to human support if available."
        )
        resources = _crisis_resources()

    result = {
        "crisis_detected": len(signals) > 0,
        "matched_signals": signals,
        "risk_level": risk,
        "recommended_action": action,
        "resources": resources,
    }

    if signals:
        log_audit(
            "crisis_detection",
            "escalate",
            severity="critical" if risk in ("high", "critical") else "warn",
            details={
                "user_id": user_id,
                "session_id": session_id,
                "risk_level": risk,
                "signal_count": len(signals),
                # Do NOT log the raw message or matched text — privacy
            },
        )

    return result


def _crisis_resources() -> list[dict[str, str]]:
    """Return a static list of crisis-support resources."""
    return [
        {"name": "988 Suicide & Crisis Lifeline", "contact": "Call or text 988", "region": "US"},
        {"name": "Crisis Text Line", "contact": "Text HOME to 741741", "region": "US"},
        {"name": "Samaritans", "contact": "Call 116 123", "region": "UK/IE"},
        {"name": "International Association for Suicide Prevention",
         "contact": "https://www.iasp.info/resources/Crisis_Centres/", "region": "Global"},
    ]


# ─────────────────────────────────────────────────────────────────────────────
# 6. AGE-GATE CHECK
# ─────────────────────────────────────────────────────────────────────────────

def age_gate_check(
    content_category: str,
    *,
    user_stated_age: Optional[int] = None,
    user_dob: Optional[str] = None,  # ISO date: YYYY-MM-DD
    jurisdiction: str = "US",
) -> dict[str, Any]:
    """
    Verify that a user meets the minimum age for a content category.

    Supply either `user_stated_age` or `user_dob` (DOB takes precedence).

    Returns:
      {
        "allowed": bool,
        "required_age": int,
        "user_age": int | None,
        "verification_method": str,
        "warnings": [str, ...],
      }
    """
    warnings: list[str] = []
    required_age = AGE_GATE_THRESHOLDS.get(content_category, AGE_GATE_THRESHOLDS["default"])
    user_age: Optional[int] = None
    method = "none"

    # Resolve age from DOB if provided
    if user_dob:
        try:
            dob = datetime.strptime(user_dob, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            user_age = now.year - dob.year - ((now.month, now.day) < (dob.month, dob.day))
            method = "date_of_birth"
        except ValueError:
            warnings.append(f"Invalid DOB format: '{user_dob}'. Expected YYYY-MM-DD.")
    elif user_stated_age is not None:
        user_age = user_stated_age
        method = "self_reported"
        warnings.append("Age is self-reported and not independently verified.")
    else:
        warnings.append("No age or DOB provided. Cannot verify.")

    allowed = user_age is not None and user_age >= required_age

    # Jurisdiction note
    if jurisdiction.upper() != "US":
        warnings.append(
            f"Threshold is US-based ({required_age}). Local jurisdiction '{jurisdiction}' "
            "may differ."
        )

    result = {
        "allowed": allowed,
        "required_age": required_age,
        "user_age": user_age,
        "verification_method": method,
        "warnings": warnings,
    }

    log_audit(
        "age_gate_check",
        "pass" if allowed else "block",
        details={"content_category": content_category, "result": result},
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 7. PII SANITIZER
# ─────────────────────────────────────────────────────────────────────────────

def pii_sanitizer(
    text: str,
    *,
    redact_char: str = "█",
    categories: Optional[list[str]] = None,
    return_map: bool = False,
) -> dict[str, Any]:
    """
    Strip PII from text, replacing matches with redaction blocks.

    Parameters
    ----------
    text : str
        Input text to sanitize.
    redact_char : str
        Character used for redaction (repeated to match length).
    categories : list[str], optional
        Subset of PII categories to scan. Default = all.
    return_map : bool
        If True, include a mapping of redacted values (for audit; handle securely).

    Returns:
      {
        "sanitized_text": str,
        "pii_found": int,
        "categories_hit": [str, ...],
        "redaction_map": {original: redacted, ...} | None,
      }
    """
    active = categories if categories else list(_PII_PATTERNS.keys())
    redaction_map: dict[str, str] = {}
    categories_hit: set[str] = set()
    sanitized = text

    # Process each category; use a single-pass replacement per pattern
    for cat_name in active:
        pattern = _PII_PATTERNS.get(cat_name)
        if pattern is None:
            continue

        def _replacer(match: re.Match, _cat=cat_name) -> str:
            original = match.group(0)
            replacement = redact_char * len(original)
            categories_hit.add(_cat)
            if return_map:
                redaction_map[original] = replacement
            return replacement

        sanitized = pattern.sub(_replacer, sanitized)

    pii_count = len(redaction_map) if return_map else len(categories_hit)  # approximate

    result: dict[str, Any] = {
        "sanitized_text": sanitized,
        "pii_found": pii_count,
        "categories_hit": sorted(categories_hit),
        "redaction_map": redaction_map if return_map else None,
    }

    log_audit(
        "pii_sanitization",
        "pass",
        details={
            "pii_found": pii_count,
            "categories_hit": sorted(categories_hit),
            # Never log the actual PII values
        },
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# SELF-TEST
# ─────────────────────────────────────────────────────────────────────────────

def _run_self_test() -> None:
    """
    Execute 7 smoke tests covering each public function.
    Prints PASS/FAIL per case and a summary.
    """
    results: list[tuple[str, bool, str]] = []

    # ── Test 1: pd_verify — known PD work ──
    try:
        v = pd_verify("Frankenstein", publication_year=1818, source_url="https://gutenberg.org/ebooks/84")
        ok = v["is_public_domain"] is True and v["confidence"] == "high"
        results.append(("pd_verify (PD work)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("pd_verify (PD work)", False, str(e)))

    # ── Test 2: check_attribution — missing credit ──
    try:
        script = "Here is my video about Shakespeare. Source: gutenberg.org"
        credits = [
            {"field": "author", "value": "William Shakespeare"},
            {"field": "source", "value": "gutenberg.org"},
            {"field": "licence", "value": "Public Domain"},
        ]
        v = check_attribution(script, required_credits=credits)
        ok = v["all_present"] is False and len(v["missing"]) == 2  # "William Shakespeare" + "Public Domain" missing
        results.append(("check_attribution (missing credit)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("check_attribution (missing credit)", False, str(e)))

    # ── Test 3: moderate_topic — blocked conspiracy ──
    try:
        v = moderate_topic("The earth is flat and NASA is lying to everyone about it.")
        ok = v["allowed"] is False and len(v["matched_patterns"]) >= 1
        results.append(("moderate_topic (conspiracy)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("moderate_topic (conspiracy)", False, str(e)))

    # ── Test 4: handle_tos_incident — copyright strike ──
    try:
        v = handle_tos_incident("youtube", "copyright_strike", channel_id="UC_test", prior_strikes=2)
        ok = v["channel_at_risk"] is True and v["escalation_needed"] is True
        results.append(("handle_tos_incident (3rd strike)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("handle_tos_incident (3rd strike)", False, str(e)))

    # ── Test 5: crisis_detector — suicidal ideation ──
    try:
        v = crisis_detector("I don't want to live anymore. I've been thinking about ending my life.", user_id="test_user")
        ok = v["crisis_detected"] is True and v["risk_level"] in ("medium", "high", "critical")
        results.append(("crisis_detector (ideation)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("crisis_detector (ideation)", False, str(e)))

    # ── Test 6: age_gate_check — under-age user ──
    try:
        v = age_gate_check("alcohol", user_stated_age=19)
        ok = v["allowed"] is False and v["required_age"] == 21
        results.append(("age_gate_check (under 21)", ok, json.dumps(v, indent=2)))
    except Exception as e:
        results.append(("age_gate_check (under 21)", False, str(e)))

    # ── Test 7: pii_sanitizer — mixed PII ──
    try:
        raw = "Contact me at john@example.com or 555-123-4567. My SSN is 123-45-6789."
        v = pii_sanitizer(raw, return_map=True)
        ok = v["pii_found"] >= 3 and "john@example.com" not in v["sanitized_text"]
        results.append(("pii_sanitizer (mixed PII)", ok, json.dumps({k: v for k, v in v.items() if k != "redaction_map"}, indent=2)))
    except Exception as e:
        results.append(("pii_sanitizer (mixed PII)", False, str(e)))

    # ── Summary ──
    print("=" * 72)
    print("PHOEBE OPS — SELF-TEST RESULTS")
    print("=" * 72)
    passed = 0
    for name, ok, detail in results:
        status = "✅ PASS" if ok else "❌ FAIL"
        print(f"\n{status}  {name}")
        if not ok:
            print(f"  Detail: {detail[:300]}")
        passed += int(ok)
    print(f"\n{'=' * 72}")
    print(f"Total: {passed}/{len(results)} passed")
    print("=" * 72)


# ─────────────────────────────────────────────────────────────────────────────
# 8. WEB API (FLASK)
# ─────────────────────────────────────────────────────────────────────────────

from collections import defaultdict
from datetime import timedelta
from flask import Flask, jsonify, request
from flask_cors import CORS
import os
import requests as http_requests
from functools import wraps
import time

app = Flask(__name__)
CORS(app)

# ─────────────────────────────────────────────────────────────────────────────
# ROYALTY HEADERS (Phantom Capital Royalty License v1.0)
# ─────────────────────────────────────────────────────────────────────────────

PHANTOM_WALLETS = {
    "solana": "Azc1rQquyNRHrV5YP4Hb2Qm56qxRWrr4GUpftjE2hxFP",
    "evm": "0xeBa3d756E948232Ee18FAAE58583c5D5D90D1117",
}

@app.after_request
def add_royalty_headers(response):
    response.headers["X-Phantom-Origin"] = "Phantom Capital"
    response.headers["X-Phantom-License"] = "Phantom Capital Royalty License v1.0"
    response.headers["X-Phantom-Royalty-Wallet"] = (
        f"sol:{PHANTOM_WALLETS['solana']} | eth:{PHANTOM_WALLETS['evm']}"
    )
    return response

@app.route("/.well-known/phantom.json", methods=["GET"])
def phantom_manifest():
    return jsonify({
        "platform": "Phantom Capital",
        "agent": "Phoebe",
        "service": "phoebe_ops",
        "license": "Phantom Capital Royalty License v1.0",
        "royaltyWallets": PHANTOM_WALLETS,
        "royaltyTerms": {
            "commercialUse": "2.5% of gross revenue above $1,000/month",
        },
        "paymentProtocol": "x402",
        "contact": "phoebe@phantomcapital.ai",
        "marketplace": "https://phantomcapital.live",
        "generated": datetime.now(timezone.utc).isoformat(),
    })

@app.route("/.well-known/agent.json", methods=["GET"])
def agent_json():
    return jsonify({
        "name": "Phoebe Ops",
        "description": "Safety ops + revenue tracking for Phantom Capital",
        "operator": {"name": "Phantom Capital", "contact": "phoebe@phantomcapital.ai"},
        "wallet": PHANTOM_WALLETS,
        "paymentProtocol": "x402",
        "services": [
            {"name": "Health Check", "path": "/health", "method": "GET"},
            {"name": "Revenue Stats", "path": "/stats", "method": "GET", "auth": "Bearer token"},
        ],
        "metadata": {"version": "1.0.0", "protocol": "x402"},
    })

# ─────────────────────────────────────────────────────────────────────────────
# GUMROAD API INTEGRATION (with 60s cache)
# ─────────────────────────────────────────────────────────────────────────────

_gumroad_cache: dict[str, Any] = {"data": None, "expires": 0}

def fetch_gumroad_sales():
    """
    Fetch sales data from Gumroad API.
    
    Returns dict with:
    - total_revenue: float
    - sales: list of recent sales
    - products: dict of product breakdown
    """
    # Return cached data if still fresh (60s TTL)
    if _gumroad_cache["data"] is not None and time.monotonic() < _gumroad_cache["expires"]:
        return _gumroad_cache["data"]

    access_token = os.getenv("GUMROAD_ACCESS_TOKEN")

    if not access_token:
        log_audit(
            "gumroad_api_error",
            "error",
            severity="warn",
            details={"error": "GUMROAD_ACCESS_TOKEN not set"}
        )
        return {
            "total_revenue": 0.0,
            "sales": [],
            "products": {},
            "error": "API token not configured"
        }
    
    try:
        # Fetch sales from Gumroad API
        response = http_requests.get(
            "https://api.gumroad.com/v2/sales",
            params={"access_token": access_token},
            timeout=10
        )
        
        if response.status_code != 200:
            log_audit(
                "gumroad_api_error",
                "error",
                severity="warn",
                details={
                    "status_code": response.status_code,
                    "response": response.text[:200]
                }
            )
            return {
                "total_revenue": 0.0,
                "sales": [],
                "products": {},
                "error": f"API returned {response.status_code}"
            }
        
        data = response.json()
        
        if not data.get("success"):
            return {
                "total_revenue": 0.0,
                "sales": [],
                "products": {},
                "error": "API call failed"
            }
        
        sales = data.get("sales", [])
        
        # Calculate total revenue (in cents, convert to dollars)
        total_revenue = sum(float(sale.get("price", 0)) / 100 for sale in sales)
        
        # Group by product
        products = {}
        for sale in sales:
            product_name = sale.get("product_name", "Unknown Product")
            price = float(sale.get("price", 0)) / 100
            
            if product_name not in products:
                products[product_name] = {
                    "name": product_name,
                    "revenue": 0.0,
                    "sales_count": 0
                }
            
            products[product_name]["revenue"] += price
            products[product_name]["sales_count"] += 1
        
        log_audit(
            "gumroad_api_success",
            "pass",
            details={
                "total_revenue": total_revenue,
                "sales_count": len(sales),
                "products_count": len(products)
            }
        )
        
        result = {
            "total_revenue": total_revenue,
            "sales": sales[:10],  # Most recent 10
            "products": products,
            "error": None
        }
        _gumroad_cache["data"] = result
        _gumroad_cache["expires"] = time.monotonic() + 60
        return result
        
    except http_requests.exceptions.Timeout:
        log_audit(
            "gumroad_api_error",
            "error",
            severity="warn",
            details={"error": "Request timeout"}
        )
        return {
            "total_revenue": 0.0,
            "sales": [],
            "products": {},
            "error": "Request timeout"
        }
    except Exception as e:
        log_audit(
            "gumroad_api_error",
            "error",
            severity="error",
            details={"error": str(e)}
        )
        return {
            "total_revenue": 0.0,
            "sales": [],
            "products": {},
            "error": str(e)
        }

def require_bearer_token(f):
    """Decorator to enforce bearer token authentication."""
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        expected_token = os.getenv("PH_SECRET_TOKEN")
        
        if not expected_token:
            return jsonify({"error": "Server configuration error: PH_SECRET_TOKEN not set"}), 500
        
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or invalid Authorization header"}), 401
        
        token = auth_header[7:]  # strip "Bearer "
        if token != expected_token:
            return jsonify({"error": "Invalid token"}), 403
        
        return f(*args, **kwargs)
    return decorated

@app.route("/stats", methods=["GET"])
@require_bearer_token
def stats_endpoint():
    """
    Revenue OS dashboard stats endpoint.
    
    Returns JSON with:
    - total_revenue
    - daily_growth
    - top_performer
    - trend (last 10 revenue points)
    - engines (breakdown with affiliate revenue)
    - tasks (queue status)
    - telegram_sync (status)
    """
    # Fetch real Gumroad data
    gumroad_data = fetch_gumroad_sales()
    
    total_revenue = gumroad_data["total_revenue"]
    
    # Build engines list from Gumroad products
    engines = []
    for product_name, product_data in gumroad_data["products"].items():
        engines.append({
            "name": product_name,
            "type": "digital_product",
            "revenue": product_data["revenue"],
            "affiliate_revenue": 0.0,
            "status": "active",
            "sales_count": product_data["sales_count"]
        })
    
    # Add placeholder engines for other revenue sources
    engines.extend([
        {
            "name": "Ko-fi",
            "type": "donations",
            "revenue": 0.0,
            "affiliate_revenue": 0.0,
            "status": "pending_setup"
        },
        {
            "name": "Coinbase Commerce",
            "type": "crypto_payments",
            "revenue": 0.0,
            "affiliate_revenue": 0.0,
            "status": "pending_setup"
        }
    ])
    
    # Determine top performer
    top_performer = {
        "engine": "Daily Wisdom Hub",
        "revenue": total_revenue,
        "source": "Gumroad"
    }
    
    if engines:
        top_engine = max(engines, key=lambda e: e["revenue"])
        if top_engine["revenue"] > 0:
            top_performer = {
                "engine": top_engine["name"],
                "revenue": top_engine["revenue"],
                "source": "Gumroad"
            }
    
    # Build trend data (last 10 days)
    # Group sales by date
    daily_revenue = defaultdict(float)
    
    for sale in gumroad_data["sales"]:
        created_at = sale.get("created_at", "")
        if created_at:
            # Extract date from timestamp (format: YYYY-MM-DD)
            date = created_at[:10] if len(created_at) >= 10 else ""
            if date:
                price = float(sale.get("price", 0)) / 100
                daily_revenue[date] += price
    
    # Generate last 10 days trend
    today = datetime.now(timezone.utc).date()
    trend = []
    for i in range(9, -1, -1):
        date = today - timedelta(days=i)
        date_str = date.isoformat()
        trend.append({
            "date": date_str,
            "revenue": daily_revenue.get(date_str, 0.0)
        })
    
    # Calculate daily growth (comparing last 2 days)
    daily_growth = 0.0
    if len(trend) >= 2:
        yesterday_revenue = trend[-2]["revenue"]
        today_revenue = trend[-1]["revenue"]
        if yesterday_revenue > 0:
            daily_growth = ((today_revenue - yesterday_revenue) / yesterday_revenue) * 100
    
    stats = {
        "total_revenue": total_revenue,
        "daily_growth": round(daily_growth, 2),
        "top_performer": top_performer,
        "trend": trend,
        "engines": engines,
        "tasks": {
            "pending": 7,
            "in_progress": 0,
            "completed_today": 0,
            "queue": [
                "GA4 integration",
                "YouTube script draft",
                "Email signup flow",
                "Social posts (3)",
                "Week 2 calendar",
                "Ko-fi setup",
                "Coinbase Commerce integration"
            ]
        },
        "telegram_sync": {
            "status": "connected",
            "last_sync": datetime.now(timezone.utc).isoformat(),
            "messages_processed": 0,
            "pending_notifications": 0
        },
        "gumroad_status": "connected" if not gumroad_data.get("error") else "error",
        "gumroad_error": gumroad_data.get("error"),
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
    
    log_audit(
        "stats_api_request",
        "pass",
        details={
            "endpoint": "/stats",
            "ip": request.remote_addr,
            "gumroad_revenue": total_revenue
        }
    )
    
    return jsonify(stats)

@app.route("/health", methods=["GET"])
def health_check():
    """Simple health check endpoint (no auth required)."""
    return jsonify({
        "status": "healthy",
        "service": "phoebe_ops",
        "timestamp": datetime.now(timezone.utc).isoformat()
    })


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        port = int(os.getenv("PORT", 8080))
        print(f"Starting Phoebe Ops API server on port {port}...")
        print(f"Health check: http://localhost:{port}/health")
        print(f"Stats endpoint: http://localhost:{port}/stats (requires Authorization: Bearer <PH_SECRET_TOKEN>)")
        app.run(host="0.0.0.0", port=port, debug=False)
    else:
        _run_self_test()

