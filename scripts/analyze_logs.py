"""Log & trace analyzer for root-cause detection and improvement mapping (IL3.2 / IE3, IE6).

Inspects ``logs/traces.jsonl``, ``logs/audit.jsonl``, and ``logs/agent.log`` to:
1. Detect latency bottlenecks by span (p50, p95, share of total time).
2. Flag latency anomalies (requests above p95 or 2x p50).
3. Verify trace completeness (every INICIO has a matching FIN in ``agent.log``).
4. Summarize errors and guardrail blocks by category.
5. Audit PII protection (checks that no raw email/RUT leaked into logs).
6. Map each finding to a concrete improvement and justifying metric (IE6).

Usage:
    PYTHONPATH=. python scripts/analyze_logs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.guardrails import AUDIT_LOG_PATH
from src.observability import TEXT_LOG_PATH, TRACES_PATH, compute_metrics, load_traces

_RAW_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]{2,}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_RAW_RUT_RE = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")


def check_incomplete_requests(log_path: Path = TEXT_LOG_PATH) -> list[str]:
    """Return request IDs that logged INICIO without a corresponding FIN."""
    if not log_path.exists():
        return []
    started = set()
    finished = set()
    for line in log_path.read_text(encoding="utf-8").splitlines():
        m_start = re.search(r"INICIO solicitud (REQ-[\w-]+)", line)
        if m_start:
            started.add(m_start.group(1))
        m_fin = re.search(r"FIN solicitud (REQ-[\w-]+)", line)
        if m_fin:
            finished.add(m_fin.group(1))
    return sorted(started - finished)


def check_pii_leaks(paths: list[Path]) -> dict:
    """Verify no unmasked emails (without '***') or raw RUTs exist in log files."""
    leaks = {"raw_emails": 0, "raw_ruts": 0}
    for path in paths:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for match in _RAW_EMAIL_RE.findall(text):
            if "***" not in match:
                leaks["raw_emails"] += 1
        leaks["raw_ruts"] += len(_RAW_RUT_RE.findall(text))
    return leaks


def analyze() -> dict:
    traces = load_traces(TRACES_PATH)
    metrics = compute_metrics(traces)
    incomplete = check_incomplete_requests(TEXT_LOG_PATH)
    pii_leaks = check_pii_leaks([TRACES_PATH, AUDIT_LOG_PATH, TEXT_LOG_PATH])

    p50 = metrics["latency_p50_s"]
    p95 = metrics["latency_p95_s"]
    anomalies = [
        {
            "request_id": t["request_id"],
            "scenario": t.get("scenario"),
            "duration_s": t["total_duration_s"],
            "tokens_total": t.get("tokens_total", 0),
            "status": t.get("status"),
        }
        for t in traces
        if t.get("total_duration_s", 0) > max(p95, p50 * 2.0) and p50 > 0
    ]

    findings = []
    if metrics["bottleneck_span"]:
        bn = metrics["bottleneck_span"]
        bn_stats = metrics["span_stats"][bn]
        findings.append(
            {
                "hallazgo": f"Cuello de botella en span '{bn}' ({bn_stats['share_pct']}% del tiempo, p95={bn_stats['p95_s']}s).",
                "mejora": "Activar caché de respuestas frecuentes (TTLCache), ajustar max_tokens y acortar contexto RAG.",
                "metrica": f"Latencia p95 del span '{bn}' y tokens promedio por solicitud.",
            }
        )
    if metrics["blocked_count"] > 0:
        findings.append(
            {
                "hallazgo": f"{metrics['blocked_count']} solicitudes bloqueadas por guardrails ({metrics['errors_by_type']}).",
                "mejora": "Auditar falsos positivos y registrar motivo exacto en audit.jsonl.",
                "metrica": "Tasa de rechazos por categoría de guardrail.",
            }
        )
    if metrics["error_count"] > 0:
        findings.append(
            {
                "hallazgo": f"{metrics['error_count']} errores en ejecución ({metrics['errors_by_type']}).",
                "mejora": "Aplicar reintentos con espera exponencial (run_with_backoff) y cola StatelessTaskQueue.",
                "metrica": "Frecuencia de errores por tipo y por minuto.",
            }
        )
    if incomplete:
        findings.append(
            {
                "hallazgo": f"{len(incomplete)} solicitudes sin línea FIN en agent.log: {incomplete[:5]}.",
                "mejora": "Asegurar bloques try/finally en trace_request y timeouts explícitos.",
                "metrica": "Ratio de solicitudes completadas vs. iniciadas.",
            }
        )
    if not findings:
        findings.append(
            {
                "hallazgo": "Sin errores ni solicitudes incompletas en la muestra analizada.",
                "mejora": "Mantener monitoreo continuo de p95 y realizar pruebas de carga concurrente.",
                "metrica": "Latencia p95 y tasa de errores.",
            }
        )

    summary = {
        "metrics": metrics,
        "incomplete_requests": incomplete,
        "latency_anomalies": anomalies,
        "pii_leaks": pii_leaks,
        "findings_to_improvements": findings,
    }

    print("\n=== Análisis de Logs y Trazabilidad (IL3.2 / IE3, IE6) ===")
    print(f"Total trazas analizadas: {metrics['total_requests']}")
    print(f"Latencia avg / p50 / p95: {metrics['latency_avg_s']:.3f}s / {p50:.3f}s / {p95:.3f}s")
    print(f"Errores: {metrics['error_count']} ({metrics['error_rate_pct']}%) | Bloqueos guardrail: {metrics['blocked_count']}")
    print(f"Solicitudes incompletas (sin FIN): {len(incomplete)}")
    print(f"Fugas de PII sin enmascarar: emails={pii_leaks['raw_emails']}, ruts={pii_leaks['raw_ruts']}")

    if metrics["span_stats"]:
        print("\nDesglose por span:")
        for name, st in sorted(metrics["span_stats"].items(), key=lambda kv: -kv[1]["share_pct"]):
            print(
                f"  - {name:28s}: n={st['count']:2d} | avg={st['avg_s']:.3f}s | "
                f"p95={st['p95_s']:.3f}s | {st['share_pct']:5.1f}% del tiempo"
            )

    print("\nHallazgos -> Mejoras justificadas (IE6):")
    for idx, item in enumerate(findings, 1):
        print(f"  {idx}. Hallazgo: {item['hallazgo']}")
        print(f"     Mejora:   {item['mejora']}")
        print(f"     Métrica:  {item['metrica']}")

    return summary


if __name__ == "__main__":
    analyze()
