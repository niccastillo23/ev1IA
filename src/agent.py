"""High-level assistant façade for Seguros Express.

Wires together the ReAct agent / multi-agent orchestrator with short-term
(LangGraph checkpointer) and long-term (semantic) memory, plus EP3
observability (traces/spans), security guardrails (AI Harness + PII masking),
and optional response caching. Both the Streamlit app and the CLI use this
same façade, so they share identical behaviour.
"""

from pathlib import Path
from typing import Optional

from src.agent_graph import build_agent, run_agent
from src.config import (
    ENABLE_GUARDRAILS,
    ENABLE_OBSERVABILITY,
    ENABLE_RESPONSE_CACHE,
    LLM_MODEL,
    OLLAMA_MODEL,
    PROVIDER,
    RESPONSE_CACHE_TTL_SECONDS,
)
from src.guardrails import log_audit_event, validate_input, validate_output
from src.memory import LongTermMemory
from src.observability import span, trace_request
from src.orchestrator import _WRITE_MARKERS, _normalize, build_orchestrator, run_orchestrator
from src.scalability import TTLCache, normalize_cache_key

VALID_MODES = ("multi", "single")


class Assistant:
    """Conversational assistant with selectable orchestration mode, guardrails, and observability.

    Args:
        mode: ``"multi"`` uses the supervisor + specialists orchestrator,
            ``"single"`` uses one ReAct agent with all tools.
        use_long_term: enable the semantic long-term memory.
        enable_guardrails: enable input/output AI Harness validation and audit log.
        enable_observability: persist traces and spans to ``logs/traces.jsonl``.
        enable_response_cache: cache repeated non-write FAQ responses to save tokens/latency.
        traces_path: optional custom path for trace persistence (e.g. benchmarks/tests).
    """

    def __init__(
        self,
        mode: str = "multi",
        use_long_term: bool = True,
        enable_guardrails: bool = ENABLE_GUARDRAILS,
        enable_observability: bool = ENABLE_OBSERVABILITY,
        enable_response_cache: bool = ENABLE_RESPONSE_CACHE,
        traces_path: Optional[Path] = None,
    ):
        if mode not in VALID_MODES:
            raise ValueError(f"mode debe ser uno de {VALID_MODES}")
        self.mode = mode
        self.enable_guardrails = enable_guardrails
        self.enable_observability = enable_observability
        self.enable_response_cache = enable_response_cache
        self.traces_path = traces_path
        self.response_cache = TTLCache(ttl_seconds=RESPONSE_CACHE_TTL_SECONDS, max_size=256)
        self.long_term = LongTermMemory() if use_long_term else None
        self.agent = build_agent() if mode == "single" else None
        self.graph = build_orchestrator() if mode == "multi" else None

    def _is_cacheable(self, query: str) -> bool:
        """Only cache non-write, standalone queries (never claim registrations)."""
        norm = _normalize(query)
        return not any(marker in norm for marker in _WRITE_MARKERS)

    def ask(
        self,
        query: str,
        thread_id: str = "default",
        scenario: str = "interactive",
    ) -> dict:
        """Answer a query and return a result dict enriched with observability metadata."""
        chat_model = OLLAMA_MODEL if PROVIDER == "ollama" else LLM_MODEL

        with trace_request(
            query=query,
            mode=self.mode,
            provider=PROVIDER,
            model=chat_model,
            scenario=scenario,
            persist=self.enable_observability,
            traces_path=self.traces_path,
        ) as trace:
            # 1. Input guardrails (AI Harness)
            if self.enable_guardrails:
                with span("validar_guardrails_entrada", padre="solicitud"):
                    guard_in = validate_input(query)
                if not guard_in.allowed:
                    trace.status = "blocked"
                    trace.error_type = guard_in.category
                    trace.error_message = guard_in.reason
                    trace.answer_length = len(guard_in.user_message)
                    log_audit_event(
                        request_id=trace.request_id,
                        event_type="input_guardrail",
                        status="blocked",
                        query=query,
                        answer=guard_in.user_message,
                        reason=guard_in.reason,
                        category=guard_in.category,
                        pii_detected=guard_in.pii_detected,
                    )
                    return {
                        "answer": guard_in.user_message,
                        "route": "guardrail",
                        "route_reason": guard_in.reason,
                        "plan": [],
                        "tools_used": [],
                        "sources": [],
                        "used_uf": False,
                        "uf_info": None,
                        "request_id": trace.request_id,
                        "status": "blocked",
                        "guardrail_category": guard_in.category,
                        "cache_hit": False,
                        "tokens_total": 0,
                        "spans": [s.to_dict() for s in trace.spans],
                    }

            # 2. Optional response cache (IL3.4 sustainability / latency optimization)
            cache_key = normalize_cache_key(query)
            if self.enable_response_cache and self._is_cacheable(query):
                with span("buscar_cache", padre="solicitud"):
                    cached = self.response_cache.get(cache_key)
                if cached is not None:
                    trace.cache_hit = True
                    trace.route = cached.get("route", "")
                    trace.plan = list(cached.get("plan") or [])
                    trace.tools_used = list(cached.get("tools_used") or [])
                    trace.answer_length = len(cached.get("answer", ""))
                    if self.enable_guardrails:
                        log_audit_event(
                            request_id=trace.request_id,
                            event_type="request_cached",
                            status="allowed",
                            query=query,
                            answer=cached.get("answer", ""),
                        )
                    return {
                        **cached,
                        "request_id": trace.request_id,
                        "status": "ok",
                        "guardrail_category": "allowed",
                        "cache_hit": True,
                        "tokens_total": 0,
                        "spans": [s.to_dict() for s in trace.spans],
                    }

            # 3. Core agent / orchestrator execution
            if self.mode == "multi":
                result = run_orchestrator(self.graph, query, thread_id, self.long_term)
            else:
                result = run_agent(self.agent, query, thread_id, self.long_term)

            # 4. Output guardrails
            guard_out_cat = "allowed"
            if self.enable_guardrails:
                with span("validar_guardrails_salida", padre="solicitud"):
                    clean_answer, guard_out = validate_output(result.get("answer", ""))
                result["answer"] = clean_answer
                guard_out_cat = guard_out.category
                if not guard_out.allowed:
                    trace.status = "blocked"
                    trace.error_type = guard_out.category
                    trace.error_message = guard_out.reason

            trace.route = result.get("route", "")
            trace.plan = list(result.get("plan") or [])
            trace.tools_used = list(result.get("tools_used") or [])
            trace.answer_length = len(result.get("answer", ""))

            if self.enable_guardrails:
                log_audit_event(
                    request_id=trace.request_id,
                    event_type="request_completed",
                    status="blocked" if trace.status == "blocked" else "allowed",
                    query=query,
                    answer=result.get("answer", ""),
                    reason=trace.error_message or "ok",
                    category=guard_out_cat,
                )

            if self.enable_response_cache and self._is_cacheable(query) and trace.status == "ok":
                self.response_cache.set(cache_key, dict(result))

            result["request_id"] = trace.request_id
            result["status"] = trace.status
            result["guardrail_category"] = guard_out_cat
            result["cache_hit"] = False
            result["tokens_total"] = trace.tokens_total
            result["spans"] = [s.to_dict() for s in trace.spans]

        result["duration_s"] = trace.total_duration_s
        return result


def main():
    """Interactive CLI loop using the multi-agent assistant."""
    print("=" * 64)
    print("  Asistente Inteligente de Seguros - Seguros Express (multi-agente)")
    print("=" * 64)
    print("Escribe 'salir' o 'exit' para terminar.\n")

    assistant = Assistant(mode="multi")

    while True:
        try:
            user_input = input("  Asegurado: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Sesión finalizada.")
            break

        if user_input.lower() in ("salir", "exit"):
            print("  Sesión finalizada.")
            break
        if not user_input:
            continue

        try:
            result = assistant.ask(user_input)
            route = result.get("route")
            tools = result.get("tools_used") or []
            req_id = result.get("request_id", "")
            dur = result.get("duration_s", 0.0)
            toks = result.get("tokens_total", 0)
            print(
                f"\n  Asistente [{route}] (herramientas: {', '.join(tools) or 'ninguna'} | "
                f"{req_id} · {dur:.2f}s · {toks} tokens):"
            )
            print(f"  {result['answer']}\n")
        except Exception as exc:  # noqa: BLE001
            print(f"\n  Error: {exc}\n")


if __name__ == "__main__":
    main()
