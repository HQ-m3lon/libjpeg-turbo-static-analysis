#!/usr/bin/env python3
"""Build airy 8-slide English Midterm Checkpoint deck on HUST template with 100% native editable shapes/charts/tables."""

import json
import zipfile
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "results" / "static"
SHOT_DIR = STATIC_DIR / "screenshots"
SLIDES_DIR = BASE_DIR / "slides"

FONT_MAIN = "Calibri"
HUST_RED = RGBColor(0xC0, 0x00, 0x00)
HUST_CRIMSON = RGBColor(0xC0, 0x20, 0x34)
NAVY = RGBColor(0x1E, 0x3A, 0x8A)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
SLATE = RGBColor(0x33, 0x41, 0x55)
TEXT_DARK = RGBColor(0x1E, 0x29, 0x3B)
TEXT_MUTED = RGBColor(0x64, 0x74, 0x8B)
LINE_GRAY = RGBColor(0xCB, 0xD5, 0xE1)
GREEN = RGBColor(0x04, 0x78, 0x57)
AMBER = RGBColor(0xB4, 0x53, 0x09)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SOFT_ROW = RGBColor(0xF8, 0xFA, 0xFC)
SOFT_BLUE = RGBColor(0xEF, 0xF6, 0xFF)
SOFT_RED = RGBColor(0xFF, 0xF1, 0xF2)
SOFT_AMBER = RGBColor(0xFF, 0xFB, 0xEB)
SOFT_TEAL = RGBColor(0xF0, 0xFD, 0xFA)


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def add_thin_vline(slide, x: float, y: float, height: float, color=LINE_GRAY) -> None:
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.012), Inches(height))
    ln.fill.solid()
    ln.fill.fore_color.rgb = color
    ln.line.fill.background()


def add_thin_hline(slide, x: float, y: float, width: float, color=LINE_GRAY) -> None:
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(width), Inches(0.012))
    ln.fill.solid()
    ln.fill.fore_color.rgb = color
    ln.line.fill.background()


def add_accent_bar(slide, x: float, y: float, height: float, color=HUST_CRIMSON) -> None:
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.048), Inches(height))
    bar.fill.solid()
    bar.fill.fore_color.rgb = color
    bar.line.fill.background()


def add_heading(slide, left: float, top: float, width: float, text: str, color=HUST_CRIMSON, size=13.5):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.30))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.name = FONT_MAIN
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color
    return tb


def add_bullets(
    slide, left: float, top: float, width: float, height: float,
    items: list[tuple[str, str, RGBColor]],
    font_size=11.5, space_after=5.5, line_spacing=1.18,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for idx, (lead, body, lead_color) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if lead:
            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_MAIN
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_MAIN
            r2.font.size = Pt(font_size)
            r2.font.color.rgb = TEXT_DARK
    return tb


def add_caption(slide, left: float, top: float, width: float, text: str, align=PP_ALIGN.CENTER):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.28))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT_MAIN
    r.font.size = Pt(9.5)
    r.font.italic = True
    r.font.color.rgb = TEXT_MUTED
    return tb


def add_pic_fit(
    slide, img_path: Path, left: float, top: float, max_w: float, max_h: float,
    border: bool = True, align_top: bool = False,
):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    w = max_w
    h = w / ratio
    if h > max_h:
        h = max_h
        w = h * ratio
    x = left + (max_w - w) / 2.0
    y = top if align_top else top + (max_h - h) / 2.0
    pic = slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    if border:
        pic.line.color.rgb = LINE_GRAY
        pic.line.width = Pt(0.75)
    return pic, (x, y, w, h)


def add_diagram_box(
    slide, left: float, top: float, width: float, height: float,
    title: str, body: str, header_rgb: RGBColor, fill_rgb: RGBColor, border_rgb: RGBColor,
    title_sz=10.0, body_sz=9.2, header_h=0.28,
):
    """Add a 100% native editable diagram node (header band + body rounded/clean box)."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = fill_rgb
    card.line.color.rgb = border_rgb
    card.line.width = Pt(1.0)

    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(header_h))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = header_rgb
    hdr.line.color.rgb = header_rgb
    hdr.line.width = Pt(0.5)
    tfh = hdr.text_frame
    tfh.word_wrap = True
    tfh.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfh.margin_left = tfh.margin_right = Pt(4)
    tfh.margin_top = tfh.margin_bottom = 0
    ph = tfh.paragraphs[0]
    ph.alignment = PP_ALIGN.CENTER
    rh = ph.add_run()
    rh.text = title
    rh.font.name = FONT_MAIN
    rh.font.size = Pt(title_sz)
    rh.font.bold = True
    rh.font.color.rgb = WHITE

    tb = slide.shapes.add_textbox(
        Inches(left + 0.06), Inches(top + header_h + 0.04),
        Inches(width - 0.12), Inches(height - header_h - 0.06),
    )
    tfb = tb.text_frame
    tfb.word_wrap = True
    tfb.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfb.margin_left = tfb.margin_right = tfb.margin_top = tfb.margin_bottom = 0
    for idx, line_txt in enumerate(body.splitlines()):
        p = tfb.paragraphs[0] if idx == 0 else tfb.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(1.5)
        r = p.add_run()
        r.text = line_txt
        r.font.name = FONT_MAIN
        r.font.size = Pt(body_sz)
        r.font.color.rgb = TEXT_DARK


def add_connector_arrow(slide, x1: float, y1: float, x2: float, y2: float, color=SLATE, width_pt=1.5, bidi=False):
    """Add a 100% native editable PowerPoint connector with vector arrowhead."""
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width_pt)
    ln = conn.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    if bidi:
        head = etree.SubElement(ln, qn("a:headEnd"))
        head.set("type", "triangle")
        head.set("w", "med")
        head.set("len", "med")
    return conn


def set_cell_horizontal_borders_only(cell, top_hex=None, bottom_hex="CBD5E1", top_w="9525", bottom_w="9525"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        el = tcPr.find(qn(tag))
        if el is not None:
            tcPr.remove(el)
    for tag in ("a:lnL", "a:lnR"):
        ln = etree.SubElement(tcPr, qn(tag))
        etree.SubElement(ln, qn("a:noFill"))
    for tag, hex_clr, w_emu in (("a:lnT", top_hex, top_w), ("a:lnB", bottom_hex, bottom_w)):
        ln = etree.SubElement(tcPr, qn(tag))
        if hex_clr:
            ln.set("w", w_emu)
            sf = etree.SubElement(ln, qn("a:solidFill"))
            srgb = etree.SubElement(sf, qn("a:srgbClr"))
            srgb.set("val", hex_clr)
        else:
            etree.SubElement(ln, qn("a:noFill"))


def style_table_cell(cell, text: str, bg_rgb: RGBColor, fg_rgb=TEXT_DARK, bold=False, size=9.8,
                     align=PP_ALIGN.CENTER, is_header=False, is_last=False):
    cell.fill.solid()
    cell.fill.fore_color.rgb = bg_rgb
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = cell.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Pt(4)
    tf.margin_top = tf.margin_bottom = Pt(2)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT_MAIN
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = fg_rgb
    if is_header:
        set_cell_horizontal_borders_only(cell, top_hex="C02034", bottom_hex="C02034", top_w="19050", bottom_w="19050")
    elif is_last:
        set_cell_horizontal_borders_only(cell, top_hex="94A3B8", bottom_hex="1E293B", top_w="12700", bottom_w="15875")
    else:
        set_cell_horizontal_borders_only(cell, top_hex=None, bottom_hex="E2E8F0", bottom_w="9525")


def build_deck() -> None:
    stats = json.loads((STATIC_DIR / "summary_stats.json").read_text(encoding="utf-8"))
    ablation = json.loads((STATIC_DIR / "ablation_summary.json").read_text(encoding="utf-8"))
    p_uni = stats["profiles"]["csa_unified"]

    tpl_path = SLIDES_DIR / "hust_template.pptx"
    prs = Presentation(str(tpl_path))
    content_layout = prs.slide_layouts[3]  # '1_Section Header'
    cover_slide = prs.slides[2]
    thank_slide = prs.slides[8]

    def setup_content_slide(title_text: str, slide_num: int):
        slide = prs.slides.add_slide(content_layout)
        for ph in list(slide.placeholders):
            idx = ph.placeholder_format.idx
            if idx == 0:
                ph.left, ph.top, ph.width, ph.height = Inches(0.28), Inches(0.06), Inches(9.44), Inches(0.50)
                tf = ph.text_frame
                tf.clear()
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT
                r = p.add_run()
                r.text = title_text
                r.font.name = FONT_MAIN
                r.font.size = Pt(18.5)
                r.font.bold = True
                r.font.color.rgb = WHITE
            elif idx in (10, 11, 12, 13):
                sp = ph._element
                sp.getparent().remove(sp)

        ft = slide.shapes.add_textbox(Inches(3.22), Inches(7.14), Inches(5.65), Inches(0.28))
        p = ft.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = "Software Security Analysis  •  Member 4 (Clang Static Analyzer)  •  libjpeg-turbo 2.0.1"
        r.font.name = FONT_MAIN
        r.font.size = Pt(9.6)
        r.font.bold = True
        r.font.color.rgb = HUST_RED

        sn = slide.shapes.add_textbox(Inches(8.92), Inches(7.14), Inches(0.80), Inches(0.28))
        p2 = sn.text_frame.paragraphs[0]
        p2.alignment = PP_ALIGN.RIGHT
        r2 = p2.add_run()
        r2.text = f"{slide_num} / 8"
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(9.8)
        r2.font.bold = True
        r2.font.color.rgb = HUST_RED
        return slide

    # ==================================================================
    # SLIDE 1: Official HUST Cover (English)
    # ==================================================================
    title_box = cover_slide.shapes[1]
    title_box.left, title_box.top, title_box.width, title_box.height = Inches(0.45), Inches(2.05), Inches(7.90), Inches(1.70)
    tf_title = title_box.text_frame
    tf_title.clear()
    tf_title.word_wrap = True
    for idx, line in enumerate(["MIDTERM CHECKPOINT", "STATIC SECURITY ANALYSIS OF libjpeg-turbo 2.0.1", "WITH CLANG STATIC ANALYZER"]):
        p = tf_title.paragraphs[0] if idx == 0 else tf_title.add_paragraph()
        p.space_after = Pt(4)
        r = p.add_run()
        r.text = line
        r.font.name = FONT_MAIN
        r.font.size = Pt(26 if idx == 0 else 22.5)
        r.font.bold = True
        r.font.color.rgb = HUST_RED if idx < 2 else TEXT_DARK

    sub_box = cover_slide.shapes[2]
    sub_box.left, sub_box.top, sub_box.width, sub_box.height = Inches(0.45), Inches(4.02), Inches(7.60), Inches(2.00)
    tf_sub = sub_box.text_frame
    tf_sub.clear()
    tf_sub.word_wrap = True
    for idx, (k, v) in enumerate([
        ("Role: ", "Member 4 — Static Analysis & Cross-Method Evaluation"),
        ("Course: ", "Software Security Analysis  •  HUST 2026.1"),
        ("Scope: ", "CSA Internals, Unified Profile Scan, FP Ablation & CVE-2018-19664 Check"),
    ]):
        p = tf_sub.paragraphs[0] if idx == 0 else tf_sub.add_paragraph()
        p.space_after = Pt(7)
        r1 = p.add_run()
        r1.text = k
        r1.font.name = FONT_MAIN
        r1.font.size = Pt(13.2)
        r1.font.bold = True
        r1.font.color.rgb = HUST_CRIMSON
        r2 = p.add_run()
        r2.text = v
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(13.2)
        r2.font.color.rgb = TEXT_DARK

    add_notes(cover_slide, "Slide 1: Cover — Static Security Analysis of libjpeg-turbo 2.0.1 using Clang Static Analyzer (Member 4).")

    # ==================================================================
    # SLIDE 2 (Content 1): CSA Architecture & Experimental Approach (100% Native Diagram)
    # ==================================================================
    s2 = setup_content_slide("1. Clang Static Analyzer Architecture & Experimental Approach", 2)

    add_heading(s2, 0.48, 0.84, 9.00, "Clang Static Analyzer (CSA) Intra-TU Symbolic Execution Pipeline", color=NAVY, size=12.8)

    # Top: Native Editable 5-Component Diagram (y=1.18..3.30)
    # Row 1: 4 main flow stages
    w_box = 2.06
    gap = 0.24
    x0 = 0.48
    y_row1 = 1.18
    h_row1 = 1.24

    add_diagram_box(
        s2, x0 + 0 * (w_box + gap), y_row1, w_box, h_row1,
        "1. Build Interception",
        "scan-build / ccc-analyzer\nIntercepts CC & CXX flags\nAnalyzes each C unit",
        SLATE, SOFT_ROW, LINE_GRAY, title_sz=9.8, body_sz=9.0,
    )
    add_diagram_box(
        s2, x0 + 1 * (w_box + gap), y_row1, w_box, h_row1,
        "2. Clang Frontend",
        "Preprocessor & Parser\nBuilds AST & Control-Flow\nGraph (CFG) per function",
        NAVY, SOFT_BLUE, RGBColor(0x93, 0xC5, 0xFD), title_sz=9.8, body_sz=9.0,
    )
    add_diagram_box(
        s2, x0 + 2 * (w_box + gap), y_row1, 2.38, h_row1,
        "3. Symbolic Execution (ExprEngine)",
        "Walks CFG to build ExplodedGraph\nTracks SVal, RegionStore (Heap/Stack)\n& RangeConstraintManager",
        HUST_CRIMSON, SOFT_RED, RGBColor(0xFD, 0xA4, 0xAF), title_sz=9.8, body_sz=8.8,
    )
    add_diagram_box(
        s2, x0 + 2 * (w_box + gap) + 2.38 + gap, y_row1, 1.98, h_row1,
        "5. BugReporter Output",
        "BFS trace extraction\nOutputs .plist (XML)\n& interactive HTML paths",
        TEAL, SOFT_TEAL, RGBColor(0x5E, 0xEA, 0xD4), title_sz=9.8, body_sz=9.0,
    )

    # Connectors across row 1
    ymid = y_row1 + h_row1 / 2
    add_connector_arrow(s2, x0 + w_box, ymid, x0 + w_box + gap, ymid, SLATE)
    add_connector_arrow(s2, x0 + 2 * w_box + gap, ymid, x0 + 2 * (w_box + gap), ymid, NAVY)
    add_connector_arrow(s2, x0 + 2 * (w_box + gap) + 2.38, ymid, x0 + 2 * (w_box + gap) + 2.38 + gap, ymid, HUST_CRIMSON)

    # Modular Checkers box underneath Stage 3
    add_diagram_box(
        s2, 2.78, 2.66, 6.66, 0.72,
        "4. Modular Checkers (checkPreCall · checkLocation · checkBind · checkDeadSymbols)",
        "Default: core.*, deadcode.DeadStores, unix.Malloc  |  Added (+10): security.insecureAPI.*, alpha.security.*, alpha.unix.cstring.*",
        AMBER, SOFT_AMBER, RGBColor(0xFC, 0xD3, 0x4D), title_sz=9.3, body_sz=8.7, header_h=0.24,
    )
    add_connector_arrow(s2, 6.27, y_row1 + h_row1, 6.27, 2.66, AMBER, bidi=True)

    add_thin_hline(s2, 0.48, 3.52, 9.04, LINE_GRAY)

    # Bottom-left: My Unified Experimental Approach
    add_accent_bar(s2, 0.48, 3.68, 2.80, NAVY)
    add_heading(s2, 0.64, 3.66, 4.10, "My Experimental Setup & Execution", color=NAVY, size=13.2)
    add_bullets(s2, 0.64, 4.02, 4.10, 2.55, [
        ("• Unified Profile: ", "Consolidated into csa_unified (default + 10 security/alpha checkers) on Ubuntu 24.04 (Clang 18.1.3, 4 vCPU, 7.8 GiB RAM).", TEXT_DARK),
        ("• Build Normalization: ", "Debug build with WITH_SIMD=OFF (analyze C fallback paths) and ENABLE_STATIC=OFF (avoid duplicate static builds).", TEXT_DARK),
        ("• 3-Tier Triage Scope: ", "Tier 1 (djpeg/writers, 92) → Tier 2 (Core decoder, 63) → Tier 3 (Encoder/TurboJPEG, 392); 100% reviewed.", TEXT_DARK),
        ("• Verification: ", "djpeg smoke test Exit 0; CTest 151/151 passed (47.57s); 143 commands match 143 .plist files.", GREEN),
    ], font_size=10.8, space_after=5.0, line_spacing=1.18)

    # Bottom-right: Terminal screenshot 02_csa_unified_run_summary.png
    _, (px, py, pw, ph) = add_pic_fit(s2, SHOT_DIR / "02_csa_unified_run_summary.png", 4.92, 3.66, 4.60, 2.66, border=True, align_top=True)
    add_caption(s2, px, py + ph + 0.04, pw, "Ubuntu VM execution summary: 104.91s, 210.0 MB RSS, 151/151 CTest passed")

    add_notes(s2, "Slide 2: CSA internal 5-layer architecture (editable PPTX shapes) and my unified scan setup on Ubuntu 24.04.")

    # ==================================================================
    # SLIDE 3 (Content 2): Quantitative Results & Per-Checker Precision (Native Chart + Table)
    # ==================================================================
    s3 = setup_content_slide("2. Quantitative Results & Per-Checker Precision (100% Triaged)", 3)

    # Top-left KPI strip (open white typography)
    kpis = [
        ("794 → 547", "Deduplicated Alerts", NAVY),
        ("2", "TP-Security", GREEN),
        ("18", "TP-Quality", TEAL),
        ("527", "FP (0 Unknown)", AMBER),
    ]
    kx = 0.48
    for val, lbl, clr in kpis:
        tb = s3.shapes.add_textbox(Inches(kx), Inches(0.88), Inches(1.12), Inches(0.76))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = val
        r1.font.name = FONT_MAIN
        r1.font.size = Pt(17.5 if len(val) < 6 else 14.5)
        r1.font.bold = True
        r1.font.color.rgb = clr
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = lbl
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(9.2)
        r2.font.color.rgb = TEXT_MUTED
        kx += 1.15

    # Bottom-left: Native Editable PowerPoint Chart (Alerts by Module Tier)
    chart_data = CategoryChartData()
    chart_data.categories = ["Tier 1\n(djpeg/writers)", "Tier 2\n(Core Decoder)", "Tier 3\n(Encoder/TJ)"]
    chart_data.add_series("Unique Alerts", (92, 63, 392))
    chart_data.add_series("True Positives (Sec + Qual)", (1, 2, 17))

    chart_frame = s3.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.45), Inches(1.78), Inches(4.45), Inches(4.55), chart_data
    )
    ch = chart_frame.chart
    ch.has_title = True
    ch.chart_title.text_frame.text = "Alert Distribution by Module Tier (n = 547)"
    ch.chart_title.text_frame.paragraphs[0].font.name = FONT_MAIN
    ch.chart_title.text_frame.paragraphs[0].font.size = Pt(11.5)
    ch.chart_title.text_frame.paragraphs[0].font.bold = True
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.font.name = FONT_MAIN
    ch.legend.font.size = Pt(9.5)
    ch.legend.include_in_layout = False
    plot = ch.plots[0]
    plot.has_data_labels = True
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    plot.data_labels.font.name = FONT_MAIN
    plot.data_labels.font.size = Pt(9.5)
    plot.data_labels.font.bold = True
    ch.series[0].format.fill.solid()
    ch.series[0].format.fill.fore_color.rgb = NAVY
    ch.series[1].format.fill.solid()
    ch.series[1].format.fill.fore_color.rgb = HUST_CRIMSON
    ch.category_axis.tick_labels.font.size = Pt(9.5)
    ch.value_axis.tick_labels.font.size = Pt(9.0)
    ch.value_axis.minimum_scale = 0
    ch.value_axis.maximum_scale = 450

    # Right: Native Minimalist Table of Per-Checker Precision
    add_heading(s3, 5.04, 0.88, 4.48, "Per-Checker Breakdown & Precision", color=HUST_CRIMSON, size=13.0)
    tbl_data = [
        ("DeprecatedOrUnsafeBufferHandling", "444", "0", "2", "442", "0.45%"),
        ("alpha.security.ArrayBoundV2", "33", "0", "0", "33", "0.00%"),
        ("core.NullDereference", "26", "0", "0", "26", "0.00%"),
        ("deadcode.DeadStores", "16", "0", "16", "0", "100.0%"),
        ("alpha.security.MallocOverflow", "9", "0", "0", "9", "0.00%"),
        ("core.NonNullParamChecker", "5", "0", "0", "5", "0.00%"),
        ("core.DivideZero / strcpy (3+3)", "6", "0", "0", "6", "0.00%"),
        ("unix.Malloc", "1", "1", "0", "0", "100.0%"),
        ("core.uninitialized.Assign", "1", "1", "0", "0", "100.0%"),
        ("Other 4 checkers (Bitwise/StdC...)", "6", "0", "0", "6", "0.00%"),
        ("TOTAL (14 active checkers)", "547", "2", "18", "527", "3.66%"),
    ]
    tbl_sh = s3.shapes.add_table(len(tbl_data) + 1, 6, Inches(5.02), Inches(1.24), Inches(4.52), Inches(4.95))
    tbl = tbl_sh.table
    for ci, w in enumerate([2.06, 0.48, 0.40, 0.48, 0.46, 0.64]):
        tbl.columns[ci].width = Inches(w)

    hdrs = ["Checker", "Uniq", "Sec", "Qual", "FP", "TP %"]
    for ci, h in enumerate(hdrs):
        style_table_cell(tbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.4,
                         align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_header=True)

    for ri, row in enumerate(tbl_data, start=1):
        is_last = (ri == len(tbl_data))
        bg = SOFT_ROW if (ri % 2 == 0 or is_last) else WHITE
        for ci, val in enumerate(row):
            fg = TEXT_DARK
            bld = is_last or (ci == 5 and val == "100.0%")
            if ci == 2 and val == "1":
                fg = GREEN
                bld = True
            elif ci == 5 and val == "100.0%":
                fg = GREEN
            elif ci == 4 and int(val) >= 26 and not is_last:
                fg = AMBER
            sz = 8.6 if (ci == 0 and len(val) > 28) else (9.2 if not is_last else 9.4)
            style_table_cell(
                tbl.cell(ri, ci), val, bg, fg, bold=bld, size=sz,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_notes(s3, "Slide 3: Native PowerPoint chart of 547 unique warnings across tiers and complete 14-checker precision summary.")

    # ==================================================================
    # SLIDE 4 (Content 3): Confirmed Security Findings (turbojpeg.c)
    # ==================================================================
    s4 = setup_content_slide("3. Confirmed Security Findings in turbojpeg.c", 4)

    _, (px, py, pw, ph) = add_pic_fit(s4, SHOT_DIR / "06_finding_tp_turbojpeg_leak.png", 0.45, 0.90, 4.05, 5.45, border=True)
    add_caption(s4, px, py + ph + 0.05, pw, "scan-build trace for CSA-0404 (turbojpeg.c:629–651)")

    add_thin_vline(s4, 4.70, 0.96, 5.55)

    add_accent_bar(s4, 4.92, 1.00, 2.08, GREEN)
    add_heading(s4, 5.10, 0.98, 4.40, "CSA-0404 · Heap Memory Leak (High · CWE-401)", color=GREEN, size=13.5)
    add_bullets(s4, 5.10, 1.34, 4.40, 1.80, [
        ("• Location: ", "turbojpeg.c:651 in tjCompress2() (70-step trace).", TEXT_DARK),
        ("• Mechanism: ", "row_pointer is allocated via malloc() at line 629. If setCompDefaults() returns -1 at line 650, line 651 executes return -1; directly and skips bailout: (line 665).", TEXT_DARK),
        ("• Proposed Fix: ", "Replace return -1; with retval = -1; goto bailout;.", GREEN),
    ], font_size=11.3, space_after=4.5, line_spacing=1.18)

    add_accent_bar(s4, 4.92, 3.38, 1.98, NAVY)
    add_heading(s4, 5.10, 3.36, 4.40, "CSA-0405 · Uninitialized Read (Medium · CWE-457)", color=NAVY, size=13.5)
    add_bullets(s4, 5.10, 3.72, 4.40, 1.70, [
        ("• Location: ", "turbojpeg.c:691 in tjCompress() (report-1e9279.html).", TEXT_DARK),
        ("• Mechanism: ", "unsigned long size; is declared uninitialized at line 679. When tjCompress2() returns early before line 647, line 691 unconditionally assigns *jpegSize = size.", TEXT_DARK),
        ("• Proposed Fix: ", "Initialize unsigned long size = 0; or guard write on retval == 0.", NAVY),
    ], font_size=11.3, space_after=4.5, line_spacing=1.18)

    add_thin_hline(s4, 4.92, 5.56, 4.55, LINE_GRAY)
    add_heading(s4, 4.92, 5.68, 4.55, "Verified Code-Quality Findings (TP-Quality = 18)", color=SLATE, size=12.0)
    add_bullets(s4, 4.92, 6.00, 4.55, 0.55, [
        ("", "16 deadcode.DeadStores (djpeg.c:638, cjpeg.c:646, jcarith.c, turbojpeg.c) + 2 sprintf calls in jerror.c:192,194 (CSA-0138/0139).", TEXT_DARK),
    ], font_size=10.8, space_after=0, line_spacing=1.15)

    add_notes(s4, "Slide 4: Detailed walkthrough of the two verified TP-Security bugs in turbojpeg.c (CSA-0404 CWE-401 leak and CSA-0405 CWE-457 uninitialized assignment).")

    # ==================================================================
    # SLIDE 5 (Content 4): False Positive Patterns & Controlled Ablation Study
    # ==================================================================
    s5 = setup_content_slide("4. False Positive Patterns & Controlled Ablation Study", 5)

    # Left column: ERREXIT screenshot + 4 FP patterns
    _, (px, py, pw, ph) = add_pic_fit(s5, SHOT_DIR / "07_finding_fp_djpeg_errexit.png", 0.45, 0.90, 4.30, 3.05, border=True, align_top=True)
    add_caption(s5, px, py + ph + 0.04, pw, "CSA-0059 (djpeg.c:676): analyzer assumes execution continues past ERREXIT()")

    add_heading(s5, 0.48, 4.35, 4.28, "Four Systematic FP Root Causes (n = 527)", color=AMBER, size=12.5)
    add_bullets(s5, 0.48, 4.68, 4.28, 1.85, [
        ("1. C11 Annex K (*_s) on glibc (442/444): ", "Flags fprintf/snprintf/memcpy/bounded sscanf absent in GNU glibc.", TEXT_DARK),
        ("2. ERREXIT()/longjmp missing noreturn: ", "Drives 23/26 NullDereference and 24/33 ArrayBoundV2 FPs.", TEXT_DARK),
        ("3. <ctype.h> + Taint (rdswitch.c:56): ", "__ctype_b_loc() lookup treated as unbounded index.", TEXT_DARK),
        ("4. LP64 / Inter-procedural invariants: ", "MallocOverflow safe on 64-bit size_t; Huffman len <= 15.", TEXT_DARK),
    ], font_size=10.4, space_after=3.5, line_spacing=1.15)

    add_thin_vline(s5, 4.92, 0.94, 5.55)

    # Right top: Native Editable PowerPoint Chart for Ablation
    ab_data = CategoryChartData()
    ab_data.categories = ["1. Unified\nProfile", "2. - Disable\nC11 Annex K", "3. + ERREXIT\nnoreturn"]
    ab_data.add_series("Unique Alerts", [r["unique_count"] for r in ablation])
    ab_data.add_series("False Positives", [r["fp"] for r in ablation])

    ab_cf = s5.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(5.10), Inches(0.90), Inches(4.42), Inches(3.25), ab_data
    )
    ac = ab_cf.chart
    ac.has_title = True
    ac.chart_title.text_frame.text = "Controlled Noise Reduction Ablation (-91.2%)"
    ac.chart_title.text_frame.paragraphs[0].font.name = FONT_MAIN
    ac.chart_title.text_frame.paragraphs[0].font.size = Pt(11.5)
    ac.chart_title.text_frame.paragraphs[0].font.bold = True
    ac.has_legend = True
    ac.legend.position = XL_LEGEND_POSITION.BOTTOM
    ac.legend.font.name = FONT_MAIN
    ac.legend.font.size = Pt(9.2)
    ac.legend.include_in_layout = False
    ap = ac.plots[0]
    ap.has_data_labels = True
    ap.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    ap.data_labels.font.name = FONT_MAIN
    ap.data_labels.font.size = Pt(9.2)
    ap.data_labels.font.bold = True
    ac.series[0].format.fill.solid()
    ac.series[0].format.fill.fore_color.rgb = NAVY
    ac.series[1].format.fill.solid()
    ac.series[1].format.fill.fore_color.rgb = AMBER
    ac.category_axis.tick_labels.font.size = Pt(9.2)
    ac.value_axis.tick_labels.font.size = Pt(8.8)
    ac.value_axis.minimum_scale = 0
    ac.value_axis.maximum_scale = 620

    # Right bottom: Native Table of Ablation Metrics
    ab_tbl_sh = s5.shapes.add_table(4, 7, Inches(5.06), Inches(4.35), Inches(4.50), Inches(1.88))
    atbl = ab_tbl_sh.table
    for ci, w in enumerate([1.30, 0.48, 0.64, 0.62, 0.50, 0.50, 0.46]):
        atbl.columns[ci].width = Inches(w)

    ahdrs = ["Configuration", "Uniq", "Drop", "TP %", "NullD", "ArrB", "Sec"]
    for ci, h in enumerate(ahdrs):
        style_table_cell(atbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.2,
                         align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_header=True)

    ab_rows = [
        ("1. Unified Profile", "547", "—", "3.66%", "26", "33", "2"),
        ("2. Disable C11 (*_s)", "103", "-81.2%", "17.48%", "26", "33", "2"),
        ("3. + ERREXIT noreturn", "48", "-91.2%", "37.50%", "3", "9", "2"),
    ]
    for ri, row in enumerate(ab_rows, start=1):
        is_last = (ri == len(ab_rows))
        bg = SOFT_ROW if ri % 2 == 0 else WHITE
        for ci, val in enumerate(row):
            fg = GREEN if (is_last and ci in (1, 2, 3, 4, 5)) or ci == 6 else TEXT_DARK
            style_table_cell(
                atbl.cell(ri, ci), val, bg, fg, bold=(is_last or ci in (2, 6)), size=8.9,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_caption(s5, 5.08, 6.28, 4.46, "NullDereference drops 26→3 (-88.5%) & ArrayBoundV2 33→9 (-72.7%) with 2/2 TP-Security intact")

    add_notes(s5, "Slide 5: Four systematic FP causes and empirical ablation results cutting noise by 91.2% while raising overall TP precision from 3.66% to 37.50%.")

    # ==================================================================
    # SLIDE 6 (Content 5): Case Study CVE-2018-19664 on wrbmp.c (Native Chain + Evidence)
    # ==================================================================
    s6 = setup_content_slide("5. Case Study: Cross-File Verification on CVE-2018-19664 (wrbmp.c)", 6)

    add_heading(s6, 0.48, 0.86, 9.00, "Fault Propagation Across 3 Translation Units (djpeg -bmp -colors 256)", color=HUST_CRIMSON, size=12.8)

    # Top: Native Editable 4-Step Chain Diagram (y=1.20..2.62)
    steps6 = [
        ("1. djpeg.c:239–240", "-colors 256 flag sets\ncinfo->quantize_colors\n= TRUE", SLATE, SOFT_ROW, LINE_GRAY),
        ("2. wrbmp.c:509–511", "JCS_CMYK sets\nput_pixel_rows; omits\nquantize check", NAVY, SOFT_BLUE, RGBColor(0x93, 0xC5, 0xFD)),
        ("3. jdmaster & wrbmp", "output_components = 1\nAllocates row buffer\nof only 1 byte / pixel", AMBER, SOFT_AMBER, RGBColor(0xFC, 0xD3, 0x4D)),
        ("4. wrbmp.c:142–148", "put_pixel_rows reads\n4 bytes/pixel (*inptr++)\nHeap Over-Read CWE-125", HUST_CRIMSON, SOFT_RED, RGBColor(0xFD, 0xA4, 0xAF)),
    ]
    sw = 2.08
    sgap = 0.24
    sx0 = 0.48
    sy = 1.22
    sh = 1.34
    for i, (st, sb, hc, fc, bc) in enumerate(steps6):
        sx = sx0 + i * (sw + sgap)
        add_diagram_box(s6, sx, sy, sw, sh, st, sb, hc, fc, bc, title_sz=9.8, body_sz=9.2, header_h=0.28)
        if i < len(steps6) - 1:
            add_connector_arrow(s6, sx + sw, sy + sh / 2, sx + sw + sgap, sy + sh / 2, SLATE)

    add_thin_hline(s6, 0.48, 2.74, 9.04, LINE_GRAY)

    # Bottom-left: Evidence terminal 08_wrbmp_cve_check.png
    _, (px, py, pw, ph) = add_pic_fit(s6, SHOT_DIR / "08_wrbmp_cve_check.png", 0.48, 2.90, 4.45, 3.22, border=True, align_top=True)
    add_caption(s6, px, py + ph + 0.05, pw, "compile_commands.json confirms -DBMP_SUPPORTED; 0 CVE alerts reported")

    add_thin_vline(s6, 5.08, 2.90, 3.60)

    # Bottom-right: 3 Technical Root Causes
    add_heading(s6, 5.26, 2.90, 4.24, "Why Intra-TU CSA Misses CVE-2018-19664", color=NAVY, size=13.2)
    add_bullets(s6, 5.26, 3.30, 4.24, 3.20, [
        ("1. Translation-Unit Isolation: ",
         "cinfo state mutates across djpeg.c, jdmaster.c, and wrbmp.c; standard scan-build analyzes each .c unit independently without cross-TU state propagation.",
         NAVY),
        ("2. Custom Indirect Allocator: ",
         "Row buffers are allocated via (*cinfo->mem->alloc_sarray) implemented in jmemmgr.c, obscuring buffer extent from wrbmp.c.",
         HUST_CRIMSON),
        ("3. Indirect Function-Pointer Dispatch: ",
         "djpeg.c:762 invokes (*dest_mgr->put_pixel_rows)(...), breaking symbolic link between jinit_write_bmp allocation (1 B/px) and CMYK loop reads (4 B/px).",
         TEXT_DARK),
    ], font_size=11.0, space_after=7.0, line_spacing=1.20)

    add_notes(s6, "Slide 6: Cross-file CVE-2018-19664 fault chain, compile_commands.json proof of -DBMP_SUPPORTED, and the 3 technical causes CSA missed it.")

    # ==================================================================
    # SLIDE 7 (Content 6): Limitations & Proposed Extensions for Final Report
    # (Strictly NO completed-work timeline or weekly schedule!)
    # ==================================================================
    s7 = setup_content_slide("6. Methodological Limitations & Proposed Final Extensions", 7)

    add_accent_bar(s7, 0.48, 0.98, 5.38, AMBER)
    add_heading(s7, 0.66, 0.96, 4.10, "Observed Methodological Limitations", color=AMBER, size=14.2)
    add_bullets(s7, 0.66, 1.40, 4.10, 5.00, [
        ("1. Cross-TU & Function-Pointer Blind Spots\n",
         "Path-sensitive symbolic execution cannot track struct-field invariants across separate C files or virtual method tables (alloc_sarray, put_pixel_rows), causing false negatives on multi-module heap bugs like CVE-2018-19664.",
         NAVY),
        ("2. High Sensitivity to Legacy C Idioms\n",
         "setjmp/longjmp error macros without noreturn hints and glibc <ctype.h> lookup macros trigger repeated false positives in core.NullDereference and ArrayBoundV2.",
         AMBER),
        ("3. Platform Mismatch in Rule Profiles\n",
         "C11 Annex K bounds checks generate 81.2% of alerts (444/547) despite *_s functions being absent on standard Linux glibc targets.",
         HUST_CRIMSON),
    ], font_size=11.4, space_after=11.0, line_spacing=1.22)

    add_thin_vline(s7, 4.96, 0.98, 5.48)

    add_accent_bar(s7, 5.16, 0.98, 5.38, GREEN)
    add_heading(s7, 5.34, 0.96, 4.18, "Proposed Extensions for Final Evaluation", color=GREEN, size=14.2)
    add_bullets(s7, 5.34, 1.40, 4.18, 5.00, [
        ("1. Hybrid Static ↔ Dynamic Validation\n",
         "Correlate CSA findings against AddressSanitizer / LeakSanitizer PoCs and coverage-guided fuzzers (AFL++, Honggfuzz), using sanitizers to catch cross-file heap overflows and verify CSA-0404/0405 at runtime.",
         GREEN),
        ("2. Platform-Tuned Analyzer Configuration\n",
         "Adopt a Linux-calibrated profile (disable C11 Annex K + add analyzer noreturn hints on error exits), reducing total alert noise by 91.2% without losing security recall.",
         NAVY),
        ("3. Patched Version & Comparative Matrix\n",
         "Re-scan libjpeg-turbo 2.0.2 to verify fix behavior and build a multi-criteria Evaluation Matrix comparing static analysis vs dynamic fuzzing across recall, precision, and compute cost.",
         HUST_CRIMSON),
    ], font_size=11.4, space_after=11.0, line_spacing=1.22)

    add_notes(s7, "Slide 7: Strictly focuses on static analysis limitations observed during experimentation and concrete methodological extensions proposed for final evaluation.")

    # ==================================================================
    # SLIDE 8: Official HUST Thank You (English)
    # ==================================================================
    for ph in thank_slide.placeholders:
        if ph.placeholder_format.idx == 12:
            ph.text = "8 / 8"
            for p in ph.text_frame.paragraphs:
                for r in p.runs:
                    r.font.name = FONT_MAIN
                    r.font.size = Pt(9.8)
                    r.font.bold = True
                    r.font.color.rgb = HUST_RED

    for sh in thank_slide.shapes:
        if not sh.is_placeholder and sh.has_text_frame and "THANK YOU" in sh.text_frame.text:
            sh.left, sh.top, sh.width, sh.height = Inches(4.35), Inches(2.55), Inches(5.10), Inches(0.95)
            tf = sh.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            r = p.add_run()
            r.text = "THANK YOU !"
            r.font.name = FONT_MAIN
            r.font.size = Pt(44)
            r.font.bold = True
            r.font.color.rgb = HUST_RED

    qa_box = thank_slide.shapes.add_textbox(Inches(4.38), Inches(3.68), Inches(5.25), Inches(1.80))
    tf_qa = qa_box.text_frame
    tf_qa.word_wrap = True
    for idx, (txt, is_b, clr, sz) in enumerate([
        ("Questions & Discussion — Member 4", True, TEXT_DARK, 15.0),
        ("Static Security Analysis of libjpeg-turbo 2.0.1 with Clang Static Analyzer", False, TEXT_MUTED, 12.2),
        ("Software Security Analysis  •  HUST 2026.1", False, HUST_CRIMSON, 12.2),
    ]):
        p = tf_qa.paragraphs[0] if idx == 0 else tf_qa.add_paragraph()
        p.space_after = Pt(6)
        r = p.add_run()
        r.text = txt
        r.font.name = FONT_MAIN
        r.font.size = Pt(sz)
        r.font.bold = is_b
        r.font.color.rgb = clr

    add_notes(thank_slide, "Slide 8: Closing and Q&A.")

    # Delete unused template slides AFTER adding all new slides
    def delete_slide_at(idx: int) -> None:
        sldIdLst = prs.slides._sldIdLst
        sldId = sldIdLst[idx]
        prs.part.drop_rel(sldId.rId)
        sldIdLst.remove(sldId)

    for idx in [7, 6, 5, 4, 3, 1, 0]:
        delete_slide_at(idx)

    # Move ThankYou (currently index 1) to end
    sldIdLst = prs.slides._sldIdLst
    thank_el = sldIdLst[1]
    sldIdLst.remove(thank_el)
    sldIdLst.append(thank_el)

    out_pptx = SLIDES_DIR / "checkpoint_m4_static.pptx"
    prs.save(out_pptx)

    with zipfile.ZipFile(out_pptx, "r") as zf:
        names = zf.namelist()
        dups = len(names) - len(set(names))

    # Programmatic audit: verify slide count, native charts, and picture shapes
    prs_chk = Presentation(str(out_pptx))
    pic_count = 0
    chart_count = 0
    for si, s in enumerate(prs_chk.slides, start=1):
        for sh in s.shapes:
            if sh.has_chart:
                chart_count += 1
            # Count content pictures excluding template images on cover/closing
            if si not in (1, len(prs_chk.slides)) and sh.shape_type == 13:  # PICTURE
                pic_count += 1

    print(
        f"[+] Saved {out_pptx} | slides={len(prs_chk.slides)} | "
        f"native_charts={chart_count} | content_evidence_pics={pic_count} | duplicate_zip={dups}"
    )
    if dups != 0:
        raise RuntimeError(f"Duplicate ZIP entries detected: {dups}")


if __name__ == "__main__":
    build_deck()
