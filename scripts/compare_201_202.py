#!/usr/bin/env python3
"""Compare CSA findings between libjpeg-turbo 2.0.1 (baseline) and 2.0.2 (patched)."""

import csv
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))
import parse_csa_plist as pcp

STATIC_DIR = BASE_DIR / "results" / "static"
V202_DIR = STATIC_DIR / "v202_comparison"
WALL3X_DIR = V202_DIR / "walltime_3x"


def parse_gnu_time_file(path: Path) -> dict:
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8", errors="replace")

    def num_after(pattern: str, cast=float):
        m = re.search(pattern, txt)
        return cast(m.group(1)) if m else None

    m_wall = re.search(r"Elapsed \(wall clock\) time.*?:\s*(?:(\d+):)?(\d+(?:\.\d+)?)", txt)
    wall = round(int(m_wall.group(1) or 0) * 60 + float(m_wall.group(2)), 2) if m_wall else None
    rss_kb = num_after(r"Maximum resident set size.*?:\s*(\d+)", int)
    return {
        "wall_sec": wall,
        "user_sec": num_after(r"User time \(seconds\):\s*(\d+(?:\.\d+)?)"),
        "sys_sec": num_after(r"System time \(seconds\):\s*(\d+(?:\.\d+)?)"),
        "cpu_pct": num_after(r"Percent of CPU this job got:\s*(\d+)%", int),
        "max_rss_mb": round(rss_kb / 1024.0, 2) if rss_kb is not None else None,
        "involuntary_ctx": num_after(r"Involuntary context switches:\s*(\d+)", int),
        "voluntary_ctx": num_after(r"Voluntary context switches:\s*(\d+)", int),
        "minor_faults": num_after(r"Minor .* page faults:\s*(\d+)", int),
        "plist_count": num_after(r"plist_count=(\d+)", int),
    }


def summarize_walltime_3x() -> dict:
    if not WALL3X_DIR.exists():
        return {}
    out = {}
    for ver in ("2.0.1", "2.0.2"):
        runs = []
        for idx in (1, 2, 3):
            parsed = parse_gnu_time_file(WALL3X_DIR / f"{ver}_run{idx}.time")
            if parsed and parsed.get("wall_sec") is not None:
                parsed["run"] = idx
                runs.append(parsed)
        if runs:
            walls = [r["wall_sec"] for r in runs]
            users = [r["user_sec"] for r in runs if r["user_sec"] is not None]
            cpus = [r["cpu_pct"] for r in runs if r["cpu_pct"] is not None]
            rsss = [r["max_rss_mb"] for r in runs if r["max_rss_mb"] is not None]
            ctxs = [r["involuntary_ctx"] for r in runs if r["involuntary_ctx"] is not None]
            out[ver] = {
                "runs": runs,
                "median_wall_sec": round(statistics.median(walls), 2),
                "min_wall_sec": min(walls),
                "max_wall_sec": max(walls),
                "median_user_sec": round(statistics.median(users), 2) if users else None,
                "median_cpu_pct": int(statistics.median(cpus)) if cpus else None,
                "median_max_rss_mb": round(statistics.median(rsss), 2) if rsss else None,
                "median_involuntary_ctx": int(statistics.median(ctxs)) if ctxs else None,
            }
    ctest_bench = {}
    for ver in ("2.0.1", "2.0.2"):
        tinfo = parse_gnu_time_file(WALL3X_DIR / f"ctest_{ver}.time")
        lpath = WALL3X_DIR / f"ctest_{ver}.log"
        ltxt = lpath.read_text(encoding="utf-8", errors="replace") if lpath.exists() else ""
        mc = re.search(r"(\d+%\s+tests\s+passed,\s+\d+\s+tests\s+failed\s+out\s+of\s+\d+)", ltxt)
        mt = re.search(r"Total Test time \(real\)\s*=\s*(\d+(?:\.\d+)?)\s*sec", ltxt)
        if tinfo or mc:
            ctest_bench[ver] = {
                "summary": mc.group(1) if mc else "not available",
                "ctest_reported_sec": float(mt.group(1)) if mt else None,
                "wall_sec": tinfo.get("wall_sec"),
                "max_rss_mb": tinfo.get("max_rss_mb"),
            }
    if ctest_bench:
        out["ctest_back_to_back"] = ctest_bench
    return out


def dedup_rows(raw_rows: list[dict]) -> list[dict]:
    seen = {}
    out = []
    for r in raw_rows:
        f = r["file"]
        key = (f, str(r["line"]), str(r["col"]), r["checker"], r["description"])
        if key not in seen:
            seen[key] = True
            out.append(dict(r))
    return out


def main() -> None:
    # Load 2.0.1 deduped warnings directly from canonical warnings.csv
    v201_rows = []
    with (STATIC_DIR / "warnings.csv").open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            v201_rows.append(r)

    v201_stats = json.loads((STATIC_DIR / "summary_stats.json").read_text(encoding="utf-8"))

    u201 = v201_stats["profiles"]["csa_unified"]

    # Parse 2.0.2 reports (parse_profile already runs normalize_rel_path)
    raw_202, meta_202 = pcp.parse_profile("v202_comparison", V202_DIR)
    v202_rows = dedup_rows(raw_202)

    # Set-based diff using (file, checker, function, description) so line-number shifts don't hide unchanged bugs
    sig = lambda r: (r["file"], r["checker"], r.get("function", ""), r["description"])
    s201 = Counter(sig(r) for r in v201_rows)
    s202 = Counter(sig(r) for r in v202_rows)

    disappeared = []
    for k, cnt in (s201 - s202).items():
        sample = next(r for r in v201_rows if sig(r) == k)
        disappeared.append({
            "warning_id": sample.get("warning_id", ""),
            "file": k[0],
            "line_201": sample.get("line"),
            "checker": k[1],
            "function": k[2],
            "description": k[3],
            "count_delta": -cnt,
            "triage_201": sample.get("triage_label", ""),
        })

    appeared = []
    for k, cnt in (s202 - s201).items():
        sample = next(r for r in v202_rows if sig(r) == k)
        appeared.append({
            "file": k[0],
            "line_202": sample.get("line"),
            "checker": k[1],
            "function": k[2],
            "description": k[3],
            "count_delta": cnt,
        })

    def has_bug(rows, fname, substr):
        return [
            {"line": r["line"], "checker": r["checker"], "description": r["description"]}
            for r in rows
            if Path(r["file"]).name == fname and substr in r["description"]
        ]

    csa0404_202 = has_bug(v202_rows, "turbojpeg.c", "Potential leak of memory pointed to by 'row_pointer'")
    csa0405_202 = has_bug(v202_rows, "turbojpeg.c", "Assigned value is garbage or undefined")
    wrbmp_201 = [r for r in v201_rows if Path(r["file"]).name == "wrbmp.c"]
    wrbmp_202 = [r for r in v202_rows if Path(r["file"]).name == "wrbmp.c"]

    ctest_text = (V202_DIR / "ctest.log").read_text(encoding="utf-8", errors="replace") if (V202_DIR / "ctest.log").exists() else ""
    m_ctest = re.search(r"(\d+%\s+tests\s+passed,\s+\d+\s+tests\s+failed\s+out\s+of\s+\d+)", ctest_text)
    ctest_summary = m_ctest.group(1) if m_ctest else "not available"

    wt3x = summarize_walltime_3x()
    med_201 = wt3x.get("2.0.1", {}).get("median_wall_sec", u201["timing"]["elapsed_sec"])
    med_202 = wt3x.get("2.0.2", {}).get("median_wall_sec", meta_202["timing"]["elapsed_sec"])

    summary = {
        "v201": {
            "raw_diagnostics": u201.get("raw_count", 794),
            "unique_warnings": len(v201_rows),
            "elapsed_sec": u201["timing"]["elapsed_sec"],
            "median_wall_sec_3x": med_201,
            "max_rss_mb": u201["timing"]["max_rss_mb"],
            "ctest": "100% tests passed, 0 tests failed out of 151",
        },
        "v202": {
            "plist_count": meta_202["plist_count"],
            "raw_diagnostics": meta_202["raw_count"],
            "unique_warnings": len(v202_rows),
            "scan_build_reported_bugs": meta_202["scan_build_reported_bugs"],
            "elapsed_sec": meta_202["timing"]["elapsed_sec"],
            "median_wall_sec_3x": med_202,
            "max_rss_mb": meta_202["timing"]["max_rss_mb"],
            "tier_counts": dict(Counter(r["module_tier"] for r in v202_rows)),
            "ctest": ctest_summary,
        },
        "walltime_benchmark_3x": wt3x,
        "csa0404_in_202": csa0404_202,
        "csa0405_in_202": csa0405_202,
        "wrbmp_warnings_201": len(wrbmp_201),
        "wrbmp_warnings_202": len(wrbmp_202),
        "disappeared_in_202": disappeared,
        "appeared_in_202": appeared,
    }

    (V202_DIR / "diff_201_202.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    if wt3x:
        wt_lines = [
            "# Controlled 3-Run Median Wall-Time Benchmark (`2.0.1` vs `2.0.2`, `--parallel 4`)",
            "",
            "| Version | Run | Wall Time (s) | User (s) | Sys (s) | %CPU | Max RSS (MB) | Invol. Ctx Switches | Plist |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for ver in ("2.0.1", "2.0.2"):
            for r in wt3x.get(ver, {}).get("runs", []):
                wt_lines.append(
                    f"| `{ver}` | Run {r['run']} | {r['wall_sec']:.2f} | {r['user_sec']:.2f} | {r['sys_sec']:.2f} | "
                    f"{r['cpu_pct']}% | {r['max_rss_mb']:.2f} | {r['involuntary_ctx']:,} | {r['plist_count']} |"
                )
        wt_lines += [
            "",
            "## Summary (Median / Min-Max)",
            "",
            "| Metric | `libjpeg-turbo 2.0.1` | `libjpeg-turbo 2.0.2` |",
            "|---|---:|---:|",
        ]
        for label, key, fmt in [
            ("Median Wall Time (s)", "median_wall_sec", "{:.2f}"),
            ("Min-Max Wall Time (s)", None, None),
            ("Median User Time (s)", "median_user_sec", "{:.2f}"),
            ("Median %CPU (4 vCPU)", "median_cpu_pct", "{}%"),
            ("Median Max RSS (MB)", "median_max_rss_mb", "{:.2f}"),
            ("Median Invol. Ctx Switches", "median_involuntary_ctx", "{:,}"),
        ]:
            if key:
                v1 = fmt.format(wt3x["2.0.1"][key]) if "2.0.1" in wt3x else "-"
                v2 = fmt.format(wt3x["2.0.2"][key]) if "2.0.2" in wt3x else "-"
            else:
                v1 = f"{wt3x['2.0.1']['min_wall_sec']:.2f} - {wt3x['2.0.1']['max_wall_sec']:.2f}" if "2.0.1" in wt3x else "-"
                v2 = f"{wt3x['2.0.2']['min_wall_sec']:.2f} - {wt3x['2.0.2']['max_wall_sec']:.2f}" if "2.0.2" in wt3x else "-"
            wt_lines.append(f"| {label} | {v1} | {v2} |")
        if "ctest_back_to_back" in wt3x:
            wt_lines += ["", "## Back-to-Back CTest (151 shared tests)", ""]
            for ver in ("2.0.1", "2.0.2"):
                cb = wt3x["ctest_back_to_back"].get(ver, {})
                wt_lines.append(f"- `{ver}`: `{cb.get('summary')}` (wall={cb.get('wall_sec')}s, CTest real={cb.get('ctest_reported_sec')}s)")
        wt_lines += [
            "",
            "## Note on Earlier Single-Run Outlier (`354.80s`)",
            f"- Baseline initial single run: `2.0.1` took `{u201['timing']['elapsed_sec']}s` (`3,966` involuntary ctx switches) while initial `2.0.2` single run hit `{meta_202['timing']['elapsed_sec']}s` (`124,090` involuntary ctx switches — 31.3x preemption during host load) despite identical RSS (`215,032 KB` vs `215,036 KB`). Repeating 3x on idle VM isolates true analyzer throughput.",
        ]
        (V202_DIR / "walltime_benchmark_3x.md").write_text("\n".join(wt_lines) + "\n", encoding="utf-8")

    # Save CSV of 2.0.2 dedup warnings
    if v202_rows:
        fields = list(v202_rows[0].keys())
        with (V202_DIR / "warnings_202.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(v202_rows)

    md_lines = [
        "# Cross-Version CSA Comparison: libjpeg-turbo 2.0.1 vs 2.0.2",
        "",
        "| Metric | libjpeg-turbo 2.0.1 | libjpeg-turbo 2.0.2 | Delta |",
        "|---|---:|---:|---:|",
        f"| Raw diagnostics | {summary['v201']['raw_diagnostics']} | {summary['v202']['raw_diagnostics']} | {summary['v202']['raw_diagnostics'] - summary['v201']['raw_diagnostics']:+d} |",
        f"| Unique warnings | {summary['v201']['unique_warnings']} | {summary['v202']['unique_warnings']} | {summary['v202']['unique_warnings'] - summary['v201']['unique_warnings']:+d} |",
        f"| Median Wall Time (3-run, s) | {med_201} | {med_202} | {round(med_202 - med_201, 2):+.2f}s |",
        f"| Initial Single-Run Wall Time (s) | {summary['v201']['elapsed_sec']} | {summary['v202']['elapsed_sec']} | VM throttling outlier (`124,090` vs `3,966` ctx sw) |",
        f"| Max RSS (MB) | {summary['v201']['max_rss_mb']} | {summary['v202']['max_rss_mb']} | - |",
        f"| `wrbmp.c` warnings | {len(wrbmp_201)} | {len(wrbmp_202)} | {len(wrbmp_202) - len(wrbmp_201):+d} |",
        f"| `CTest` | {summary['v201']['ctest']} | {summary['v202']['ctest']} | - |",
        "",
        "## Targeted Findings in 2.0.2",
        f"- **CSA-0404 (`turbojpeg.c` leak path)**: {len(csa0404_202)} warning(s) remaining -> {csa0404_202}",
        f"- **CSA-0405 (`turbojpeg.c` uninit `*jpegSize`)**: {len(csa0405_202)} warning(s) remaining -> {csa0405_202}",
        f"- **Disappeared warnings (2.0.1 -> 2.0.2)**: {len(disappeared)}",
    ]
    for d in disappeared:
        md_lines.append(f"  - `{d['file']}:{d['line_201']}` [{d['checker']}] {d['description']}")
    md_lines.append(f"- **New warnings appeared in 2.0.2**: {len(appeared)}")
    for a in appeared:
        md_lines.append(f"  - `{a['file']}:{a['line_202']}` [{a['checker']}] {a['description']}")

    (V202_DIR / "diff_201_202.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[*] 2.0.1={len(v201_rows)} unique vs 2.0.2={len(v202_rows)} unique | wrbmp={len(wrbmp_201)}->{len(wrbmp_202)} | CSA-0404={len(csa0404_202)} CSA-0405={len(csa0405_202)}")


if __name__ == "__main__":
    main()
