#!/usr/bin/env python3
"""
SoloFlow AI — Live Site Patrol Script (Zero External Dependencies)
Verifies https://soloflow-ai.pages.dev availability, sitemap.xml validity,
HTTP 200 across all indexed URLs, non-empty HTML, and Kit embed integrity.
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_BASE = "https://soloflow-ai.pages.dev"
KIT_ZH_UID = "86ac30884e"
KIT_ZH_SRC = "https://soloflowai.kit.com/86ac30884e/index.js"
USER_AGENT = "SoloFlowAI-Patrol/1.0 (+https://soloflow-ai.pages.dev)"


def fetch(url: str, timeout: int = 15) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        return resp.status, resp.geturl(), body


def main() -> int:
    ap = argparse.ArgumentParser(description="Live production patrol for SoloFlow AI")
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--report-out", default="", help="Optional path to save Markdown report")
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    expected_host = urlparse(base).netloc
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    failures: list[str] = []
    checked_urls: list[str] = []

    # 1. Fetch sitemap.xml
    sitemap_url = f"{base}/sitemap.xml"
    urls_to_check: list[str] = [f"{base}/", f"{base}/en/"]
    try:
        status, final_url, sm_body = fetch(sitemap_url)
        if status != 200:
            failures.append(f"`{sitemap_url}` returned HTTP {status}")
        else:
            root = ET.fromstring(sm_body)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in root.findall("sm:url/sm:loc", ns):
                if loc.text:
                    u = loc.text.strip()
                    if u not in urls_to_check:
                        urls_to_check.append(u)
    except Exception as exc:
        failures.append(f"`{sitemap_url}` fetch/parse error: {exc}")

    # 2. Check every URL
    for url in urls_to_check:
        checked_urls.append(url)
        try:
            status, final_url, body = fetch(url)
        except urllib.error.HTTPError as exc:
            failures.append(f"`{url}` returned HTTP {exc.code}")
            continue
        except Exception as exc:
            failures.append(f"`{url}` request failed: {exc}")
            continue

        if status != 200:
            failures.append(f"`{url}` returned HTTP {status}")
        if urlparse(final_url).netloc != expected_host:
            failures.append(f"`{url}` redirected to unexpected host `{final_url}`")
        if len(body) < 1500 or "<main" not in body or "</html>" not in body.lower():
            failures.append(f"`{url}` appears empty or truncated ({len(body)} bytes)")

        path = urlparse(url).path
        is_en = path == "/en" or path.startswith("/en/")
        if not is_en:
            if KIT_ZH_UID not in body or KIT_ZH_SRC not in body:
                failures.append(f"`{url}` missing zh-Hant Kit embed (`data-uid=\"{KIT_ZH_UID}\"`)")
        else:
            if KIT_ZH_UID in body:
                failures.append(f"`{url}` leaked zh-Hant Kit UID `{KIT_ZH_UID}` onto English page")

    lines = [
        f"## SoloFlow AI Live Site Patrol ({now})",
        "",
        f"- **Target**: `{base}`",
        f"- **Pages Checked**: `{len(checked_urls)}`",
        f"- **Status**: {'❌ FAILED (' + str(len(failures)) + ' issue(s))' if failures else '✅ ALL PASSED (0 issues)'}",
        "",
    ]
    if failures:
        lines.append("### Detected Anomalies")
        for f in failures:
            lines.append(f"- {f}")
        lines.append("")

    report_md = "\n".join(lines)
    print(report_md)
    if args.report_out:
        Path(args.report_out).write_text(report_md, encoding="utf-8")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
