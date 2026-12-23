#!/usr/bin/env python3
"""
SoloFlow AI — Weekly Cloudflare Web Analytics Read-Only Metrics Puller
Zero external dependencies (Python 3 standard library only).
Reads credentials strictly from environment variables (GitHub Actions Secrets):
  - CF_API_TOKEN (read-only Analytics permission)
  - CF_ACCOUNT_ID
  - CF_SITE_TAG (optional; locks query to a specific Web Analytics siteTag)
  - CF_HOST_FILTER (optional; defaults to soloflow-ai.pages.dev)

When Secrets are not configured, exits cleanly in standby mode (exit code 0,
has_data=false) without causing red CI/Actions noise or empty Issues.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

GRAPHQL_ENDPOINT = "https://api.cloudflare.com/client/v4/graphql"
USER_AGENT = "SoloFlowAI-Metrics/1.0 (+https://soloflow-ai.pages.dev)"

QUERY = """
query WeeklyWebAnalytics($accountTag: string!, $filter: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!) {
  viewer {
    accounts(filter: { accountTag: $accountTag }) {
      totals: rumPageloadEventsAdaptiveGroups(limit: 1, filter: $filter) {
        count
        sum { visits }
      }
      topPaths: rumPageloadEventsAdaptiveGroups(
        limit: 10
        filter: $filter
        orderBy: [sum_visits_DESC]
      ) {
        count
        sum { visits }
        dimensions { requestPath }
      }
      topReferers: rumPageloadEventsAdaptiveGroups(
        limit: 5
        filter: $filter
        orderBy: [sum_visits_DESC]
      ) {
        sum { visits }
        dimensions { refererHost }
      }
    }
  }
}
"""


def write_status(status_out: str, has_data: bool, mode: str) -> None:
    if status_out:
        Path(status_out).write_text(
            f"has_data={'true' if has_data else 'false'}\nmode={mode}\n",
            encoding="utf-8",
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only weekly Cloudflare Web Analytics puller")
    ap.add_argument("--report-out", default="", help="Optional Markdown report path")
    ap.add_argument("--status-out", default="", help="Optional key=value status file for GitHub Actions")
    args = ap.parse_args()

    token = os.environ.get("CF_API_TOKEN", "").strip()
    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip()
    site_tag = os.environ.get("CF_SITE_TAG", "").strip()
    host_filter = os.environ.get("CF_HOST_FILTER", "soloflow-ai.pages.dev").strip()

    if not token or not account_id:
        msg = (
            "待命模式：尚未綁定 Secrets（CF_API_TOKEN / CF_ACCOUNT_ID）。\n"
            "待日後於 GitHub Repository Secrets 填入唯讀 Cloudflare Web Analytics 憑證後，"
            "每週一 09:30（台北時間）將自動拉取近 7 天流量與熱門路徑並開立 `metrics` Issue。"
        )
        print(msg)
        write_status(args.status_out, has_data=False, mode="standby")
        if args.report_out:
            Path(args.report_out).write_text(msg + "\n", encoding="utf-8")
        return 0

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=7)
    flt: dict[str, object] = {
        "datetime_geq": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "datetime_leq": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bot": 0,
    }
    if site_tag:
        flt["siteTag"] = site_tag
    elif host_filter:
        flt["requestHost"] = host_filter

    payload = json.dumps({
        "query": QUERY,
        "variables": {"accountTag": account_id, "filter": flt},
    }).encode("utf-8")

    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        print(f"[WARN] Cloudflare GraphQL HTTP {exc.code}: {exc.reason} (secrets not echoed)")
        write_status(args.status_out, has_data=False, mode="api_error")
        return 1
    except Exception as exc:
        print(f"[WARN] Cloudflare GraphQL request failed: {exc}")
        write_status(args.status_out, has_data=False, mode="network_error")
        return 1

    if body.get("errors"):
        err_msgs = "; ".join(str(e.get("message", "unknown")) for e in body["errors"])
        print(f"[WARN] Cloudflare GraphQL returned errors: {err_msgs}")
        write_status(args.status_out, has_data=False, mode="graphql_error")
        return 1

    accounts = body.get("data", {}).get("viewer", {}).get("accounts", [])
    if not accounts:
        print("待命模式：查詢成功但無對應站點數據。")
        write_status(args.status_out, has_data=False, mode="empty")
        return 0

    acct = accounts[0]
    totals = acct.get("totals") or []
    total_events = int(totals[0].get("count", 0)) if totals else 0
    total_visits = int((totals[0].get("sum") or {}).get("visits", 0)) if totals else 0
    top_paths = acct.get("topPaths") or []
    top_referers = acct.get("topReferers") or []

    lines = [
        f"## SoloFlow AI 每週流量摘要（{start.strftime('%Y-%m-%d')} ～ {now.strftime('%Y-%m-%d')} UTC）",
        "",
        "> 觀察與提報模式：由 `scripts/pull_metrics.py` 唯讀拉取 Cloudflare Web Analytics 近 7 天摘要，絕不自動變更網站。",
        "",
        f"- **篩選範圍**：`{site_tag or host_filter}`",
        f"- **近 7 天造訪次數（Visits）**：`{total_visits}`",
        f"- **近 7 天頁面載入事件（Page Load Events）**：`{total_events}`",
        "",
        "### 熱門頁面（Top 10）",
        "",
        "| 路徑 | Visits | Page Loads |",
        "| :--- | ---: | ---: |",
    ]
    if top_paths:
        for row in top_paths:
            path = (row.get("dimensions") or {}).get("requestPath") or "/"
            visits = int((row.get("sum") or {}).get("visits", 0))
            cnt = int(row.get("count", 0))
            lines.append(f"| `{path}` | {visits} | {cnt} |")
    else:
        lines.append("| _尚無資料_ | 0 | 0 |")

    lines.extend(["", "### 主要來源網域（Top 5）", ""])
    if top_referers:
        for row in top_referers:
            ref = (row.get("dimensions") or {}).get("refererHost") or "(direct)"
            visits = int((row.get("sum") or {}).get("visits", 0))
            lines.append(f"- `{ref}`：{visits} visits")
    else:
        lines.append("- _尚無外部來源資料_")

    report_md = "\n".join(lines) + "\n"
    print(report_md)
    if args.report_out:
        Path(args.report_out).write_text(report_md, encoding="utf-8")
    write_status(args.status_out, has_data=True, mode="live")
    return 0


if __name__ == "__main__":
    sys.exit(main())
