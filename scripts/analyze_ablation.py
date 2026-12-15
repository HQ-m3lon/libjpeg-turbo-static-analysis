#!/usr/bin/env python3
"""Analyze controlled FP ablation runs (Unified -> Disable C11 Annex K -> + ERREXIT noreturn)."""

import csv
import json
from collections import Counter
from pathlib import Path

from parse_csa_plist import parse_profile

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "results" / "static"
ABL_DIR = STATIC_DIR / "ablation"


def dedup_rows(raw_rows: list[dict]) -> list[dict]:
    seen = {}
    out = []
    for r in raw_rows:
        key = (r["file"], str(r["line"]), str(r["col"]), r["checker"], r["description"])
        if key in seen:
            continue
        seen[key] = True
        out.append(r)
    return out


def main() -> None:
    triage_map = {}
    with (STATIC_DIR / "warnings.csv").open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            key = (r["file"], str(r["line"]), str(r["col"]), r["checker"])
            triage_map[key] = r["triage_label"]

    configs = [
        ("csa_unified", "1. Unified Profile (All Checkers)", STATIC_DIR / "csa_unified"),
        ("ablation_noc11", "2. - Disable C11 Annex K (*_s)", ABL_DIR / "ablation_noc11"),
        ("ablation_noc11_noreturn", "3. - Disable C11 + ERREXIT noreturn", ABL_DIR / "ablation_noc11_noreturn"),
    ]

    results = []
    for name, label, pdir in configs:
        raw, meta = parse_profile(name, pdir)
        uniq = dedup_rows(raw)
        by_chk = Counter(r["checker"] for r in uniq)

        tp_sec = 0
        tp_qual = 0
        fp = 0
        new_unmatched = 0
        for r in uniq:
            # In src_ablation_noreturn, normalize path prefix already strips libjpeg-turbo-2.0.1/ or src_ablation_noreturn/
            fn = r["file"].replace("src_ablation_noreturn/", "")
            key = (fn, str(r["line"]), str(r["col"]), r["checker"])
            lbl = triage_map.get(key)
            if lbl == "TP-Security":
                tp_sec += 1
            elif lbl == "TP-Quality":
                tp_qual += 1
            elif lbl == "FP":
                fp += 1
            else:
                new_unmatched += 1

        has_leak = any(Path(r["file"]).name == "turbojpeg.c" and r["line"] == 651 and r["checker"] == "unix.Malloc" for r in uniq)
        has_uninit = any(Path(r["file"]).name == "turbojpeg.c" and r["line"] == 691 and r["checker"] == "core.uninitialized.Assign" for r in uniq)
        wrbmp_cve = [
            r for r in uniq
            if Path(r["file"]).name == "wrbmp.c"
            and r["checker"] != "security.insecureAPI.DeprecatedOrUnsafeBufferHandling"
        ]

        tot = len(uniq)
        sec_prec = round(100.0 * tp_sec / tot, 2) if tot else 0.0
        overall_tp = round(100.0 * (tp_sec + tp_qual) / tot, 2) if tot else 0.0
        results.append(
            {
                "config": name,
                "label": label,
                "raw_count": meta["raw_count"],
                "unique_count": tot,
                "elapsed_sec": meta["timing"].get("elapsed_sec"),
                "max_rss_mb": meta["timing"].get("max_rss_mb"),
                "tp_security": tp_sec,
                "tp_quality": tp_qual,
                "fp": fp,
                "unmatched": new_unmatched,
                "security_precision_pct": sec_prec,
                "overall_tp_pct": overall_tp,
                "null_deref": by_chk.get("core.NullDereference", 0),
                "array_bound_v2": by_chk.get("alpha.security.ArrayBoundV2", 0),
                "c11_unsafe": by_chk.get("security.insecureAPI.DeprecatedOrUnsafeBufferHandling", 0),
                "preserves_both_tp_sec": bool(has_leak and has_uninit),
                "wrbmp_non_c11_alerts": len(wrbmp_cve),
            }
        )

    base_u = results[0]["unique_count"]
    for item in results:
        item["reduction_vs_unified_pct"] = round(100.0 * (base_u - item["unique_count"]) / base_u, 2) if base_u else 0.0

    (STATIC_DIR / "ablation_summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    md = [
        "# Controlled FP Ablation Study (`csa_unified` Sensitivity Analysis)",
        "",
        "| Configuration | Time | RAM | Unique | Reduction | TP-Sec | TP-Qual | FP | Overall TP % | NullDeref | ArrayBoundV2 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        md.append(
            f"| {r['label']} | {r['elapsed_sec']}s | {r['max_rss_mb']} MB | {r['unique_count']} | "
            f"-{r['reduction_vs_unified_pct']:.1f}% | {r['tp_security']} | {r['tp_quality']} | {r['fp']} | "
            f"{r['overall_tp_pct']:.2f}% | {r['null_deref']} | {r['array_bound_v2']} |"
        )
    (STATIC_DIR / "ablation_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("=== Controlled FP Ablation Summary ===")
    for r in results:
        print(
            f"  {r['label']:<36s} | unique={r['unique_count']:3d} (-{r['reduction_vs_unified_pct']:4.1f}%) "
            f"| TP-Sec={r['tp_security']} TP-Qual={r['tp_quality']} FP={r['fp']:3d} "
            f"| TP%={r['overall_tp_pct']:5.2f}% | NullDeref={r['null_deref']:2d} ArrayBound={r['array_bound_v2']:2d}"
        )


if __name__ == "__main__":
    main()
