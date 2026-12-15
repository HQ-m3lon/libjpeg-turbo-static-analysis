#!/usr/bin/env python3
"""Parse unified CSA .plist & logs into deduplicated CSV, summary stats, and per-checker precision."""

import csv
import json
import plistlib
import re
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "results" / "static"

ADDED_CHECKERS = {
    "optin.portability.UnixAPI",
    "security.insecureAPI.DeprecatedOrUnsafeBufferHandling",
    "security.insecureAPI.strcpy",
    "security.insecureAPI.rand",
    "alpha.security.ArrayBoundV2",
    "alpha.security.MallocOverflow",
    "alpha.security.taint.TaintPropagation",
    "alpha.core.SizeofPtr",
    "alpha.unix.cstring.OutOfBounds",
    "alpha.unix.cstring.BufferOverlap",
}

TIER1_FILES = {
    "djpeg.c", "wrbmp.c", "cdjpeg.c", "rdcolmap.c",
    "rdswitch.c", "wrgif.c", "wrppm.c", "wrtarga.c",
}

TIER2_EXTRA = {
    "jquant1.c", "jquant2.c", "jidctflt.c", "jidctfst.c",
    "jidctint.c", "jidctred.c", "jmemmgr.c", "jmemnobs.c",
    "jerror.c", "jutils.c", "jaricom.c", "jcomapi.c",
    "jsimd_none.c", "jstdhuff.c",
}


def normalize_rel_path(raw_path: str) -> str:
    p = raw_path.replace("\\", "/")
    for marker in ("libjpeg-turbo-2.0.1/", "libjpeg-turbo-2.0.2/", "src_ablation_noreturn/", "tmp_src_synthetic/"):
        if marker in p:
            return p.split(marker, 1)[1]
    return Path(p).name


def classify_tier(rel_path: str) -> str:
    name = Path(rel_path).name
    if name in TIER1_FILES:
        return "Tier1-djpeg"
    if name.startswith("jd") or name in TIER2_EXTRA:
        return "Tier2-core-decoder"
    return "Tier3-other"


def parse_time_log(time_log: Path) -> dict:
    info = {"elapsed_str": "", "elapsed_sec": None, "max_rss_kb": None, "max_rss_mb": None}
    if not time_log.exists():
        return info
    text = time_log.read_text(encoding="utf-8", errors="replace")
    m_time = re.search(r"Elapsed \(wall clock\) time.*?:\s*([0-9]+:[0-9:.]+)", text)
    if m_time:
        val = m_time.group(1).strip()
        info["elapsed_str"] = val
        parts = val.split(":")
        try:
            if len(parts) == 2:
                info["elapsed_sec"] = round(int(parts[0]) * 60 + float(parts[1]), 2)
            elif len(parts) == 3:
                info["elapsed_sec"] = round(int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]), 2)
        except ValueError:
            pass
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", text)
    if m_rss:
        kb = int(m_rss.group(1))
        info["max_rss_kb"] = kb
        info["max_rss_mb"] = round(kb / 1024.0, 2)
    return info


def parse_scan_build_bug_count(scan_log: Path) -> int | None:
    if not scan_log.exists():
        return None
    text = scan_log.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"scan-build:\s+(\d+)\s+bugs?\s+found", text)
    if m:
        return int(m.group(1))
    if "scan-build: No bugs found" in text:
        return 0
    return None


def build_html_fallback_map(reports_dir: Path) -> dict:
    mapping = {}
    for idx_html in reports_dir.rglob("index.html"):
        text = idx_html.read_text(encoding="utf-8", errors="replace")
        rows = re.findall(r"<tr[^>]*>.*?</tr>", text, flags=re.DOTALL)
        for row in rows:
            m_href = re.search(r'href="(report-[^"#]+\.html)#EndPath"', row)
            if not m_href:
                continue
            tds = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.DOTALL)
            clean_tds = [re.sub(r"<[^>]+>", "", td).strip() for td in tds]
            if len(clean_tds) >= 5:
                rel_html = str((idx_html.parent / m_href.group(1)).relative_to(STATIC_DIR)).replace("\\", "/")
                mapping[(clean_tds[2], clean_tds[4], clean_tds[1])] = rel_html
    return mapping


def parse_profile(profile: str, profile_dir: Path | None = None) -> tuple[list[dict], dict]:
    if profile_dir is None:
        profile_dir = STATIC_DIR / profile
    reports_dir = profile_dir / "reports"
    raw_rows = []
    html_fallback = build_html_fallback_map(reports_dir)
    plist_files = sorted(reports_dir.rglob("report-*.plist"))

    for plist_path in plist_files:
        with plist_path.open("rb") as f:
            data = plistlib.load(f)
        files = data.get("files", [])
        diagnostics = data.get("diagnostics", [])
        for diag in diagnostics:
            loc = diag.get("location", {})
            file_idx = loc.get("file", 0)
            raw_file = files[file_idx] if isinstance(file_idx, int) and file_idx < len(files) else ""
            rel_file = normalize_rel_path(raw_file)
            line = int(loc.get("line", 0))
            col = int(loc.get("col", 0))
            checker = diag.get("check_name", "")
            category = diag.get("category", "")
            bug_type = diag.get("type", "")
            desc = diag.get("description", "")
            issue_hash = diag.get("issue_hash_content_of_line_in_context", "")
            func_name = diag.get("issue_context", "")
            path_steps = len(diag.get("path", []))

            html_list = diag.get("HTMLDiagnostics_files", [])
            html_rel = ""
            if html_list:
                candidate = plist_path.parent / html_list[0]
                if candidate.exists():
                    html_rel = str(candidate.relative_to(STATIC_DIR)).replace("\\", "/")
            if not html_rel:
                html_rel = html_fallback.get((Path(rel_file).name, str(line), bug_type), "")

            raw_rows.append(
                {
                    "profile": profile,
                    "file": rel_file,
                    "line": line,
                    "col": col,
                    "function": func_name,
                    "module_tier": classify_tier(rel_file),
                    "checker": checker,
                    "category": category,
                    "type": bug_type,
                    "description": desc,
                    "issue_hash": issue_hash,
                    "path_steps": path_steps,
                    "plist_file": str(plist_path.relative_to(STATIC_DIR)).replace("\\", "/"),
                    "html_file": html_rel,
                }
            )

    meta = {
        "plist_count": len(plist_files),
        "raw_count": len(raw_rows),
        "scan_build_reported_bugs": parse_scan_build_bug_count(profile_dir / "scan_build.log"),
        "timing": parse_time_log(profile_dir / "time.log"),
    }
    return raw_rows, meta


def load_triage_lookup(csv_path: Path, cache_path: Path) -> dict:
    lookup = {}
    if cache_path.exists():
        raw_cache = json.loads(cache_path.read_text(encoding="utf-8"))
        for k, v in raw_cache.items():
            parts = k.split("|", 4)
            if len(parts) == 5:
                lookup[tuple(parts)] = v
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                lbl = row.get("triage_label", "")
                if not lbl or lbl == "Deferred-W4":
                    continue
                key = (row.get("file", ""), str(row.get("line", "")), str(row.get("col", "")),
                       row.get("checker", ""), row.get("description", ""))
                # Prefer unified profile if already present
                if key not in lookup or row.get("profile") == "csa_unified":
                    lookup[key] = {
                        "severity": row.get("severity", ""),
                        "triage_label": lbl,
                        "evidence_note": row.get("evidence_note", ""),
                        "dynamic_mapping": row.get("dynamic_mapping", ""),
                    }
    return lookup


def compute_precision_table(dedup_rows: list[dict]) -> list[dict]:
    by_chk = {}
    for r in dedup_rows:
        chk = r["checker"]
        d = by_chk.setdefault(chk, {"TP-Security": 0, "TP-Quality": 0, "FP": 0, "Other": 0})
        lbl = r["triage_label"]
        if lbl in d:
            d[lbl] += 1
        else:
            d["Other"] += 1

    table = []
    for chk, counts in sorted(by_chk.items(), key=lambda kv: (-sum(kv[1].values()), kv[0])):
        tot = sum(counts.values())
        tp_sec = counts["TP-Security"]
        tp_qual = counts["TP-Quality"]
        fp = counts["FP"]
        sec_prec = round(100.0 * tp_sec / tot, 2) if tot else 0.0
        overall_tp = round(100.0 * (tp_sec + tp_qual) / tot, 2) if tot else 0.0
        fp_rate = round(100.0 * fp / tot, 2) if tot else 0.0
        grp = "Added (Extended)" if chk in ADDED_CHECKERS else "Default Baseline"
        table.append(
            {
                "checker": chk,
                "group": grp,
                "unique_warnings": tot,
                "tp_security": tp_sec,
                "tp_quality": tp_qual,
                "fp": fp,
                "security_precision_pct": sec_prec,
                "overall_tp_pct": overall_tp,
                "fp_rate_pct": fp_rate,
            }
        )
    return table


def main() -> None:
    profile = "csa_unified"
    all_raw, meta = parse_profile(profile)

    raw_csv = STATIC_DIR / "warnings_raw.csv"
    raw_fields = [
        "profile", "file", "line", "col", "function", "module_tier",
        "checker", "category", "type", "description", "issue_hash",
        "path_steps", "plist_file", "html_file",
    ]
    with raw_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=raw_fields)
        writer.writeheader()
        writer.writerows(all_raw)

    dedup_csv = STATIC_DIR / "warnings.csv"
    triage_lookup = load_triage_lookup(dedup_csv, STATIC_DIR / "triage_cache.json")

    seen = {}
    dedup_rows = []
    for row in all_raw:
        key = (row["file"], str(row["line"]), str(row["col"]), row["checker"], row["description"])
        if key in seen:
            seen[key]["occurrences"] += 1
            if not seen[key]["html_file"] and row["html_file"]:
                seen[key]["html_file"] = row["html_file"]
            continue
        item = dict(row)
        item["occurrences"] = 1
        prev = triage_lookup.get(key, {})
        item["severity"] = prev.get("severity", "")
        item["triage_label"] = prev.get("triage_label", "")
        item["evidence_note"] = prev.get("evidence_note", "")
        item["dynamic_mapping"] = prev.get("dynamic_mapping", "")
        seen[key] = item
        dedup_rows.append(item)

    dedup_rows.sort(key=lambda r: (r["module_tier"], r["file"], r["line"], r["col"], r["checker"]))
    for idx, item in enumerate(dedup_rows, start=1):
        item["warning_id"] = f"CSA-{idx:04d}"

    dedup_fields = [
        "warning_id", "profile", "file", "line", "col", "function", "module_tier",
        "checker", "category", "type", "description", "occurrences", "path_steps",
        "html_file", "severity", "triage_label", "evidence_note", "dynamic_mapping",
    ]
    with dedup_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=dedup_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(dedup_rows)

    prec_rows = compute_precision_table(dedup_rows)
    prec_csv = STATIC_DIR / "per_checker_precision.csv"
    with prec_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(prec_rows[0].keys()))
        writer.writeheader()
        writer.writerows(prec_rows)

    prec_md = [
        "# Per-Checker Precision & False Positive Rate (`csa_unified`, 100% Triaged)",
        "",
        "| Checker | Group | Unique | TP-Security | TP-Quality | FP | Security Precision | Overall TP Rate | FP Rate |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in prec_rows:
        prec_md.append(
            f"| `{r['checker']}` | {r['group']} | {r['unique_warnings']} | {r['tp_security']} | {r['tp_quality']} | "
            f"{r['fp']} | {r['security_precision_pct']:.2f}% | {r['overall_tp_pct']:.2f}% | {r['fp_rate_pct']:.2f}% |"
        )
    tot_u = len(dedup_rows)
    tot_sec = sum(r["tp_security"] for r in prec_rows)
    tot_qual = sum(r["tp_quality"] for r in prec_rows)
    tot_fp = sum(r["fp"] for r in prec_rows)
    prec_md.append(
        f"| **TOTAL (`14` active checkers)** | **All** | **{tot_u}** | **{tot_sec}** | **{tot_qual}** | **{tot_fp}** | "
        f"**{100.0*tot_sec/tot_u:.2f}%** | **{100.0*(tot_sec+tot_qual)/tot_u:.2f}%** | **{100.0*tot_fp/tot_u:.2f}%** |"
    )
    (STATIC_DIR / "per_checker_precision.md").write_text("\n".join(prec_md) + "\n", encoding="utf-8")

    by_tier = Counter(r["module_tier"] for r in dedup_rows)
    by_checker = Counter(r["checker"] for r in dedup_rows)
    by_category = Counter(r["category"] for r in dedup_rows)
    by_file = Counter(r["file"] for r in dedup_rows)
    by_triage = Counter(r["triage_label"] or "Untriaged" for r in dedup_rows)
    cve_files = [r for r in dedup_rows if Path(r["file"]).name in {"wrbmp.c", "djpeg.c", "jdmaster.c"}]

    stats = {
        "unified_profile": profile,
        "profiles": {
            profile: {
                **meta,
                "unique_count": len(dedup_rows),
                "by_tier": dict(by_tier),
                "by_checker": dict(by_checker.most_common()),
                "by_category": dict(by_category.most_common()),
                "top_files": by_file.most_common(12),
                "by_triage": dict(by_triage),
                "per_checker_precision": prec_rows,
                "cve_related_findings": [
                    {
                        "warning_id": r["warning_id"],
                        "file": r["file"],
                        "line": r["line"],
                        "checker": r["checker"],
                        "description": r["description"],
                        "triage_label": r["triage_label"],
                    }
                    for r in cve_files
                ],
            }
        },
    }
    (STATIC_DIR / "summary_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")

    t = meta["timing"]
    md = [
        "# CSA Unified Run Summary (`csa_unified`)",
        "",
        f"- **Raw warnings (`.plist`)**: {meta['raw_count']} (`scan-build` HTML reported: {meta['scan_build_reported_bugs']})",
        f"- **Unique warnings (deduplicated)**: {len(dedup_rows)}",
        f"- **Elapsed wall time**: {t.get('elapsed_str')} ({t.get('elapsed_sec')}s)",
        f"- **Max RSS RAM**: {t.get('max_rss_mb')} MB ({t.get('max_rss_kb')} KB)",
        "- **By Module Tier**: " + ", ".join(f"`{k}`={v}" for k, v in sorted(by_tier.items())),
        "- **By Triage Label**: " + ", ".join(f"`{k}`={v}" for k, v in sorted(by_triage.items())),
        "",
        "## Top Checkers",
    ]
    for chk, cnt in by_checker.most_common():
        md.append(f"- `{chk}`: {cnt}")
    md.extend(["", "## Top Files"])
    for fn, cnt in by_file.most_common(12):
        md.append(f"- `{fn}`: {cnt}")
    (STATIC_DIR / "summary_stats.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"[+] Wrote {raw_csv} ({len(all_raw)} raw)")
    print(f"[+] Wrote {dedup_csv} ({len(dedup_rows)} unique) | triage={dict(by_triage)}")
    print(f"[+] Wrote {prec_csv} ({len(prec_rows)} checkers)")


if __name__ == "__main__":
    main()
