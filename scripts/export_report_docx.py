#!/usr/bin/env python3
"""Export report/Static_Analysis_Report.md to a minimalist 2-color academic A4 Word (.docx) document."""

from pathlib import Path
from urllib.parse import unquote, urlparse

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from markdown_it import MarkdownIt
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
MD_PATH = BASE_DIR / "report" / "Static_Analysis_Report.md"
DOCX_PATH = BASE_DIR / "report" / "Static_Analysis_Report.docx"

FONT_BODY = "Times New Roman"
FONT_CODE = "Consolas"

# Strictly 2 ink colors only: HUST Red for headings, Black for all body/tables/captions/code
HUST_RED = RGBColor(0xC0, 0x00, 0x00)
BLACK = RGBColor(0x00, 0x00, 0x00)

CONTENT_WIDTH_CM = 16.5


def resolve_local_path(uri: str) -> Path | None:
    if uri.startswith("file:///"):
        parsed = urlparse(uri)
        raw_path = unquote(parsed.path)
        if len(raw_path) >= 3 and raw_path[0] == "/" and raw_path[2] == ":":
            raw_path = raw_path[1:]
        p = Path(raw_path)
        return p if p.exists() else None
    p = (MD_PATH.parent / uri).resolve()
    return p if p.exists() else None


def set_cell_margins(cell, top=60, bottom=60, left=80, right=80) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tcMar.append(el)
    tcPr.append(tcMar)


def set_booktabs_borders(cell, top=None, bottom=None) -> None:
    """Minimalist academic booktabs borders: horizontal black rules only, no vertical lines."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side in ("left", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "none")
        tcBorders.append(el)
    for side, sz in (("top", top), ("bottom", bottom)):
        el = OxmlElement(f"w:{side}")
        if sz:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
        else:
            el.set(qn("w:val"), "none")
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def style_code_paragraph(paragraph) -> None:
    """Minimalist pure-white code block with a thin left black rule only."""
    pPr = paragraph._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="6" w:space="8" w:color="000000"/>'
            f'</w:pBdr>'
        )
    )


def extract_plain_text(tokens) -> str:
    if not tokens:
        return ""
    out = []
    for tok in tokens:
        if tok.type in ("text", "code_inline"):
            out.append(tok.content)
        elif tok.type in ("softbreak", "hardbreak"):
            out.append(" ")
    return "".join(out)


def add_inline_runs(
    paragraph,
    children,
    base_size: float = 11.5,
    base_color: RGBColor = BLACK,
    base_bold: bool = False,
    base_italic: bool = False,
) -> None:
    if not children:
        return
    bold = base_bold
    italic = base_italic
    for tok in children:
        t = tok.type
        if t == "strong_open":
            bold = True
        elif t == "strong_close":
            bold = base_bold
        elif t == "em_open":
            italic = True
        elif t == "em_close":
            italic = base_italic
        elif t in ("link_open", "link_close"):
            continue
        elif t == "softbreak":
            r = paragraph.add_run(" ")
            r.font.name = FONT_BODY
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
        elif t == "hardbreak":
            r = paragraph.add_run("\n")
            r.font.name = FONT_BODY
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
        elif t == "code_inline":
            r = paragraph.add_run(tok.content)
            r.font.name = FONT_CODE
            r.font.size = Pt(max(base_size - 1.5, 8.5))
            r.font.bold = bold
            r.font.italic = italic
            r.font.color.rgb = base_color
        elif t == "text":
            r = paragraph.add_run(tok.content)
            r.font.name = FONT_BODY
            r.font.size = Pt(base_size)
            r.font.bold = bold
            r.font.italic = italic
            r.font.color.rgb = base_color


def render_image_block(doc: Document, img_tok, fig_idx: int) -> bool:
    src = img_tok.attrGet("src") or ""
    alt = img_tok.content or ""
    if not alt and img_tok.children:
        alt = extract_plain_text(img_tok.children)
    local = resolve_local_path(src)
    if not local:
        print(f"[!] Missing image: {src}")
        return False

    with Image.open(local) as im:
        iw, ih = im.size
    ratio = iw / ih
    if ratio >= 1.2:
        w_cm = 15.0
        h_cm = w_cm / ratio
        if h_cm > 10.0:
            h_cm = 10.0
            w_cm = h_cm * ratio
    else:
        h_cm = 11.2
        w_cm = h_cm * ratio
        if w_cm > 14.0:
            w_cm = 14.0
            h_cm = w_cm / ratio

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(local), width=Cm(w_cm), height=Cm(h_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(f"Figure {fig_idx}: {alt}")
    rc.font.name = FONT_BODY
    rc.font.size = Pt(10.0)
    rc.font.italic = True
    rc.font.color.rgb = BLACK
    return True


def compute_col_widths(rows_data: list[list[tuple]], total_cm: float = CONTENT_WIDTH_CM) -> list[float]:
    ncols = len(rows_data[0])
    weights = [0.0] * ncols
    for r in rows_data:
        for ci, (cell_tokens, _align) in enumerate(r):
            txt = extract_plain_text(cell_tokens)
            score = max(len(txt), 4)
            weights[ci] = max(weights[ci], min(score, 46))
    adj = [max(w ** 0.72, 2.2) for w in weights]
    s = sum(adj)
    widths = [total_cm * a / s for a in adj]
    min_w = 0.95 if ncols >= 9 else 1.35
    for i in range(ncols):
        if widths[i] < min_w:
            widths[i] = min_w
    scale = total_cm / sum(widths)
    return [w * scale for w in widths]


def main() -> None:
    raw_md = MD_PATH.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark", {"html": False, "typographer": False}).enable("table")
    md.validateLink = lambda url: True
    tokens = md.parse(raw_md)

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.0)

    # No header and no footer
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False

    normal_style = doc.styles["Normal"]
    normal_style.font.name = FONT_BODY
    normal_style.font.size = Pt(11.5)
    normal_style.font.color.rgb = BLACK

    list_stack: list[tuple[str, int]] = []
    fig_counter = 0
    table_count = 0

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        t = tok.type

        if t == "heading_open":
            level = int(tok.tag[1])
            inline_tok = tokens[i + 1]
            p = doc.add_paragraph()
            if level == 1:
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(10)
                p.paragraph_format.line_spacing = 1.15
                add_inline_runs(p, inline_tok.children, base_size=16.5, base_color=HUST_RED, base_bold=True)
            elif level == 2:
                p.paragraph_format.space_before = Pt(14)
                p.paragraph_format.space_after = Pt(5)
                p.paragraph_format.keep_with_next = True
                add_inline_runs(p, inline_tok.children, base_size=13.5, base_color=HUST_RED, base_bold=True)
            else:
                p.paragraph_format.space_before = Pt(9)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.keep_with_next = True
                add_inline_runs(p, inline_tok.children, base_size=12.0, base_color=HUST_RED, base_bold=True)
            i += 3
            continue

        if t == "hr":
            # Omit horizontal rules between sections for minimalist layout
            i += 1
            continue

        if t in ("blockquote_open", "blockquote_close"):
            i += 1
            continue

        if t == "bullet_list_open":
            list_stack.append(("bullet", 0))
            i += 1
            continue

        if t == "ordered_list_open":
            start = 1
            if tok.attrGet("start"):
                start = int(tok.attrGet("start"))
            list_stack.append(("ordered", start - 1))
            i += 1
            continue

        if t in ("bullet_list_close", "ordered_list_close"):
            if list_stack:
                list_stack.pop()
            i += 1
            continue

        if t == "list_item_open":
            if list_stack and list_stack[-1][0] == "ordered":
                kind, num = list_stack[-1]
                list_stack[-1] = (kind, num + 1)
            i += 1
            continue

        if t == "list_item_close":
            i += 1
            continue

        if t in ("fence", "code_block"):
            code_text = tok.content.rstrip("\n")
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.35 * len(list_stack) + 0.45)
            p.paragraph_format.right_indent = Cm(0.25)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.08
            p.paragraph_format.keep_together = True
            style_code_paragraph(p)
            r = p.add_run(code_text)
            r.font.name = FONT_CODE
            r.font.size = Pt(9.0)
            r.font.color.rgb = BLACK
            i += 1
            continue

        if t == "paragraph_open":
            inline_tok = tokens[i + 1]
            children = inline_tok.children or []
            non_empty = [c for c in children if not (c.type == "text" and not c.content.strip())]
            if len(non_empty) == 1 and non_empty[0].type == "image":
                fig_counter += 1
                render_image_block(doc, non_empty[0], fig_counter)
                i += 3
                continue

            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if list_stack else WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(4.5)
            if list_stack:
                depth = len(list_stack)
                p.paragraph_format.left_indent = Cm(0.65 * depth)
                p.paragraph_format.first_line_indent = Cm(-0.38)
                p.paragraph_format.space_after = Pt(3.0)
                kind, num = list_stack[-1]
                prev_type = tokens[i - 1].type if i > 0 else ""
                if prev_type == "list_item_open":
                    prefix = f"{num}. " if kind == "ordered" else ("•  " if depth == 1 else "◦  ")
                    rp = p.add_run(prefix)
                    rp.font.name = FONT_BODY
                    rp.font.size = Pt(11.5)
                    rp.font.bold = (kind == "ordered")
                    rp.font.color.rgb = BLACK
            add_inline_runs(p, children, base_size=11.5, base_color=BLACK)
            i += 3
            continue

        if t == "table_open":
            rows_data: list[list[tuple]] = []
            has_header = False
            i += 1
            while i < n and tokens[i].type != "table_close":
                tt = tokens[i].type
                if tt == "thead_open":
                    has_header = True
                elif tt == "tr_open":
                    row_cells = []
                    i += 1
                    while i < n and tokens[i].type != "tr_close":
                        if tokens[i].type in ("th_open", "td_open"):
                            style_attr = tokens[i].attrGet("style") or ""
                            align = WD_ALIGN_PARAGRAPH.LEFT
                            if "text-align:right" in style_attr:
                                align = WD_ALIGN_PARAGRAPH.RIGHT
                            elif "text-align:center" in style_attr:
                                align = WD_ALIGN_PARAGRAPH.CENTER
                            cell_inline = tokens[i + 1]
                            row_cells.append((cell_inline.children or [], align))
                            i += 3
                            continue
                        i += 1
                    rows_data.append(row_cells)
                i += 1

            if rows_data:
                table_count += 1
                ncols = len(rows_data[0])
                col_widths = compute_col_widths(rows_data)
                tbl = doc.add_table(rows=len(rows_data), cols=ncols)
                tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                tbl.autofit = False

                for ri, row_cells in enumerate(rows_data):
                    row = tbl.rows[ri]
                    set_row_cant_split(row)
                    is_hdr = (ri == 0 and has_header)
                    is_last = (ri == len(rows_data) - 1)
                    if is_hdr:
                        set_row_header(row)

                    for ci, (cell_tokens, align) in enumerate(row_cells):
                        cell = row.cells[ci]
                        cell.width = Cm(col_widths[ci])
                        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                        set_cell_margins(
                            cell,
                            top=60,
                            bottom=60,
                            left=(40 if ncols >= 9 else 80),
                            right=(40 if ncols >= 9 else 80),
                        )
                        if is_hdr:
                            set_booktabs_borders(cell, top=8, bottom=6)
                        elif is_last:
                            set_booktabs_borders(cell, top=None, bottom=8)
                        else:
                            set_booktabs_borders(cell, top=None, bottom=None)

                        cp = cell.paragraphs[0]
                        cp.alignment = align
                        cp.paragraph_format.space_before = Pt(0)
                        cp.paragraph_format.space_after = Pt(0)
                        cp.paragraph_format.line_spacing = 1.08
                        if is_hdr:
                            cp.paragraph_format.keep_with_next = True
                        add_inline_runs(
                            cp,
                            cell_tokens,
                            base_size=9.5 if is_hdr else 9.3,
                            base_color=BLACK,
                            base_bold=is_hdr,
                        )

                sp = doc.add_paragraph()
                sp.paragraph_format.space_before = Pt(0)
                sp.paragraph_format.space_after = Pt(4)

            i += 1
            continue

        i += 1

    doc.save(str(DOCX_PATH))
    print(
        f"[+] Exported {DOCX_PATH.name}: {DOCX_PATH.stat().st_size:,} bytes | "
        f"figures={fig_counter} | tables={table_count}"
    )


if __name__ == "__main__":
    main()
