#!/usr/bin/env python3
"""
SoloFlow AI — Zero-Dependency Static Site Verification Script
Uses Python 3 standard library only.
Exits with code 0 when all checks pass, or code 1 with actionable diagnostics.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_SECTIONS = {
    "pain-time",
    "tools-cost",
    "steps",
    "pitfalls",
    "blueprint",
    "sources",
}

BANNED_TOPICS_FILE = REPO_ROOT / "ops" / "banned_topics.txt"


def load_banned_topics() -> list[str]:
    if not BANNED_TOPICS_FILE.exists():
        return []
    terms: list[str] = []
    for raw_line in BANNED_TOPICS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        terms.append(line)
    return terms


SECRET_PATTERNS = [
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("GitHub PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----")),
]

LOCAL_PATH_PATTERNS = [
    ("Unix home path", re.compile(r"(?<!\w)/home/[A-Za-z0-9._-]+")),
    ("macOS Users path", re.compile(r"(?<!\w)/Users/[A-Za-z0-9._-]+")),
    ("Windows drive path", re.compile(r"(?<![A-Za-z])[A-Z]:\\[A-Za-z0-9._\\-]+")),
    ("file:// URI", re.compile(r"file:///")),
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ALLOWED_DEMO_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "yourdomain.com",
    "yourbrand.com",
    "users.noreply.github.com",
}

PHONE_TW_RE = re.compile(r"(?<!\d)09\d{2}[-\s]?\d{3}[-\s]?\d{3}(?!\d)")

KIT_ZH_UID = "86ac30884e"
KIT_ZH_SRC = "https://soloflowai.kit.com/86ac30884e/index.js"
KIT_EN_TODO = "TODO: Replace with SoloFlow-en-Inline"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

EXCLUDED_DIRS = {"drafts", "_templates", ".git", ".github", "scripts", "ops", "__pycache__"}
EXCLUDED_FILES = {"README.md", "AGENTS.md"}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.has_title = False
        self.title_text = ""
        self._in_title = False
        self.metas: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self.anchors: list[dict[str, str]] = []
        self.scripts: list[dict[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.data_sections: list[str] = []
        self.json_ld_blocks: list[str] = []
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()

        if "data-section" in attr_map:
            self.data_sections.append(attr_map["data-section"])

        if t == "title":
            self._in_title = True
        elif t == "meta":
            self.metas.append(attr_map)
        elif t == "link":
            self.links.append(attr_map)
        elif t == "a":
            self.anchors.append(attr_map)
        elif t == "img":
            self.images.append(attr_map)
        elif t == "script":
            self.scripts.append(attr_map)
            if attr_map.get("type", "").lower() == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
            if self.title_text.strip():
                self.has_title = True
        elif t == "script" and self._in_json_ld:
            self._in_json_ld = False
            self.json_ld_blocks.append("".join(self._json_ld_buf).strip())
            self._json_ld_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text += data
        if self._in_json_ld:
            self._json_ld_buf.append(data)


def rel_str(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def collect_published_html() -> list[Path]:
    pages: list[Path] = []
    for p in sorted(REPO_ROOT.rglob("*.html")):
        rel_parts = p.relative_to(REPO_ROOT).parts
        if any(part in EXCLUDED_DIRS for part in rel_parts):
            continue
        if p.name in EXCLUDED_FILES:
            continue
        pages.append(p)
    return pages


def expected_url_path(html_file: Path) -> str:
    rel = html_file.relative_to(REPO_ROOT).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def resolve_local_ref(source_file: Path, ref: str) -> Path | None:
    ref = ref.strip()
    if not ref or ref.startswith(("#", "http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
        return None
    parsed = urlparse(ref)
    clean_path = parsed.path
    if not clean_path:
        return None

    if clean_path.startswith("/"):
        target = REPO_ROOT / clean_path.lstrip("/")
    else:
        target = (source_file.parent / clean_path).resolve()

    if clean_path.endswith("/") or target.is_dir():
        return target / "index.html"
    return target


def check_security_and_privacy(file_path: Path, text: str, errors: list[str]) -> None:
    rel = rel_str(file_path)

    for label, pattern in SECRET_PATTERNS:
        m = pattern.search(text)
        if m:
            errors.append(
                f"[FAIL] {rel} | Security ({label}) | Matched '{m.group(0)[:12]}...' "
                f"-> Fix: Remove secret/token from repository immediately."
            )

    for label, pattern in LOCAL_PATH_PATTERNS:
        m = pattern.search(text)
        if m:
            errors.append(
                f"[FAIL] {rel} | Privacy ({label}) | Found local path '{m.group(0)}' "
                f"-> Fix: Replace local filesystem path with relative or site-root URL."
            )

    for email in EMAIL_RE.findall(text):
        domain = email.split("@", 1)[1].lower()
        if domain not in ALLOWED_DEMO_EMAIL_DOMAINS:
            errors.append(
                f"[FAIL] {rel} | Privacy (Email) | Found non-placeholder email '{email}' "
                f"-> Fix: Remove personal email or replace with an @example.com placeholder."
            )

    m_phone = PHONE_TW_RE.search(text)
    if m_phone:
        errors.append(
            f"[FAIL] {rel} | Privacy (Phone) | Found phone-like number '{m_phone.group(0)}' "
            f"-> Fix: Remove personal phone numbers from public site files."
        )


def check_templates(errors: list[str]) -> int:
    checked = 0
    for name, is_zh in [("workflow-zh.html", True), ("workflow-en.html", False)]:
        tpl = REPO_ROOT / "_templates" / name
        if not tpl.exists():
            errors.append(
                f"[FAIL] _templates/{name} | Template Missing | File does not exist "
                f"-> Fix: Create _templates/{name} with all 6 data-section blocks."
            )
            continue
        checked += 1
        raw = tpl.read_text(encoding="utf-8")
        parser = PageParser()
        parser.feed(raw)
        missing = REQUIRED_SECTIONS - set(parser.data_sections)
        if missing:
            errors.append(
                f"[FAIL] _templates/{name} | Template Sections | Missing data-section: {sorted(missing)} "
                f"-> Fix: Add all 6 required data-section attributes to the template."
            )
        if is_zh:
            if KIT_ZH_UID not in raw or KIT_ZH_SRC not in raw:
                errors.append(
                    f"[FAIL] _templates/{name} | Template Kit Embed | Missing zh-Hant Kit script "
                    f"-> Fix: Include Kit script with data-uid=\"{KIT_ZH_UID}\" and src=\"{KIT_ZH_SRC}\"."
                )
        else:
            if KIT_EN_TODO not in raw and "kit.com" not in raw:
                errors.append(
                    f"[FAIL] _templates/{name} | Template Kit EN Marker | Missing '{KIT_EN_TODO}' "
                    f"-> Fix: Add the EN Kit TODO placeholder comment."
                )
    return checked


def main() -> int:
    errors: list[str] = []
    published_pages = collect_published_html()

    if not published_pages:
        print("[FAIL] Repository | No published HTML pages found -> Fix: Generate site HTML files at root.")
        return 1

    banned_topics = load_banned_topics()
    if not banned_topics:
        errors.append(
            "[FAIL] ops/banned_topics.txt | Governance Missing | Missing or empty banned_topics.txt "
            "-> Fix: Restore ops/banned_topics.txt with one banned topic per line."
        )

    # 1. Check security & privacy across published static & public governance files
    extra_static = [
        REPO_ROOT / "assets" / "style.css",
        REPO_ROOT / "assets" / "app.js",
        REPO_ROOT / "robots.txt",
        REPO_ROOT / "sitemap.xml",
        REPO_ROOT / "README.md",
        REPO_ROOT / "AGENTS.md",
    ]
    ops_dir = REPO_ROOT / "ops"
    if ops_dir.is_dir():
        extra_static.extend(sorted(p for p in ops_dir.rglob("*") if p.is_file()))
    for p in extra_static:
        if p.exists():
            check_security_and_privacy(p, p.read_text(encoding="utf-8"), errors)

    # 2. Check _templates/
    templates_checked = check_templates(errors)

    # 3. Parse sitemap.xml
    sitemap_path = REPO_ROOT / "sitemap.xml"
    sitemap_paths: set[str] = set()
    if not sitemap_path.exists():
        errors.append(
            "[FAIL] sitemap.xml | SEO Missing | File does not exist "
            "-> Fix: Generate /sitemap.xml with all zh-Hant and en URLs."
        )
    else:
        try:
            sm_root = ET.fromstring(sitemap_path.read_text(encoding="utf-8"))
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in sm_root.findall("sm:url/sm:loc", ns):
                if loc.text:
                    sitemap_paths.add(urlparse(loc.text.strip()).path)
        except ET.ParseError as exc:
            errors.append(
                f"[FAIL] sitemap.xml | XML Syntax | Invalid XML: {exc} "
                f"-> Fix: Correct XML syntax in sitemap.xml."
            )

    # Track bilingual pairs
    zh_workflows: set[str] = set()
    en_workflows: set[str] = set()
    zh_categories: set[str] = set()
    en_categories: set[str] = set()

    # 4. Inspect every published HTML page
    json_ld_total = 0
    internal_links_checked = 0

    for page in published_pages:
        rel = rel_str(page)
        raw = page.read_text(encoding="utf-8")
        raw_lower = raw.lower()
        is_en = rel.startswith("en/")
        is_workflow = rel.startswith("workflows/") or rel.startswith("en/workflows/")

        if rel.startswith("workflows/") and page.name == "index.html":
            zh_workflows.add(page.parent.name)
        elif rel.startswith("en/workflows/") and page.name == "index.html":
            en_workflows.add(page.parent.name)
        elif rel.startswith("category/") and page.name == "index.html":
            zh_categories.add(page.parent.name)
        elif rel.startswith("en/category/") and page.name == "index.html":
            en_categories.add(page.parent.name)

        # Security & privacy
        check_security_and_privacy(page, raw, errors)

        # Topic boundary (loaded from ops/banned_topics.txt)
        for term in banned_topics:
            if term.lower() in raw_lower:
                errors.append(
                    f"[FAIL] {rel} | Topic Boundary | Found banned term '{term}' "
                    f"-> Fix: Remove off-scope topic content from published HTML."
                )

        # Parse HTML
        parser = PageParser()
        parser.feed(raw)

        # Basic SEO tags
        if not parser.has_title:
            errors.append(f"[FAIL] {rel} | SEO | Missing <title> -> Fix: Add a unique descriptive <title>.")

        has_desc = any(
            m.get("name", "").lower() == "description" and m.get("content", "").strip()
            for m in parser.metas
        )
        if not has_desc:
            errors.append(
                f"[FAIL] {rel} | SEO | Missing <meta name=\"description\"> "
                f"-> Fix: Add a non-empty meta description."
            )

        canonical_links = [l for l in parser.links if l.get("rel", "").lower() == "canonical" and l.get("href")]
        if len(canonical_links) != 1:
            errors.append(
                f"[FAIL] {rel} | SEO Canonical | Expected 1 canonical link, found {len(canonical_links)} "
                f"-> Fix: Add exactly one <link rel=\"canonical\" href=\"...\">."
            )

        hreflangs = {
            l.get("hreflang", ""): l.get("href", "")
            for l in parser.links
            if l.get("rel", "").lower() == "alternate" and l.get("hreflang")
        }
        for required_hl in ("zh-Hant", "en", "x-default"):
            if not hreflangs.get(required_hl):
                errors.append(
                    f"[FAIL] {rel} | SEO hreflang | Missing <link rel=\"alternate\" hreflang=\"{required_hl}\"> "
                    f"-> Fix: Add bidirectional zh-Hant, en, and x-default hreflang links."
                )

        # Sitemap inclusion
        url_path = expected_url_path(page)
        if sitemap_paths and url_path not in sitemap_paths:
            errors.append(
                f"[FAIL] {rel} | Sitemap Coverage | Path '{url_path}' not found in sitemap.xml "
                f"-> Fix: Add {url_path} with xhtml:link hreflang alternates to sitemap.xml."
            )

        # Kit embed integrity
        kit_zh_matches = [
            s for s in parser.scripts
            if s.get("data-uid") == KIT_ZH_UID and s.get("src") == KIT_ZH_SRC
        ]
        if not is_en:
            if not kit_zh_matches:
                errors.append(
                    f"[FAIL] {rel} | Kit ZH Embed | Missing unescaped Kit script "
                    f"(data-uid=\"{KIT_ZH_UID}\" src=\"{KIT_ZH_SRC}\") "
                    f"-> Fix: Embed the official zh-Hant Kit <script> tag."
                )
            elif rel == "index.html" and len(kit_zh_matches) < 2:
                errors.append(
                    f"[FAIL] {rel} | Kit ZH Homepage Placement | Expected Kit script both below hero and before footer (>=2), found {len(kit_zh_matches)} "
                    f"-> Fix: Include Kit subscription cards below hero and before footer on /index.html."
                )
        else:
            if KIT_ZH_UID in raw:
                errors.append(
                    f"[FAIL] {rel} | Kit EN Isolation | Chinese Kit UID '{KIT_ZH_UID}' leaked into English page "
                    f"-> Fix: Remove zh-Hant Kit embed from English pages and keep '{KIT_EN_TODO}' placeholder."
                )
            has_en_kit_script = any("kit.com/" in s.get("src", "") for s in parser.scripts)
            if KIT_EN_TODO not in raw and not has_en_kit_script:
                errors.append(
                    f"[FAIL] {rel} | Kit EN Placeholder | Missing '{KIT_EN_TODO}' comment or active EN kit.com embed "
                    f"-> Fix: Add <!-- {KIT_EN_TODO} Kit JS embed code --> to the EN subscribe block."
                )

        # JSON-LD validation
        ld_types: set[str] = set()
        for idx, block in enumerate(parser.json_ld_blocks, start=1):
            json_ld_total += 1
            try:
                parsed_ld = json.loads(block)
                if isinstance(parsed_ld, dict) and "@type" in parsed_ld:
                    t = parsed_ld["@type"]
                    if isinstance(t, str):
                        ld_types.add(t)
                    elif isinstance(t, list):
                        ld_types.update(str(x) for x in t)
            except json.JSONDecodeError as exc:
                errors.append(
                    f"[FAIL] {rel} | JSON-LD #{idx} | Invalid JSON: {exc} "
                    f"-> Fix: Repair JSON syntax inside <script type=\"application/ld+json\">."
                )

        # Workflow detail page 6-section + metadata + schema checks
        if is_workflow:
            missing_sec = REQUIRED_SECTIONS - set(parser.data_sections)
            if missing_sec:
                errors.append(
                    f"[FAIL] {rel} | Workflow 6 Sections | Missing data-section: {sorted(missing_sec)} "
                    f"-> Fix: Ensure all 6 required sections exist with data-section attributes."
                )

            lv_metas = [
                m.get("content", "").strip()
                for m in parser.metas
                if m.get("name", "").lower() == "last-verified"
            ]
            if not lv_metas or not DATE_RE.match(lv_metas[0]):
                errors.append(
                    f"[FAIL] {rel} | Verification Date | Missing or invalid <meta name=\"last-verified\" content=\"YYYY-MM-DD\"> "
                    f"-> Fix: Add valid ISO date YYYY-MM-DD in meta last-verified."
                )
            elif lv_metas[0] not in raw.split("</head>", 1)[-1]:
                errors.append(
                    f"[FAIL] {rel} | Verification Date | Date '{lv_metas[0]}' not shown visibly in page body "
                    f"-> Fix: Display the verification date in the page metadata/cost section."
                )

            for req_schema in ("HowTo", "FAQPage"):
                if req_schema not in ld_types:
                    errors.append(
                        f"[FAIL] {rel} | Workflow JSON-LD | Missing '{req_schema}' schema "
                        f"-> Fix: Embed valid {req_schema} JSON-LD matching visible page content."
                    )

        # Internal link & static asset checks
        refs_to_check: list[tuple[str, str]] = []
        for a in parser.anchors:
            if "href" in a:
                refs_to_check.append(("a[href]", a["href"]))
        for l in parser.links:
            if l.get("rel", "").lower() in {"stylesheet", "icon", "preload"} and l.get("href"):
                refs_to_check.append(("link[href]", l["href"]))
        for s in parser.scripts:
            if s.get("src"):
                refs_to_check.append(("script[src]", s["src"]))
        for img in parser.images:
            if img.get("src"):
                refs_to_check.append(("img[src]", img["src"]))

        for attr_kind, ref in refs_to_check:
            target = resolve_local_ref(page, ref)
            if target is None:
                continue
            internal_links_checked += 1
            if not target.exists():
                errors.append(
                    f"[FAIL] {rel} | Broken Link ({attr_kind}) | Target '{ref}' does not exist on disk "
                    f"-> Fix: Create '{target.relative_to(REPO_ROOT).as_posix() if target.is_relative_to(REPO_ROOT) else target}' or fix the href/src path."
                )

    # 5. Bilingual pairing checks
    for slug in sorted(zh_workflows - en_workflows):
        errors.append(
            f"[FAIL] workflows/{slug}/index.html | Bilingual Pairing | Missing English counterpart en/workflows/{slug}/index.html "
            f"-> Fix: Create en/workflows/{slug}/index.html from _templates/workflow-en.html."
        )
    for slug in sorted(en_workflows - zh_workflows):
        errors.append(
            f"[FAIL] en/workflows/{slug}/index.html | Bilingual Pairing | Missing zh-Hant counterpart workflows/{slug}/index.html "
            f"-> Fix: Create workflows/{slug}/index.html from _templates/workflow-zh.html."
        )
    for cat in sorted(zh_categories - en_categories):
        errors.append(
            f"[FAIL] category/{cat}/index.html | Bilingual Pairing | Missing English category en/category/{cat}/index.html "
            f"-> Fix: Create en/category/{cat}/index.html."
        )
    for cat in sorted(en_categories - zh_categories):
        errors.append(
            f"[FAIL] en/category/{cat}/index.html | Bilingual Pairing | Missing zh-Hant category category/{cat}/index.html "
            f"-> Fix: Create category/{cat}/index.html."
        )

    # Report
    print("=" * 64)
    print("SoloFlow AI Static Site Verification Report")
    print("=" * 64)
    print(f"Published HTML pages checked : {len(published_pages)}")
    print(f"Bilingual workflow pairs     : {len(zh_workflows)} zh-Hant / {len(en_workflows)} en")
    print(f"Bilingual category pairs     : {len(zh_categories)} zh-Hant / {len(en_categories)} en")
    print(f"Templates verified           : {templates_checked}")
    print(f"JSON-LD blocks parsed        : {json_ld_total}")
    print(f"Sitemap URLs indexed         : {len(sitemap_paths)}")
    print(f"Internal links/assets tested : {internal_links_checked}")
    print("-" * 64)

    if errors:
        print(f"RESULT: FAILED ({len(errors)} issue(s) found)\n")
        for err in errors:
            print(err)
        return 1

    print("RESULT: ALL CHECKS PASSED (0 issues)")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
