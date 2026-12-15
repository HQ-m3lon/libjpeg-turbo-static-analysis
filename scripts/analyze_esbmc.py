#!/usr/bin/env python3
"""Parse ESBMC v8.8 logs and timing files into structured JSON and Markdown comparison."""

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ESBMC_DIR = BASE_DIR / "results" / "static" / "esbmc_comparison"
LOG_DIR = ESBMC_DIR / "logs"

CASES = [
    ("syn_case_a", "Synthetic Case A", "Single function OOB write"),
    ("syn_case_b1", "Synthetic Case B1", "Intra-TU direct call OOB write"),
    ("syn_case_b2", "Synthetic Case B2", "Intra-TU volatile function pointer OOB write"),
    ("syn_case_c1", "Synthetic Case C1", "Cross-TU direct call OOB write"),
    ("syn_case_c2", "Synthetic Case C2", "Cross-TU volatile function pointer OOB write"),
    ("tj_csa0404_unpatched", "TurboJPEG Slice CSA-0404 (Unpatched)", "Latent early return leaking row_pointer"),
    ("tj_csa0404_patched", "TurboJPEG Slice CSA-0404 (Patched)", "Patched bailout freeing row_pointer"),
    ("tj_csa0405_unpatched", "TurboJPEG Slice CSA-0405 (Unpatched)", "Uninitialized stack size read/assign"),
    ("tj_csa0405_patched", "TurboJPEG Slice CSA-0405 (Patched)", "Guarded *jpegSize with size = 0"),
    ("real_djpeg_wrbmp", "Real libjpeg-turbo 2.0.1 (djpeg.c + wrbmp.c)", "Production multi-file target (--unwind 2 --timeout 45s)"),
]


def parse_time_sec(text: str) -> float:
    m = re.search(r"Elapsed \(wall clock\) time.*?:\s*(?:(\d+):)?(\d+(?:\.\d+)?)", text)
    if not m:
        return 0.0
    mins = int(m.group(1) or 0)
    secs = float(m.group(2))
    return round(mins * 60 + secs, 2)


def parse_rss_mb(text: str) -> float:
    m = re.search(r"Maximum resident set size.*?:\s*(\d+)", text)
    return round(int(m.group(1)) / 1024.0, 2) if m else 0.0


def parse_verdict(log: str) -> tuple[str, str]:
    if "VERIFICATION FAILED" in log:
        cwes = re.findall(r"CWE:\s*([^\n]+)", log)
        lines = [ln.strip() for ln in log.splitlines()]
        detail = ""
        for idx, ln in enumerate(lines):
            if ln == "Violated property:":
                for nxt in lines[idx + 1 : idx + 5]:
                    if nxt and not nxt.startswith("file ") and not nxt.startswith("CWE:"):
                        detail = nxt
                        break
                if detail:
                    break
        if not detail:
            detail = "Violated property"
        if cwes:
            detail += f" ({cwes[0].strip()})"
        return "VERIFICATION FAILED", detail
    if "VERIFICATION SUCCESSFUL" in log:
        return "VERIFICATION SUCCESSFUL", "All checked properties held under BMC bound"
    if "Timed out" in log or "timeout" in log.lower():
        return "TIMEOUT", "Exceeded 45s solver/BMC budget"
    if "ERROR:" in log:
        err = next((ln.strip() for ln in log.splitlines() if "ERROR:" in ln), "Front-end/parse/linking error")
        return "ERROR / ABORTED", err[:140]
    return "UNKNOWN", "See log"


def main() -> None:
    rows = []
    for tag, label, scope in CASES:
        lp = LOG_DIR / f"{tag}.log"
        tp = LOG_DIR / f"{tag}.time"
        log_txt = lp.read_text(encoding="utf-8", errors="replace") if lp.exists() else ""
        time_txt = tp.read_text(encoding="utf-8", errors="replace") if tp.exists() else ""
        verdict, detail = parse_verdict(log_txt)
        rows.append({
            "tag": tag,
            "label": label,
            "scope": scope,
            "verdict": verdict,
            "detail": detail,
            "wall_sec": parse_time_sec(time_txt),
            "max_rss_mb": parse_rss_mb(time_txt),
        })

    ver_txt = (ESBMC_DIR / "esbmc_version.txt").read_text(encoding="utf-8", errors="replace").strip() if (ESBMC_DIR / "esbmc_version.txt").exists() else "ESBMC 8.8.0"
    payload = {"esbmc_version": ver_txt, "results": rows}
    (ESBMC_DIR / "esbmc_summary.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# ESBMC ({ver_txt}) vs Clang Static Analyzer Comparison",
        "",
        "| Target Case | Scope / Purpose | ESBMC Verdict | Wall Time (s) | Max RSS (MB) | Details |",
        "|---|---|---|---:|---:|---|",
    ]
    for r in rows:
        lines.append(f"| {r['label']} | {r['scope']} | **{r['verdict']}** | {r['wall_sec']:.2f} | {r['max_rss_mb']:.2f} | {r['detail']} |")

    (ESBMC_DIR / "esbmc_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for r in rows:
        print(f"[*] {r['tag']}: {r['verdict']} ({r['wall_sec']:.2f}s, {r['max_rss_mb']:.1f} MB) -> {r['detail']}")


if __name__ == "__main__":
    main()
