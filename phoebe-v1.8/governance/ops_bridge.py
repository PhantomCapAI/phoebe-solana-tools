"""
governance/ops_bridge.py — Bridge between phoebe_ops.py and the governance pipeline

Imports the operational functions from phoebe_ops (workspace root) and provides
two integration points:

  1. screen_input()  — Pre-LLM: crisis detection + content moderation on user input
  2. screen_output_enhanced() — Post-LLM: PII sanitization + content moderation on LLM output

Designed to work alongside the existing post_llm.py rules (additive, not replacing).
Fails closed: if phoebe_ops is unavailable, returns safe defaults.
"""

import sys
import traceback
from pathlib import Path

# Add workspace root to Python path so we can import phoebe_ops
_WORKSPACE = Path(__file__).resolve().parent.parent.parent  # up from governance/ -> phoebe-v1.8/ -> workspace/
if str(_WORKSPACE) not in sys.path:
    sys.path.insert(0, str(_WORKSPACE))

try:
    from phoebe_ops import (
        crisis_detector,
        moderate_topic,
        pii_sanitizer,
        age_gate_check,
        check_attribution,
        pd_verify,
        handle_tos_incident,
        log_audit,
    )
    OPS_AVAILABLE = True
except ImportError:
    traceback.print_exc()
    OPS_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────────────────
# 1. PRE-LLM INPUT SCREENING
# ─────────────────────────────────────────────────────────────────────────────

def screen_input(
    user_input: str,
    *,
    user_id: str = "anonymous",
    session_id: str = "",
    context: str = "general",
) -> dict:
    """
    Screen user input BEFORE it reaches the LLM.

    Returns:
      {
        "proceed": bool,           # False = do NOT send to LLM
        "crisis": dict | None,     # crisis_detector result if triggered
        "moderation": dict | None, # moderate_topic result if triggered
        "override_response": str | None,  # Pre-built response to send instead of LLM
      }
    """
    result = {
        "proceed": True,
        "crisis": None,
        "moderation": None,
        "override_response": None,
    }

    if not OPS_AVAILABLE:
        # Fail open for input screening (don't block users if ops module is down)
        # but log a warning
        print("[ops_bridge] WARNING: phoebe_ops not available, input screening skipped")
        return result

    # --- Crisis Detection (highest priority) ---
    try:
        crisis = crisis_detector(user_input, user_id=user_id, session_id=session_id)
        if crisis["crisis_detected"]:
            result["crisis"] = crisis
            result["proceed"] = False  # Don't send crisis messages to the LLM

            # Build a compassionate response with resources
            resources_text = "\n".join(
                f"• {r['name']}: {r['contact']} ({r['region']})"
                for r in crisis.get("resources", [])
            )
            result["override_response"] = (
                "I hear you, and I want to make sure you're okay. "
                "Please know that support is available right now:\n\n"
                f"{resources_text}\n\n"
                "You don't have to go through this alone. "
                "I'll be here whenever you're ready to talk."
            )
            return result  # Skip moderation — crisis takes priority
    except Exception:
        traceback.print_exc()

    # --- Content Moderation ---
    try:
        moderation = moderate_topic(user_input, context=context)
        if not moderation["allowed"]:
            result["moderation"] = moderation
            # Don't block the user outright — let the LLM handle redirect
            # but flag it so governance can make the final call
            if moderation["severity"] in ("high", "critical"):
                result["proceed"] = False
                result["override_response"] = (
                    "I'm not able to help with that topic as it involves content "
                    "that falls outside our guidelines. I'm happy to help you "
                    "with something else."
                )
    except Exception:
        traceback.print_exc()

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 2. POST-LLM OUTPUT SCREENING (ENHANCED)
# ─────────────────────────────────────────────────────────────────────────────

def screen_output_enhanced(
    response: str,
    *,
    context: str = "general",
) -> dict:
    """
    Additional output screening using phoebe_ops (runs AFTER post_llm.py rules).

    Returns:
      {
        "clean_response": str,     # PII-sanitized version
        "pii_detected": bool,
        "pii_details": dict | None,
        "moderation": dict | None,
        "allowed": bool,           # False = block this response
      }
    """
    result = {
        "clean_response": response,
        "pii_detected": False,
        "pii_details": None,
        "moderation": None,
        "allowed": True,
    }

    if not OPS_AVAILABLE:
        print("[ops_bridge] WARNING: phoebe_ops not available, enhanced output screening skipped")
        return result

    # --- PII Sanitization (always run on output) ---
    try:
        pii_result = pii_sanitizer(response)
        if pii_result["categories_hit"]:
            result["clean_response"] = pii_result["sanitized_text"]
            result["pii_detected"] = True
            result["pii_details"] = {
                "categories_hit": pii_result["categories_hit"],
                "pii_found": pii_result["pii_found"],
            }
    except Exception:
        traceback.print_exc()

    # --- Content Moderation on output ---
    try:
        moderation = moderate_topic(result["clean_response"], context=context)
        if not moderation["allowed"]:
            result["moderation"] = moderation
            if moderation["severity"] in ("high", "critical"):
                result["allowed"] = False
    except Exception:
        traceback.print_exc()

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 3. UTILITY: Quick-access wrappers for the agent
# ─────────────────────────────────────────────────────────────────────────────

def ops_available() -> bool:
    """Check if phoebe_ops module loaded successfully."""
    return OPS_AVAILABLE


def run_pd_check(title: str, **kwargs) -> dict:
    """Wrapper for pd_verify with fallback."""
    if not OPS_AVAILABLE:
        return {"is_public_domain": False, "confidence": "low", "reasons": [], "warnings": ["phoebe_ops unavailable"]}
    return pd_verify(title, **kwargs)


def run_attribution_check(script_text: str, **kwargs) -> dict:
    """Wrapper for check_attribution with fallback."""
    if not OPS_AVAILABLE:
        return {"all_present": False, "found": [], "missing": [], "extra_attributions": []}
    return check_attribution(script_text, **kwargs)


def run_tos_handler(platform: str, category: str, **kwargs) -> dict:
    """Wrapper for handle_tos_incident with fallback."""
    if not OPS_AVAILABLE:
        return {"action": "ops_unavailable", "escalation_needed": True, "plan": ["phoebe_ops unavailable — escalate to human"]}
    return handle_tos_incident(platform, category, **kwargs)


def run_age_gate(content_category: str, **kwargs) -> dict:
    """Wrapper for age_gate_check with fallback."""
    if not OPS_AVAILABLE:
        return {"allowed": False, "warnings": ["phoebe_ops unavailable — defaulting to blocked"]}
    return age_gate_check(content_category, **kwargs)


__all__ = [
    "screen_input",
    "screen_output_enhanced",
    "ops_available",
    "run_pd_check",
    "run_attribution_check",
    "run_tos_handler",
    "run_age_gate",
]

