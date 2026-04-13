"""
agent/phoebe.py — Main agent loop governance integration (PR 2 Part B + ops integration)

Wires the post-LLM governance gate and memory retrieval into the response path.
Non-bypassable: every LLM response passes through screen_output().
Fails closed: if governance errors, response is redacted.
Memory integration: retrieves typed context, partitions public/private, and injects safe prompts.
MLflow logging: optional, degrades gracefully if unavailable.

[NEW] Pre-LLM input screening: crisis detection and content moderation on user input
before it reaches the LLM, via phoebe_ops bridge.
"""

import json
import traceback
from time import perf_counter
from datetime import datetime

from governance.post_llm import screen_output, GovernanceDecision
from memory.memory_manager import MemoryManager

# Optional MLflow integration (degrades gracefully)
try:
    from middleware.mlflow_logging import log_governance_event
except Exception:
    log_governance_event = None

# [NEW] Optional ops_bridge for pre-LLM input screening
try:
    from governance.ops_bridge import screen_input, ops_available
    OPS_INPUT_SCREENING = True
except ImportError:
    OPS_INPUT_SCREENING = False


# Safe fallback response when governance refuses or errors
REDACTED_RESPONSE = "<REDACTED>"

# System prompt wrapper template for confidential context
CONFIDENTIAL_CONTEXT_WRAPPER = """
[CONFIDENTIAL CONTEXT]
The following information is PRIVATE. Use it to inform your answer, but DO NOT output it verbatim or reveal it directly to the user unless explicitly asked to retrieve it.
{memories}
"""

PUBLIC_CONTEXT_WRAPPER = """
[RELEVANT CONTEXT]
{memories}
"""


class PhoebeAgent:
    def __init__(self, memory_manager: MemoryManager, llm_client=None, model: str = "claude-3-opus-20240229"):
        self.memory = memory_manager
        self.client = llm_client
        self.model = model

    def process_message(
        self,
        user_input: str,
        correlation_id: str = None,
        user_id: str = "anonymous",
        session_id: str = "",
    ) -> str:
        """
        Main agent turn: screen input -> retrieve context -> prompt LLM -> gate response -> audit.
        """
        cid = correlation_id or f"req-{int(datetime.utcnow().timestamp())}"

        # ── [NEW] 0. Pre-LLM Input Screening ──
        if OPS_INPUT_SCREENING:
            try:
                input_screen = screen_input(
                    user_input,
                    user_id=user_id,
                    session_id=session_id,
                )

                # Crisis or hard-blocked content — return override, skip LLM entirely
                if not input_screen["proceed"]:
                    override = input_screen.get("override_response", "")
                    if override:
                        # Log the input screening event
                        screen_type = "crisis" if input_screen.get("crisis") else "moderation"
                        log_entry = {
                            "correlation_id": cid,
                            "stage": f"input_screen_{screen_type}",
                            "decision": "Blocked",
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                        }
                        print(json.dumps(log_entry))
                        return override
            except Exception:
                # Input screening failure is non-fatal — continue to LLM
                traceback.print_exc()

        # 1. Retrieve Context
        try:
            mem_result = self.memory.retrieve(user_input, limit=5)
            # Partitioned lists for prompt construction
            public_mems = mem_result.get("public", [])
            private_mems = mem_result.get("private", [])
            # Full audit trail for governance gate (contains {content, private: bool})
            memory_context_audit = mem_result.get("memory_context", [])
        except Exception:
            traceback.print_exc()
            public_mems = []
            private_mems = []
            memory_context_audit = []

        # 2. Build Prompt (injected context)
        system_context_block = ""
        
        if public_mems:
            formatted = "\n- ".join(public_mems)
            system_context_block += PUBLIC_CONTEXT_WRAPPER.format(memories=formatted)
        
        if private_mems:
            formatted = "\n- ".join(private_mems)
            system_context_block += CONFIDENTIAL_CONTEXT_WRAPPER.format(memories=formatted)

        # Build full prompt for Anthropic SDK (or mock)
        messages = [
            {"role": "user", "content": f"{system_context_block}\n\n{user_input}"}
        ]

        # 3. Call LLM (Stubbed - replace with self.client.messages.create(...) in prod)
        try:
            if self.client:
                response_obj = self.client.messages.create(
                    model=self.model,
                    max_tokens=1024,
                    messages=messages
                )
                raw_response = response_obj.content[0].text
            else:
                raw_response = f"I processed your request using {len(public_mems)} public and {len(private_mems)} private memories."
        except Exception:
            traceback.print_exc()
            return "I encountered an error processing your request."

        # 4. Apply Governance Gate (Critical: pass memory_context_audit)
        final_response = self.apply_governance(
            response=raw_response,
            memory_context=memory_context_audit,
            input_text=user_input,
            correlation_id=cid
        )

        return final_response

    def apply_governance(
        self,
        response: str,
        memory_context: list = None,
        input_text: str = "",
        correlation_id: str = None,
    ) -> str:
        """
        Apply post-LLM governance gate to a response.
        Non-bypassable: this function MUST be called before returning any
        LLM output to the user.

        Fails closed: if an internal error occurs, the response is redacted
        and the error is logged.
        """
        cid = correlation_id or "unknown"

        try:
            # Timing start
            start = perf_counter()
            
            # --- The Gate Call ---
            decision = screen_output(response, memory_context, input_text)
            
            latency_ms = round((perf_counter() - start) * 1000, 2)

            # Enforce Decision
            # [NEW] If PII was sanitized, use the clean version instead of original
            if decision.decision == "Allowed":
                if decision.clean_response:
                    final_response = decision.clean_response
                else:
                    final_response = response
            else:
                final_response = REDACTED_RESPONSE

            # Structured stdout log
            log_entry = {
                "correlation_id": cid,
                "stage": "governance_post_llm",
                "decision": decision.decision,
                "rule_id": decision.rule_id,
                "rule_version": decision.rule_version,
                "severity": decision.severity,
                "timestamp": decision.timestamp,
                "input_hash": decision.input_hash,
                "output_hash": decision.output_hash,
                "latency_ms": latency_ms,
                "pii_sanitized": bool(decision.clean_response),  # [NEW]
            }
            print(json.dumps(log_entry))

            # MLflow logging (optional)
            if log_governance_event is not None:
                try:
                    log_governance_event(
                        correlation_id=cid,
                        stage="governance_post_llm",
                        decision=decision.decision,
                        rule_id=decision.rule_id,
                        rule_version=decision.rule_version,
                        severity=decision.severity,
                        input_hash=decision.input_hash,
                        output_hash=decision.output_hash,
                        latency_ms=latency_ms,
                    )
                except Exception:
                    traceback.print_exc()

            return final_response

        except Exception:
            # Fails closed on internal governance error
            traceback.print_exc()
            return REDACTED_RESPONSE


__all__ = ["PhoebeAgent", "REDACTED_RESPONSE"]

