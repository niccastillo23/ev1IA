"""Observability, structured tracing (spans), resource metrics, and log analytics.

Implements IL3.1 and IL3.2 using Python's standard library:
- Hierarchical ``span(nombre, padre=...)`` context manager (logging + trace tree).
- Request-scoped ``RequestTrace`` with unique ``request_id`` (``REQ-...``),
  wall-clock latency, CPU time, RSS memory (MB), and LLM token usage.
- Incremental JSON Lines persistence (``logs/traces.jsonl``) + readable text
  log with ``asctime`` (``logs/agent.log``).
- Aggregation utilities (p50, p95, error rate by type, bottleneck detection)
  shared by the benchmark script, log analyzer, and Streamlit dashboard.
"""

from __future__ import annotations

import contextvars
import json
import logging
import math
import resource
import sys
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from src.config import PROJECT_ROOT
from src.guardrails import detect_and_mask_pii

LOGS_DIR = PROJECT_ROOT / "logs"
TRACES_PATH = LOGS_DIR / "traces.jsonl"
TEXT_LOG_PATH = LOGS_DIR / "agent.log"

_CURRENT_TRACE: contextvars.ContextVar[Optional["RequestTrace"]] = contextvars.ContextVar(
    "current_trace", default=None
)

_LOGGER: Optional[logging.Logger] = None


def get_logger() -> logging.Logger:
    """Return a configured file + stream logger with ``asctime`` formatting."""
    global _LOGGER
    if _LOGGER is not None:
        return _LOGGER

    logger = logging.getLogger("seguros_express.observability")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(TEXT_LOG_PATH, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    _LOGGER = logger
    return logger


def get_memory_mb() -> float:
    """Return current process peak RSS memory in megabytes (macOS & Linux)."""
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return round(usage / (1024 * 1024), 2)
    return round(usage / 1024, 2)


def extract_token_usage(response: Any, prompt_text: str = "", answer_text: str = "") -> dict:
    """Extract input/output token counts from a LangChain AIMessage.

    Supports both LangChain ``usage_metadata`` (standard in v1), OpenAI/NIM
    ``response_metadata['token_usage']``, and Ollama ``response_metadata``
    (``prompt_eval_count`` / ``eval_count``). Falls back to a ~4 chars/token
    estimate when provider metadata is unavailable.
    """
    tokens_in = 0
    tokens_out = 0
    estimated = False

    usage = getattr(response, "usage_metadata", None)
    if isinstance(usage, dict):
        tokens_in = int(usage.get("input_tokens") or 0)
        tokens_out = int(usage.get("output_tokens") or 0)

    if tokens_in == 0 and tokens_out == 0:
        meta = getattr(response, "response_metadata", None) or {}
        if isinstance(meta, dict):
            token_usage = meta.get("token_usage") or {}
            if isinstance(token_usage, dict) and token_usage:
                tokens_in = int(token_usage.get("prompt_tokens") or 0)
                tokens_out = int(token_usage.get("completion_tokens") or 0)
            elif "prompt_eval_count" in meta or "eval_count" in meta:
                tokens_in = int(meta.get("prompt_eval_count") or 0)
                tokens_out = int(meta.get("eval_count") or 0)

    if tokens_in == 0 and tokens_out == 0 and (prompt_text or answer_text):
        tokens_in = max(1, len(prompt_text) // 4) if prompt_text else 0
        tokens_out = max(1, len(answer_text) // 4) if answer_text else 0
        estimated = True

    return {
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "tokens_total": tokens_in + tokens_out,
        "tokens_estimated": estimated,
    }


def classify_error(exc: Exception) -> str:
    """Classify an exception into a normalized observability error type."""
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    if "429" in msg or "rate limit" in msg or "too many requests" in msg:
        return "rate_limit_429"
    if "timeout" in name or "timeout" in msg or "timed out" in msg:
        return "timeout"
    if "connection" in name or "connection" in msg or "refused" in msg:
        return "connection_error"
    if "recursion" in name or "recursion" in msg:
        return "recursion_limit"
    return "runtime_error"


@dataclass
class SpanRecord:
    """Single timed operation inside a request trace."""

    name: str
    parent: Optional[str]
    duration_s: float
    status: str = "ok"
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "parent": self.parent,
            "duration_s": round(self.duration_s, 4),
            "status": self.status,
            "error": self.error,
            "metadata": self.metadata,
        }


@dataclass
class RequestTrace:
    """End-to-end observability trace for a single user request."""

    request_id: str
    query: str
    mode: str = "multi"
    provider: str = ""
    model: str = ""
    scenario: str = "interactive"
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    route: str = ""
    plan: list = field(default_factory=list)
    tools_used: list = field(default_factory=list)
    cache_hit: bool = False
    status: str = "ok"
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_total: int = 0
    tokens_estimated: bool = False
    total_duration_s: float = 0.0
    cpu_time_s: float = 0.0
    memory_mb: float = 0.0
    answer_length: int = 0
    pii_detected: list = field(default_factory=list)
    spans: list[SpanRecord] = field(default_factory=list)

    _t0: float = field(default_factory=time.perf_counter, repr=False)
    _cpu0: float = field(default_factory=time.process_time, repr=False)

    def add_tokens(self, usage: dict) -> None:
        self.tokens_in += int(usage.get("tokens_in") or 0)
        self.tokens_out += int(usage.get("tokens_out") or 0)
        self.tokens_total = self.tokens_in + self.tokens_out
        if usage.get("tokens_estimated"):
            self.tokens_estimated = True

    def finalize(self) -> None:
        self.total_duration_s = round(time.perf_counter() - self._t0, 4)
        self.cpu_time_s = round(time.process_time() - self._cpu0, 4)
        self.memory_mb = get_memory_mb()

    def to_dict(self) -> dict:
        masked_query, pii_found = detect_and_mask_pii(self.query)
        all_pii = sorted(set(self.pii_detected + pii_found))
        return {
            "request_id": self.request_id,
            "timestamp": self.timestamp,
            "mode": self.mode,
            "provider": self.provider,
            "model": self.model,
            "scenario": self.scenario,
            "query_masked": masked_query[:300],
            "query_length": len(self.query or ""),
            "answer_length": self.answer_length,
            "route": self.route,
            "plan": self.plan,
            "tools_used": self.tools_used,
            "cache_hit": self.cache_hit,
            "status": self.status,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "total_duration_s": self.total_duration_s,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "tokens_total": self.tokens_total,
            "tokens_estimated": self.tokens_estimated,
            "cpu_time_s": self.cpu_time_s,
            "memory_mb": self.memory_mb,
            "pii_detected": all_pii,
            "spans": [s.to_dict() for s in self.spans],
        }


def get_current_trace() -> Optional[RequestTrace]:
    """Return the active ``RequestTrace`` for the current context, if any."""
    return _CURRENT_TRACE.get()


def new_request_id() -> str:
    """Generate a compact traceable request ID, e.g. ``REQ-20261203-195501-a1b2``."""
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"REQ-{ts}-{uuid.uuid4().hex[:4]}"


def save_trace(trace: RequestTrace, path: Optional[Path] = None) -> dict:
    """Append a finalized trace to ``logs/traces.jsonl``."""
    target = path or TRACES_PATH
    payload = trace.to_dict()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return payload


@contextmanager
def trace_request(
    query: str,
    mode: str = "multi",
    provider: str = "",
    model: str = "",
    scenario: str = "interactive",
    persist: bool = True,
    traces_path: Optional[Path] = None,
):
    """Context manager for a full request trace (INICIO -> spans -> FIN)."""
    req_id = new_request_id()
    trace = RequestTrace(
        request_id=req_id,
        query=query,
        mode=mode,
        provider=provider,
        model=model,
        scenario=scenario,
    )
    logger = get_logger()
    masked_q, pii_found = detect_and_mask_pii(query)
    trace.pii_detected = pii_found
    logger.info(
        "INICIO solicitud %s mode=%s scenario=%s query=%r",
        req_id,
        mode,
        scenario,
        masked_q[:120],
    )

    token = _CURRENT_TRACE.set(trace)
    try:
        yield trace
    except Exception as exc:
        trace.status = "error"
        trace.error_type = classify_error(exc)
        trace.error_message = str(exc)[:300]
        logger.error(
            "ERROR solicitud %s error_type=%s detalle=%s",
            req_id,
            trace.error_type,
            trace.error_message,
        )
        raise
    finally:
        trace.finalize()
        logger.info(
            "FIN solicitud %s status=%s duracion=%.3fs tokens=%d cpu=%.3fs mem=%.1fMB",
            req_id,
            trace.status,
            trace.total_duration_s,
            trace.tokens_total,
            trace.cpu_time_s,
            trace.memory_mb,
        )
        _CURRENT_TRACE.reset(token)
        if persist:
            save_trace(trace, path=traces_path)


@contextmanager
def span(nombre: str, padre: Optional[str] = "solicitud", metadata: Optional[dict] = None):
    """Context manager that times an operation, logs it, and attaches it to the active trace."""
    logger = get_logger()
    active = _CURRENT_TRACE.get()
    req_id = active.request_id if active else "NO-REQ"
    inicio = time.perf_counter()
    status = "ok"
    err_str = None
    try:
        yield
    except Exception as exc:
        status = "error"
        err_str = f"{classify_error(exc)}: {exc}"[:200]
        logger.error(
            "req=%s span=%s padre=%s status=error detalle=%s",
            req_id,
            nombre,
            padre,
            err_str,
        )
        raise
    finally:
        duracion = time.perf_counter() - inicio
        logger.info(
            "req=%s span=%s padre=%s duracion=%.3fs status=%s",
            req_id,
            nombre,
            padre,
            duracion,
            status,
        )
        if active is not None:
            active.spans.append(
                SpanRecord(
                    name=nombre,
                    parent=padre,
                    duration_s=duracion,
                    status=status,
                    error=err_str,
                    metadata=dict(metadata or {}),
                )
            )


def load_traces(path: Optional[Path] = None) -> list[dict]:
    """Load all traces from a JSONL file."""
    target = path or TRACES_PATH
    if not target.exists():
        return []
    records = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def percentile(values: list[float], p: float) -> float:
    """Compute percentile ``p`` (0..100) using linear interpolation."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(float(ordered[0]), 4)
    k = (len(ordered) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(float(ordered[int(k)]), 4)
    d0 = ordered[f] * (c - k)
    d1 = ordered[c] * (k - f)
    return round(float(d0 + d1), 4)


def compute_metrics(traces: list[dict]) -> dict:
    """Aggregate observability metrics (latency p50/p95, errors, tokens, spans)."""
    total = len(traces)
    if total == 0:
        return {
            "total_requests": 0,
            "ok_count": 0,
            "error_count": 0,
            "blocked_count": 0,
            "error_rate_pct": 0.0,
            "blocked_rate_pct": 0.0,
            "cache_hit_rate_pct": 0.0,
            "latency_avg_s": 0.0,
            "latency_p50_s": 0.0,
            "latency_p95_s": 0.0,
            "latency_max_s": 0.0,
            "tokens_total": 0,
            "tokens_avg": 0.0,
            "tokens_in_avg": 0.0,
            "tokens_out_avg": 0.0,
            "cpu_avg_s": 0.0,
            "memory_peak_mb": 0.0,
            "errors_by_type": {},
            "span_stats": {},
            "bottleneck_span": None,
        }

    latencies = [float(t.get("total_duration_s", 0.0)) for t in traces]
    ok_count = sum(1 for t in traces if t.get("status") == "ok")
    error_count = sum(1 for t in traces if t.get("status") == "error")
    blocked_count = sum(1 for t in traces if t.get("status") == "blocked")
    cache_hits = sum(1 for t in traces if t.get("cache_hit"))

    errors_by_type: dict[str, int] = {}
    for t in traces:
        if t.get("status") in ("error", "blocked"):
            et = t.get("error_type") or t.get("status")
            errors_by_type[et] = errors_by_type.get(et, 0) + 1

    tokens_in_list = [int(t.get("tokens_in", 0)) for t in traces]
    tokens_out_list = [int(t.get("tokens_out", 0)) for t in traces]
    tokens_tot_list = [int(t.get("tokens_total", 0)) for t in traces]
    cpu_list = [float(t.get("cpu_time_s", 0.0)) for t in traces]
    mem_list = [float(t.get("memory_mb", 0.0)) for t in traces]

    # Per-span breakdown
    span_buckets: dict[str, list[float]] = {}
    for t in traces:
        for sp in t.get("spans") or []:
            name = sp.get("name", "unknown")
            span_buckets.setdefault(name, []).append(float(sp.get("duration_s", 0.0)))

    total_span_time = sum(sum(v) for v in span_buckets.values()) or 1e-9
    span_stats = {}
    for name, durs in span_buckets.items():
        span_sum = sum(durs)
        span_stats[name] = {
            "count": len(durs),
            "avg_s": round(span_sum / len(durs), 4),
            "p50_s": percentile(durs, 50),
            "p95_s": percentile(durs, 95),
            "max_s": round(max(durs), 4),
            "share_pct": round((span_sum / total_span_time) * 100.0, 2),
        }

    bottleneck_span = None
    if span_stats:
        bottleneck_span = max(span_stats.items(), key=lambda kv: kv[1]["share_pct"])[0]

    return {
        "total_requests": total,
        "ok_count": ok_count,
        "error_count": error_count,
        "blocked_count": blocked_count,
        "error_rate_pct": round((error_count / total) * 100.0, 2),
        "blocked_rate_pct": round((blocked_count / total) * 100.0, 2),
        "cache_hit_rate_pct": round((cache_hits / total) * 100.0, 2),
        "latency_avg_s": round(sum(latencies) / total, 4),
        "latency_p50_s": percentile(latencies, 50),
        "latency_p95_s": percentile(latencies, 95),
        "latency_max_s": round(max(latencies), 4),
        "tokens_total": sum(tokens_tot_list),
        "tokens_avg": round(sum(tokens_tot_list) / total, 1),
        "tokens_in_avg": round(sum(tokens_in_list) / total, 1),
        "tokens_out_avg": round(sum(tokens_out_list) / total, 1),
        "cpu_avg_s": round(sum(cpu_list) / total, 4),
        "memory_peak_mb": round(max(mem_list), 2) if mem_list else 0.0,
        "errors_by_type": errors_by_type,
        "span_stats": span_stats,
        "bottleneck_span": bottleneck_span,
    }
