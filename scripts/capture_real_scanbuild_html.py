#!/usr/bin/env python3
"""Capture 100% unmodified scan-build HTML reports from csa_unified via Chrome DevTools Protocol."""

import base64
import csv
import json
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "results" / "static"
SHOT_DIR = STATIC_DIR / "screenshots"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def find_browser() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("Chrome/Edge executable not found")


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class CDPSession:
    def __init__(self, ws_url: str):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self._id = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        req_id = self._id
        payload = {"id": req_id, "method": method, "params": params or {}}
        self.ws.send(json.dumps(payload))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP error on {method}: {msg['error']}")
                return msg.get("result", {})

    def close(self):
        self.ws.close()


def wait_for_devtools(port: int, timeout_s: float = 20.0) -> str:
    deadline = time.time() + timeout_s
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{port}/json/list"
    last_err = None
    while time.time() < deadline:
        try:
            with opener.open(url, timeout=2) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
                for t in targets:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        return t["webSocketDebuggerUrl"]
        except Exception as exc:
            last_err = exc
            time.sleep(0.3)
    raise RuntimeError(f"Timed out waiting for Chrome DevTools endpoint (last error: {last_err})")


def capture_page(
    cdp: CDPSession,
    html_path: Path,
    out_png: Path,
    width: int,
    height: int,
    scale: float = 2.0,
    scroll_js: str | None = None,
) -> None:
    if not html_path.exists():
        raise FileNotFoundError(f"Missing HTML file: {html_path}")

    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        {
            "width": width,
            "height": height,
            "deviceScaleFactor": scale,
            "mobile": False,
        },
    )
    cdp.call("Page.navigate", {"url": html_path.resolve().as_uri()})

    for _ in range(40):
        res = cdp.call("Runtime.evaluate", {"expression": "document.readyState", "returnByValue": True})
        if res.get("result", {}).get("value") == "complete":
            break
        time.sleep(0.15)
    time.sleep(0.5)

    if scroll_js:
        cdp.call("Runtime.evaluate", {"expression": scroll_js, "returnByValue": True})
        time.sleep(0.5)

    shot = cdp.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    out_png.write_bytes(base64.b64decode(shot["data"]))
    print(f"[+] Captured {out_png.name} from {html_path.name} ({out_png.stat().st_size // 1024} KB)")


def lookup_report_html(file_name: str, line: int, checker: str) -> Path:
    with (STATIC_DIR / "warnings.csv").open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["profile"] == "csa_unified" and Path(r["file"]).name == file_name and int(r["line"]) == line and r["checker"] == checker:
                if r["html_file"]:
                    return STATIC_DIR / r["html_file"]
    raise FileNotFoundError(f"Could not find HTML report for {file_name}:{line} [{checker}]")


def main():
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    port = find_free_port()
    tmp_dir = Path(tempfile.mkdtemp(prefix="csa_cdp_"))

    uni_rep = max((STATIC_DIR / "csa_unified" / "reports").glob("2026-*"), key=lambda p: p.stat().st_mtime)

    proc = subprocess.Popen(
        [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--remote-debugging-port={port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={tmp_dir}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp = None
    try:
        ws_url = wait_for_devtools(port)
        cdp = CDPSession(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")

        # 1. Unified dashboard index.html
        capture_page(cdp, uni_rep / "index.html", SHOT_DIR / "04_html_dashboard_unified.png", 980, 860, scale=2.0)

        # 2. CSA-0054 (or dynamic ID): turbojpeg.c:651 unix.Malloc
        h_leak = lookup_report_html("turbojpeg.c", 651, "unix.Malloc")
        capture_page(
            cdp,
            h_leak,
            SHOT_DIR / "06_finding_tp_turbojpeg_leak.png",
            820,
            1160,
            scale=2.0,
            scroll_js="(document.querySelector('[data-linenumber=\"641\"]') || document.getElementById('EndPath')).scrollIntoView({block:'center', behavior:'instant'});",
        )

        # 3. turbojpeg.c:691 core.uninitialized.Assign
        h_uninit = lookup_report_html("turbojpeg.c", 691, "core.uninitialized.Assign")
        capture_page(
            cdp,
            h_uninit,
            SHOT_DIR / "06b_finding_tp_turbojpeg_uninit.png",
            860,
            780,
            scale=2.0,
            scroll_js="(document.querySelector('[data-linenumber=\"685\"]') || document.getElementById('EndPath')).scrollIntoView({block:'center', behavior:'instant'});",
        )

        # 4. djpeg.c:676 core.NullDereference
        h_djpeg = lookup_report_html("djpeg.c", 676, "core.NullDereference")
        capture_page(
            cdp,
            h_djpeg,
            SHOT_DIR / "07_finding_fp_djpeg_errexit.png",
            880,
            780,
            scale=2.0,
            scroll_js="(document.querySelector('[data-linenumber=\"668\"]') || document.getElementById('EndPath')).scrollIntoView({block:'center', behavior:'instant'});",
        )

        # 5. rdswitch.c:56 alpha.security.ArrayBoundV2
        h_rdswitch = lookup_report_html("rdswitch.c", 56, "alpha.security.ArrayBoundV2")
        capture_page(
            cdp,
            h_rdswitch,
            SHOT_DIR / "07b_finding_fp_extended_arraybound.png",
            780,
            760,
            scale=2.0,
            scroll_js="(document.getElementById('EndPath') || document.querySelector('[data-linenumber=\"56\"]')).scrollIntoView({block:'center', behavior:'instant'});",
        )
    finally:
        if cdp is not None:
            try:
                cdp.close()
            except Exception:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
