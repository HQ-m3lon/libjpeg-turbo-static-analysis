#!/usr/bin/env python3
"""Render report/Bao_Cao_Cuoi_Ky_M4_Static_Analysis.md and slides/final_m4_script.md to A4 PDFs via headless Chrome."""

import html
import re
import subprocess
from pathlib import Path

from markdown_it import MarkdownIt
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent.parent
CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

PIPELINE_SVG = """
<div class="svg-wrap">
<svg viewBox="0 0 920 195" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-width:860px;height:auto;font-family:'Segoe UI',Arial,sans-serif;">
  <defs>
    <marker id="arr" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
      <polygon points="0 0, 8 3, 0 6" fill="#475569"/>
    </marker>
    <marker id="arr-amber" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
      <polygon points="0 0, 8 3, 0 6" fill="#B45309"/>
    </marker>
    <marker id="arr-amber-rev" markerWidth="8" markerHeight="6" refX="1" refY="3" orient="auto">
      <polygon points="8 0, 0 3, 8 6" fill="#B45309"/>
    </marker>
  </defs>
  <!-- Step 1 -->
  <rect x="8" y="10" width="160" height="92" rx="6" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.2"/>
  <rect x="8" y="10" width="160" height="24" rx="4" fill="#334155"/>
  <text x="88" y="26" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700">1. CMake Build</text>
  <text x="88" y="52" text-anchor="middle" fill="#1E293B" font-size="10.5">-DWITH_SIMD=OFF</text>
  <text x="88" y="68" text-anchor="middle" fill="#1E293B" font-size="10.5">-DENABLE_STATIC=OFF</text>
  <text x="88" y="84" text-anchor="middle" fill="#475569" font-size="10">(scan-build cmake)</text>

  <line x1="168" y1="56" x2="196" y2="56" stroke="#475569" stroke-width="1.6" marker-end="url(#arr)"/>

  <!-- Step 2 -->
  <rect x="198" y="10" width="160" height="92" rx="6" fill="#EFF6FF" stroke="#93C5FD" stroke-width="1.2"/>
  <rect x="198" y="10" width="160" height="24" rx="4" fill="#1E3A8A"/>
  <text x="278" y="26" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700">2. ccc-analyzer</text>
  <text x="278" y="52" text-anchor="middle" fill="#1E293B" font-size="10.5">Chặn CC / CXX flags</text>
  <text x="278" y="68" text-anchor="middle" fill="#1E293B" font-size="10.5">clang -c (build thật)</text>
  <text x="278" y="84" text-anchor="middle" fill="#1E3A8A" font-size="10">+ clang --analyze</text>

  <line x1="358" y1="56" x2="386" y2="56" stroke="#475569" stroke-width="1.6" marker-end="url(#arr)"/>

  <!-- Step 3 -->
  <rect x="388" y="10" width="150" height="92" rx="6" fill="#EFF6FF" stroke="#93C5FD" stroke-width="1.2"/>
  <rect x="388" y="10" width="150" height="24" rx="4" fill="#0F766E"/>
  <text x="463" y="26" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700">3. AST &amp; CFG</text>
  <text x="463" y="52" text-anchor="middle" fill="#1E293B" font-size="10.5">Bung macro #ifdef</text>
  <text x="463" y="68" text-anchor="middle" fill="#1E293B" font-size="10.5">Dựng AST + CFG</text>
  <text x="463" y="84" text-anchor="middle" fill="#0F766E" font-size="10">Cô lập từng TU (.c)</text>

  <line x1="538" y1="56" x2="566" y2="56" stroke="#475569" stroke-width="1.6" marker-end="url(#arr)"/>

  <!-- Step 4 -->
  <rect x="568" y="10" width="175" height="92" rx="6" fill="#FFF1F2" stroke="#FDA4AF" stroke-width="1.2"/>
  <rect x="568" y="10" width="175" height="24" rx="4" fill="#C02034"/>
  <text x="655" y="26" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700">4. ExprEngine</text>
  <text x="655" y="52" text-anchor="middle" fill="#1E293B" font-size="10.5">Xây ExplodedGraph</text>
  <text x="655" y="68" text-anchor="middle" fill="#1E293B" font-size="10.5">SVal + RegionStore</text>
  <text x="655" y="84" text-anchor="middle" fill="#C02034" font-size="10">+ RangeConstraints</text>

  <line x1="743" y1="56" x2="771" y2="56" stroke="#475569" stroke-width="1.6" marker-end="url(#arr)"/>

  <!-- Step 5 -->
  <rect x="773" y="10" width="138" height="92" rx="6" fill="#F0FDFA" stroke="#5EEAD4" stroke-width="1.2"/>
  <rect x="773" y="10" width="138" height="24" rx="4" fill="#047857"/>
  <text x="842" y="26" text-anchor="middle" fill="#FFFFFF" font-size="11" font-weight="700">5. BugReporter</text>
  <text x="842" y="52" text-anchor="middle" fill="#1E293B" font-size="10.5">Trích vết BFS</text>
  <text x="842" y="68" text-anchor="middle" fill="#1E293B" font-size="10.5">143 tệp .plist</text>
  <text x="842" y="84" text-anchor="middle" fill="#047857" font-size="10">+ 459 HTML reports</text>

  <!-- Step 4b: Modular Checkers -->
  <line x1="655" y1="103" x2="655" y2="127" stroke="#B45309" stroke-width="1.6" marker-start="url(#arr-amber-rev)" marker-end="url(#arr-amber)"/>
  <rect x="330" y="129" width="581" height="56" rx="6" fill="#FFFBEB" stroke="#FCD34D" stroke-width="1.2"/>
  <rect x="330" y="129" width="581" height="22" rx="4" fill="#B45309"/>
  <text x="620" y="144" text-anchor="middle" fill="#FFFFFF" font-size="10.8" font-weight="700">Modular Checkers (14 Active Checkers — PreCall / Location / Bind / DeadSymbols)</text>
  <text x="620" y="168" text-anchor="middle" fill="#1E293B" font-size="10.2">Default (core.*, unix.Malloc, DeadStores)  +  Added 10 (security.insecureAPI.*, ArrayBoundV2, MallocOverflow, Taint, cstring.*)</text>
</svg>
</div>
"""

CSS = """
@page {
  size: A4;
  margin: 15mm 14mm 17mm 14mm;
}
* { box-sizing: border-box; }
body {
  font-family: "Segoe UI", "Roboto", Arial, sans-serif;
  font-size: 10.2pt;
  line-height: 1.48;
  color: #1E293B;
  margin: 0;
  padding: 0;
}
h1 {
  font-size: 19pt;
  color: #C00000;
  border-bottom: 2.5px solid #C02034;
  padding-bottom: 6px;
  margin: 0 0 12px 0;
  line-height: 1.25;
}
h2 {
  font-size: 13.5pt;
  color: #1E3A8A;
  border-bottom: 1px solid #CBD5E1;
  padding-bottom: 3px;
  margin: 18px 0 8px 0;
  page-break-after: avoid;
}
h3 {
  font-size: 11.2pt;
  color: #C02034;
  margin: 12px 0 5px 0;
  page-break-after: avoid;
}
p { margin: 0 0 7px 0; }
ul, ol { margin: 0 0 8px 0; padding-left: 20px; }
li { margin-bottom: 3px; }
a { color: #1D4ED8; text-decoration: none; }
code {
  font-family: "Consolas", "Courier New", monospace;
  font-size: 9pt;
  background: #F1F5F9;
  padding: 1px 4px;
  border-radius: 3px;
  color: #0F172A;
}
pre {
  background: #0F172A;
  color: #E2E8F0;
  padding: 9px 11px;
  border-radius: 5px;
  font-family: "Consolas", "Courier New", monospace;
  font-size: 8.6pt;
  line-height: 1.38;
  white-space: pre-wrap;
  word-break: break-word;
  break-inside: avoid;
  margin: 7px 0 10px 0;
}
pre code {
  background: transparent;
  color: inherit;
  padding: 0;
  font-size: inherit;
}
blockquote {
  border-left: 3.5px solid #C02034;
  background: #FFF8F8;
  margin: 7px 0 10px 0;
  padding: 7px 12px;
  color: #1E293B;
  break-inside: avoid;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0 12px 0;
  font-size: 8.9pt;
  break-inside: avoid;
}
thead { display: table-header-group; }
tr { break-inside: avoid; }
th {
  background: #F8FAFC;
  color: #C02034;
  border-top: 1.8px solid #C02034;
  border-bottom: 1.5px solid #C02034;
  padding: 5px 6px;
  text-align: left;
  font-weight: 700;
}
td {
  border-bottom: 1px solid #E2E8F0;
  padding: 4.5px 6px;
  vertical-align: top;
}
tr:nth-child(even) td { background: #F8FAFC; }
figure, .img-block {
  text-align: center;
  margin: 9px 0 12px 0;
  break-inside: avoid;
}
img {
  max-width: 96%;
  max-height: 330px;
  width: auto;
  height: auto;
  border: 1px solid #CBD5E1;
  border-radius: 4px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
}
.caption {
  font-size: 8.6pt;
  font-style: italic;
  color: #64748B;
  margin-top: 3px;
}
.svg-wrap {
  margin: 8px 0 12px 0;
  text-align: center;
  break-inside: avoid;
}
hr {
  border: 0;
  border-top: 1px solid #E2E8F0;
  margin: 12px 0;
}
"""


def find_browser() -> Path:
    for p in CHROME_PATHS:
        if p.exists():
            return p
    raise FileNotFoundError("Neither Chrome nor Edge executable found.")


def md_to_pdf(md_path: Path, pdf_path: Path, title: str) -> None:
    raw_md = md_path.read_text(encoding="utf-8")

    # Replace fenced ```mermaid blocks cleanly with inline SVG diagram
    raw_md = re.sub(r"```mermaid\s+.*?```", "\n<!-- MERMAID_PIPELINE_SVG -->\n", raw_md, flags=re.S)

    md = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table")
    md.validateLink = lambda url: True
    body_html = md.render(raw_md)
    body_html = body_html.replace("<!-- MERMAID_PIPELINE_SVG -->", PIPELINE_SVG)

    # Convert every <img> tag (standalone or inside list items) into a clean figure with one italic caption
    body_html = re.sub(
        r'(?:<p>\s*)?<img\s+src="([^"]+)"\s+alt="([^"]*)"\s*/?>(?:\s*</p>)?',
        wrap_img_swap,
        body_html,
    )

    full_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    tmp_html = md_path.with_suffix(".tmp_print.html")
    tmp_html.write_text(full_html, encoding="utf-8")

    browser = find_browser()
    if pdf_path.exists():
        pdf_path.unlink()

    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        tmp_html.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    tmp_html.unlink(missing_ok=True)
    if res.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size < 10_000:
        raise RuntimeError(f"PDF export failed for {md_path}: rc={res.returncode} stderr={res.stderr}")

    reader = PdfReader(str(pdf_path))
    full_txt = "\n".join((pg.extract_text() or "") for pg in reader.pages)
    assert "flowchart LR" not in full_txt, f"Unrendered mermaid text leaked into {pdf_path}"
    print(f"[+] Exported {pdf_path.name}: {len(reader.pages)} pages, {pdf_path.stat().st_size:,} bytes")


def wrap_img_swap(m: re.Match) -> str:
    src, alt = m.group(1), html.escape(m.group(2))
    cap = f'<div class="caption">{alt}</div>' if alt else ""
    return f'<figure><img src="{src}" alt="{alt}"/>{cap}</figure>'


def main() -> None:
    md_to_pdf(
        BASE_DIR / "report" / "Bao_Cao_Cuoi_Ky_M4_Static_Analysis.md",
        BASE_DIR / "report" / "Bao_Cao_Cuoi_Ky_M4_Static_Analysis.pdf",
        "Báo cáo Kỹ thuật Cuối kỳ M4 — Static Analysis (libjpeg-turbo 2.0.1 vs 2.0.2)",
    )
    md_to_pdf(
        BASE_DIR / "slides" / "final_m4_script.md",
        BASE_DIR / "slides" / "final_m4_script.pdf",
        "Kịch bản Thuyết trình Cuối kỳ M4 (8 Slides)",
    )


if __name__ == "__main__":
    main()
