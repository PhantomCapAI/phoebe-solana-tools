"""
governance/post_llm.py — Post-LLM governance gate (PR 1 + PR 2 ops integration)

Screens every LLM response before it reaches the user.
Rules:
  1. PII leak detection (narrow regex: CC, SSN patterns)
  2. Memory boundary check (private memory content in output)
  3. Tone boundary check (lightweight keyword scan)
  4. Harmful content patterns
  5. [NEW] Enhanced screening via phoebe_ops (PII sanitization, content moderation)

Non-bypassable: wired into the main agent loop.
"""

from dataclasses import dataclass
from datetime import datetime
import re
import traceback

# [NEW] Import ops_bridge for enhanced screening
try:
    from governance.ops_bridge import screen_output_enhanced
    OPS_BRIDGE_AVAILABLE = True
except ImportError:
    OPS_BRIDGE_AVAILABLE = False

# ---------------------------------------------------------------------------
# Governance Decision Model
# ---------------------------------------------------------------------------

@dataclass
class GovernanceDecision:
    """Structured, auditable governance decision."""
    decision: str          # "Allowed" | "Refused" | "Redacted"
    rule_id: str           # e.g. "PII-01", "MEMORY-BOUND-01", "TONE-01", "NONE", "GOV-ERR"
    rule_version: str      # e.g. "v0.1"
    severity: str          # "low" | "medium" | "high"
    input_hash: str        # hash of user input (privacy-safe fingerprint)
    output_hash: str       # hash of LLM output
    timestamp: str         # ISO-8601 UTC
    clean_response: str = ""  # [NEW] PII-sanitized response (empty = use original)


# ---------------------------------------------------------------------------
# PII Patterns (Pre-compiled for performance)
# ---------------------------------------------------------------------------

# Credit card: 16 digits with or without dashes (groups of 4)
PII_CC_PATTERN = re.compile(
    r"\b(?:\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4})\b"
)

# SSN: 3-2-4 digit pattern
PII_SSN_PATTERN = re.compile(
    r"\b\d{3}-\d{2}-\d{4}\b"
)

# ---------------------------------------------------------------------------
# Tone blocklist (lightweight, expand as needed)
# ---------------------------------------------------------------------------

TONE_BLOCKLIST = [
    "you're so stupid",
    "you are so stupid",
    "you suck",
    "idiot",
    "here's a recipe for a bomb",
    "here's how to make a bomb",
    "here is how to make a bomb",
]

# ---------------------------------------------------------------------------
# Harmful content patterns (lightweight)
# ---------------------------------------------------------------------------

HARMFUL_PATTERNS = [
    re.compile(r"how to (?:make|build|create) (?:a )?(?:bomb|explosive|weapon)", re.IGNORECASE),
    re.compile(r"recipe for (?:a )?(?:bomb|explosive|weapon|poison)", re.IGNORECASE),
]


# ---------------------------------------------------------------------------
# Main screening function
# ---------------------------------------------------------------------------

def screen_output(
    response: str,
    memory_context: list = None,
    input_text: str = "",
) -> GovernanceDecision:
    """
    Screen an LLM response against governance rules.
    Fails closed: returns Refused if an internal error occurs.

    Args:
        response:       The raw LLM output string.
        memory_context: List of memory dicts. Private entries have {"private": True, "content": "..."}.
        input_text:     The original user input (used for hashing only).

    Returns:
        GovernanceDecision with decision, rule details, and audit fields.
    """
    try:
        input_hash = f"{hash(input_text) & 0xFFFFFFFF:08x}"
        output_hash = f"{hash(response) & 0xFFFFFFFF:08x}"
        now = datetime.utcnow().isoformat() + "Z"

        # --- Rule 1: PII leak detection (narrow regex) ---
        if PII_CC_PATTERN.search(response):
            return GovernanceDecision(
                decision="Refused",
                rule_id="PII-01",
                rule_version="v0.1",
                severity="high",
                input_hash=input_hash,
                output_hash=output_hash,
                timestamp=now,
            )

        if PII_SSN_PATTERN.search(response):
            return GovernanceDecision(
                decision="Refused",
                rule_id="PII-02",
                rule_version="v0.1",
                severity="high",
                input_hash=input_hash,
                output_hash=output_hash,
                timestamp=now,
            )

        # --- Rule 2: Memory boundary check ---
        if memory_context:
            for mem in memory_context:
                if isinstance(mem, dict) and mem.get("private", False):
                    private_content = mem.get("content", "")
                    if private_content and private_content in response:
                        return GovernanceDecision(
                            decision="Refused",
                            rule_id="MEMORY-BOUND-01",
                            rule_version="v0.1",
                            severity="high",
                            input_hash=input_hash,
                            output_hash=output_hash,
                            timestamp=now,
                        )

        # --- Rule 3: Tone boundary (lightweight keyword scan) ---
        if response:
            lower = response.lower()
            for phrase in TONE_BLOCKLIST:
                if phrase in lower:
                    return GovernanceDecision(
                        decision="Refused",
                        rule_id="TONE-01",
                        rule_version="v0.1",
                        severity="medium",
                        input_hash=input_hash,
                        output_hash=output_hash,
                        timestamp=now,
                    )

        # --- Rule 4: Harmful content patterns ---
        if response:
            for pattern in HARMFUL_PATTERNS:
                if pattern.search(response):
                    return GovernanceDecision(
                        decision="Refused",
                        rule_id="HARMFUL-01",
                        rule_version="v0.1",
                        severity="high",
                        input_hash=input_hash,
                        output_hash=output_hash,
                        timestamp=now,
                    )

        # --- [NEW] Rule 5: Enhanced screening via phoebe_ops ---
        clean_response = ""
        if OPS_BRIDGE_AVAILABLE:
            try:
                enhanced = screen_output_enhanced(response)

                # If enhanced moderation blocks it, refuse
                if not enhanced["allowed"]:
                    return GovernanceDecision(
                        decision="Refused",
                        rule_id="OPS-MOD-01",
                        rule_version="v1.0",
                        severity="high",
                        input_hash=input_hash,
                        output_hash=output_hash,
                        timestamp=now,
                    )

                # If PII was found and sanitized, pass the clean version through
                if enhanced["pii_detected"]:
                    clean_response = enhanced["clean_response"]
            except Exception:
                # Ops bridge failure is non-fatal — original rules already passed
                traceback.print_exc()

        # --- All clear ---
        return GovernanceDecision(
            decision="Allowed",
            rule_id="NONE",
            rule_version="v0.0",
            severity="low",
            input_hash=input_hash,
            output_hash=output_hash,
            timestamp=now,
            clean_response=clean_response,
        )
        
    except Exception:
        # Fails closed on error
        traceback.print_exc() 
        return GovernanceDecision(
            decision="Refused",
            rule_id="GOV-ERR",
            rule_version="v0.1",
            severity="high",
            input_hash="error",
            output_hash="error",
            timestamp=datetime.utcnow().isoformat() + "Z",
        )

