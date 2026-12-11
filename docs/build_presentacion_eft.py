"""Genera la presentación ejecutiva de la Evaluación Final Transversal (EFT).

3 diapositivas claras, sin términos complejos, pensadas para una reunión
ejecutiva de máximo 10 minutos (defensa individual — 80% de la EFT):
  1. El Problema y la Solución (Seguros Express · EP1 → EP2 → EP3)
  2. Cómo funciona el Asistente (flujo simple + herramientas + memoria)
  3. Resultados Reales, Seguridad y Próximos Pasos (3 KPI SMART + demo en vivo)

Uso:
    .venv/bin/python docs/build_presentacion_eft.py

Produce: docs/presentacion_eft.pptx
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
ACCENT_SOFT = RGBColor(0xEE, 0xF2, 0xF7)
OK_BG = RGBColor(0xEC, 0xFD, 0xF5)
OK_INK = RGBColor(0x06, 0x5F, 0x46)
WARN_BG = RGBColor(0xFF, 0xFB, 0xEB)
WARN_INK = RGBColor(0x92, 0x40, 0x0E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Arial"
W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.75)

AUTOR = "Nicolás Castillo"
RAMO = "ISY0101 · Evaluación Final Transversal (EFT)"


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
    _, tf = textbox(slide, MARGIN, Inches(0.5), W - 2 * MARGIN, Inches(1.1))
    r = tf.paragraphs[0].add_run()
    r.text = title
    _set_font(r, 29, INK, bold=True)
    p = tf.add_paragraph()
    p.space_before = Pt(4)
    r2 = p.add_run()
    r2.text = subtitle
    _set_font(r2, 15, ACCENT, bold=True)

    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, MARGIN, Inches(1.72), W - 2 * MARGIN, Emu(9525))
    line.fill.solid()
    line.fill.fore_color.rgb = BORDER
    line.line.fill.background()
    line.shadow.inherit = False


def add_footer(slide, num):
    _, tf = textbox(slide, MARGIN, Inches(7.0), W - 2 * MARGIN, Inches(0.3))
    r = tf.paragraphs[0].add_run()
    r.text = f"Seguros Express S.A. · {AUTOR} · {RAMO}"
    _set_font(r, 9.5, FAINT)
    _, tf2 = textbox(slide, W - MARGIN - Inches(1), Inches(7.0), Inches(1), Inches(0.3), align=PP_ALIGN.RIGHT)
    r2 = tf2.paragraphs[0].add_run()
    r2.text = f"{num} / 3"
    _set_font(r2, 9.5, FAINT)


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def box(slide, x, y, w, h, text, fill=SURFACE, line=BORDER, size=11.5, bold=True, color=INK):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = line
    shp.line.width = Pt(1)
    shp.shadow.inherit = False
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    _set_font(r, size, color, bold=bold)
    return shp


def arrow_right(slide, x, cy, w=Inches(0.28)):
    shp = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x, cy - Inches(0.08), w, Inches(0.16))
    shp.fill.solid()
    shp.fill.fore_color.rgb = FAINT
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def lead_bullets(slide, items, x, y, w, h, size=16, gap=18):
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


def kpi_card(slide, x, y, w, h, title, value, detail, badge_text, ok=True):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = SURFACE
    shp.line.color.rgb = BORDER
    shp.line.width = Pt(1)
    shp.shadow.inherit = False

    _, tf = textbox(slide, x + Inches(0.22), y + Inches(0.2), w - Inches(0.44), h - Inches(0.4))
    r0 = tf.paragraphs[0].add_run()
    r0.text = title
    _set_font(r0, 14, ACCENT, bold=True)

    p1 = tf.add_paragraph()
    p1.space_before = Pt(8)
    r1 = p1.add_run()
    r1.text = value
    _set_font(r1, 22, INK, bold=True)

    p2 = tf.add_paragraph()
    p2.space_before = Pt(6)
    r2 = p2.add_run()
    r2.text = detail
    _set_font(r2, 12.5, MUTED)

    badge = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, x + Inches(0.22), y + h - Inches(0.56), w - Inches(0.44), Inches(0.36)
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
    _set_font(br, 11, OK_INK if ok else WARN_INK, bold=True)


def slide_1(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "Asistente Inteligente · Seguros Express S.A.",
        f"Propuesta Ejecutiva Final  ·  {AUTOR}",
    )

    lead_bullets(
        s,
        [
            (
                "El problema",
                "Los clientes llaman por dudas repetitivas de póliza (grúa, deducible, talleres, reembolsos), "
                "saturando la atención y generando riesgo de respuestas distintas al manual oficial.",
            ),
            (
                "La solución",
                "Un asistente virtual 100% local (Ollama) que responde solo con el manual oficial, "
                "calcula montos con la UF del día y registra siniestros entregando un folio.",
            ),
            (
                "Evolución del proyecto",
                "EP1: búsqueda en el manual  →  EP2: agente con herramientas y memoria  →  "
                "EP3: medición real (dashboard), ahorro con caché y seguridad.",
            ),
            (
                "Valor para la empresa",
                "Atención 24/7, costo $0 en APIs externas, datos privados dentro de la empresa y "
                "cero invención de información (si no está en el manual, lo dice).",
            ),
        ],
        MARGIN,
        Inches(2.1),
        W - 2 * MARGIN,
        Inches(4.6),
        size=16.5,
        gap=22,
    )
    add_footer(s, 1)
    add_notes(
        s,
        "Buenas tardes. Presento el Asistente Inteligente de Seguros Express. "
        "El problema que resuelve es la saturación por consultas frecuentes de póliza y el riesgo de dar datos erróneos. "
        "Construimos un asistente 100% local en Ollama que responde únicamente con el manual oficial, calcula deducibles "
        "con la UF vigente y registra siniestros con folio. Evolucionó en 3 etapas: búsqueda en manual, agente con herramientas "
        "y memoria, y finalmente observabilidad y seguridad para producción.",
    )


def slide_2(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "¿Cómo funciona el Asistente por dentro?",
        "Flujo simple: seguridad primero, luego herramientas reales y respuesta verificada",
    )

    y = Inches(2.05)
    bw, bh = Inches(2.1), Inches(0.86)
    gap = Inches(0.32)
    x = MARGIN
    steps = [
        ("1. Cliente\nhace consulta", SURFACE, BORDER, INK),
        ("2. Filtro seguro\nbloquea ataques\ny tapa datos", WHITE, BORDER, INK),
        ("3. Planificador\nelige qué pasos\nejecutar", WHITE, BORDER, INK),
        ("4. Herramientas\nmanual, UF,\ntalleres, folio", WHITE, BORDER, INK),
        ("5. Respuesta\nclara + registro\nen dashboard", ACCENT_SOFT, ACCENT, INK),
    ]
    for i, (text, fill, line, color) in enumerate(steps):
        box(s, x, y, bw, bh, text, fill=fill, line=line, size=11, color=color)
        if i < len(steps) - 1:
            arrow_right(s, x + bw + Inches(0.02), y + bh / 2, w=gap - Inches(0.04))
        x += bw + gap

    lead_bullets(
        s,
        [
            (
                "Búsqueda exacta y por sentido",
                "Combina búsqueda por palabras clave (códigos como 800-500-100) y búsqueda inteligente local (0.12 s).",
            ),
            (
                "Acciones reales (no solo texto)",
                "Consulta el valor real de la UF (mindicador.cl), busca talleres por ciudad y guarda siniestros con folio.",
            ),
            (
                "Memoria de conversación",
                "Recuerda el hilo (ej. «¿cuánto es el deducible?» → «¿y eso en pesos?») y puede trabajar en varios pasos.",
            ),
            (
                "Control de calidad",
                "Validado con 47 pruebas automáticas y reglas estrictas para nunca inventar teléfonos ni coberturas.",
            ),
        ],
        MARGIN,
        Inches(3.25),
        W - 2 * MARGIN,
        Inches(3.5),
        size=15.5,
        gap=16,
    )
    add_footer(s, 2)
    add_notes(
        s,
        "El flujo funciona en 5 pasos: entra la consulta, pasa primero por filtros de seguridad que bloquean ataques "
        "y tapan datos personales en los logs, luego un supervisor arma un plan (por ejemplo registrar un choque y además "
        "calcular el deducible en pesos), las herramientas obtienen los datos reales y el modelo redacta la respuesta usando "
        "solo esa información. Todo queda medido en logs para el dashboard.",
    )


def slide_3(prs):
    s = blank_slide(prs)
    add_title(
        s,
        "Resultados Reales, Seguridad y Próximos Pasos",
        "Medición en 19 escenarios variados (3 KPI SMART) y mejoras respaldadas en datos",
    )

    cw = Inches(3.75)
    ch = Inches(2.95)
    gap = Inches(0.29)
    y = Inches(1.98)

    kpi_card(
        s,
        MARGIN,
        y,
        cw,
        ch,
        "KPI 1 · Calidad",
        "89.5% / 83.3%",
        "Precisión 89.5% (meta >=85%)\nConsistencia 83.3% (meta >=90%)\nSin alucinaciones en temas ajenos.",
        "EN MEJORA (afinar sinónimos)",
        ok=False,
    )
    kpi_card(
        s,
        MARGIN + cw + gap,
        y,
        cw,
        ch,
        "KPI 2 · Rapidez y Ahorro",
        "12.1 s típico · -100%",
        "Tiempo normal 12.1 s (lentos 26.1 s).\nCaché baja repetidas de 8.49 s a 0 s\ny ahorra 100% de tokens.",
        "EN MEJORA (cuello: LLM 80.6%)",
        ok=False,
    )
    kpi_card(
        s,
        MARGIN + 2 * (cw + gap),
        y,
        cw,
        ch,
        "KPI 3 · Seguridad y PII",
        "100% · 0 fugas",
        "Ataques bloqueados en 0.00 s.\nCorreos (d***@duoc.cl) y RUTs tapados\nen todos los logs.",
        "CUMPLE AL 100%",
        ok=True,
    )

    box(
        s,
        MARGIN,
        Inches(5.22),
        W - 2 * MARGIN,
        Inches(1.42),
        "Próximos pasos para producción (basados en datos):\n"
        "• Activar caché de preguntas frecuentes y acortar contexto para bajar el tiempo del LLM (80.6% del total).\n"
        "• Mantener caché de UF (1 hora) + valor de respaldo y usar cola stateless para escalar a más usuarios.\n"
        "→ Ahora pasamos a la demostración en vivo: Chatbot (puerto 8502) + Dashboard de métricas (puerto 8501).",
        fill=ACCENT_SOFT,
        line=ACCENT,
        size=13,
        bold=False,
        color=INK,
    )

    add_footer(s, 3)
    add_notes(
        s,
        "Finalmente, medimos el sistema en 19 escenarios variados con 3 KPI SMART: "
        "cumplimos al 100% en seguridad y privacidad (cero fugas de correos o RUTs), logramos 89.5% de precisión "
        "y comprobamos que el caché ahorra el 100% de tiempo y tokens en preguntas repetidas. "
        "Los logs nos mostraron que el 80.6% del tiempo se va en el modelo local, así que los próximos pasos son "
        "activar el caché en producción, afinar sinónimos para subir consistencia y escalar con cola stateless. "
        "Ahora les muestro el chatbot y el dashboard funcionando en vivo.",
    )


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    slide_1(prs)
    slide_2(prs)
    slide_3(prs)

    out = Path(__file__).resolve().parent / "presentacion_eft.pptx"
    prs.save(str(out))
    print(f"OK -> {out} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
