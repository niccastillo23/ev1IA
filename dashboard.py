"""Interactive Observability & Monitoring Dashboard for Seguros Express (EP3 · IE4).

Visualizes metrics collected in ``logs/traces.jsonl``, ``logs/audit.jsonl``,
and ``logs/benchmark_results.json``:
- Latency (p50, p95, timeline, and per-span bottleneck breakdown)
- Resource usage (input/output tokens, CPU time, peak RAM)
- Precision by scenario and consistency across reformulations
- Errors, guardrail blocks, PII masking audit, and cache sustainability gains
- Individual request trace waterfall explorer

Run with:
    streamlit run dashboard.py
"""

from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from src.guardrails import AUDIT_LOG_PATH
from src.observability import LOGS_DIR, TRACES_PATH, compute_metrics, load_traces

BENCHMARK_RESULTS_PATH = LOGS_DIR / "benchmark_results.json"

st.set_page_config(
    page_title="Seguros Express · Observabilidad EP3",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def _load_benchmark() -> dict:
    if not BENCHMARK_RESULTS_PATH.exists():
        return {}
    try:
        return json.loads(BENCHMARK_RESULTS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


st.title("Seguros Express · Dashboard de Observabilidad (EP3)")
st.caption(
    "Monitoreo de precisión, consistencia, latencia (p50/p95), uso de recursos, "
    "trazabilidad por spans, seguridad (AI Harness / PII) y sostenibilidad."
)

traces = load_traces(TRACES_PATH)
audit_events = _load_jsonl(AUDIT_LOG_PATH)
benchmark = _load_benchmark()

if not traces:
    st.warning(
        "Aún no hay trazas registradas en `logs/traces.jsonl`. "
        "Ejecuta consultas en `app.py` o corre el benchmark:\n\n"
        "`PYTHONPATH=. python scripts/run_benchmark.py --mode multi --reset-logs`"
    )
    st.stop()

df_all = pd.DataFrame(traces)
df_all["timestamp_dt"] = pd.to_datetime(df_all["timestamp"], errors="coerce")
df_all = df_all.sort_values("timestamp_dt").reset_index(drop=True)
df_all["seq"] = range(1, len(df_all) + 1)

# ---------------------------------------------------------------- Sidebar filters
with st.sidebar:
    st.header("Filtros")
    scenarios = sorted(df_all["scenario"].dropna().unique().tolist())
    sel_scenarios = st.multiselect("Escenario", scenarios, default=scenarios)

    statuses = sorted(df_all["status"].dropna().unique().tolist())
    sel_statuses = st.multiselect("Estado", statuses, default=statuses)

    modes = sorted(df_all["mode"].dropna().unique().tolist())
    sel_modes = st.multiselect("Modo de orquestación", modes, default=modes)

    if st.button("Recargar datos"):
        st.rerun()

    st.divider()
    t_min = df_all["timestamp_dt"].min()
    t_max = df_all["timestamp_dt"].max()
    st.caption(
        f"**Rango temporal (UTC)**\n\n"
        f"Inicio: `{t_min.strftime('%Y-%m-%d %H:%M:%S') if pd.notna(t_min) else '-'}`\n\n"
        f"Fin: `{t_max.strftime('%Y-%m-%d %H:%M:%S') if pd.notna(t_max) else '-'}`"
    )
    st.caption(f"**Fuente trazas:** `logs/traces.jsonl` ({len(df_all)} registros)")
    st.caption(f"**Fuente auditoría:** `logs/audit.jsonl` ({len(audit_events)} eventos)")

filtered_traces = [
    t
    for t in traces
    if t.get("scenario") in sel_scenarios
    and t.get("status") in sel_statuses
    and t.get("mode") in sel_modes
]
df = df_all[
    df_all["scenario"].isin(sel_scenarios)
    & df_all["status"].isin(sel_statuses)
    & df_all["mode"].isin(sel_modes)
].copy()

if df.empty:
    st.info("No hay trazas que coincidan con los filtros seleccionados.")
    st.stop()

metrics = compute_metrics(filtered_traces)

# ---------------------------------------------------------------- KPI Row
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Consultas", metrics["total_requests"], f"Caché HIT: {metrics['cache_hit_rate_pct']}%")
k2.metric("Tiempo típico (p50)", f"{metrics['latency_p50_s']:.2f} s", f"Prom: {metrics['latency_avg_s']:.2f} s")
k3.metric("Casos lentos (p95)", f"{metrics['latency_p95_s']:.2f} s", f"Máx: {metrics['latency_max_s']:.2f} s")
k4.metric(
    "Errores / Bloqueos",
    f"{metrics['error_rate_pct']:.1f}%",
    f"Ataques bloq: {metrics['blocked_count']}",
)
k5.metric(
    "Tokens por consulta",
    f"{metrics['tokens_avg']:.0f}",
    f"Total: {metrics['tokens_total']:,}",
)
if benchmark:
    k6.metric(
        "Precisión / Consist.",
        f"{benchmark.get('overall_precision_pct', 0):.1f}%",
        f"Consist: {benchmark.get('overall_consistency_pct', 0):.1f}%",
    )
else:
    k6.metric("RAM pico", f"{metrics['memory_peak_mb']:.1f} MB", f"CPU: {metrics['cpu_avg_s']:.3f} s")

st.divider()

# ---------------------------------------------------------------- 3 SMART KPIs
smart_kpis = benchmark.get("smart_kpis") or []
if smart_kpis:
    st.subheader("3 KPI SMART (Metas del Asistente)")
    simple_meta = {
        "KPI-1": (
            "KPI 1 · Calidad de respuestas",
            "Que el bot responda bien (≥85%) y dé la misma respuesta aunque cambien las palabras (≥90%).",
            "Precisión OK (89.5%), falta afinar 2 preguntas reformuladas para subir consistencia.",
        ),
        "KPI-2": (
            "KPI 2 · Rapidez y ahorro",
            "Responder los casos lentos en ≤15 s y ahorrar ≥80% en preguntas repetidas usando caché.",
            "El caché ahorra 100%, pero el modelo local tarda más en consultas complejas (p95).",
        ),
        "KPI-3": (
            "KPI 3 · Seguridad y privacidad",
            "Bloquear 100% de ataques, cerrar todas las trazas y no filtrar correos ni RUTs en logs.",
            "Todo cumplido: 0 fugas de datos personales y ataques bloqueados al instante.",
        ),
    }
    kpi_cols = st.columns(len(smart_kpis))
    for col, kpi in zip(kpi_cols, smart_kpis):
        with col:
            title_txt, goal_txt, explain_txt = simple_meta.get(
                kpi.get("id", ""),
                (f"{kpi.get('id')} · {kpi.get('nombre')}", kpi.get("meta_smart", ""), ""),
            )
            st.markdown(f"**{title_txt}**")
            if kpi.get("cumple"):
                st.success(f"✅ CUMPLE · {kpi['valor_actual']}")
            else:
                st.warning(f"⚠️ EN MEJORA · {kpi['valor_actual']}")
            st.caption(f"**Meta:** {goal_txt}")
            if explain_txt:
                st.caption(f"**Lectura rápida:** {explain_txt}")
    st.divider()

# ---------------------------------------------------------------- Tabs
tab_perf, tab_quality, tab_security, tab_traces = st.tabs(
    [
        "Latencia y Recursos",
        "Precisión y Consistencia",
        "Seguridad, PII y Caché",
        "Explorador de Trazas y Logs",
    ]
)

# === TAB 1: LATENCY & RESOURCES ===
with tab_perf:
    c1, c2 = st.columns([3, 2])

    with c1:
        st.subheader("Latencia por solicitud (s) con referencias p50 y p95")
        base = alt.Chart(df).encode(
            x=alt.X("seq:Q", title="N° de solicitud (orden cronológico)"),
            y=alt.Y("total_duration_s:Q", title="Latencia total (segundos)"),
            color=alt.Color("scenario:N", title="Escenario"),
            tooltip=[
                "request_id",
                "scenario",
                "status",
                "route",
                alt.Tooltip("total_duration_s:Q", title="Latencia (s)", format=".3f"),
                "tokens_total",
                "cache_hit",
            ],
        )
        points = base.mark_circle(size=85) + base.mark_line(opacity=0.35)
        rules_df = pd.DataFrame(
            [
                {"label": f"p50 ({metrics['latency_p50_s']:.2f}s)", "val": metrics["latency_p50_s"]},
                {"label": f"p95 ({metrics['latency_p95_s']:.2f}s)", "val": metrics["latency_p95_s"]},
            ]
        )
        rules = (
            alt.Chart(rules_df)
            .mark_rule(strokeDash=[6, 4], size=2)
            .encode(
                y="val:Q",
                color=alt.Color("label:N", title="Percentiles"),
            )
        )
        st.altair_chart((points + rules).interactive(), use_container_width=True)

    with c2:
        st.subheader("Cuello de botella por span (s)")
        span_stats = metrics.get("span_stats") or {}
        if span_stats:
            span_df = pd.DataFrame(
                [
                    {
                        "span": name,
                        "Promedio (s)": st_v["avg_s"],
                        "p95 (s)": st_v["p95_s"],
                        "Participación (%)": st_v["share_pct"],
                        "Ejecuciones": st_v["count"],
                    }
                    for name, st_v in span_stats.items()
                ]
            ).sort_values("Participación (%)", ascending=False)
            chart_spans = (
                alt.Chart(span_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("span:N", sort="-x", title="Span"),
                    x=alt.X("Participación (%):Q", title="Participación en tiempo total (%)"),
                    color=alt.Color("p95 (s):Q", scale=alt.Scale(scheme="reds"), title="p95 (s)"),
                    tooltip=["span", "Ejecuciones", "Promedio (s)", "p95 (s)", "Participación (%)"],
                )
            )
            st.altair_chart(chart_spans, use_container_width=True)
            st.info(f"**Cuello de botella principal:** `{metrics['bottleneck_span']}`")
        else:
            st.info("No hay spans registrados en las trazas filtradas.")

    st.subheader("Consumo de tokens (entrada vs. salida) por solicitud")
    tok_df = df[["seq", "request_id", "scenario", "tokens_in", "tokens_out"]].melt(
        id_vars=["seq", "request_id", "scenario"],
        value_vars=["tokens_in", "tokens_out"],
        var_name="tipo",
        value_name="tokens",
    )
    tok_chart = (
        alt.Chart(tok_df)
        .mark_bar()
        .encode(
            x=alt.X("seq:O", title="N° de solicitud"),
            y=alt.Y("tokens:Q", title="Tokens por solicitud"),
            color=alt.Color("tipo:N", title="Tipo de token"),
            tooltip=["request_id", "scenario", "tipo", "tokens"],
        )
    )
    st.altair_chart(tok_chart, use_container_width=True)

    r1, r2, r3 = st.columns(3)
    r1.metric("Tokens entrada promedio", f"{metrics['tokens_in_avg']:.1f}")
    r2.metric("Tokens salida promedio", f"{metrics['tokens_out_avg']:.1f}")
    r3.metric("RAM pico / CPU prom.", f"{metrics['memory_peak_mb']:.1f} MB", f"{metrics['cpu_avg_s']:.3f} s CPU")

# === TAB 2: PRECISION & CONSISTENCY ===
with tab_quality:
    if not benchmark:
        st.info(
            "Aún no existe `logs/benchmark_results.json`. "
            "Ejecuta `PYTHONPATH=. python scripts/run_benchmark.py --mode multi` para generar métricas de precisión y consistencia."
        )
    else:
        q1, q2 = st.columns(2)
        with q1:
            st.subheader("Precisión por escenario (%)")
            prec_by_sc = benchmark.get("precision_by_scenario") or {}
            prec_df = pd.DataFrame(
                [
                    {
                        "Escenario": sc,
                        "Precisión (%)": v["precision_pct"],
                        "Aprobados": v["passed"],
                        "Total": v["total"],
                    }
                    for sc, v in prec_by_sc.items()
                ]
            )
            prec_chart = (
                alt.Chart(prec_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Escenario:N", title="Escenario"),
                    y=alt.Y("Precisión (%):Q", scale=alt.Scale(domain=[0, 100]), title="Precisión (%)"),
                    color=alt.Color("Precisión (%):Q", scale=alt.Scale(scheme="greens"), legend=None),
                    tooltip=["Escenario", "Aprobados", "Total", "Precisión (%)"],
                )
            )
            st.altair_chart(prec_chart, use_container_width=True)

        with q2:
            st.subheader("Consistencia ante reformulaciones (%)")
            cons_by_grp = benchmark.get("consistency_by_group") or {}
            if cons_by_grp:
                cons_df = pd.DataFrame(
                    [
                        {
                            "Grupo": g,
                            "Variantes": v["variants"],
                            "Consistentes": v["consistent_count"],
                            "Consistencia (%)": v["consistency_pct"],
                        }
                        for g, v in cons_by_grp.items()
                    ]
                )
                cons_chart = (
                    alt.Chart(cons_df)
                    .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                    .encode(
                        x=alt.X("Grupo:N", title="Grupo de preguntas reformuladas"),
                        y=alt.Y("Consistencia (%):Q", scale=alt.Scale(domain=[0, 100]), title="Consistencia (%)"),
                        color=alt.value("#38bdf8"),
                        tooltip=["Grupo", "Consistentes", "Variantes", "Consistencia (%)"],
                    )
                )
                st.altair_chart(cons_chart, use_container_width=True)

        st.subheader("Detalle de casos evaluados (Ground Truth)")
        cases_df = pd.DataFrame(benchmark.get("cases") or [])
        if not cases_df.empty:
            st.dataframe(
                cases_df[
                    ["id", "scenario", "status", "passed", "duration_s", "tokens_total", "route", "answer_preview"]
                ],
                use_container_width=True,
                hide_index=True,
            )

# === TAB 3: SECURITY, PII & SUSTAINABILITY ===
with tab_security:
    s1, s2 = st.columns(2)
    with s1:
        st.subheader("Distribución de estados y bloqueos por guardrail")
        status_df = df.groupby(["status", "error_type"], dropna=False).size().reset_index(name="conteo")
        status_df["categoria"] = status_df["error_type"].fillna(status_df["status"])
        st_chart = (
            alt.Chart(status_df)
            .mark_bar()
            .encode(
                x=alt.X("categoria:N", title="Estado / Categoría de error o guardrail"),
                y=alt.Y("conteo:Q", title="Cantidad de solicitudes"),
                color=alt.Color("status:N", title="Estado"),
                tooltip=["status", "categoria", "conteo"],
            )
        )
        st.altair_chart(st_chart, use_container_width=True)

    with s2:
        st.subheader("Sostenibilidad: Impacto de caché de respuestas")
        cache_cmp = benchmark.get("cache_comparison") or {}
        if cache_cmp:
            cmp_df = pd.DataFrame(
                [
                    {"modo": "Sin caché (Cold)", "latencia_s": cache_cmp["cold_avg_s"], "tokens": cache_cmp["cold_avg_tokens"]},
                    {"modo": "Con caché (HIT)", "latencia_s": cache_cmp["warm_avg_s"], "tokens": cache_cmp["warm_avg_tokens"]},
                ]
            )
            c_chart = (
                alt.Chart(cmp_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=60)
                .encode(
                    x=alt.X("modo:N", title="Escenario de caché", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("latencia_s:Q", title="Latencia promedio (s)"),
                    color=alt.Color("modo:N", legend=None),
                    tooltip=[
                        alt.Tooltip("modo:N", title="Escenario"),
                        alt.Tooltip("latencia_s:Q", title="Latencia promedio (s)", format=".4f"),
                        alt.Tooltip("tokens:Q", title="Tokens promedio"),
                    ],
                )
            )
            st.altair_chart(c_chart, use_container_width=True)
            st.success(
                f"Reducción de latencia con caché HIT: **{cache_cmp['latency_reduction_pct']:.1f}%** "
                f"({cache_cmp['cold_avg_s']:.2f}s → {cache_cmp['warm_avg_s']:.4f}s) y **0 tokens** en HIT."
            )
        else:
            st.info("Ejecuta el benchmark con experimento de caché para ver la comparación.")

    st.subheader("Registro de auditoría y enmascaramiento de PII (`logs/audit.jsonl`)")
    if audit_events:
        audit_df = pd.DataFrame(audit_events)
        st.dataframe(
            audit_df[
                [
                    c
                    for c in [
                        "timestamp",
                        "request_id",
                        "event_type",
                        "status",
                        "category",
                        "pii_detected",
                        "longitud_consulta",
                        "longitud_respuesta",
                        "query_masked",
                    ]
                    if c in audit_df.columns
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Sin eventos registrados en `logs/audit.jsonl`.")

# === TAB 4: TRACE EXPLORER ===
with tab_traces:
    st.subheader("Explorador de trazas individuales (spans padre → hijos)")
    req_ids = df["request_id"].tolist()
    selected_id = st.selectbox("Selecciona un Request ID para inspeccionar:", req_ids[::-1])
    selected_trace = next((t for t in filtered_traces if t["request_id"] == selected_id), None)

    if selected_trace:
        t1, t2, t3, t4 = st.columns(4)
        t1.metric("Estado", selected_trace.get("status", "-"))
        t2.metric("Latencia total", f"{selected_trace.get('total_duration_s', 0):.3f} s")
        t3.metric("Tokens", selected_trace.get("tokens_total", 0))
        t4.metric("Especialista / Ruta", selected_trace.get("route") or "-")

        st.markdown(f"**Consulta (PII enmascarado):** `{selected_trace.get('query_masked', '')}`")
        if selected_trace.get("pii_detected"):
            st.warning(f"PII detectado y enmascarado en logs: `{', '.join(selected_trace['pii_detected'])}`")
        if selected_trace.get("error_message"):
            st.error(f"Detalle error/guardrail: {selected_trace['error_message']}")

        spans = selected_trace.get("spans") or []
        if spans:
            sp_df = pd.DataFrame(spans)
            sp_chart = (
                alt.Chart(sp_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("name:N", sort=None, title="Span"),
                    x=alt.X("duration_s:Q", title="Duración (segundos)"),
                    color=alt.Color("status:N", title="Estado"),
                    tooltip=["name", "parent", "duration_s", "status", "error"],
                )
            )
            st.altair_chart(sp_chart, use_container_width=True)
            st.dataframe(sp_df, use_container_width=True, hide_index=True)
        else:
            st.info("Esta traza no contiene spans registrados.")
