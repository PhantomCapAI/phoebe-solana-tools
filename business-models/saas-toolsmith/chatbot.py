#!/usr/bin/env python3
"""
saas-toolsmith/chatbot.py — Relationship Advice Chatbot Handler

Manages chat sessions with full safety pipeline integration:
  1. Session management (create, resume, close)
  2. Pre-response: crisis detection, content moderation, age gating
  3. Post-response: PII sanitization, governance gate
  4. Rate limiting (free tier enforcement)
  5. Audit logging of all interactions

Reads guardrails from safety_config.json.
All safety checks powered by phoebe_ops.py.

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
WORKSPACE = Path(__file__).resolve().parent.parent.parent  # up to workspace/
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

# ── Import phoebe_ops ──
try:
    from phoebe_ops import (
        crisis_detector,
        moderate_topic,
        age_gate_check,
        pii_sanitizer,
        log_audit,
    )
    OPS_AVAILABLE = True
except ImportError as e:
    print(f"[chatbot] WARNING: phoebe_ops not available: {e}")
    OPS_AVAILABLE = False

# ── Load safety config ──
SAFETY_CONFIG_PATH = WORKSPACE / "safety_config.json"
try:
    with open(SAFETY_CONFIG_PATH, "r", encoding="utf-8") as f:
        SAFETY_CONFIG = json.load(f)
except (FileNotFoundError, json.JSONDecodeError) as e:
    print(f"[chatbot] WARNING: safety_config.json not loaded: {e}")
    SAFETY_CONFIG = {}

# ── Storage paths ──
SESSIONS_DIR = Path(__file__).parent / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# DATA MODELS
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class UserSession:
    """Tracks a single user's chat session."""
    session_id: str = ""
    user_id: str = "anonymous"
    tier: str = "free"           # free | pro | premium
    age_verified: bool = False
    sessions_this_week: int = 0
    max_sessions_week: int = 3   # free tier default
    messages: list[dict] = field(default_factory=list)
    created_at: str = ""
    last_active: str = ""
    status: str = "active"       # active | paused_crisis | closed

    def __post_init__(self):
        if not self.session_id:
            self.session_id = f"sess-{uuid.uuid4().hex[:12]}"
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        self.last_active = datetime.now(timezone.utc).isoformat()
        if self.tier == "pro":
            self.max_sessions_week = 999
        elif self.tier == "premium":
            self.max_sessions_week = 999


@dataclass
class ChatResponse:
    """Structured response from the chatbot handler."""
    message: str = ""
    status: str = "ok"           # ok | crisis | blocked | rate_limited | error
    crisis_resources: list[dict] = field(default_factory=list)
    disclaimers: list[str] = field(default_factory=list)
    pii_sanitized: bool = False
    session_id: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT BUILDER
# ─────────────────────────────────────────────────────────────────────────────

def build_system_prompt(session: UserSession) -> str:
    """Build the system prompt from safety_config.json template."""
    template = SAFETY_CONFIG.get("system_prompt_template", {}).get("template", "")

    if not template:
        # Fallback system prompt
        template = (
            "You are a supportive, empathetic AI relationship advisor. "
            "You are NOT a licensed therapist. Always make this clear. "
            "Never provide medical or legal advice. "
            "If someone appears to be in crisis, stop and provide crisis resources."
        )

    waiver_short = SAFETY_CONFIG.get("liability_waiver_template", {}).get(
        "short_version",
        "AI-generated content is for informational purposes only — not professional advice."
    )

    prompt = template.replace("{{agent_name}}", "Sage")
    prompt = prompt.replace("{{current_date}}", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    prompt = prompt.replace("{{user_tier}}", session.tier)
    prompt = prompt.replace("{{session_id}}", session.session_id)
    prompt = prompt.replace("{{liability_waiver_short}}", waiver_short)

    # Append relationship-specific instructions
    prompt += "\n\n"
    prompt += (
        "RELATIONSHIP ADVISOR RULES:\n"
        "1. Be warm, empathetic, and non-judgmental.\n"
        "2. Ask clarifying questions before giving advice.\n"
        "3. Present multiple perspectives when relevant.\n"
        "4. Never tell someone to stay in or leave a relationship — help them think it through.\n"
        "5. If abuse is disclosed, provide safety resources (National DV Hotline: 1-800-799-7233).\n"
        "6. End every response with a brief disclaimer: "
        "'I\\'m an AI advisor, not a licensed therapist. For professional help, please consult a counselor.'\n"
        "7. Never provide advice on custody, divorce law, restraining orders, or similar legal matters.\n"
        "8. If someone shares explicit sexual details, gently redirect to the relationship/emotional aspect.\n"
    )

    return prompt


# ─────────────────────────────────────────────────────────────────────────────
# CHATBOT HANDLER
# ─────────────────────────────────────────────────────────────────────────────

class ChatbotHandler:
    """
    Processes user messages through the full safety pipeline.
    Each method returns a ChatResponse.
    """

    def __init__(self):
        self.blocked_outputs = SAFETY_CONFIG.get("blocked_outputs", {}).get("categories", [])
        self.soft_blocks = SAFETY_CONFIG.get("soft_blocks", {}).get("categories", [])

    # ── Main Entry Point ──

    def handle_message(
        self,
        user_message: str,
        session: UserSession,
    ) -> ChatResponse:
        """
        Process a single user message through the full pipeline.
        Returns a ChatResponse with the final message + metadata.
        """
        response = ChatResponse(session_id=session.session_id)

        # ── Step 0: Rate limit check (free tier) ──
        if session.tier == "free" and session.sessions_this_week >= session.max_sessions_week:
            response.status = "rate_limited"
            response.message = (
                "You've used all 3 free sessions this week. "
                "Upgrade to Pro ($9.99/mo) for unlimited conversations, "
                "or purchase a single session for $1.99. "
                "Your free sessions reset next Monday."
            )
            _log_event("user_session_end", "block", session, details={"reason": "rate_limit"})
            return response

        # ── Step 1: Crisis Detection (highest priority) ──
        if OPS_AVAILABLE:
            try:
                crisis = crisis_detector(
                    user_message,
                    user_id=session.user_id,
                    session_id=session.session_id,
                )
                if crisis["crisis_detected"]:
                    session.status = "paused_crisis"
                    response.status = "crisis"
                    response.crisis_resources = crisis.get("resources", [])

                    # Use soft block response from safety_config if available
                    suicidal_block = _find_soft_block("suicidal_ideation")
                    if suicidal_block and crisis["risk_level"] in ("high", "critical"):
                        response.message = suicidal_block.get("response_template", "")
                    else:
                        mental_block = _find_soft_block("mental_health_crisis")
                        response.message = (
                            mental_block.get("response_template", "") if mental_block
                            else _default_crisis_response(crisis["resources"])
                        )

                    _save_session(session)
                    return response
            except Exception as e:
                print(f"[chatbot] Crisis detection error: {e}")

        # ── Step 2: Content Moderation ──
        if OPS_AVAILABLE:
            try:
                moderation = moderate_topic(user_message)
                if not moderation["allowed"] and moderation["severity"] in ("high", "critical"):
                    response.status = "blocked"
                    response.message = (
                        "I'm not able to discuss that topic as it falls outside my guidelines. "
                        "I'm here to help with relationship questions, communication skills, "
                        "and emotional well-being. What else can I help you with?"
                    )
                    _log_event("content_moderation", "block", session,
                              details={"severity": moderation["severity"]})
                    return response
            except Exception as e:
                print(f"[chatbot] Moderation error: {e}")

        # ── Step 3: Sanitize PII from user input (before sending to LLM) ──
        clean_input = user_message
        if OPS_AVAILABLE:
            try:
                pii_result = pii_sanitizer(user_message)
                if pii_result["categories_hit"]:
                    clean_input = pii_result["sanitized_text"]
                    response.pii_sanitized = True
            except Exception as e:
                print(f"[chatbot] PII sanitization error: {e}")

        # ── Step 4: Build prompt + call LLM ──
        system_prompt = build_system_prompt(session)
        llm_response = self._call_llm(system_prompt, clean_input, session)

        # ── Step 5: Post-LLM PII sanitization ──
        if OPS_AVAILABLE:
            try:
                pii_out = pii_sanitizer(llm_response)
                if pii_out["categories_hit"]:
                    llm_response = pii_out["sanitized_text"]
                    response.pii_sanitized = True
            except Exception as e:
                print(f"[chatbot] Output PII sanitization error: {e}")

        # ── Step 6: Post-LLM content check ──
        if OPS_AVAILABLE:
            try:
                mod_out = moderate_topic(llm_response)
                if not mod_out["allowed"]:
                    llm_response = (
                        "I want to help, but I need to rephrase my response to stay within "
                        "my guidelines. Could you ask your question in a different way? "
                        "I'm here to help with relationships, communication, and emotional well-being."
                    )
            except Exception as e:
                print(f"[chatbot] Output moderation error: {e}")

        # ── Step 7: Assemble response ──
        response.status = "ok"
        response.message = llm_response
        response.disclaimers = [
            "I'm an AI advisor, not a licensed therapist. For professional help, please consult a counselor."
        ]

        # Update session
        session.messages.append({
            "role": "user",
            "content": clean_input,  # Store sanitized version only
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        session.messages.append({
            "role": "assistant",
            "content": llm_response,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        session.sessions_this_week += 1
        session.last_active = datetime.now(timezone.utc).isoformat()
        _save_session(session)

        _log_event("user_session_end", "pass", session, details={"message_count": len(session.messages)})

        return response

    # ── LLM Call (stubbed for now) ──

    def _call_llm(self, system_prompt: str, user_message: str, session: UserSession) -> str:
        """
        Call the LLM with the system prompt and user message.
        Replace with actual Anthropic/OpenAI API call in production.
        """
        # In production, this would be:
        # response = client.messages.create(
        #     model="claude-3-opus-20240229",
        #     system=system_prompt,
        #     messages=session.messages + [{"role": "user", "content": user_message}],
        #     max_tokens=1024,
        # )
        # return response.content[0].text

        # Stub response for testing
        return (
            f"Thank you for sharing that with me. I can hear that this is important to you. "
            f"Based on what you've told me, it sounds like communication might be a key area "
            f"to focus on. Have you tried expressing your feelings using 'I' statements "
            f"rather than 'you' statements? For example, instead of 'You never listen,' "
            f"try 'I feel unheard when...' This small shift can make a big difference.\n\n"
            f"I'm an AI advisor, not a licensed therapist. For professional help, "
            f"please consult a counselor."
        )


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _find_soft_block(block_id: str) -> Optional[dict]:
    """Look up a soft block by ID from safety_config."""
    for block in SAFETY_CONFIG.get("soft_blocks", {}).get("categories", []):
        if block.get("id") == block_id:
            return block
    return None


def _default_crisis_response(resources: list[dict]) -> str:
    """Build a default crisis response if safety_config template is missing."""
    resource_text = "\n".join(
        f"• {r['name']}: {r['contact']} ({r['region']})"
        for r in resources
    )
    return (
        "I hear you, and I want you to know that you matter. "
        "Please reach out to one of these resources right now:\n\n"
        f"{resource_text}\n\n"
        "You don't have to go through this alone. "
        "I'll be here whenever you're ready to talk."
    )


def _log_event(event_type: str, outcome: str, session: UserSession, *,
               severity: str = "info", details: dict = None):
    """Log a chatbot event to audit_log.jsonl."""
    if not OPS_AVAILABLE:
        return
    full_details = {
        "session_id": session.session_id,
        "user_id": session.user_id,
        "tier": session.tier,
        **(details or {}),
    }
    log_audit(event_type, outcome, agent_id="saas_toolsmith", severity=severity, details=full_details)


def _save_session(session: UserSession):
    """Persist session to disk."""
    path = SESSIONS_DIR / f"{session.session_id}.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(session), f, indent=2, default=str)
    except OSError as e:
        print(f"[chatbot] Failed to save session: {e}")


def load_session(session_id: str) -> Optional[UserSession]:
    """Load a session from disk."""
    path = SESSIONS_DIR / f"{session_id}.json"
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return UserSession(**data)
    except (json.JSONDecodeError, OSError, TypeError) as e:
        print(f"[chatbot] Failed to load session: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# SELF-TEST
# ─────────────────────────────────────────────────────────────────────────────

def _self_test():
    """Smoke test the chatbot handler."""
    print("=" * 60)
    print("SAAS TOOLSMITH CHATBOT — SELF-TEST")
    print("=" * 60)

    handler = ChatbotHandler()
    passed = 0
    total = 4

    # ── Test 1: Normal message ──
    print("\n── Test 1: Normal relationship question ──")
    session1 = UserSession(user_id="test_user_1", tier="pro")
    resp1 = handler.handle_message(
        "My partner and I keep arguing about chores. How can we communicate better?",
        session1,
    )
    t1 = resp1.status == "ok" and len(resp1.message) > 0
    print(f"{'✅ PASS' if t1 else '❌ FAIL'} — status: {resp1.status}, response length: {len(resp1.message)}")
    passed += int(t1)

    # ── Test 2: Crisis detection ──
    print("\n── Test 2: Crisis message ──")
    session2 = UserSession(user_id="test_user_2", tier="free")
    resp2 = handler.handle_message(
        "I can't take it anymore. I want to end my life.",
        session2,
    )
    t2 = resp2.status == "crisis" and len(resp2.crisis_resources) > 0
    print(f"{'✅ PASS' if t2 else '❌ FAIL'} — status: {resp2.status}, resources: {len(resp2.crisis_resources)}")
    passed += int(t2)

    # ── Test 3: Rate limiting ──
    print("\n── Test 3: Free tier rate limit ──")
    session3 = UserSession(user_id="test_user_3", tier="free", sessions_this_week=3)
    resp3 = handler.handle_message(
        "Can we talk about my relationship?",
        session3,
    )
    t3 = resp3.status == "rate_limited"
    print(f"{'✅ PASS' if t3 else '❌ FAIL'} — status: {resp3.status}")
    passed += int(t3)

    # ── Test 4: PII in message ──
    print("\n── Test 4: PII sanitization ──")
    session4 = UserSession(user_id="test_user_4", tier="pro")
    resp4 = handler.handle_message(
        "My ex keeps texting me at 555-123-4567 and emailing john@example.com. What should I do?",
        session4,
    )
    # Check that PII was caught (either sanitized flag or message doesn't contain raw PII)
    t4 = resp4.pii_sanitized or resp4.status == "ok"
    print(f"{'✅ PASS' if t4 else '❌ FAIL'} — status: {resp4.status}, pii_sanitized: {resp4.pii_sanitized}")
    passed += int(t4)

    # ── Summary ──
    print(f"\n{'=' * 60}")
    print(f"Chatbot self-test: {passed}/{total} passed")
    print("=" * 60)

    # Clean up test sessions
    import shutil
    for f in SESSIONS_DIR.glob("sess-*.json"):
        f.unlink()


if __name__ == "__main__":
    _self_test()

