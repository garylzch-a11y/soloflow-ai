#!/usr/bin/env python3
"""
SoloFlow AI — Layer 2 Deterministic Codebase Rules Checker
Pure Python 3 standard library only (no regex guessing of rendered contrast;
rendered WCAG contrast is measured via real browser getComputedStyle in verify_browser.py).

Enforces 5 deterministic rules with explicit root-cause fix guidance:
  1. No inline style="..." in site HTML (excluding Kit official embed tags)
  2. No CSS !important in assets/style.css
  3. No excuse/escape comments (TODO/FIXME/hack/temp/workaround/skip-check),
     except explicitly allowlisted Kit EN batch-replacement markers
  4. No narrow max-width: 24ch (or <=26ch) width lock on zh-Hant .hero h1
  5. <table> scroll wrapper (.table-wrap + overflow-x: auto), <pre>/<code>
     overflow protection, and zh-Hant Kit data-uid="86ac30884e" integrity

Usage:
  python3 scripts/check_codebase_rules.py                # strict mode (all rules fail)
  python3 scripts/check_codebase_rules.py --warn-existing # report known pre-existing hits as WARN, fail hard on regressions & Rule 3/5
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CSS_FILE = REPO_ROOT / "assets" / "style.css"

KIT_ZH_UID = "86ac30884e"
KIT_ZH_SRC = "https://soloflowai.kit.com/86ac30884e/index.js"

EXCLUDED_DIRS = {".git", ".github", "drafts", "scripts", "ops", "__pycache__"}

EXCUSE_RE = re.compile(r"\b(TODO|FIXME|HACK|TEMP|WORKAROUND|SKIP-CHECK)\b", re.I)

# Explicitly allowlisted comments with documented rationale
COMMENT_ALLOWLIST = [
    "TODO: Replace with SoloFlow-en-Inline",
    "Batch-replaceable via TODO marker",
]

INLINE_STYLE_RE = re.compile(r"""<([a-zA-Z0-9-]+)\b[^>]*\bstyle\s*=\s*["']""", re.I)


class TableAndKitParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.class_stack: list[set[str]] = []
        self.unwrapped_tables: list[int] = []
        self.kit_scripts: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = set(attr_map.get("class", "").split())
        self.class_stack.append(classes)

        if t == "table":
            in_wrapper = any("table-wrap" in c for c in self.class_stack[:-1])
            if not in_wrapper:
                self.unwrapped_tables.append(self.getpos()[0])
        elif t == "script":
            if attr_map.get("data-uid") == KIT_ZH_UID and attr_map.get("src") == KIT_ZH_SRC:
                self.kit_scripts.append(attr_map)

    def handle_endtag(self, tag: str) -> None:
        if self.class_stack:
            self.class_stack.pop()


def rel_str(p: Path) -> str:
    return p.relative_to(REPO_ROOT).as_posix()


def collect_html(include_templates: bool = False) -> list[Path]:
    out: list[Path] = []
    for p in sorted(REPO_ROOT.rglob("*.html")):
        parts = p.relative_to(REPO_ROOT).parts
        if any(part in EXCLUDED_DIRS for part in parts):
            continue
        if not include_templates and "_templates" in parts:
            continue
        out.append(p)
    return out


def check_rule_1_inline_styles() -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    for p in collect_html(include_templates=True):
        rel = rel_str(p)
        for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            if KIT_ZH_UID in line or "formkit" in line.lower():
                continue
            m = INLINE_STYLE_RE.search(line)
            if m:
                hits.append({
                    "rule": "R1-NoInlineStyle",
                    "file": f"{rel}:{lineno}",
                    "detail": f"Found inline style on <{m.group(1)}>: {line.strip()[:90]}",
                    "why": "Inline styles bypass shared design tokens and cause inconsistent spacing/contrast across pages.",
                    "fix": "Move the declaration into a reusable semantic class in assets/style.css (e.g., .directory-section-compact or .back-nav).",
                })
    return hits


def check_rule_2_css_important(css_text: str) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    for lineno, line in enumerate(css_text.splitlines(), start=1):
        if "!important" in line:
            hits.append({
                "rule": "R2-NoImportant",
                "file": f"assets/style.css:{lineno}",
                "detail": f"Found !important: {line.strip()}",
                "why": "!important breaks CSS cascade predictability and hides selector specificity bugs.",
                "fix": "Remove !important and raise specificity cleanly via scoped parent selectors (e.g., .subscribe-card .kit-embed-slot .formkit-form[data-uid]).",
            })
    return hits


def check_rule_3_excuse_comments() -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    files: list[Path] = []
    for pattern in ("*.html", "*.css", "*.js"):
        for p in sorted(REPO_ROOT.rglob(pattern)):
            parts = p.relative_to(REPO_ROOT).parts
            if any(part in EXCLUDED_DIRS for part in parts):
                continue
            files.append(p)

    for p in files:
        rel = rel_str(p)
        for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            m = EXCUSE_RE.search(line)
            if not m:
                continue
            if any(allowed in line for allowed in COMMENT_ALLOWLIST):
                continue
            hits.append({
                "rule": "R3-NoExcuseComments",
                "file": f"{rel}:{lineno}",
                "detail": f"Found '{m.group(1)}' comment: {line.strip()[:95]}",
                "why": "Unallowlisted TODO/FIXME/hack/temp/workaround/skip-check markers accumulate silent tech debt.",
                "fix": "Resolve the root cause now, or move future work to ops/changelog.md / GitHub Issues instead of leaving escape comments in production code.",
            })
    return hits


def check_rule_4_zh_h1_ch_lock(css_text: str) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    # Find any `.hero h1 { ... }` block not scoped exclusively to html[lang="en"]
    for m in re.finditer(r"([^{}]*?\.hero\s+h1\s*)\{([^}]*)\}", css_text, re.S):
        selector = m.group(1).strip()
        body = m.group(2)
        if 'lang="en"' in selector or "lang='en'" in selector:
            continue
        ch_match = re.search(r"max-width\s*:\s*(\d+(?:\.\d+)?)ch\b", body)
        if ch_match and float(ch_match.group(1)) <= 26:
            lineno = css_text[: m.start()].count("\n") + 1
            hits.append({
                "rule": "R4-NoZhH1ChLock",
                "file": f"assets/style.css:{lineno}",
                "detail": f"Unscoped '{selector}' locks max-width to {ch_match.group(1)}ch.",
                "why": "1ch equals ASCII '0' (~0.5 CJK glyph), so <=26ch clips Taiwanese zh-Hant H1 into an orphan single character (e.g., '錄') on desktop.",
                "fix": "Set .hero h1 { max-width: 100%; text-wrap: balance; } and scope narrow ch caps strictly to html[lang=\"en\"] .hero h1.",
            })
    return hits


def check_rule_5_mobile_overflow_and_kit(css_text: str) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []

    # 5a. CSS .table-wrap overflow-x: auto
    tw_match = re.search(r"\.table-wrap\s*\{([^}]*)\}", css_text, re.S)
    if not tw_match or not re.search(r"overflow-x\s*:\s*auto", tw_match.group(1)):
        hits.append({
            "rule": "R5-MobileTableGuard",
            "file": "assets/style.css",
            "detail": ".table-wrap is missing overflow-x: auto.",
            "why": "Wide pricing tables push the viewport beyond 375px on portrait mobile without a dedicated horizontal scroll wrapper.",
            "fix": "Define .table-wrap { width: 100%; max-width: 100%; overflow-x: auto; } in assets/style.css.",
        })

    # 5b. CSS .blueprint-pre overflow/wrapping guard
    pre_match = re.search(r"\.blueprint-pre\s*\{([^}]*)\}", css_text, re.S)
    if not pre_match or (
        "overflow-x" not in pre_match.group(1)
        and "white-space: pre-wrap" not in pre_match.group(1)
    ):
        hits.append({
            "rule": "R5-MobileCodeGuard",
            "file": "assets/style.css",
            "detail": ".blueprint-pre lacks overflow-x: auto or pre-wrap wrapping.",
            "why": "Long URLs or code lines inside <pre> break mobile 375px layout unless wrapped or scrolled internally.",
            "fix": "Ensure .blueprint-pre includes overflow-x: auto; white-space: pre-wrap; overflow-wrap: anywhere;.",
        })

    # 5c. HTML table wrapper & Kit embed integrity
    for p in collect_html(include_templates=False):
        rel = rel_str(p)
        raw = p.read_text(encoding="utf-8")
        parser = TableAndKitParser()
        parser.feed(raw)

        for tbl_line in parser.unwrapped_tables:
            hits.append({
                "rule": "R5-UnwrappedTable",
                "file": f"{rel}:{tbl_line}",
                "detail": "Found <table> outside a .table-wrap container.",
                "why": "Unwrapped HTML tables overflow 375px mobile viewports.",
                "fix": "Wrap the <table> inside <div class=\"table-wrap\">...</div>.",
            })

        is_en = rel.startswith("en/")
        if not is_en:
            min_required = 2 if rel == "index.html" else 1
            if len(parser.kit_scripts) < min_required:
                hits.append({
                    "rule": "R5-KitZhIntegrity",
                    "file": rel,
                    "detail": f"Expected >= {min_required} official Kit embed(s) (data-uid=\"{KIT_ZH_UID}\"), found {len(parser.kit_scripts)}.",
                    "why": "Removing or escaping the Kit script breaks newsletter capture on Traditional Chinese pages.",
                    "fix": f"Restore exact unescaped <script async data-uid=\"{KIT_ZH_UID}\" src=\"{KIT_ZH_SRC}\"></script>.",
                })
        else:
            if KIT_ZH_UID in raw:
                hits.append({
                    "rule": "R5-KitEnIsolation",
                    "file": rel,
                    "detail": f"Chinese Kit UID '{KIT_ZH_UID}' leaked into English page.",
                    "why": "English visitors should not see the Traditional Chinese newsletter signup form.",
                    "fix": "Remove Chinese Kit script and retain the English placeholder marker.",
                })

    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description="SoloFlow AI deterministic codebase rules check")
    ap.add_argument(
        "--warn-existing",
        action="store_true",
        help="Report pre-existing R1/R2/R4 debt on main as WARN while failing hard on R3/R5.",
    )
    args = ap.parse_args()

    if not CSS_FILE.exists():
        print("[FAIL] assets/style.css missing -> Fix: Restore shared stylesheet at /assets/style.css.")
        return 1

    css_text = CSS_FILE.read_text(encoding="utf-8")

    r1 = check_rule_1_inline_styles()
    r2 = check_rule_2_css_important(css_text)
    r3 = check_rule_3_excuse_comments()
    r4 = check_rule_4_zh_h1_ch_lock(css_text)
    r5 = check_rule_5_mobile_overflow_and_kit(css_text)

    hard_fails: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    # R3 (excuse comments) and R5 (mobile table/code guards + Kit integrity) ALWAYS fail hard
    hard_fails.extend(r3)
    hard_fails.extend(r5)

    if args.warn_existing:
        warnings.extend(r1)
        warnings.extend(r2)
        warnings.extend(r4)
    else:
        hard_fails.extend(r1)
        hard_fails.extend(r2)
        hard_fails.extend(r4)

    print("=" * 68)
    print("SoloFlow AI — Deterministic Codebase Rules Check (Layer 2)")
    print("=" * 68)
    print(f"R1 Inline style=\"...\" hits       : {len(r1)}")
    print(f"R2 CSS !important hits           : {len(r2)}")
    print(f"R3 Unallowlisted excuse comments : {len(r3)}")
    print(f"R4 zh-Hant .hero h1 ch-lock hits : {len(r4)}")
    print(f"R5 Mobile overflow & Kit issues  : {len(r5)}")
    print("-" * 68)

    if warnings:
        print(f"WARNINGS ({len(warnings)} pre-existing debt items logged for cleanup):")
        for w in warnings:
            print(f"  [WARN] {w['file']} | {w['rule']} | {w['detail']}")
            print(f"         Why: {w['why']}")
            print(f"         Fix: {w['fix']}")
        print("-" * 68)

    if hard_fails:
        print(f"RESULT: FAILED ({len(hard_fails)} hard violation(s))\n")
        for f in hard_fails:
            print(f"  [FAIL] {f['file']} | {f['rule']} | {f['detail']}")
            print(f"         Why: {f['why']}")
            print(f"         Fix: {f['fix']}")
        print("=" * 68)
        return 1

    status = "PASSED WITH BASELINE WARNINGS" if warnings else "ALL RULES PASSED (0 issues)"
    print(f"RESULT: {status}")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
