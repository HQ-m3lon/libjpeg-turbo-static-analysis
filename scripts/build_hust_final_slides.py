#!/usr/bin/env python3
"""Build clean 8-slide Final Report deck (Cover + 7 Content, no Thank You) on HUST template."""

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
SOFT_GREEN = RGBColor(0xEC, 0xFD, 0xF5)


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


def add_heading(slide, left: float, top: float, width: float, text: str, color=HUST_CRIMSON, size=14.0):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.32))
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
    font_size=12.0, space_after=4.0, line_spacing=1.12, font_name=FONT_MAIN,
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
            r1.font.name = font_name
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = font_name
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
    r.font.size = Pt(9.3)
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
    title_sz=10.5, body_sz=9.8, header_h=0.26,
):
    """Add a 100% native editable diagram node."""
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
    tfh.margin_left = tfh.margin_right = Pt(3)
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
        Inches(left + 0.05), Inches(top + header_h + 0.03),
        Inches(width - 0.10), Inches(height - header_h - 0.05),
    )
    tfb = tb.text_frame
    tfb.word_wrap = True
    tfb.vertical_anchor = MSO_ANCHOR.MIDDLE
    tfb.margin_left = tfb.margin_right = tfb.margin_top = tfb.margin_bottom = 0
    for idx, line_txt in enumerate(body.splitlines()):
        p = tfb.paragraphs[0] if idx == 0 else tfb.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(1.2)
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


def style_table_cell(cell, text: str, bg_rgb: RGBColor, fg_rgb=TEXT_DARK, bold=False, size=9.4,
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
    diff202 = json.loads((STATIC_DIR / "v202_comparison" / "diff_201_202.json").read_text(encoding="utf-8"))
    syn_res = json.loads((STATIC_DIR / "synthetic_injection" / "injection_results.json").read_text(encoding="utf-8"))
    esbmc_res = json.loads((STATIC_DIR / "esbmc_comparison" / "esbmc_summary.json").read_text(encoding="utf-8"))

    p_uni = stats["profiles"]["csa_unified"]
    v201_m = diff202["v201"]
    v202_m = diff202["v202"]
    wt3x = diff202["walltime_benchmark_3x"]
    esbmc_map = {r["tag"]: r for r in esbmc_res["results"]}

    tpl_path = SLIDES_DIR / "hust_template.pptx"
    prs = Presentation(str(tpl_path))
    content_layout = prs.slide_layouts[3]  # '1_Section Header'
    cover_slide = prs.slides[2]

    def setup_content_slide(title_text: str):
        slide = prs.slides.add_slide(content_layout)
        for ph in list(slide.placeholders):
            idx = ph.placeholder_format.idx
            if idx == 0:
                ph.left, ph.top, ph.width, ph.height = Inches(0.28), Inches(0.05), Inches(9.44), Inches(0.54)
                tf = ph.text_frame
                tf.clear()
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT
                r = p.add_run()
                r.text = title_text
                r.font.name = FONT_MAIN
                r.font.size = Pt(24.0)
                r.font.bold = True
                r.font.color.rgb = WHITE
            elif idx in (10, 11, 12, 13):
                sp = ph._element
                sp.getparent().remove(sp)
        return slide

    # ==================================================================
    # SLIDE 1: Official HUST Cover (English)
    # ==================================================================
    title_box = cover_slide.shapes[1]
    title_box.left, title_box.top, title_box.width, title_box.height = Inches(0.45), Inches(2.00), Inches(8.10), Inches(1.75)
    tf_title = title_box.text_frame
    tf_title.clear()
    tf_title.word_wrap = True
    for idx, line in enumerate([
        "FINAL PROJECT REPORT",
        "STATIC SECURITY ANALYSIS OF libjpeg-turbo 2.0.1 & 2.0.2",
        "WITH CLANG STATIC ANALYZER",
    ]):
        p = tf_title.paragraphs[0] if idx == 0 else tf_title.add_paragraph()
        p.space_after = Pt(4)
        r = p.add_run()
        r.text = line
        r.font.name = FONT_MAIN
        r.font.size = Pt(24.0 if idx == 0 else 21.5)
        r.font.bold = True
        r.font.color.rgb = HUST_RED if idx < 2 else TEXT_DARK

    sub_box = cover_slide.shapes[2]
    sub_box.left, sub_box.top, sub_box.width, sub_box.height = Inches(0.45), Inches(4.02), Inches(8.20), Inches(2.10)
    tf_sub = sub_box.text_frame
    tf_sub.clear()
    tf_sub.word_wrap = True
    for idx, (k, v) in enumerate([
        ("Role: ", "Member 4 — Static Analysis & Cross-Method Evaluation"),
        ("Course: ", "Software Security Analysis  •  HUST 2026.1"),
        ("Scope: ", "Unified CSA, 100% Triage, PoC (Valgrind 3.22), FP Ablation, 5-Case Boundary, v2.0.2 Diff & ESBMC v8.8"),
    ]):
        p = tf_sub.paragraphs[0] if idx == 0 else tf_sub.add_paragraph()
        p.space_after = Pt(6)
        r1 = p.add_run()
        r1.text = k
        r1.font.name = FONT_MAIN
        r1.font.size = Pt(12.0)
        r1.font.bold = True
        r1.font.color.rgb = HUST_CRIMSON
        r2 = p.add_run()
        r2.text = v
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(12.0)
        r2.font.color.rgb = TEXT_DARK

    add_notes(cover_slide, "Slide 1: Final Project Cover — Static Security Analysis of libjpeg-turbo 2.0.1 & 2.0.2 with Clang Static Analyzer (Member 4).")

    # ==================================================================
    # SLIDE 2 (Content 1): CSA Architecture & Experimental Setup
    # ==================================================================
    s2 = setup_content_slide("1. CSA Architecture & Experimental Setup")

    add_heading(s2, 0.48, 0.78, 9.00, "Clang Static Analyzer (CSA) Intra-TU Symbolic Execution Pipeline", color=NAVY, size=14.0)

    w_box, gap, x0, y_row1, h_row1 = 2.06, 0.24, 0.48, 1.12, 1.18
    add_diagram_box(
        s2, x0 + 0 * (w_box + gap), y_row1, w_box, h_row1,
        "1. Build Interception",
        "scan-build / ccc-analyzer\nIntercepts CC & CXX flags\nAnalyzes each C unit",
        SLATE, SOFT_ROW, LINE_GRAY, title_sz=10.5, body_sz=10.0,
    )
    add_diagram_box(
        s2, x0 + 1 * (w_box + gap), y_row1, w_box, h_row1,
        "2. Clang Frontend",
        "Preprocessor & Parser\nBuilds AST & CFG\nfor each function",
        NAVY, SOFT_BLUE, RGBColor(0x93, 0xC5, 0xFD), title_sz=10.5, body_sz=10.0,
    )
    add_diagram_box(
        s2, x0 + 2 * (w_box + gap), y_row1, 2.38, h_row1,
        "3. Symbolic Execution",
        "Builds ExplodedGraph\nTracks SVal, RegionStore\n& RangeConstraintMgr",
        HUST_CRIMSON, SOFT_RED, RGBColor(0xFD, 0xA4, 0xAF), title_sz=10.5, body_sz=10.0,
    )
    add_diagram_box(
        s2, x0 + 2 * (w_box + gap) + 2.38 + gap, y_row1, 1.98, h_row1,
        "5. BugReporter",
        "BFS trace extraction\nOutputs .plist (XML)\n& interactive HTML",
        TEAL, SOFT_TEAL, RGBColor(0x5E, 0xEA, 0xD4), title_sz=10.5, body_sz=10.0,
    )

    ymid = y_row1 + h_row1 / 2
    add_connector_arrow(s2, x0 + w_box, ymid, x0 + w_box + gap, ymid, SLATE)
    add_connector_arrow(s2, x0 + 2 * w_box + gap, ymid, x0 + 2 * (w_box + gap), ymid, NAVY)
    add_connector_arrow(s2, x0 + 2 * (w_box + gap) + 2.38, ymid, x0 + 2 * (w_box + gap) + 2.38 + gap, ymid, HUST_CRIMSON)

    add_diagram_box(
        s2, 2.78, 2.48, 6.66, 0.70,
        "4. Modular Checkers (checkPreCall · checkLocation · checkBind · checkDeadSymbols)",
        "Default: core.*, deadcode.DeadStores, unix.Malloc  |  Added (+10): security.insecureAPI.*, alpha.security.*, alpha.unix.cstring.*",
        AMBER, SOFT_AMBER, RGBColor(0xFC, 0xD3, 0x4D), title_sz=10.5, body_sz=9.8, header_h=0.25,
    )
    add_connector_arrow(s2, 6.27, y_row1 + h_row1, 6.27, 2.48, AMBER, bidi=True)

    add_heading(s2, 0.48, 3.38, 4.38, "Experimental Setup & Cross-Tools", color=NAVY, size=14.0)
    add_bullets(s2, 0.48, 3.74, 4.38, 2.95, [
        ("• Unified Profile: ", "csa_unified (Clang 18.1.3) on Ubuntu 24.04 VM (4 vCPU, 7.8 GiB RAM).", TEXT_DARK),
        ("• Build Flags: ", "WITH_SIMD=OFF (pure-C fallback) & ENABLE_STATIC=OFF (shared-only).", TEXT_DARK),
        ("• Cross-Tools: ", "Validated findings via Valgrind 3.22, ASan/LSan, and ESBMC v8.8.", TEXT_DARK),
        ("• Verification: ", "CTest 151/151 passed (302/302 if static ON); 143 cmds = 143 .plist.", GREEN),
    ], font_size=12.0, space_after=4.0, line_spacing=1.14)

    _, (px, py, pw, ph) = add_pic_fit(s2, SHOT_DIR / "02_csa_unified_run_summary.png", 5.00, 3.38, 4.52, 2.75, border=True, align_top=True)
    add_caption(s2, px, py + ph + 0.04, pw, f"Ubuntu VM baseline: {p_uni['timing']['elapsed_sec']}s wall time, {p_uni['timing']['max_rss_mb']} MB RSS, 151/151 CTest passed")

    add_notes(s2, "Slide 2: CSA internal 5-layer pipeline, normalized build (151/151 shared vs 302/302 dual), and cross-validation stack (Valgrind 3.22, LSan, ESBMC v8.8).")

    # ==================================================================
    # SLIDE 3 (Content 2): Quantitative Results & Precision
    # ==================================================================
    s3 = setup_content_slide("2. Quantitative Results & Precision")

    kpis = [
        (f"{p_uni['raw_count']} → {p_uni['unique_count']}", "Deduplicated Alerts", NAVY),
        (str(p_uni["by_triage"]["TP-Security"]), "TP-Security", GREEN),
        (str(p_uni["by_triage"]["TP-Quality"]), "TP-Quality", TEAL),
        (str(p_uni["by_triage"]["FP"]), "FP (0 Unknown)", AMBER),
    ]
    kx = 0.48
    for val, lbl, clr in kpis:
        tb = s3.shapes.add_textbox(Inches(kx), Inches(0.84), Inches(1.12), Inches(0.74))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = val
        r1.font.name = FONT_MAIN
        r1.font.size = Pt(17.0 if len(val) < 6 else 14.0)
        r1.font.bold = True
        r1.font.color.rgb = clr
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = lbl
        r2.font.name = FONT_MAIN
        r2.font.size = Pt(9.2)
        r2.font.color.rgb = TEXT_MUTED
        kx += 1.15

    chart_data = CategoryChartData()
    chart_data.categories = ["Tier 1\n(djpeg/writers)", "Tier 2\n(Core Decoder)", "Tier 3\n(Encoder/TJ)"]
    chart_data.add_series("Unique Alerts", (p_uni["by_tier"]["Tier1-djpeg"], p_uni["by_tier"]["Tier2-core-decoder"], p_uni["by_tier"]["Tier3-other"]))
    chart_data.add_series("True Positives (Sec + Qual)", (1, 2, 17))

    chart_frame = s3.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.45), Inches(1.68), Inches(4.45), Inches(4.54), chart_data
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

    add_heading(s3, 5.04, 0.84, 4.48, "Per-Checker Precision (100% Triaged)", color=HUST_CRIMSON, size=14.0)
    tbl_data = [
        ("DeprecatedOrUnsafeBufferHandling", "444", "0", "2", "442", "0.45%"),
        ("alpha.security.ArrayBoundV2", "33", "0", "0", "33", "0.00%"),
        ("core.NullDereference", "26", "0", "0", "26", "0.00%"),
        ("deadcode.DeadStores", "16", "0", "16", "0", "100.0%"),
        ("unix.Malloc", "1", "1", "0", "0", "100.0%"),
        ("core.uninitialized.Assign", "1", "1", "0", "0", "100.0%"),
        ("Other 8 checkers (MallocOvf, NonNull...)", "26", "0", "0", "26", "0.00%"),
        ("TOTAL (14 active checkers)", "547", "2", "18", "527", "3.66%"),
    ]
    tbl_sh = s3.shapes.add_table(len(tbl_data) + 1, 6, Inches(5.02), Inches(1.28), Inches(4.52), Inches(4.35))
    tbl = tbl_sh.table
    for ci, w in enumerate([2.06, 0.48, 0.40, 0.48, 0.46, 0.64]):
        tbl.columns[ci].width = Inches(w)

    hdrs = ["Checker", "Uniq", "Sec", "Qual", "FP", "TP %"]
    for ci, h in enumerate(hdrs):
        style_table_cell(tbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.6,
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
            sz = 9.0 if (ci == 0 and len(val) > 28) else (9.5 if not is_last else 9.6)
            style_table_cell(
                tbl.cell(ri, ci), val, bg, fg, bold=bld, size=sz,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_caption(s3, 0.48, 6.32, 9.04, "Reconciliation: 143 .plist files emit 794 raw diagnostics → 547 unique alerts (459 HTML reports + 88 merged duplicates)")

    add_notes(s3, "Slide 3: Native chart of 547 unique alerts across module tiers, 14-checker precision matrix, and exact 459 HTML vs 794 raw vs 547 unique reconciliation.")

    # ==================================================================
    # SLIDE 4 (Content 3): Security Findings in turbojpeg.c
    # ==================================================================
    s4 = setup_content_slide("3. Security Findings in turbojpeg.c")

    _, (px, py, pw, ph) = add_pic_fit(s4, SHOT_DIR / "06_finding_tp_turbojpeg_leak.png", 0.50, 0.86, 3.92, 5.45, border=True)
    add_caption(s4, px, py + ph + 0.05, pw, "scan-build trace for CSA-0404 (turbojpeg.c:629–651)")

    add_heading(s4, 4.86, 0.84, 4.66, "CSA-0404 · Latent Heap Leak (CWE-401)", color=GREEN, size=14.0)
    add_bullets(s4, 4.86, 1.18, 4.66, 2.00, [
        ("• Location: ", "turbojpeg.c:651 in tjCompress2() (70-step trace, unix.Malloc).", TEXT_DARK),
        ("• Mechanism: ", "Allocates row_pointer at L629; return -1 at L651 skips bailout cleanup.", TEXT_DARK),
        ("• Risk Rating: ", "Latent Defect (Potential: High · Runtime 2.0.1: Low via longjmp); needs hardening.", GREEN),
    ], font_size=12.0, space_after=4.0, line_spacing=1.12)

    add_heading(s4, 4.86, 3.24, 4.66, "CSA-0405 · Uninitialized Read (CWE-457)", color=AMBER, size=14.0)
    add_bullets(s4, 4.86, 3.58, 4.66, 1.65, [
        ("• Location: ", "turbojpeg.c:691 in tjCompress() (uninitialized.Assign).", TEXT_DARK),
        ("• Mechanism: ", "size is uninitialized at L679; early error still writes *jpegSize = size.", TEXT_DARK),
        ("• Impact: ", "Leaks prior stack frame words into caller *jpegSize on rc = -1.", AMBER),
    ], font_size=12.0, space_after=4.0, line_spacing=1.12)

    add_heading(s4, 4.86, 5.32, 4.66, "Code-Quality Findings (TP-Quality = 18)", color=SLATE, size=14.0)
    add_bullets(s4, 4.86, 5.66, 4.66, 0.95, [
        ("", "16 deadcode.DeadStores (100% precision) + 2 internal sprintf calls in jerror.c:192,194 (bounded by JMSG_LENGTH_MAX=200 & JMSG_STR_PARM_MAX=80; snprintf hardening).", TEXT_DARK),
    ], font_size=12.0, space_after=0, line_spacing=1.12)

    add_notes(s4, "Slide 4: CSA-0404 classified as Latent Defect (Potential High / Runtime 2.0.1 Low via THROW/longjmp), CSA-0405 CWE-457 uninitialized read, and bounded jerror.c sprintf clarification.")

    # ==================================================================
    # SLIDE 5 (Content 4): PoC, Valgrind & Minimal Patch
    # ==================================================================
    s5 = setup_content_slide("4. PoC, Valgrind & Minimal Patch")

    add_heading(s5, 0.48, 0.84, 4.24, "Isolated PoC & Valgrind 3.22.0", color=NAVY, size=14.0)
    add_bullets(s5, 0.48, 1.18, 4.24, 1.96, [
        ("• -Wl,-z,now Stack Proof: ", "Disables lazy PLT wipe; poison_stack leaks 0xcafebabecafed00d into out_size.", HUST_CRIMSON),
        ("• Valgrind Memcheck: ", "--track-origins=yes flags 97 errors (14 ctx) pre-patch vs 0 post-patch.", GREEN),
    ], font_size=12.0, space_after=4.5, line_spacing=1.13)

    add_heading(s5, 0.48, 3.16, 4.24, "Before vs After Minimal 3-Hunk Patch", color=HUST_CRIMSON, size=14.0)
    poc_tbl_sh = s5.shapes.add_table(6, 3, Inches(0.48), Inches(3.52), Inches(4.24), Inches(2.86))
    ptbl = poc_tbl_sh.table
    for ci, w in enumerate([1.34, 1.56, 1.34]):
        ptbl.columns[ci].width = Inches(w)

    for ci, h in enumerate(["Check Metric", "Unpatched 2.0.1", "Minimal Patch"]):
        style_table_cell(ptbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.4,
                         align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_header=True)

    poc_rows = [
        ("CSA-0405 out_size", "0xdeadbeef →\n0xcafebabecafed00d", "0xdeadbeef preserved"),
        ("Valgrind 3.22.0", "97 errors (14 ctx)", "0 errors (0 B leaked)"),
        ("CSA-0404 (LSan/VG)", "0 B (Latent Defect)", "0 B (goto bailout)"),
        ("CSA (L651/L691)", "2 (TP-Security)", "0 alerts"),
        ("CTest (-g -O0)", "151/151 (137.27s)", "151/151 (137.88s)"),
    ]
    for ri, row in enumerate(poc_rows, start=1):
        is_last = (ri == len(poc_rows))
        bg = SOFT_ROW if ri % 2 == 0 else WHITE
        for ci, val in enumerate(row):
            fg = TEXT_DARK
            bld = (ci == 2)
            if ci == 1 and ri in (1, 2):
                fg = HUST_CRIMSON
                bld = True
            elif ci == 2:
                fg = GREEN
            style_table_cell(
                ptbl.cell(ri, ci), val, bg, fg, bold=bld, size=8.9,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_caption(s5, 0.48, 6.46, 4.24, "Artifacts saved in results/static/poc_verification/")

    add_thin_vline(s5, 4.86, 0.88, 5.82)

    _, (px, py, pw, ph) = add_pic_fit(s5, SHOT_DIR / "09_poc_turbojpeg_verification.png", 5.00, 0.88, 4.52, 2.72, border=True, align_top=True)
    add_caption(s5, px, py + ph + 0.04, pw, "Sentinel leak (0xcafebabecafed00d), Valgrind Memcheck & 151/151 CTest")

    add_heading(s5, 5.00, 3.92, 4.52, "Minimal Fix Applied (3-Hunk Patch)", color=GREEN, size=14.0)
    add_bullets(s5, 5.00, 4.26, 4.52, 2.40, [
        ("1. Leak Guard (L651): ", "Use retval = -1; goto bailout; to always free row_pointer.", TEXT_DARK),
        ("2. Init Local (L679): ", "Set unsigned long size = 0; to eliminate stack garbage.", TEXT_DARK),
        ("3. Output Guard (L691): ", "Write *jpegSize only when retval == 0, preserving sentinel.", GREEN),
    ], font_size=12.0, space_after=4.5, line_spacing=1.14)

    add_notes(s5, "Slide 5: Dynamic PoC proof with -Wl,-z,now revealing 0xcafebabecafed00d overwrite, Valgrind 3.22.0 Memcheck (97 errors -> 0), and 151/151 CTest verification.")

    # ==================================================================
    # SLIDE 6 (Content 5): FP Root Causes & Ablation Study
    # ==================================================================
    s6 = setup_content_slide("5. FP Root Causes & Ablation Study")

    _, (px, py, pw, ph) = add_pic_fit(s6, SHOT_DIR / "07_finding_fp_djpeg_errexit.png", 0.56, 0.84, 3.96, 2.66, border=True, align_top=True)
    add_caption(s6, px, py + ph + 0.04, pw, "CSA-0059 (djpeg.c:676): assumes execution past ERREXIT()")

    add_heading(s6, 0.48, 3.82, 4.30, "Four Systematic FP Causes (n = 527)", color=AMBER, size=14.0)
    add_bullets(s6, 0.48, 4.16, 4.30, 2.55, [
        ("1. C11 Annex K (442/444): ", "Flags memcpy/snprintf absent on GNU glibc.", TEXT_DARK),
        ("2. ERREXIT() noreturn: ", "Drives 23/26 NullDeref & 24/33 ArrayBoundV2 FPs.", TEXT_DARK),
        ("3. <ctype.h> + Taint: ", "__ctype_b_loc()[ch] lookup flagged at rdswitch.c.", TEXT_DARK),
        ("4. LP64 Invariants: ", "MallocOverflow safe on 64-bit size_t; Huff len<=15.", TEXT_DARK),
    ], font_size=12.0, space_after=3.5, line_spacing=1.12)

    add_thin_vline(s6, 4.92, 0.88, 5.75)

    ab_data = CategoryChartData()
    ab_data.categories = ["1. Unified\nProfile", "2. - Disable\nC11 Annex K", "3. + ERREXIT\nnoreturn"]
    ab_data.add_series("Unique Alerts", [r["unique_count"] for r in ablation])
    ab_data.add_series("False Positives", [r["fp"] for r in ablation])

    ab_cf = s6.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(5.10), Inches(0.84), Inches(4.42), Inches(3.25), ab_data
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
    ac.value_axis.maximum_scale = 700

    ab_tbl_sh = s6.shapes.add_table(4, 7, Inches(5.06), Inches(4.28), Inches(4.50), Inches(1.88))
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

    add_caption(s6, 5.08, 6.24, 4.46, "NullDereference drops 26→3 (-88.5%) & ArrayBoundV2 33→9 (-72.7%) with 2/2 TP-Security intact")

    add_notes(s6, "Slide 6: Four systematic FP root causes and controlled ablation cutting noise by 91.2% without losing CSA-0404/0405.")

    # ==================================================================
    # SLIDE 7 (Content 6): CSA Boundary: Synthetic 5-Case
    # ==================================================================
    s7 = setup_content_slide("6. CSA Boundary: Synthetic 5-Case")

    add_heading(s7, 0.48, 0.80, 9.00, "Controlled 1-Byte OOB (small_buf[1]): Separating Cross-TU vs volatile Callback", color=NAVY, size=14.0)

    syn_boxes = [
        ("A · Intra-Func", "wrbmp.c:case_a()\nsmall_buf[1]=0xAA\nDETECTED", GREEN, SOFT_GREEN, RGBColor(0x6E, 0xE7, 0xB7)),
        ("B1 · Intra-TU", "case_b1→callee()\nDirect same TU\nDETECTED", GREEN, SOFT_GREEN, RGBColor(0x6E, 0xE7, 0xB7)),
        ("B2 · Intra-TU*cb", "case_b2→(*cb)()\nvolatile same TU\nDETECTED", GREEN, SOFT_GREEN, RGBColor(0x6E, 0xE7, 0xB7)),
        ("C1 · Cross-TU", "djpeg.c→wrbmp.c\nDirect cross-TU\nMISSED (0)", HUST_CRIMSON, SOFT_RED, RGBColor(0xFD, 0xA4, 0xAF)),
        ("C2 · Cross+cb", "djpeg→(*cb)→wrbmp\nCross-TU volatile\nMISSED (0)", HUST_CRIMSON, SOFT_RED, RGBColor(0xFD, 0xA4, 0xAF)),
    ]
    bw, bgap, bx0, by, bh = 1.66, 0.19, 0.48, 1.18, 1.24
    for i, (bt, bb, hc, fc, bc) in enumerate(syn_boxes):
        bx = bx0 + i * (bw + bgap)
        add_diagram_box(s7, bx, by, bw, bh, bt, bb, hc, fc, bc, title_sz=10.2, body_sz=9.6, header_h=0.25)
        if i < len(syn_boxes) - 1:
            add_connector_arrow(s7, bx + bw, by + bh / 2, bx + bw + bgap, by + bh / 2, SLATE)

    add_thin_hline(s7, 0.48, 2.58, 9.04, LINE_GRAY)

    add_heading(s7, 0.48, 2.74, 4.10, "Controlled Boundary Conclusions", color=TEAL, size=14.0)
    add_bullets(s7, 0.48, 3.10, 4.10, 3.55, [
        ("• Overall Recall: ", f"Detected {syn_res['detected_count']}/{syn_res['total_cases']} (60.0%) on djpeg (60 .plist).", GREEN),
        ("• Volatile Same-TU: ", "Case B2 detected (ArrayBoundV2, 5 steps) inside wrbmp.c.", TEXT_DARK),
        ("• Cross-TU Wall: ", "Direct Case C1 missed across .c files even with no callback.", HUST_CRIMSON),
        ("• CVE-2018-19664 Link: ", "-DBMP_SUPPORTED active, yet 0 CVE alerts (CTU=OFF bottleneck).", NAVY),
    ], font_size=12.0, space_after=4.5, line_spacing=1.14)

    add_thin_vline(s7, 4.72, 2.74, 3.85)

    _, (px, py, pw, ph) = add_pic_fit(s7, SHOT_DIR / "11_synthetic_injection_boundary.png", 4.86, 2.78, 4.66, 3.30, border=True)
    add_caption(s7, px, py + ph + 0.04, pw, "5-case Synthetic Injection (3/5 DETECTED) & FP Ablation verification")

    add_notes(s7, "Slide 7: 5-Case Synthetic Injection isolates Cross-TU vs volatile indirect calls — B2 detected intra-TU while direct C1 across TUs is missed; links to CVE-2018-19664 (-DBMP_SUPPORTED active, 0 CVE alerts).")

    # ==================================================================
    # SLIDE 8 (Content 7 — Final Slide): v2.0.2 Diff & ESBMC v8.8 vs CSA
    # ==================================================================
    s8 = setup_content_slide("7. v2.0.2 Diff & ESBMC v8.8 vs CSA")

    csa4_202 = diff202["csa0404_in_202"][0]["line"]
    csa5_202 = diff202["csa0405_in_202"][0]["line"]
    w1, w2 = wt3x["2.0.1"], wt3x["2.0.2"]
    c_a = esbmc_map["syn_case_a"]
    c_404 = esbmc_map["tj_csa0404_unpatched"]
    c_405 = esbmc_map["tj_csa0405_unpatched"]
    c_real = esbmc_map["real_djpeg_wrbmp"]

    add_heading(s8, 0.48, 0.80, 4.30, "Version Diff: 2.0.1 vs Patched 2.0.2", color=NAVY, size=14.0)
    cmp_tbl_sh = s8.shapes.add_table(5, 4, Inches(0.48), Inches(1.14), Inches(4.30), Inches(1.44))
    ctbl = cmp_tbl_sh.table
    for ci, w in enumerate([1.42, 0.94, 0.94, 1.00]):
        ctbl.columns[ci].width = Inches(w)

    for ci, h in enumerate(["Metric", "2.0.1", "2.0.2", "Delta"]):
        style_table_cell(ctbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.0,
                         align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_header=True)

    cmp_rows = [
        ("Raw / Unique", f"{v201_m['raw_diagnostics']}/{v201_m['unique_warnings']}", f"{v202_m['raw_diagnostics']}/{v202_m['unique_warnings']}", "+0"),
        ("wrbmp.c Alerts", f"{diff202['wrbmp_warnings_201']} (C11 FP)", f"{diff202['wrbmp_warnings_202']} (C11 FP)", "+0"),
        ("CSA-0404 / 0405", "L651 / L691", f"L{csa4_202} / L{csa5_202}", "Unfixed"),
        ("3-Run Min / CTest", f"{w1['min_wall_sec']:.1f}s / 151", f"{w2['min_wall_sec']:.1f}s / 151", "+0.6s / 0 fail"),
    ]
    for ri, row in enumerate(cmp_rows, start=1):
        is_last = (ri == len(cmp_rows))
        bg = SOFT_ROW if ri % 2 == 0 else WHITE
        for ci, val in enumerate(row):
            fg = TEXT_DARK
            bld = (ci == 0)
            if ci == 3 and val == "Unfixed":
                fg = HUST_CRIMSON
                bld = True
            elif ci == 3 and val == "+0":
                fg = NAVY
                bld = True
            elif ci == 3 and val == "+0.6s / 0 fail":
                fg = GREEN
                bld = True
            elif ci == 2 and ri == 3:
                fg = HUST_CRIMSON
                bld = True
            style_table_cell(
                ctbl.cell(ri, ci), val, bg, fg, bold=bld, size=8.6,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_bullets(s8, 0.48, 2.66, 4.30, 0.62, [
        ("• Blind to CVE Fix: ", "2.0.2 fixes wrbmp.c, yet CSA stays +0; both API bugs persist.", AMBER),
    ], font_size=12.0, space_after=0, line_spacing=1.12)

    add_thin_hline(s8, 0.48, 3.34, 4.30, LINE_GRAY)

    add_heading(s8, 0.48, 3.44, 4.30, "ESBMC v8.8 (BMC) vs CSA Runs", color=HUST_CRIMSON, size=14.0)
    etbl_sh = s8.shapes.add_table(5, 4, Inches(0.48), Inches(3.78), Inches(4.30), Inches(2.16))
    etbl = etbl_sh.table
    for ci, w in enumerate([1.28, 0.72, 1.48, 0.82]):
        etbl.columns[ci].width = Inches(w)

    for ci, h in enumerate(["Target", "CSA", "ESBMC v8.8", "Cost"]):
        style_table_cell(etbl.cell(0, ci), h, SOFT_ROW, HUST_CRIMSON, bold=True, size=9.0,
                         align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_header=True)

    es_rows = [
        ("Synthetic A..C2", "3/5", "5/5 FAILED (CWE-787)", f"{c_a['wall_sec']:.2f}s/97M"),
        ("Slice CSA-0404", "Leak", "FAILED(401)→PASS", f"{c_404['wall_sec']:.2f}s/96M"),
        ("Slice CSA-0405*", "Uninit", "assert FAILED→PASS", f"{c_405['wall_sec']:.2f}s/96M"),
        ("Real djpeg+wrbmp", "Full TU", "TIMEOUT (882 VCC)", f"{c_real['wall_sec']:.1f}s/1.3G"),
    ]
    for ri, row in enumerate(es_rows, start=1):
        is_last = (ri == len(es_rows))
        bg = SOFT_ROW if ri % 2 == 0 else WHITE
        for ci, val in enumerate(row):
            fg = HUST_CRIMSON if (is_last and ci in (2, 3)) else (GREEN if (ri < 4 and ci == 2) else TEXT_DARK)
            bld = (ci == 0) or (ri == 4 and ci == 2)
            style_table_cell(
                etbl.cell(ri, ci), val, bg, fg, bold=bld, size=8.6,
                align=(PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER), is_last=is_last,
            )

    add_caption(s8, 0.48, 6.04, 4.30, "*CSA-0405 needs explicit assert() (0 default VCCs; counterexample 0xFF..FF)")

    add_thin_vline(s8, 4.90, 0.86, 5.72)

    _, (px, py, pw, ph) = add_pic_fit(s8, SHOT_DIR / "12_esbmc_vs_csa_comparison.png", 5.04, 0.86, 4.48, 2.66, border=True, align_top=True)
    add_caption(s8, px, py + ph + 0.04, pw, "ESBMC v8.8.0 results across 5-case, TurboJPEG slices & real targets")

    add_heading(s8, 5.04, 3.84, 4.48, "Practical Role & Takeaways", color=TEAL, size=14.0)
    add_bullets(s8, 5.04, 4.20, 4.48, 2.45, [
        ("• Whole-Program GOTO: ", "Links multi-file A..C2 together, catching C1 & C2 (<0.7s).", GREEN),
        ("• Solver Explosion: ", "Real djpeg+wrbmp hits 1.29 GB / 45.2s timeout & loses *dest_mgr.", HUST_CRIMSON),
        ("• Slice Verifier Role: ", "Not a CSA replacement; verifies small API patches alongside tuned CSA (-91.2%) & Fuzzing.", TEAL),
    ], font_size=12.0, space_after=4.5, line_spacing=1.13)

    add_notes(s8, "Slide 8 (Final): Cross-version 2.0.1 vs 2.0.2 (+0 delta, CSA-0404/0405 at L668/L708) paired with ESBMC v8.8.0 vs CSA (5/5 small slices vs 45.2s/1.29 GB timeout on real djpeg+wrbmp).")

    # Delete ALL unused template slides [8, 7, 6, 5, 4, 3, 1, 0] -> keep Cover (index 2 -> 0) + 7 added content slides
    def delete_slide_at(idx: int) -> None:
        sldIdLst = prs.slides._sldIdLst
        sldId = sldIdLst[idx]
        prs.part.drop_rel(sldId.rId)
        sldIdLst.remove(sldId)

    for idx in [8, 7, 6, 5, 4, 3, 1, 0]:
        delete_slide_at(idx)

    out_pptx = SLIDES_DIR / "final_m4_static.pptx"
    prs.save(out_pptx)

    with zipfile.ZipFile(out_pptx, "r") as zf:
        names = zf.namelist()
        dups = len(names) - len(set(names))

    prs_chk = Presentation(str(out_pptx))
    pic_count = 0
    chart_count = 0
    for si, s in enumerate(prs_chk.slides, start=1):
        for sh in s.shapes:
            if sh.has_chart:
                chart_count += 1
            if si > 1 and sh.shape_type == 13:
                pic_count += 1

    print(
        f"[+] Saved {out_pptx} | slides={len(prs_chk.slides)} | "
        f"native_charts={chart_count} | content_evidence_pics={pic_count} | duplicate_zip={dups}"
    )
    if dups != 0:
        raise RuntimeError(f"Duplicate ZIP entries detected: {dups}")


if __name__ == "__main__":
    build_deck()
