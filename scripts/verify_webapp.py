#!/usr/bin/env python3
"""无头浏览器跑 HTML 页面里的 #selftest，输出 PASS/FAIL 并给出退出码。

用法:
    python3 scripts/verify_webapp.py examples/word-poster.html
    python3 scripts/verify_webapp.py examples/word-poster.html --json
    python3 scripts/verify_webapp.py app.html --hash "#selftest" --timeout 20

退出码:
    0  全部 PASS
    1  有 FAIL
    2  自检没跑起来（找不到浏览器 / 页面没输出日志 / 超时）

只用标准库，跨 Windows / macOS / Linux。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = {
    "win32": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ],
    "darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ],
    "linux": [
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/usr/bin/microsoft-edge",
    ],
}


def find_browser(explicit: str | None) -> str | None:
    if explicit:
        return explicit if Path(explicit).exists() else None
    env = os.environ.get("HERMES_BROWSER") or os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    for name in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        p = shutil.which(name)
        if p:
            return p
    for p in CANDIDATES.get(sys.platform, []):
        if p and Path(p).exists():
            return p
    return None


def build_cmd(browser: str, url: str, profile: str) -> list[str]:
    return [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--hide-scrollbars",
        "--virtual-time-budget=10000",
        f"--user-data-dir={profile}",
        "--window-size=1400,900",
        "--dump-dom",
        url,
    ]


def extract_log(dom: str) -> tuple[str | None, str | None]:
    """返回 (selftest 文本, 页面 title)"""
    title = None
    m = re.search(r"<title[^>]*>(.*?)</title>", dom, re.S | re.I)
    if m:
        title = html.unescape(m.group(1)).strip()
    m = re.search(r'<pre[^>]*id=["\']log["\'][^>]*>(.*?)</pre>', dom, re.S | re.I)
    if not m:
        return None, title
    return html.unescape(m.group(1)).strip(), title


def main() -> int:
    ap = argparse.ArgumentParser(description="Run #selftest in a headless browser.")
    ap.add_argument("html", help="path to the html file")
    ap.add_argument("--hash", default="#selftest", help="URL hash that triggers the test block")
    ap.add_argument("--timeout", type=int, default=120, help="seconds before giving up")
    ap.add_argument("--browser", default=None, help="explicit browser binary path")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--dump", default=None, help="save raw DOM to this path for debugging")
    args = ap.parse_args()

    target = Path(args.html).resolve()
    if not target.exists():
        print(f"找不到文件: {target}", file=sys.stderr)
        return 2

    browser = find_browser(args.browser)
    if not browser:
        print(
            "找不到 Chromium 系浏览器。用 --browser 指定路径，或设 HERMES_BROWSER 环境变量。",
            file=sys.stderr,
        )
        return 2

    url = target.as_uri() + (args.hash or "")
    profile = tempfile.mkdtemp(prefix="selftest-")
    cmd = build_cmd(browser, url, profile)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        print(f"超时（{args.timeout}s）：{url}", file=sys.stderr)
        return 2

    dom = proc.stdout or ""
    if args.dump:
        Path(args.dump).write_text(dom, encoding="utf-8", errors="replace")

    log, title = extract_log(dom)
    if not log:
        tail = (proc.stderr or "").strip().splitlines()[-6:]
        print("页面没有输出 <pre id=\"log\"> —— 自检没跑起来。", file=sys.stderr)
        print("浏览器 stderr（末 6 行）：", file=sys.stderr)
        for line in tail:
            print("  " + line, file=sys.stderr)
        print(f"URL: {url}", file=sys.stderr)
        return 2

    lines = [ln.strip() for ln in log.splitlines() if ln.strip()]
    passes = [ln for ln in lines if ln.startswith("PASS")]
    fails = [ln for ln in lines if ln.startswith("FAIL")]
    ok = not fails and (title or "").startswith("SELFTEST-ALL-PASS")

    if args.json:
        print(
            json.dumps(
                {
                    "file": str(target),
                    "browser": browser,
                    "title": title,
                    "pass": len(passes),
                    "fail": len(fails),
                    "failures": [f[5:].strip() for f in fails],
                    "ok": ok,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for ln in lines:
            print(ln)
        print()
        print(f"{'✅ 全部通过' if ok else '❌ 有失败'}：{len(passes)} PASS / {len(fails)} FAIL" f"  |  {target.name}")
        if title:
            print(f"title = {title}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
