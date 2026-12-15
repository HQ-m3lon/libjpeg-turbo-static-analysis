#!/usr/bin/env python3
"""Evaluate CSA detection boundary on 5 synthetic injected OOB bugs (Cases A, B1, B2, C1, C2)."""

import json
import plistlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SYN_DIR = BASE_DIR / "results" / "static" / "synthetic_injection"
REP_DIR = SYN_DIR / "reports"


def main() -> None:
    diags = []
    for p in sorted(REP_DIR.rglob("report-*.plist")):
        data = plistlib.loads(p.read_bytes())
        files = data.get("files", [])
        for d in data.get("diagnostics", []):
            loc = d.get("location", {})
            fi = loc.get("file", 0)
            fn = Path(files[fi]).name if fi < len(files) else ""
            if fn in ("wrbmp.c", "djpeg.c"):
                diags.append({
                    "file": fn,
                    "line": loc.get("line"),
                    "col": loc.get("col"),
                    "function": d.get("issue_context", ""),
                    "checker": d.get("check_name", ""),
                    "description": d.get("description", ""),
                    "path_steps": len(d.get("path", [])),
                })

    def match_case(func_substrs: tuple[str, ...]):
        return [d for d in diags if any(s in d.get("function", "") for s in func_substrs)]

    hits_a = match_case(("wrbmp_syn_case_a",))
    hits_b1 = match_case(("wrbmp_syn_case_b1", "wrbmp_syn_b1_callee"))
    hits_b2 = match_case(("wrbmp_syn_case_b2", "wrbmp_syn_b2_callee"))
    hits_c1 = match_case(("wrbmp_syn_c1_callee", "djpeg_syn_case_c1_caller"))
    hits_c2 = match_case(("wrbmp_syn_c2_callee", "djpeg_syn_case_c2_caller"))

    specs = [
        ("Case A (Intra-function OOB)", "Single function (direct index)", "wrbmp.c:wrbmp_syn_case_a()", hits_a, "Unexpected miss"),
        ("Case B1 (Intra-TU direct call OOB)", "Cross-function direct call (same TU)", "wrbmp.c:wrbmp_syn_case_b1() -> wrbmp_syn_b1_callee()", hits_b1, "No diagnostic emitted"),
        ("Case B2 (Intra-TU indirect callback OOB)", "Intra-TU via volatile function pointer", "wrbmp.c:wrbmp_syn_case_b2() -> (*cb)() -> wrbmp_syn_b2_callee()", hits_b2, "No diagnostic emitted (opaque volatile callback breaks inline IPA within TU)"),
        ("Case C1 (Cross-TU direct call OOB)", "Cross-TU direct call (djpeg.c -> wrbmp.c)", "djpeg.c:djpeg_syn_case_c1_caller() -> wrbmp.c:wrbmp_syn_c1_callee()", hits_c1, "No diagnostic emitted (default per-TU scan-build boundary)"),
        ("Case C2 (Cross-TU indirect callback OOB)", "Cross-TU via volatile function pointer", "djpeg.c:djpeg_syn_case_c2_caller() -> (*cb)() -> wrbmp.c:wrbmp_syn_c2_callee()", hits_c2, "No diagnostic emitted (cross-TU + opaque callback boundary)"),
    ]

    cases = []
    for title, scope, loc, hits, miss_reason in specs:
        cases.append({
            "case": title,
            "scope": scope,
            "location": loc,
            "detected": len(hits) > 0,
            "status": "DETECTED" if hits else "MISSED",
            "miss_reason": "" if hits else miss_reason,
            "findings": hits,
        })

    results = {
        "cases": cases,
        "detected_count": sum(1 for c in cases if c["detected"]),
        "total_cases": len(cases),
    }

    (SYN_DIR / "injection_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = [
        "# Controlled Synthetic Bug Injection Results (5-Case CSA Detection Boundary)",
        "",
        "| Case | Scope | Location | CSA Result | Checker / Details |",
        "|---|---|---|---|---|",
    ]
    for c in results["cases"]:
        detail = "; ".join(f"{f['checker']}: {f['description']}" for f in c["findings"]) if c["findings"] else c["miss_reason"]
        lines.append(f"| {c['case']} | {c['scope']} | `{c['location']}` | **{c['status']}** | {detail} |")

    (SYN_DIR / "injection_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for c in results["cases"]:
        print(f"[*] {c['case']}: {c['status']} ({len(c['findings'])} finding(s))")


if __name__ == "__main__":
    main()
