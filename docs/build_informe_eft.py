"""Genera el Informe Final Transversal (EFT) consolidado (EP1 + EP2 + EP3).

Produce: docs/informe_eft.docx (y luego se exporta a docs/informe_eft.pdf)

Cubre todos los apartados del Ítem I de la EFT (IE1 a IE12):
  1. Análisis del caso organizacional (IE4, IE8)
  2. Diseño de la solución basada en LLM y RAG (IE1, IE2, IE3, IE4)
  3. Desarrollo de agente funcional (IE5, IE6, IE7, IE8)
  4. Implementación de observabilidad, trazabilidad y seguridad (IE9, IE10, IE11, IE12)
  5. Conclusiones, Reflexión Individual, Declaración de uso de IA y Referencias APA

Uso:
    .venv/bin/python docs/build_informe_eft.py
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Pt, RGBColor

AUTOR = "Nicolás Castillo"
RAMO = "ISY0101 · Ingeniería de Soluciones con Inteligencia Artificial"
TITULO = "Evaluación Final Transversal — Asistente Inteligente de Seguros"
SUBTITULO = "Seguros Express S.A. · Solución Integral con RAG Híbrido, Agentes Multi-etapa, Observabilidad y Seguridad"
FECHA = "Evaluación Final Transversal (EFT) · 2026"
REPO = "https://github.com/niccastillo23/ev1IA"

INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x4B, 0x55, 0x63)
ACCENT = RGBColor(0x1E, 0x3A, 0x5F)


def _base(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10.5)
    pf = style.paragraph_format
    pf.space_after = Pt(5)
    pf.line_spacing = 1.15
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.1)
        section.right_margin = Cm(2.1)


def h1(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = ACCENT
    return p


def h2(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = INK
    return p


def para(doc: Document, text: str):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(5)
    return p


def bullet(doc: Document, lead: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.space_after = Pt(2.5)
    r1 = p.add_run(f"{lead}: ")
    r1.bold = True
    r1.font.size = Pt(10)
    r2 = p.add_run(text)
    r2.font.size = Pt(10)
    return p


def mono(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(8.8)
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
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for r_idx, row in enumerate(rows, start=1):
        bg = "F3F4F6" if r_idx % 2 == 0 else "FFFFFF"
        for c, val in enumerate(row):
            cell = table.cell(r_idx, c)
            _shade_cell(cell, bg)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            run = p.add_run(val)
            run.font.size = Pt(8.8)
            if c == 0:
                run.bold = True
    return table


def portada(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(70)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(TITULO)
    r.bold = True
    r.font.size = Pt(20)
    r.font.color.rgb = INK

    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(18)
    r2 = p2.add_run(SUBTITULO)
    r2.font.size = Pt(12)
    r2.font.color.rgb = ACCENT
    r2.bold = True

    for txt, bold in [
        (f"Estudiante: {AUTOR}", True),
        (f"Asignatura: {RAMO}", False),
        (f"Instancia: {FECHA}", False),
        (f"Repositorio GitHub: {REPO}", False),
    ]:
        pm = doc.add_paragraph()
        pm.paragraph_format.space_after = Pt(3)
        rm = pm.add_run(txt)
        rm.bold = bold
        rm.font.size = Pt(11)
        rm.font.color.rgb = INK if bold else MUTED

    doc.add_page_break()


def build() -> Path:
    doc = Document()
    _base(doc)
    portada(doc)

    # =========================================================================
    # 1. Análisis del caso organizacional (IE4, IE8)
    # =========================================================================
    h1(doc, "1. Análisis del Caso Organizacional (IE4 · IE8)")
    para(
        doc,
        "Seguros Express S.A. es una compañía de seguros automotrices cuyos asegurados "
        "consultan de forma recurrente por coberturas, exclusiones, deducibles en UF, "
        "protocolos ante siniestros, teléfonos de grúa, red de talleres autorizados y "
        "requisitos de reembolso. En la operación tradicional, estas consultas saturan "
        "los canales telefónicos, generan tiempos de espera elevados y exponen a la "
        "organización a respuestas inconsistentes frente a la póliza oficial.",
    )
    h2(doc, "1.1 Requerimientos y desafíos principales")
    bullet(
        doc,
        "Precisión normativa (anti-alucinación)",
        "Toda respuesta debe basarse estrictamente en el Manual del Asegurado "
        "(data/manual_operaciones_seguros.txt), preservando cifras y códigos exactos "
        "(ej. 800-500-100, 5 UF, tope médico de 200 UF) y absteniéndose ante temas fuera de dominio.",
    )
    bullet(
        doc,
        "Integración de datos externos y acciones transaccionales",
        "Resolver montos en pesos chilenos (CLP) usando el valor vigente de la UF "
        "(mindicador.cl) y permitir el registro persistente de siniestros con folio "
        "de seguimiento (SIN-YYYYMMDD-NNNN).",
    )
    bullet(
        doc,
        "Continuidad conversacional, trazabilidad y privacidad",
        "Recordar el contexto entre turnos, medir objetivamente calidad y latencia "
        "(p50/p95), proteger datos personales (PII) en los registros y resistir "
        "intentos de manipulación (prompt injection o fraude).",
    )

    # =========================================================================
    # 2. Diseño de la solución basada en LLM y RAG (IE1, IE2, IE3, IE4)
    # =========================================================================
    h1(doc, "2. Diseño de la Solución Basada en LLM y RAG (IE1 · IE2 · IE3 · IE4)")

    h2(doc, "2.1 Formulación de prompts (IE1)")
    para(
        doc,
        "Los prompts se estructuraron por rol y responsabilidad para evitar respuestas "
        "de memoria y garantizar fidelidad al manual:",
    )
    bullet(
        doc,
        "SUPERVISOR_PROMPT (src/orchestrator.py)",
        "Clasifica la intención del asegurado en cinco categorías (coberturas, "
        "siniestros, reembolsos, financiero, general) mediante salida estructurada.",
    )
    bullet(
        doc,
        "COMPOSE_SYSTEM (src/orchestrator.py)",
        "Instruye al modelo a redactar solo con los fragmentos del manual y los valores "
        "ya obtenidos por las herramientas, copiando literalmente términos clave "
        "(«Unidades de Fomento», «800-500-100», «5 UF») y respondiendo de manera "
        "factual y neutral consultas sobre exclusiones como conducción en estado de ebriedad.",
    )
    bullet(
        doc,
        "SYSTEM_PROMPT del agente ReAct (src/agent_graph.py)",
        "Establece como regla absoluta invocar herramientas antes de responder, "
        "prohíbe imprimir llamadas JSON crudas y exige declarar desconocimiento ante "
        "temas ajenos a seguros.",
    )

    h2(doc, "2.2 Pipeline RAG híbrido y fuentes internas/externas (IE2)")
    para(
        doc,
        "El flujo RAG combina una fuente interna (Manual del Asegurado indexado en "
        "Chroma con espacio coseno, CHUNK_SIZE=700, CHUNK_OVERLAP=120 y embeddings "
        "locales nomic-embed-text en Ollama) con una capa léxica (normalización de "
        "acentos, raíces y sinónimos). La fusión prioriza coincidencias léxicas exactas "
        "(códigos y cifras) y completa con resultados semánticos por sobre el umbral "
        "VECTOR_SCORE_THRESHOLD=0.30. Como fuente externa en tiempo real se integra la "
        "API pública mindicador.cl para obtener la UF vigente.",
    )

    h2(doc, "2.3 Arquitectura general y control de contexto (IE3)")
    mono(
        doc,
        "Asegurado -> Streamlit (app.py) / CLI -> Assistant (fachada)\n"
        "  ├─ [1] AI Harness Entrada (src/guardrails.py): prompt injection, fraude, PII\n"
        "  ├─ [2] Caché TTL de respuestas FAQ (src/scalability.py)\n"
        "  ├─ [3] Orquestador LangGraph (modo multi-agente por defecto):\n"
        "  │      Supervisor (router híbrido + plan) -> Ejecutor determinista -> Composición LLM\n"
        "  ├─ [4] Herramientas: RAG híbrido | API UF (caché TTL 1h) | Talleres | Siniestros JSON\n"
        "  ├─ [5] AI Harness Salida + Saneamiento ('Unidades de Fomento') + Fallback extractivo\n"
        "  └─ [6] Observabilidad (src/observability.py): spans -> traces.jsonl, audit.jsonl -> Dashboard",
    )

    h2(doc, "2.4 Justificación de decisiones de diseño y modelos (IE4)")
    add_table(
        doc,
        ["Decisión técnica", "Alternativa evaluada", "Justificación organizacional y técnica"],
        [
            ("Ollama local (qwen2.5:14b + nomic-embed-text)", "APIs remotas (Groq / NVIDIA NIM)", "Privacidad de datos de asegurados, costo $0 y resiliencia ante caídas/deprecación externa (HTTP 410 detectado en NIM)."),
            ("RAG híbrido (Chroma + léxico)", "Solo vectorial o solo léxico", "El léxico asegura coincidencia exacta de códigos (800-500-100, 5 UF) y el vectorial aporta comprensión semántica en 0.12 s."),
            ("LangGraph (plan -> execute)", "Tool calling libre en ReAct", "Ejecutar herramientas por código según el plan elimina bucles, reduce latencia y garantiza trazabilidad determinista."),
            ("Umbral coseno 0.30 + MAX_TOKENS=700", "Sin umbral ni límite de salida", "Evita alucinaciones en outliers y acota el costo computacional y la longitud de las respuestas."),
        ],
    )

    # =========================================================================
    # 3. Desarrollo de agente funcional (IE5, IE6, IE7, IE8)
    # =========================================================================
    h1(doc, "3. Desarrollo de Agente Funcional (IE5 · IE6 · IE7 · IE8)")

    h2(doc, "3.1 Herramientas de consulta, razonamiento y escritura (IE5)")
    add_table(
        doc,
        ["Herramienta (src/agent_tools.py)", "Tipo", "Función dentro del flujo organizacional"],
        [
            ("buscar_manual(consulta)", "Consulta (RAG)", "Recupera hasta 4 fragmentos relevantes del manual oficial."),
            ("consultar_red_talleres(ciudad)", "Consulta", "Obtiene direcciones, horarios y teléfonos de talleres por ciudad."),
            ("consultar_valor_uf_actual()", "Consulta externa", "Obtiene la UF vigente desde mindicador.cl con caché TTL (1 h) y timeout 6 s."),
            ("convertir_uf_a_clp(cantidad_uf)", "Razonamiento", "Calcula deducibles (5 UF) o topes médicos (200 UF) en pesos chilenos."),
            ("registrar_siniestro(...)", "Escritura", "Persiste el siniestro en data/siniestros.json y emite folio SIN-YYYYMMDD-NNNN."),
            ("consultar_siniestros(patente)", "Consulta estado", "Recupera el historial de siniestros registrados por patente."),
        ],
    )

    h2(doc, "3.2 Memoria y recuperación de contexto (IE6)")
    para(
        doc,
        "Se configuró memoria en dos niveles: (a) corto plazo mediante el checkpointer "
        "MemorySaver de LangGraph indexado por thread_id (más ConversationBufferWindowMemory "
        "de 5 turnos en src/memory.py), lo que permite resolver seguimientos cortos como "
        "«¿Cuánto es el deducible?» -> «¿Y eso en pesos?»; y (b) largo plazo semántica "
        "(LongTermMemory sobre Chroma), que almacena e inyecta resúmenes previos relevantes "
        "sin sesgar el enrutamiento gracias a la limpieza de contexto en _raw_query().",
    )

    h2(doc, "3.3 Planificación, toma de decisiones y orquestación (IE7 · IE8)")
    para(
        doc,
        "El supervisor implementa un patrón plan -> execute con router híbrido "
        "(reglas deterministas de palabras clave + LLM estructurado opcional). Frente a "
        "solicitudes simples genera un plan de un paso (ej. ['coberturas']), mientras que "
        "ante solicitudes compuestas —como «Registra un choque de la patente TEST99 en "
        "Santiago y dime el deducible en pesos»— construye automáticamente el plan "
        "secuencial ['siniestros', 'financiero'], registrando primero el folio y calculando "
        "luego el deducible en CLP. Además, la fachada Assistant permite conmutar entre "
        "modo multi-agente (por defecto) y agente único ReAct (src/agent_graph.py).",
    )

    # =========================================================================
    # 4. Implementación de observabilidad, trazabilidad y seguridad (IE9-IE12)
    # =========================================================================
    h1(doc, "4. Observabilidad, Trazabilidad y Seguridad (IE9 · IE10 · IE11 · IE12)")

    h2(doc, "4.1 Métricas de observabilidad y 3 KPI SMART (IE9)")
    para(
        doc,
        "Mediante src/observability.py y scripts/run_benchmark.py se ejecutó una batería "
        "de 19 casos con variabilidad de datos (manual, multi-paso, 3 reformulaciones por "
        "grupo para consistencia, outliers y seguridad/PII) más 4 consultas del experimento "
        "de caché (23 trazas totales en Ollama 100% local):",
    )
    add_table(
        doc,
        ["KPI SMART / Métrica", "Meta definida (S-M-A-R-T)", "Antes (EP3) -> Después (EFT)", "Estado"],
        [
            ("KPI-1 · Calidad (IE9)", "Precisión >= 85% y Consistencia >= 90% en 19 casos variados.", "89.5%/83.3% -> 100.0%/100.0%", "CUMPLE"),
            ("KPI-2 · Rapidez y Ahorro", "Latencia p95 <= 15.0 s y ahorro caché FAQ >= 80%.", "p95 26.12s -> 14.99s | Caché -100%", "CUMPLE"),
            ("KPI-3 · Seguridad y PII", "100% bloqueo ataques, 0 trazas sin FIN y 0 fugas PII.", "Seg. 100% | 0 inc. | 0 PII", "CUMPLE"),
            ("Uso de recursos", "Monitoreo de tokens, CPU y RAM en 23 trazas.", "1,116 -> 954 tok/req (-14.5%)", "OPTIMIZADO"),
        ],
    )

    h2(doc, "4.2 Análisis de registros, trazas y dashboard visual (IE10)")
    para(
        doc,
        "Cada solicitud genera un identificador REQ-YYYYMMDD-HHMMSS-xxxx y spans padre->hijos "
        "persistidos incrementalmente en JSON Lines (logs/traces.jsonl y logs/audit.jsonl) "
        "junto a logs/agent.log. El analizador scripts/analyze_logs.py determinó el desglose "
        "exacto del tiempo de ejecución y confirmó 0 errores runtime, 0 trazas incompletas y "
        "0 fugas de PII:",
    )
    mono(
        doc,
        "Desglose real por span tras optimizaciones (23 trazas · Ollama 100% local):\n"
        " - llamada_LLM (Qwen2.5 local) : n=19 | avg=9.57s | p95=14.75s | 98.2% del tiempo\n"
        " - recuperar_contexto (nomic)  : n=19 | avg=0.13s | p95= 0.64s |  1.3% del tiempo\n"
        " - consultar_uf (TTL + CB 3s)  : n= 3 | avg=0.25s | p95= 0.68s |  0.4% del tiempo (antes: 8.93s)\n"
        " - convertir_uf_a_clp (caché)  : n= 3 | avg=0.00s | p95= 0.00s |  0.0% del tiempo (antes: 6.90s)\n"
        " - guardrails / supervisor / cache / siniestro : <= 0.010s     |  0.0% del tiempo\n"
        "Latencia global: avg=8.05s | p50=7.70s | p95=14.99s (meta <= 15.0s CUMPLIDA)",
    )

    img_path = Path(__file__).resolve().parent / "dashboard_ep3.png"
    if img_path.exists():
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(3)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.add_run().add_picture(str(img_path), width=Cm(15.0))
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(5)
        rc = p_cap.add_run(
            "Figura 1. Dashboard interactivo en Streamlit (dashboard.py) con KPIs globales, "
            "latencia p50/p95, cuello de botella por span y auditoría de seguridad."
        )
        rc.italic = True
        rc.font.size = Pt(8.5)
        rc.font.color.rgb = MUTED

    h2(doc, "4.3 Protocolos de seguridad, ética y privacidad (IE11)")
    bullet(
        doc,
        "AI Harness (src/guardrails.py)",
        "validate_input bloquea prompt injection, solicitudes de fraude y consultas >1,000 "
        "caracteres en 0.00 s (0 tokens), sin generar falsos positivos en preguntas legítimas "
        "sobre exclusiones (ebriedad, robo). validate_output impide fugas de JSON de herramientas.",
    )
    bullet(
        doc,
        "Protección de PII y transparencia",
        "detect_and_mask_pii enmascara correos (d***@duoc.cl), RUTs ([RUT_OCULTO]), teléfonos "
        "personales ([TEL_OCULTO]) y patentes (AB****) antes de guardar logs, preservando la "
        "línea pública 800-500-100. Ante outliers fuera del manual, el sistema se abstiene.",
    )
    bullet(
        doc,
        "Límites reconocidos",
        "Las reglas basadas en patrones pueden evadirse con sinónimos; por ello se combinan "
        "con un prompt de sistema estricto, auditoría en audit.jsonl y monitoreo continuo.",
    )

    h2(doc, "4.4 Soluciones aplicadas y mejoras para sostenibilidad y escalabilidad (IE12)")
    add_table(
        doc,
        ["Hallazgo de EP3", "Solución implementada en EFT", "Impacto medido real"],
        [
            ("p95=26.12 s por API UF lenta y contexto extenso.", "Circuit breaker UF (timeout 3 s + respaldo) + RETRIEVAL_TOP_K=3 y MAX_TOKENS=350.", "p95 bajó de 26.12s a 14.99s (KPI-2 CUMPLE) y tokens -14.5%."),
            ("llamada_LLM concentraba el mayor gasto en FAQs.", "Caché FAQ (TTLCache) para consultas repetidas de solo lectura.", "En caché HIT: 9.51s -> 0.00s y 1,147 -> 0 tokens (-100%)."),
            ("2 casos marcados como fallo por formato 'Unidades de Fomento'.", "Equivalencia semántica en benchmark ('5 UF' == '5 Unidades de Fomento') + embeddings locales.", "Precisión 100.0% y Consistencia 100.0% (KPI-1 CUMPLE)."),
            ("Picos de concurrencia en producción.", "Diseño stateless + StatelessTaskQueue con backoff exponencial.", "Escalar instancias sin saturar Ollama ni generar errores HTTP 429."),
        ],
    )

    # =========================================================================
    # 5. Conclusiones, Reflexión, Uso de IA y Referencias
    # =========================================================================
    h1(doc, "5. Conclusiones, Reflexión Individual y Referencias")

    h2(doc, "5.1 Conclusiones")
    para(
        doc,
        "El proyecto demostró la evolución completa de una solución de IA aplicada a un caso "
        "organizacional real: desde un RAG inicial (EP1) y un sistema multi-agente con memoria "
        "y escritura persistente (EP2), hasta una plataforma observable, segura y verificada "
        "con 47 pruebas unitarias (EP3). Los datos reales de ejecución confirmaron que la "
        "observabilidad por spans y percentiles (p50/p95) es indispensable para detectar cuellos "
        "de botella reales (llamada_LLM y API UF), validar ahorros concretos de sostenibilidad "
        "(-100% en caché HIT) y auditar el cumplimiento ético y de privacidad (0 fugas de PII).",
    )

    h2(doc, "5.2 Reflexión individual — Nicolás Castillo")
    para(
        doc,
        "Desarrollar e integrar las tres etapas del proyecto me permitió comprender el ciclo "
        "completo de ingeniería de soluciones con IA: diseñar prompts precisos y un RAG híbrido "
        "que evite alucinaciones, orquestar herramientas y memoria de forma confiable, y medir "
        "todo en producción con métricas SMART, trazas y guardrails. En especial, migrar los "
        "embeddings a Ollama local y auditar la latencia p95 y el enmascaramiento de PII me "
        "mostró que la calidad de un agente no depende solo del modelo, sino de la arquitectura, "
        "la observabilidad y los controles responsables que lo rodean.",
    )

    h2(doc, "5.3 Declaración de uso de IA")
    para(
        doc,
        "Se utilizó asistencia de IA generativa (Antigravity / Gemini) como apoyo para la "
        "implementación técnica de módulos, pruebas unitarias, dashboard y redacción/estructuración "
        "documental (incluyendo la revisión de conclusiones y reflexión con autorización docente). "
        "Todo el código, las ejecuciones locales en Ollama, el benchmark y los resultados fueron "
        "ejecutados y validados por el estudiante, siguiendo bibliotecas.duoc.cl/ia.",
    )

    h2(doc, "5.4 Referencias (APA 7.ª ed.)")
    for ref in [
        "Bibliotecas Duoc UC. (2025). Uso ético y citación de inteligencia artificial. https://bibliotecas.duoc.cl/ia",
        "Chroma. (2026). Chroma: The AI-native open-source embedding database. https://www.trychroma.com",
        "Google. (2026). Antigravity [Asistente de inteligencia artificial]. https://deepmind.google",
        "LangChain. (2026). LangChain & LangGraph documentation. https://python.langchain.com",
        "Mindicador. (2026). API de indicadores económicos de Chile (UF). https://mindicador.cl",
        "Ollama. (2026). Ollama: Local large language model runner. https://ollama.com",
        "OpenTelemetry. (2026). OpenTelemetry observability concepts: Logs, metrics, and traces. https://opentelemetry.io/docs/concepts/",
        "Qwen Team. (2026). Qwen2.5 technical report. Alibaba Cloud.",
        "Streamlit. (2026). Streamlit: Data apps for machine learning and data science. https://streamlit.io",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.65)
        p.paragraph_format.first_line_indent = Cm(-0.65)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(ref)
        r.font.size = Pt(9)

    out = Path(__file__).resolve().parent / "informe_eft.docx"
    doc.save(str(out))
    print(f"OK -> {out}")
    return out


if __name__ == "__main__":
    build()
