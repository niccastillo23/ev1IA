"""Genera la presentación PPTX de la EP3 en 3 diapositivas claras y fáciles de explicar.

Estructura (3 slides):
  1. Portada + 3 KPI SMART (qué medimos y qué resultó)
  2. Hallazgos en logs y mejoras (IE6 · IE7)
  3. Seguridad, privacidad y cierre (IE8 · IE9)

Uso:
    .venv/bin/python docs/build_presentacion_ep3.py

Produce: docs/presentacion_ep3.pptx
"""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

BG = RGBColor(0xFF, 0xFF, 0xFF)
SURFACE = RGBColor(0xF6, 0xF7, 0xF9)
BORDER = RGBColor(0xE2, 0xE5, 0xEB)
INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x4B, 0x55, 0x63)
FAINT = RGBColor(0x9C, 0xA3, 0xAF)
ACCENT = RGBColor(0x1E, 0x3A, 0x5F)
OK_BG = RGBColor(0xEC, 0xFD, 0xF5)
OK_INK = RGBColor(0x06, 0x5F, 0x46)
WARN_BG = RGBColor(0xFF, 0xFB, 0xEB)
WARN_INK = RGBColor(0x92, 0x40, 0x0E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Arial"
W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.75)

AUTORES = "Nicolás Castillo"
RAMO = "ISY1010 · Ingeniería de Soluciones con IA · EP3"


def _set_font(run, size, color=INK, bold=False, italic=False):
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.italic = italic
    run.font.name = FONT


def blank_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = BG
    return slide


def textbox(slide, x, y, w, h, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.paragraphs[0].alignment = align
    return tb, tf


def add_title(slide, title, subtitle):
    _, tf = textbox(slide, MARGIN, Inches(0.55), W - 2 * MARGIN, Inches(1.1))
    r = tf.paragraphs[0].add_run()
    r.text = title
    _set_font(r, 30, INK, bold=True)
    p = tf.add_paragraph()
    p.space_before = Pt(4)
    r2 = p.add_run()
    r2.text = subtitle
    _set_font(r2, 15, ACCENT, bold=True)

    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, MARGIN, Inches(1.78), W - 2 * MARGIN, Emu(9525))
    line.fill.solid()
    line.fill.fore_color.rgb = BORDER
    line.line.fill.background()
    line.shadow.inherit = False


def add_footer(slide, num):
    _, tf = textbox(slide, MARGIN, Inches(7.0), W - 2 * MARGIN, Inches(0.3))
    r = tf.paragraphs[0].add_run()
    r.text = f"Seguros Express S.A. · {RAMO}"
    _set_font(r, 9.5, FAINT)
    _, tf2 = textbox(slide, W - MARGIN - Inches(1), Inches(7.0), Inches(1), Inches(0.3), align=PP_ALIGN.RIGHT)
    r2 = tf2.paragraphs[0].add_run()
    r2.text = f"{num} / 3"
    _set_font(r2, 9.5, FAINT)


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def card(slide, x, y, w, h, title, big_value, detail, badge_text, ok=True):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = SURFACE
    shp.line.color.rgb = BORDER
    shp.line.width = Pt(1)
    shp.shadow.inherit = False

    _, tf = textbox(slide, x + Inches(0.24), y + Inches(0.22), w - Inches(0.48), h - Inches(0.44))
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = title
    _set_font(r0, 14, ACCENT, bold=True)

    p1 = tf.add_paragraph()
    p1.space_before = Pt(10)
    r1 = p1.add_run()
    r1.text = big_value
    _set_font(r1, 24, INK, bold=True)

    p2 = tf.add_paragraph()
    p2.space_before = Pt(8)
    r2 = p2.add_run()
    r2.text = detail
    _set_font(r2, 13, MUTED)

    badge = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, x + Inches(0.24), y + h - Inches(0.62), w - Inches(0.48), Inches(0.4)
    )
    badge.fill.solid()
    badge.fill.fore_color.rgb = OK_BG if ok else WARN_BG
    badge.line.fill.background()
    badge.shadow.inherit = False
    btf = badge.text_frame
    btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]
    bp.alignment = PP_ALIGN.CENTER
    br = bp.add_run()
    br.text = badge_text
    _set_font(br, 11.5, OK_INK if ok else WARN_INK, bold=True)


def lead_bullets(slide, items, x, y, w, h, size=17, gap=22):
    _, tf = textbox(slide, x, y, w, h)
    first = True
    for lead, rest in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(gap)
        rb = p.add_run()
        rb.text = "•  "
        _set_font(rb, size, ACCENT, bold=True)
        rl = p.add_run()
        rl.text = f"{lead}: "
        _set_font(rl, size, INK, bold=True)
        rr = p.add_run()
        rr.text = rest
        _set_font(rr, size, MUTED)


def slide_1(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "Observabilidad del Asistente · Seguros Express",
        f"Evaluación Parcial 3  ·  {AUTORES}",
    )

    _, tf = textbox(s, MARGIN, Inches(2.0), W - 2 * MARGIN, Inches(0.55))
    r = tf.paragraphs[0].add_run()
    r.text = "Medimos el agente (Ollama Qwen2.5 + RAG) en 19 escenarios variados con 3 KPI SMART:"
    _set_font(r, 16, MUTED)

    cw = Inches(3.75)
    ch = Inches(3.75)
    gap = Inches(0.29)
    y = Inches(2.7)

    card(
        s,
        MARGIN,
        y,
        cw,
        ch,
        "KPI 1 · Calidad",
        "89.5% / 83.3%",
        "Precisión 89.5% (meta >=85%)\nConsistencia 83.3% (meta >=90%)\n\nEmbeddings 100% locales en Ollama\n(nomic-embed-text, 0 errores).",
        "META PARCIAL (ajustar RAG)",
        ok=False,
    )
    card(
        s,
        MARGIN + cw + gap,
        y,
        cw,
        ch,
        "KPI 2 · Velocidad y Caché",
        "p50 12.1s · p95 26.1s",
        "Meta: p95 <= 15s y ahorro caché >= 80%\nCaché ahorró 100% de tiempo y tokens.\n\n80.6% del tiempo ocurre en el LLM.",
        "META PARCIAL (cuello: LLM)",
        ok=False,
    )
    card(
        s,
        MARGIN + 2 * (cw + gap),
        y,
        cw,
        ch,
        "KPI 3 · Seguridad y PII",
        "100% · 0 fugas",
        "Meta: 100% guardrails, 0 trazas rotas\ny 0 datos personales en logs.\n\n2 ataques bloqueados en 0.00s.",
        "CUMPLE",
        ok=True,
    )

    add_footer(s, 1)
    add_notes(
        s,
        "Hola, hoy mostramos cómo le agregamos observabilidad y seguridad a nuestro asistente de Seguros Express. "
        "Para medirlo bien definimos 3 KPI SMART: calidad, velocidad/ahorro y seguridad. "
        "Lo más valioso fue que los logs nos mostraron exactamente por qué fallaron el KPI 1 y 2, "
        "mientras que en seguridad y privacidad cumplimos al 100%.",
    )


def slide_2(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "¿Qué encontramos en los logs y cómo lo mejoramos?",
        "Trazabilidad por spans (IE6) y mejoras de escalabilidad basadas en datos (IE7)",
    )

    lead_bullets(
        s,
        [
            (
                "1. Cuello de botella en el LLM (80.6% del tiempo)",
                "Ollama Qwen2.5 tarda 10.9s promedio (1,116 tokens/consulta), mientras el RAG local "
                "tarda solo 0.12s. Mejora: acortar contexto y ajustar max_tokens.",
            ),
            (
                "2. Ahorro real con caché de respuestas (-100%)",
                "En consultas repetidas, el caché bajó la espera de 8.49s a 0.00s y de 1,269 a 0 tokens "
                "(ahorro directo en tiempo y energía).",
            ),
            (
                "3. API externa UF (18.5% del tiempo)",
                "mindicador.cl eleva el p95 a 26.1s en consultas financieras. "
                "Mejora: caché TTL de UF (3600s) + timeout corto (6s).",
            ),
            (
                "4. Escalabilidad sin saturar el sistema",
                "Embeddings y chat 100% locales en Ollama + diseño stateless con cola y "
                "reintentos exponenciales para crecer sin depender de APIs externas.",
            ),
        ],
        MARGIN,
        Inches(2.15),
        W - 2 * MARGIN,
        Inches(4.6),
        size=16.5,
        gap=22,
    )

    add_footer(s, 2)
    add_notes(
        s,
        "Al analizar los logs por span vimos que el 80.6% del tiempo se va en la llamada al modelo LLM "
        "(10.9s promedio), mientras que la búsqueda en el manual con embeddings locales toma solo 0.12s. "
        "Con estos datos implementamos caché de UF y caché de respuestas (bajando de 8.49s a 0 segundos y "
        "0 tokens en preguntas repetidas) y diseñamos una cola stateless para escalar.",
    )


def slide_3(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "Seguridad, Privacidad y Cierre",
        "Uso responsable en producción (IE8) y respaldo en dashboard interactivo (IE9)",
    )

    lead_bullets(
        s,
        [
            (
                "Filtros antes y después (AI Harness)",
                "Bloqueamos intentos de manipular al bot (prompt injection) y fraude antes de llegar al modelo, "
                "sin bloquear preguntas legítimas sobre exclusiones como ebriedad.",
            ),
            (
                "Cero datos personales en logs (PII)",
                "Enmascaramos correos (d***@duoc.cl), RUTs y patentes antes de guardar en JSONL, "
                "manteniendo intacto el número público de grúa (800-500-100).",
            ),
            (
                "Transparencia sin alucinaciones",
                "Ante preguntas fuera del manual (outliers), el asistente se abstiene en vez de inventar.",
            ),
            (
                "Límites y monitoreo continuo",
                "Reconocemos que las reglas de texto pueden evadirse; por eso auditamos eventos y "
                "monitoreamos métricas en vivo en nuestro dashboard de Streamlit.",
            ),
        ],
        MARGIN,
        Inches(2.15),
        W - 2 * MARGIN,
        Inches(4.6),
        size=16.5,
        gap=22,
    )

    add_footer(s, 3)
    add_notes(
        s,
        "Por último, para llevar este agente a producción protegimos la entrada y salida con guardrails "
        "y enmascaramiento de PII: verificamos 0 fugas de correos o RUTs en los logs. "
        "También somos transparentes con sus límites: las listas de palabras pueden evadirse, por eso "
        "auditamos todo en JSONL y lo seguimos en tiempo real en el dashboard. Ahora podemos mostrar el dashboard y responder preguntas.",
    )


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    slide_1(prs)
    slide_2(prs)
    slide_3(prs)

    out = Path(__file__).resolve().parent / "presentacion_ep3.pptx"
    prs.save(str(out))
    print(f"OK -> {out} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
