#!/usr/bin/env python3
"""
SoloFlow AI — Layer 3 Real-Browser Verification Script (Playwright + Chromium)
Measures true rendered WCAG 2.1 contrast via window.getComputedStyle, checks
scrollWidth <= clientWidth across 1280x800 and 375x812 viewports, tests core
reader flows from ops/feature_map.md, and saves full-page screenshots outside
the repository root (uploaded as CI artifacts).

Usage:
  python3 scripts/verify_browser.py --out-dir /tmp/soloflow-evidence
  python3 scripts/verify_browser.py --base-url https://soloflow-ai.pages.dev --out-dir /tmp/soloflow-live
  python3 scripts/verify_browser.py --warn-contrast --out-dir /tmp/soloflow-ci
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import shutil
import socketserver
import sys
import threading
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

CONTRAST_JS = r"""
(checks) => {
  function parseRGBA(str) {
    if (!str) return null;
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)/);
    if (!m) return null;
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), m[4] === undefined ? 1 : parseFloat(m[4])];
  }
  function blend(fg, bg) {
    const a = fg[3];
    return [
      fg[0] * a + bg[0] * (1 - a),
      fg[1] * a + bg[1] * (1 - a),
      fg[2] * a + bg[2] * (1 - a),
      1,
    ];
  }
  function effectiveBg(el) {
    const layers = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const c = parseRGBA(getComputedStyle(cur).backgroundColor);
      if (c && c[3] > 0) {
        layers.push(c);
        if (c[3] >= 0.999) break;
      }
      cur = cur.parentElement;
    }
    let result = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) {
      result = blend(layers[i], result);
    }
    return result;
  }
  function relLum(rgb) {
    const toLin = (v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * toLin(rgb[0]) + 0.7152 * toLin(rgb[1]) + 0.0722 * toLin(rgb[2]);
  }
  function ratio(c1, c2) {
    const l1 = relLum(c1);
    const l2 = relLum(c2);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  }
  return checks.map((item) => {
    const el = document.querySelector(item.selector);
    if (!el) return { name: item.name, selector: item.selector, found: false };
    const cs = getComputedStyle(el);
    const fg = parseRGBA(cs.color) || [0, 0, 0, 1];
    const bg = effectiveBg(el);
    const r = ratio(fg, bg);
    const bgLum = relLum(bg);
    return {
      name: item.name,
      selector: item.selector,
      found: true,
      fg: cs.color,
      bg: `rgb(${Math.round(bg[0])}, ${Math.round(bg[1])}, ${Math.round(bg[2])})`,
      ratio: Number(r.toFixed(2)),
      bgLum: Number(bgLum.toFixed(3)),
      fontSize: cs.fontSize,
      minRatio: item.minRatio || null,
      minBgLum: item.minBgLum || null,
    };
  });
}
"""

ALIGNMENT_JS = r"""
() => {
  const pick = (sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: Number(r.left.toFixed(1)), right: Number(r.right.toFixed(1)), width: Number(r.width.toFixed(1)) };
  };
  const tiles = Array.from(document.querySelectorAll('.category-tile'));
  const lastTile = tiles.length ? tiles[tiles.length - 1].getBoundingClientRect() : null;
  return {
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    brandMark: pick('.brand-mark'),
    langSwitch: pick('.lang-switch'),
    heroMetrics: pick('.hero-metrics'),
    upperSubscribe: pick('.subscribe-band .subscribe-card'),
    categoryGrid: pick('.category-grid'),
    lastCategoryTile: lastTile ? { x: Number(lastTile.left.toFixed(1)), right: Number(lastTile.right.toFixed(1)), width: Number(lastTile.width.toFixed(1)) } : null,
    darkSubscribe: pick('.subscribe-card-dark'),
    footerGrid: pick('.footer-grid'),
  };
}
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def start_local_server() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(QuietHandler, directory=str(REPO_ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}"


def launch_browser(pw):
    # Prefer Playwright bundled chromium if present; fall back to system Chrome/Chromium
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        for exe in (shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
            if exe:
                return pw.chromium.launch(headless=True, executable_path=exe)
        raise


def main() -> int:
    ap = argparse.ArgumentParser(description="SoloFlow AI real-browser Playwright verifier")
    ap.add_argument("--base-url", default="", help="Live URL (e.g., https://soloflow-ai.pages.dev). Omit to serve local repo.")
    ap.add_argument("--out-dir", default="/tmp/soloflow-browser-evidence", help="Directory for full-page screenshots and JSON summary")
    ap.add_argument("--warn-contrast", action="store_true", help="Report contrast/alignment baseline issues as WARN instead of failing exit code")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[FAIL] Playwright is not installed.")
        print("       Install: pip install playwright && playwright install chromium")
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    httpd = None
    if args.base_url:
        base_url = args.base_url.rstrip("/")
    else:
        httpd, base_url = start_local_server()

    hard_errors: list[str] = []
    warnings: list[str] = []
    report: dict[str, object] = {"base_url": base_url, "pages": {}, "interactions": {}, "screenshots": []}

    contrast_targets = [
        {"name": "Hero H1", "selector": ".hero h1", "minRatio": 3.0},
        {"name": "Hero Lead", "selector": ".hero-lead", "minRatio": 4.5},
        {"name": "Upper Subscribe Heading", "selector": ".subscribe-band .subscribe-card h2", "minRatio": 3.0},
        {"name": "Dark Subscribe Heading", "selector": ".subscribe-card-dark h2", "minRatio": 3.0},
        {"name": "Dark Subscribe Body", "selector": ".subscribe-card-dark p", "minRatio": 4.5},
        {"name": "Dark Kit Slot Backdrop (protects black Built with Kit)", "selector": ".subscribe-card-dark .kit-embed-slot", "minBgLum": 0.70},
    ]

    pages_to_check = [
        ("zh-home", "/"),
        ("en-home", "/en/"),
        ("zh-category", "/category/web-research/"),
        ("zh-workflow", "/workflows/weekly-research-to-newsletter/"),
    ]

    try:
        with sync_playwright() as pw:
            browser = launch_browser(pw)

            # 1. Desktop (1280x800) + Mobile Portrait (375x812) visual & layout audit
            for vp_name, vp_size in [("desktop-1280", {"width": 1280, "height": 800}), ("mobile-375", {"width": 375, "height": 812})]:
                context = browser.new_context(viewport=vp_size)
                page = context.new_page()

                for slug, path in pages_to_check:
                    url = f"{base_url}{path}"
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    page.wait_for_timeout(1200)
                    status = resp.status if resp else 0
                    if status != 200:
                        hard_errors.append(f"[{vp_name}] {path}: HTTP {status} (expected 200)")
                        continue

                    # Scroll top -> bottom -> top so lazy elements render and full-page height is verified
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(300)
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(200)

                    align = page.evaluate(ALIGNMENT_JS)
                    overflow = align["scrollWidth"] > align["clientWidth"]
                    if overflow:
                        hard_errors.append(
                            f"[{vp_name}] {path}: Horizontal overflow scrollWidth={align['scrollWidth']} > clientWidth={align['clientWidth']}"
                        )

                    # Contrast audit on desktop (computed styles match across viewports)
                    contrast_results = []
                    if vp_name == "desktop-1280":
                        contrast_results = page.evaluate(CONTRAST_JS, contrast_targets)
                        for cr in contrast_results:
                            if not cr.get("found"):
                                continue
                            if cr.get("minRatio") and cr["ratio"] < cr["minRatio"]:
                                msg = (
                                    f"[contrast] {path} | {cr['name']}: ratio={cr['ratio']}:1 < {cr['minRatio']}:1 "
                                    f"(fg={cr['fg']} on bg={cr['bg']})"
                                )
                                (warnings if args.warn_contrast else hard_errors).append(msg)
                            if cr.get("minBgLum") and cr["bgLum"] < cr["minBgLum"]:
                                msg = (
                                    f"[kit-backdrop] {path} | {cr['name']}: bgLum={cr['bgLum']} < {cr['minBgLum']} "
                                    f"(bg={cr['bg']}; black 'Built with Kit' badge needs light inner card)"
                                )
                                (warnings if args.warn_contrast else hard_errors).append(msg)

                        # Alignment delta check on homepages (SF left vs EN right vs cards)
                        if slug in ("zh-home", "en-home") and align.get("brandMark") and align.get("langSwitch"):
                            ref_left = align["brandMark"]["x"]
                            ref_right = align["langSwitch"]["right"]
                            for box_name in ("upperSubscribe", "darkSubscribe", "lastCategoryTile", "footerGrid"):
                                box = align.get(box_name)
                                if not box:
                                    continue
                                if box_name != "lastCategoryTile" and abs(box["x"] - ref_left) > 2.5:
                                    msg = f"[align] {path} | {box_name} left={box['x']} vs SF left={ref_left}"
                                    (warnings if args.warn_contrast else hard_errors).append(msg)
                                if abs(box["right"] - ref_right) > 2.5:
                                    msg = f"[align] {path} | {box_name} right={box['right']} vs EN right={ref_right}"
                                    (warnings if args.warn_contrast else hard_errors).append(msg)

                    shot_path = out_dir / f"{slug}_{vp_name}.png"
                    page.screenshot(path=str(shot_path), full_page=True)
                    report["screenshots"].append(str(shot_path))

                    report["pages"][f"{slug}:{vp_name}"] = {
                        "url": url,
                        "status": status,
                        "overflow": overflow,
                        "alignment": align,
                        "contrast": contrast_results,
                    }

                context.close()

            # 2. Core Reader Interactions (Feature Map F1, F2, F4, F6 mobile nav)
            icontext = browser.new_context(viewport={"width": 1280, "height": 800})
            ipage = icontext.new_page()

            # F2: Filter & Search on /
            ipage.goto(f"{base_url}/", wait_until="domcontentloaded", timeout=20000)
            ipage.click('button[data-filter-category="web-research"]')
            visible_after_cat = ipage.locator("[data-workflow-card]:not(.is-hidden)").count()
            ipage.fill("#workflow-search", "Visualping")
            visible_after_search = ipage.locator("[data-workflow-card]:not(.is-hidden)").count()
            ipage.fill("#workflow-search", "")
            ipage.click('button[data-filter-category="all"]')
            visible_reset = ipage.locator("[data-workflow-card]:not(.is-hidden)").count()
            report["interactions"]["F2_filter_search"] = {
                "web_research_count": visible_after_cat,
                "visualping_count": visible_after_search,
                "reset_count": visible_reset,
            }
            if not (visible_after_cat == 2 and visible_after_search == 1 and visible_reset == 5):
                hard_errors.append(
                    f"[F2] Filter/search mismatch: cat={visible_after_cat}, search={visible_after_search}, reset={visible_reset}"
                )

            # F1: Language Switcher / -> /en/ -> /
            ipage.click('.lang-switch a[href="/en/"]')
            ipage.wait_for_load_state("domcontentloaded")
            en_url = ipage.url
            ipage.click('.lang-switch a[href="/"]')
            ipage.wait_for_load_state("domcontentloaded")
            back_zh_url = ipage.url
            report["interactions"]["F1_lang_switch"] = {"en_url": en_url, "back_zh_url": back_zh_url}
            if "/en/" not in en_url:
                hard_errors.append(f"[F1] EN switch failed: landed on {en_url}")

            # F4: One-click Copy Blueprint button
            ipage.goto(f"{base_url}/workflows/weekly-research-to-newsletter/", wait_until="domcontentloaded", timeout=20000)
            copy_btn = ipage.locator(".copy-btn").first
            before_lbl = copy_btn.inner_text().strip()
            copy_btn.click()
            ipage.wait_for_timeout(200)
            after_lbl = copy_btn.inner_text().strip()
            report["interactions"]["F4_copy_blueprint"] = {"before": before_lbl, "after": after_lbl}
            if after_lbl == before_lbl:
                hard_errors.append(f"[F4] Copy button label did not change after click (remained '{before_lbl}')")
            icontext.close()

            # F6: Mobile 375px Menu Toggle
            mcontext = browser.new_context(viewport={"width": 375, "height": 812})
            mpage = mcontext.new_page()
            mpage.goto(f"{base_url}/", wait_until="domcontentloaded", timeout=20000)
            mpage.click("#mobile-menu-toggle")
            expanded = mpage.get_attribute("#mobile-menu-toggle", "aria-expanded")
            drawer_open = "is-open" in (mpage.get_attribute("#mobile-nav-drawer", "class") or "")
            report["interactions"]["F6_mobile_menu"] = {"aria_expanded": expanded, "drawer_open": drawer_open}
            if expanded != "true" or not drawer_open:
                hard_errors.append(f"[F6] Mobile menu drawer failed to open (expanded={expanded}, open={drawer_open})")
            mcontext.close()

            browser.close()
    finally:
        if httpd:
            httpd.shutdown()

    summary_path = out_dir / "browser_verify_summary.json"
    summary_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 68)
    print(f"SoloFlow AI — Real Browser Verification (Layer 3) | {base_url}")
    print("=" * 68)
    print(f"Screenshots saved : {len(report['screenshots'])} -> {out_dir}")
    print(f"Summary JSON      : {summary_path}")
    print(f"Interactions      : {json.dumps(report['interactions'], ensure_ascii=False)}")
    print("-" * 68)
    if warnings:
        print(f"WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"  [WARN] {w}")
        print("-" * 68)
    if hard_errors:
        print(f"RESULT: FAILED ({len(hard_errors)} hard error(s))")
        for e in hard_errors:
            print(f"  [FAIL] {e}")
        print("=" * 68)
        return 1

    print("RESULT: PASSED" + (f" ({len(warnings)} warning(s))" if warnings else " (0 issues)"))
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
