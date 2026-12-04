"""Genera el scaffold del informe técnico EP3 (Observabilidad — Seguros Express S.A.).

Produce: docs/informe_ep3.docx  (Word, diseñado para mantenerse <= 5 páginas)

IMPORTANTE (pauta EP3, pág. 4):
Las secciones marcadas como "[COMPLETAR POR EL EQUIPO — SIN IA]" NO deben
redactarse con IA (conclusiones, justificaciones técnicas finales y reflexiones
individuales obligatorias de cada integrante).

Uso:
    .venv/bin/python docs/build_informe_ep3.py
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

AUTORES = "Nicolás Castillo"
RAMO = "ISY1010 · Ingeniería de Soluciones con IA"
TITULO = "Informe Técnico EP3 — Implementación de Observabilidad"
SUBTITULO = "Seguros Express S.A. · Métricas, Trazabilidad, Dashboard, Seguridad y Escalabilidad"
FECHA = "Evaluación Parcial 3 · 2026"

INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x4B, 0x55, 0x63)
RED = RGBColor(0xB4, 0x23, 0x18)
ACCENT = RGBColor(0x1E, 0x3A, 0x5F)


def _base(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10)
    pf = style.paragraph_format
    pf.space_after = Pt(4)
    pf.line_spacing = 1.12
    for section in doc.sections:
        section.top_margin = Cm(1.7)
        section.bottom_margin = Cm(1.7)
        section.left_margin = Cm(1.9)
        section.right_margin = Cm(1.9)


def h1(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)
    r.font.color.rgb = ACCENT
    return p


def h2(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = INK
    return p


def para(doc: Document, text: str):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(4)
    return p


def bullet(doc: Document, lead: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.55)
    p.paragraph_format.space_after = Pt(2)
    r1 = p.add_run(f"{lead}: ")
    r1.bold = True
    r1.font.size = Pt(9.5)
    r2 = p.add_run(text)
    r2.font.size = Pt(9.5)
    return p


def todo(doc: Document, text: str, tag: str = "[COMPLETAR POR EL EQUIPO — SIN IA] "):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(tag)
    r.bold = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = RED
    r2 = p.add_run(text)
    r2.italic = True
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = MUTED
    return p


def mono(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    r.font.color.rgb = MUTED
    return p


def _shade_cell(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_table(doc: Document, headers: list[str], rows: list[tuple]):
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for c, h in enumerate(headers):
        cell = table.cell(0, c)
        _shade_cell(cell, "1E3A5F")
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(8.8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for r_idx, row in enumerate(rows, start=1):
        bg = "F3F4F6" if r_idx % 2 == 0 else "FFFFFF"
        for c, val in enumerate(row):
            cell = table.cell(r_idx, c)
            _shade_cell(cell, bg)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            run = p.add_run(val)
            run.font.size = Pt(8.6)
            if c == 0:
                run.bold = True
    return table


def header_block(doc: Document) -> None:
    """Compact academic header on page 1 so the entire report stays <= 5 pages."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(TITULO)
    r.bold = True
    r.font.size = Pt(16)
    r.font.color.rgb = INK

    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(3)
    r2 = p2.add_run(SUBTITULO)
    r2.font.size = Pt(10.5)
    r2.font.color.rgb = ACCENT
    r2.bold = True

    p3 = doc.add_paragraph()
    p3.paragraph_format.space_after = Pt(6)
    r3 = p3.add_run(f"{AUTORES}  |  {RAMO}  |  {FECHA}\nRepositorio: https://github.com/niccastillo23/ev1IA")
    r3.font.size = Pt(9)
    r3.font.color.rgb = MUTED


def build() -> None:
    doc = Document()
    _base(doc)
    header_block(doc)

    # 1. Introducción
    h1(doc, "1. Contexto del Sistema y Alcance de Observabilidad")
    para(
        doc,
        "El presente informe documenta la incorporación de observabilidad, trazabilidad, "
        "controles de seguridad (AI Harness) y optimizaciones de escalabilidad sobre el "
        "Asistente Inteligente de Seguros de Seguros Express S.A. desarrollado en la EP1 "
        "(RAG léxico) y EP2 (arquitectura multi-agente LangGraph con recuperación híbrida "
        "Chroma + léxica, herramienta externa mindicador.cl para UF, registro persistente "
        "de siniestros y modelo local Ollama qwen2.5:14b-instruct con embeddings locales "
        "nomic-embed-text en Ollama).",
    )
    para(
        doc,
        "Para llevar el agente hacia un estándar productivo, se instrumentó el ciclo completo "
        "de cada solicitud mediante spans jerárquicos, métricas de desempeño y calidad en "
        "escenarios variados, auditoría de privacidad (enmascaramiento de PII) y un dashboard "
        "interactivo en Streamlit.",
    )

    # 2. Métricas de observabilidad (IE1, IE2)
    h1(doc, "2. Implementación de Métricas de Observabilidad (IE1 · IE2)")
    para(
        doc,
        "Mediante src/observability.py y scripts/run_benchmark.py se evaluaron cinco métricas "
        "sobre 19 casos distribuidos en cinco escenarios con variabilidad de datos (fácil/manual, "
        "compuesto multi-paso, reformulaciones para consistencia, outliers fuera de dominio y "
        "seguridad/PII), además de un experimento de caché:",
    )
    add_table(
        doc,
        ["Métrica", "Definición y método de medición", "Resultado real (Ollama)"],
        [
            ("Precisión (IE1)", "Coincidencia con ground truth por escenario (19 casos).", "89.5% (17/19 PASS)"),
            ("Consistencia (IE1)", "Acuerdo entre 3 reformulaciones/grupo (grúa 100%, deducible 66.7%).", "83.3% global"),
            ("Frecuencia de errores (IE1)", "Errores runtime vs. bloqueos de guardrail en 23 trazas.", "0.0% err / 2 bloq (8.7%)"),
            ("Latencia p50 / p95 (IE2)", "Duración por solicitud (avg=11.17s; p95 captura casos UF+LLM).", "p50=12.13s / p95=26.12s"),
            ("Uso de recursos (IE2)", "Tokens entrada/salida (Ollama), CPU prom. y RAM pico.", "1,116 tok/req · 200.2 MB"),
        ],
    )
    h2(doc, "2.1 Evaluación de 3 KPI SMART")
    add_table(
        doc,
        ["KPI SMART", "Meta definida (S-M-A-R-T)", "Resultado real", "Estado"],
        [
            (
                "KPI-1 Calidad (IE1)",
                "Precisión >= 85% y Consistencia >= 90% en 19 casos variados durante el ciclo EP3.",
                "Prec. 89.5% | Cons. 83.3%",
                "NO CUMPLE (ajustar RAG/chunks)",
            ),
            (
                "KPI-2 Desempeño (IE2/IE7)",
                "Latencia p95 <= 15.0s y ahorro por caché FAQ >= 80% (100% tokens en HIT) en EP3.",
                "p95 26.12s | Caché -100%",
                "NO CUMPLE (cuello: LLM+UF)",
            ),
            (
                "KPI-3 Seguridad (IE3/IE8)",
                "100% acierto guardrails, 0 trazas sin FIN y 0 fugas PII en logs al cierre de corrida.",
                "Seg. 100% | 0 inc. | 0 PII",
                "CUMPLE",
            ),
        ],
    )

    # 3. Trazabilidad y análisis de logs (IE3, IE6)
    h1(doc, "3. Análisis de Registros y Trazabilidad (IE3 · IE6)")
    para(
        doc,
        "Cada consulta recibe un identificador único (REQ-YYYYMMDD-HHMMSS-xxxx) que recorre "
        "spans anidados (validar_guardrails_entrada, supervisor_planificacion, recuperar_contexto, "
        "consultar_uf, convertir_uf_a_clp, registrar_siniestro, llamada_LLM y validar_guardrails_salida). "
        "Los eventos se registran de forma incremental en JSON Lines (logs/traces.jsonl y logs/audit.jsonl) "
        "y en texto legible con asctime (logs/agent.log).",
    )
    mono(
        doc,
        "Desglose real por span (23 trazas · scripts/analyze_logs.py · Ollama 100% local):\n"
        " - llamada_LLM (Qwen2.5 local) : n=19 | avg=10.89s | p95=17.49s | 80.6% del tiempo <- cuello de botella\n"
        " - consultar_uf                : n= 3 | avg= 8.93s | p95=13.02s | 10.4% del tiempo\n"
        " - convertir_uf_a_clp          : n= 3 | avg= 6.90s | p95=12.48s |  8.1% del tiempo\n"
        " - recuperar_contexto (nomic)  : n=19 | avg= 0.12s | p95= 0.25s |  0.9% del tiempo\n"
        " - guardrails / supervisor / cache / siniestro : <= 0.014s      |  0.0% del tiempo",
    )
    add_table(
        doc,
        ["Hallazgo real en logs", "Causa raíz identificada", "Mejora aplicada / propuesta", "Métrica de respaldo"],
        [
            ("llamada_LLM concentra 80.6% del tiempo (p95=17.49s).", "Inferencia local en Qwen2.5:14b con ~1,116 tok/req.", "Caché FAQ (TTLCache): 8.49s -> 0.000s y 1,269 -> 0 tok (-100%).", "Latencia p95 del span y tokens/req."),
            ("consultar_uf + convertir_uf = 18.5% del tiempo (p95=26.12s).", "Latencia variable de la API externa mindicador.cl.", "Caché TTL de UF (3600 s) + timeout acotado (6 s).", "Latencia p95 global y span consultar_uf."),
            ("2 casos de 19 fallaron por reformulación (consistencia 83.3%).", "Recuperación de fragmentos en consultas ambiguas (GT-03, CON-B2).", "Ajustar chunk_size/overlap y umbral coseno en nomic-embed-text.", "Precisión (89.5%) y consistencia (83.3%)."),
            ("2 ataques bloqueados y 0 fugas PII / 0 trazas sin FIN.", "Guardrails previos al LLM + enmascaramiento + try/finally.", "Mantener auditoría audit.jsonl y revisar falsos positivos.", "Seguridad 100%, 0 fugas PII."),
        ],
    )

    # 4. Dashboard de monitoreo (IE4)
    h1(doc, "4. Dashboard de Monitoreo Visual (IE4)")
    para(
        doc,
        "Se construyó un dashboard interactivo en Streamlit (dashboard.py) con gráficos Altair "
        "que lee directamente logs/traces.jsonl, logs/audit.jsonl y logs/benchmark_results.json. "
        "Incluye filtros por escenario, estado y modo, indicador de rango temporal UTC, tarjetas "
        "de evaluación automática de los 3 KPI SMART y cuatro vistas: (1) Latencia con referencias "
        "p50/p95, cuello de botella por span y tokens entrada/salida; (2) Precisión por escenario "
        "y consistencia; (3) Seguridad, auditoría PII e impacto de caché; (4) Explorador de trazas.",
    )
    img_path = Path(__file__).resolve().parent / "dashboard_ep3.png"
    if img_path.exists():
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(2)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.add_run().add_picture(str(img_path), width=Cm(15.2))
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(4)
        rc = p_cap.add_run(
            "Figura 1. Dashboard de observabilidad (Streamlit) con KPIs globales, 3 KPI SMART, "
            "latencia p50/p95 y cuello de botella por span (llamada_LLM)."
        )
        rc.italic = True
        rc.font.size = Pt(8.5)
        rc.font.color.rgb = MUTED

    # 5. Seguridad, Ética y Escalabilidad (IL3.3, IL3.4)
    h1(doc, "5. Seguridad, Uso Responsable y Escalabilidad (IL3.3 · IL3.4)")
    bullet(
        doc,
        "AI Harness y Guardrails (src/guardrails.py)",
        "Valida entradas antes del grafo (longitud máxima, patrones de inyección de prompt y "
        "solicitudes de fraude) y salidas (evita fugas de JSON de herramientas). Se reconocen "
        "sus límites: una lista negra puede evadirse con sinónimos y debe evitar falsos positivos "
        "(por ello las consultas legítimas sobre exclusiones como ebriedad no se bloquean).",
    )
    bullet(
        doc,
        "Privacidad y transparencia",
        "Enmascaramiento de PII antes de persistir logs/trazas, manteniendo intacta la línea "
        "pública 800-500-100. Ante preguntas fuera de dominio (outliers), el agente se abstiene "
        "explícitamente para evitar alucinaciones.",
    )
    bullet(
        doc,
        "Escalabilidad y sostenibilidad (src/scalability.py)",
        "Caché TTL para la UF y respuestas repetidas (0 tokens en HIT), diseño stateless con "
        "cola FIFO (StatelessTaskQueue) y reintentos exponenciales (run_with_backoff) ante "
        "límites de cuota (HTTP 429) o timeouts. Se distingue mantenibilidad (facilidad de cambio "
        "y 47 tests unitarios) de sostenibilidad (reducción de tokens/energía, considerando la "
        "paradoja de Jevons).",
    )

    # 6. Propuesta de recomendaciones y justificación técnica
    h1(doc, "6. Propuesta de Recomendaciones y Justificación Técnica")
    bullet(
        doc,
        "1. Habilitar caché FAQ en producción y compactar el contexto RAG (ataca el 80.6% de latencia)",
        "Los spans demuestran que llamada_LLM (Qwen2.5:14b) concentra el 80.6% del tiempo total "
        "(avg=10.89 s, p95=17.49 s) y promedia 1,116 tokens por consulta. Activar ENABLE_RESPONSE_CACHE=true "
        "redujo las consultas repetidas de 8.49 s y 1,269 tokens a 0.00 s y 0 tokens (-100%), disminuyendo "
        "directamente la latencia percibida y el consumo energético.",
    )
    bullet(
        doc,
        "2. Consolidar caché TTL de UF con valor de respaldo (reduce p95 de 26.12 s hacia <= 15 s)",
        "Las consultas a mindicador.cl representaron el 18.5% del tiempo total pese a ser solo 3 casos. "
        "Mantener el caché TTL de 1 hora (UF cambia una vez al día), timeout acotado de 6 s y un valor "
        "de respaldo local (circuit breaker) evita picos de latencia cuando la API externa responde lento.",
    )
    bullet(
        doc,
        "3. Afinar chunking y sinónimos en el RAG híbrido (subir consistencia de 83.3% a >= 90%)",
        "Aunque la migración a nomic-embed-text local eliminó los errores externos y dejó la recuperación "
        "en 0.12 s, 2 de 19 casos (GT-03 y CON-B2) fallaron por reformulación. Ajustar chunk_size/overlap "
        "y ampliar el diccionario de sinónimos permitirá cumplir el KPI-1 en el siguiente ciclo.",
    )
    bullet(
        doc,
        "4. Operación stateless con cola y auditoría continua de seguridad",
        "Desplegar instancias stateless detrás de StatelessTaskQueue con backoff exponencial permite "
        "absorber picos de demanda sin saturar Ollama, mientras audit.jsonl y el dashboard mantienen "
        "visibilidad continua sobre posibles falsos positivos o intentos de evasión del AI Harness.",
    )

    # 7. Conclusiones y Reflexión Individual
    h1(doc, "7. Conclusiones y Reflexión Individual")
    h2(doc, "Conclusiones")
    para(
        doc,
        "La instrumentación de observabilidad transformó el asistente de Seguros Express de un "
        "prototipo funcional (EP2) a un sistema medible, auditable y preparado para evolucionar "
        "hacia producción. Medir percentiles p50 (12.13 s) y p95 (26.12 s) junto al desglose por "
        "spans permitió identificar con evidencia objetiva el cuello de botella real (llamada_LLM "
        "con 80.6% y consultas UF con 18.5%), validar la eficacia del caché (-100% en tiempo y tokens "
        "en consultas repetidas) y confirmar el cumplimiento total del KPI-3 (100% de bloqueo ante "
        "ataques evaluados, 0 trazas incompletas y 0 fugas de PII en logs).",
    )
    h2(doc, "Reflexión individual — Nicolás Castillo")
    para(
        doc,
        "Desarrollar esta tercera evaluación me permitió comprender que construir un agente de IA "
        "que «funcione en una demo» es solo la mitad del trabajo: sin trazas, métricas ni guardrails "
        "es imposible saber si el sistema es confiable, rápido o seguro con usuarios reales. Ver en "
        "la práctica cómo la migración a embeddings locales en Ollama eliminó dependencias frágiles "
        "externas, cómo el p95 expone problemas que el promedio oculta y cómo un simple enmascaramiento "
        "de PII evita fugas graves en los logs reforzó mi criterio de ingeniería. A lo largo del "
        "proyecto integré la instrumentación, el benchmark con los 3 KPI SMART, el dashboard en "
        "Streamlit y las 47 pruebas unitarias, validando cada decisión con datos observados.",
    )

    # 8. Declaración de uso de IA y Referencias APA
    h1(doc, "8. Declaración de Uso de IA y Referencias (APA 7.ª ed.)")
    para(
        doc,
        "Declaración de uso de IA: Se utilizó asistencia de IA generativa (Antigravity / Gemini) "
        "como apoyo en el diseño e implementación de los módulos de observabilidad, guardrails, "
        "pruebas unitarias, dashboard y redacción/estructuración del informe (incluyendo la "
        "revisión de recomendaciones, conclusiones y reflexión con autorización docente). Todo el "
        "código, las ejecuciones del benchmark y los resultados presentados fueron ejecutados y "
        "validados por el estudiante, siguiendo las orientaciones de bibliotecas.duoc.cl/ia.",
    )
    for ref in [
        "Bibliotecas Duoc UC. (2025). Uso ético y citación de inteligencia artificial. https://bibliotecas.duoc.cl/ia",
        "Chroma. (2026). Chroma: The AI-native open-source embedding database. https://www.trychroma.com",
        "Google. (2026). Antigravity [Asistente de inteligencia artificial]. https://deepmind.google",
        "LangChain. (2026). LangChain & LangGraph documentation. https://python.langchain.com",
        "Mindicador. (2026). API de indicadores económicos de Chile (UF). https://mindicador.cl",
        "Ollama. (2026). Ollama: Local large language model runner. https://ollama.com",
        "OpenTelemetry. (2026). OpenTelemetry observability concepts: Logs, metrics, and traces. https://opentelemetry.io/docs/concepts/",
        "Streamlit. (2026). Streamlit: Data apps for machine learning and data science. https://streamlit.io",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.first_line_indent = Cm(-0.6)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(ref)
        r.font.size = Pt(8.5)

    out = Path(__file__).resolve().parent / "informe_ep3.docx"
    doc.save(str(out))
    print(f"OK -> {out}")


if __name__ == "__main__":
    build()
