#!/usr/bin/env python3
"""
SoloFlow AI — Weekly Public Pain-Point Collector (Zero External Dependencies)
Reads public sources from ops/sources.json, gracefully skips any source returning
403/429/timeout/parse errors, filters by solo-business/workflow keywords, removes
ops/banned_topics.txt matches, deduplicates against existing site workflows and
ops/backlog.md, and outputs up to 5 structured Markdown candidates.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = REPO_ROOT / "ops" / "sources.json"
BANNED_FILE = REPO_ROOT / "ops" / "banned_topics.txt"
BACKLOG_FILE = REPO_ROOT / "ops" / "backlog.md"

USER_AGENT = "SoloFlowAI-Collector/1.0 (+https://soloflow-ai.pages.dev)"

# Light exclusion of low-level engineering topics out of scope for non-coding solo operators
DEV_NOISE_TERMS = {
    "kubernetes",
    "kernel",
    "compiler",
    "assembly",
    "rust crate",
    "c++",
    "terraform",
    "docker swarm",
    "mcp server",
    "graphql schema",
    "memory leak",
    "segfault",
    "cli coding",
    "coding agent",
    "claude code",
    "codex session",
    "engineering teams",
    "zapier enterprise",
}

TAG_RE = re.compile(r"<[^>]+>")
TOKEN_RE = re.compile(r"[a-z0-9\u4e00-\u9fff]{2,}")
STOPWORDS = {
    "the", "and", "for", "with", "how", "your", "that", "this", "from", "into",
    "using", "best", "guide", "2025", "2026", "tools", "tool", "free", "tips",
    "how", "why", "what", "are", "you", "can", "use", "new", "more", "about",
}


def strip_html(raw: str) -> str:
    text = html.unescape(TAG_RE.sub(" ", raw or ""))
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS}


def load_banned_topics() -> list[str]:
    if not BANNED_FILE.exists():
        return []
    out: list[str] = []
    for line in BANNED_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(s.lower())
    return out


def load_existing_corpus() -> list[tuple[str, set[str]]]:
    corpus: list[tuple[str, set[str]]] = []

    for wf_dir in (REPO_ROOT / "workflows", REPO_ROOT / "en" / "workflows"):
        if not wf_dir.is_dir():
            continue
        for p in sorted(wf_dir.glob("*/index.html")):
            raw = p.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.I | re.S)
            title = strip_html(m.group(1)) if m else p.parent.name.replace("-", " ")
            corpus.append((title.lower(), tokenize(title + " " + p.parent.name.replace("-", " "))))

    if BACKLOG_FILE.exists():
        for line in BACKLOG_FILE.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s.startswith("- `"):
                clean = s.lstrip("- ").replace("`", "")
                corpus.append((clean.lower(), tokenize(clean)))

    return corpus


def is_duplicate(title: str, existing: list[tuple[str, set[str]]]) -> bool:
    t_low = title.lower().strip()
    t_tokens = tokenize(t_low)
    if not t_tokens:
        return True
    for ex_text, ex_tokens in existing:
        if t_low in ex_text or ex_text in t_low:
            return True
        if not ex_tokens:
            continue
        overlap = len(t_tokens & ex_tokens)
        union = len(t_tokens | ex_tokens)
        min_len = min(len(t_tokens), len(ex_tokens))
        if (union and overlap / union >= 0.50) or (min_len >= 3 and overlap / min_len >= 0.65):
            return True
    return False


def fetch_text(url: str, timeout: int = 12) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_hn_algolia(raw: str) -> list[dict[str, str]]:
    data = json.loads(raw)
    items: list[dict[str, str]] = []
    for hit in data.get("hits", []):
        title = strip_html(hit.get("title") or hit.get("story_title") or "")
        url = (hit.get("url") or "").strip()
        if not url and hit.get("objectID"):
            url = f"https://news.ycombinator.com/item?id={hit['objectID']}"
        snippet = strip_html(hit.get("story_text") or "")[:220]
        if title and url:
            items.append({
                "title": title,
                "url": url,
                "snippet": snippet,
                "published": (hit.get("created_at") or "")[:10],
            })
    return items


def parse_devto_json(raw: str) -> list[dict[str, str]]:
    data = json.loads(raw)
    items: list[dict[str, str]] = []
    for art in data if isinstance(data, list) else []:
        title = strip_html(art.get("title") or "")
        url = (art.get("url") or "").strip()
        snippet = strip_html(art.get("description") or "")[:220]
        if title and url:
            items.append({
                "title": title,
                "url": url,
                "snippet": snippet,
                "published": (art.get("published_at") or "")[:10],
            })
    return items


def parse_rss_or_atom(raw: str) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    root = ET.fromstring(raw.strip())

    # RSS 2.0 <item>
    for el in root.findall(".//item"):
        title = strip_html(el.findtext("title") or "")
        link = (el.findtext("link") or "").strip()
        desc = strip_html(el.findtext("description") or "")[:220]
        pub = (el.findtext("pubDate") or "")[:16]
        if title and link:
            items.append({"title": title, "url": link, "snippet": desc, "published": pub})

    # Atom <entry> fallback
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for el in root.findall(".//atom:entry", ns) + root.findall(".//entry"):
            title = strip_html(el.findtext("atom:title", "", ns) or el.findtext("title") or "")
            link_el = el.find("atom:link", ns)
            if link_el is None:
                link_el = el.find("link")
            link = (link_el.get("href", "") if link_el is not None else "").strip()
            desc = strip_html(el.findtext("atom:summary", "", ns) or el.findtext("summary") or "")[:220]
            pub = (el.findtext("atom:updated", "", ns) or el.findtext("updated") or "")[:10]
            if title and link:
                items.append({"title": title, "url": link, "snippet": desc, "published": pub})
    return items


def main() -> int:
    ap = argparse.ArgumentParser(description="SoloFlow AI weekly public pain-point collector")
    ap.add_argument("--report-out", default="", help="Optional Markdown output path")
    ap.add_argument("--status-out", default="", help="Optional key=value status file for GitHub Actions")
    args = ap.parse_args()

    if not SOURCES_FILE.exists():
        print("[FAIL] ops/sources.json missing", file=sys.stderr)
        return 1

    cfg = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    keywords = [k.lower() for k in cfg.get("keywords", [])]
    max_candidates = int(cfg.get("max_candidates", 5))
    banned = load_banned_topics()
    existing = load_existing_corpus()

    source_logs: list[dict[str, object]] = []
    scored_pool: list[dict[str, object]] = []
    seen_urls: set[str] = set()

    for src in cfg.get("sources", []):
        sid = src.get("id", "unknown")
        sname = src.get("name", sid)
        stype = src.get("type", "rss")
        url = src.get("url", "")

        if not src.get("enabled", False):
            source_logs.append({"id": sid, "name": sname, "status": "DISABLED", "raw": 0, "matched": 0, "note": src.get("notes", "")})
            continue

        try:
            raw = fetch_text(url)
            if stype == "hn_algolia":
                parsed = parse_hn_algolia(raw)
            elif stype == "devto_json":
                parsed = parse_devto_json(raw)
            else:
                parsed = parse_rss_or_atom(raw)
        except urllib.error.HTTPError as exc:
            source_logs.append({"id": sid, "name": sname, "status": f"SKIP (HTTP {exc.code})", "raw": 0, "matched": 0, "note": str(exc.reason)})
            continue
        except Exception as exc:
            source_logs.append({"id": sid, "name": sname, "status": "SKIP (Error)", "raw": 0, "matched": 0, "note": str(exc)[:100]})
            continue

        matched_count = 0
        for item in parsed:
            u = item["url"]
            if u in seen_urls:
                continue
            combined = f"{item['title']} {item['snippet']}".lower()

            if any(b in combined for b in banned):
                continue
            if any(noise in combined for noise in DEV_NOISE_TERMS):
                continue

            hits = [kw for kw in keywords if kw in combined]
            if not hits:
                continue
            if is_duplicate(item["title"], existing):
                continue

            seen_urls.add(u)
            matched_count += 1
            # Bonus score when keyword matches directly in the title
            title_hits = [kw for kw in keywords if kw in item["title"].lower()]
            score = len(hits) + len(title_hits) * 2
            scored_pool.append({
                "source_id": sid,
                "source_name": sname,
                "title": item["title"],
                "url": u,
                "snippet": item["snippet"],
                "published": item["published"],
                "matched_keywords": sorted(set(hits))[:5],
                "score": score,
            })

        source_logs.append({"id": sid, "name": sname, "status": "OK", "raw": len(parsed), "matched": matched_count, "note": ""})

    # Diversify selection: round-robin highest-scoring items across distinct sources first, up to max_candidates
    scored_pool.sort(key=lambda x: (-int(x["score"]), str(x["title"])))
    selected: list[dict[str, object]] = []
    picked_corpus = list(existing)
    used_indices: set[int] = set()

    # Pass 1: at most 1 top candidate per source for diversity
    seen_sources: set[str] = set()
    for idx, cand in enumerate(scored_pool):
        if len(selected) >= max_candidates:
            break
        if cand["source_id"] in seen_sources:
            continue
        if is_duplicate(str(cand["title"]), picked_corpus):
            continue
        selected.append(cand)
        used_indices.add(idx)
        seen_sources.add(str(cand["source_id"]))
        picked_corpus.append((str(cand["title"]).lower(), tokenize(str(cand["title"]))))

    # Pass 2: fill remaining slots by highest score
    for idx, cand in enumerate(scored_pool):
        if len(selected) >= max_candidates:
            break
        if idx in used_indices:
            continue
        if is_duplicate(str(cand["title"]), picked_corpus):
            continue
        selected.append(cand)
        used_indices.add(idx)
        picked_corpus.append((str(cand["title"]).lower(), tokenize(str(cand["title"]))))

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"## SoloFlow AI 每週公開痛點候選單（{now}）",
        "",
        "> 觀察與提報模式：本單由 `scripts/collect_pain_points.py` 零 Token 自動整理（已排除 `ops/banned_topics.txt` 並與站內既有工作流及 `ops/backlog.md` 去重）。未經老闆回覆「同意」，不會自動產出或合併至 `main`。",
        "",
        "### 一、公開來源連通性摘要",
        "",
        "| 來源 | 狀態 | 原始筆數 | 過濾後符合 |",
        "| :--- | :--- | ---: | ---: |",
    ]
    for sl in source_logs:
        lines.append(f"| {sl['name']} | `{sl['status']}` | {sl['raw']} | {sl['matched']} |")

    lines.append("")
    lines.append(f"### 二、本週精選候選痛點（共 {len(selected)} / {max_candidates} 條）")
    lines.append("")

    if not selected:
        lines.append("_本週未檢索到與既有目錄不重複的新候選痛點。_")
    else:
        for i, cand in enumerate(selected, start=1):
            kws = ", ".join(cand["matched_keywords"])
            lines.append(f"#### {i}. {cand['title']}")
            lines.append(f"- **來源**：{cand['source_name']}（日期：`{cand['published'] or 'N/A'}`）")
            lines.append(f"- **公開連結**：{cand['url']}")
            lines.append(f"- **命中關鍵字**：`{kws}`")
            if cand["snippet"]:
                lines.append(f"- **原始摘要**：{cand['snippet']}")
            lines.append("")

    report_md = "\n".join(lines).rstrip() + "\n"
    print(report_md)

    if args.report_out:
        Path(args.report_out).write_text(report_md, encoding="utf-8")
    if args.status_out:
        Path(args.status_out).write_text(f"candidate_count={len(selected)}\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    sys.exit(main())
