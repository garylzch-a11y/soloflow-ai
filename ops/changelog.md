# SoloFlow AI — 變更紀錄（Changelog）

## 2026-12-23 — 改建為倒立信任金字塔（4 層內圈優先版，PR 待審）
- **分支**：`chore/trust-pyramid-inner-loop`（從最新 `main` 開出，完全未更動 `index.html`、`en/`、`assets/style.css` 與 Kit 嵌入碼）
- **清理中斷的 v3 半成品**：移除未完成的 `ops/slop_words.txt`、`ops/sources.json`、`ops/backlog.md`、`ops/experiments.md`、`ops/monetization.json`、`ops/playbooks/`（4 份空殼 SOP），並刪除未推送的本地分支 `chore/rebuild-trust-pyramid-v3`。
- **第 2 層確定性檢查**：
  - 更新 `scripts/verify_site.py` 統一讀取 `ops/banned_topics.txt`（單一禁詞來源）。
  - 新增 `scripts/check_codebase_rules.py`（5 條確定性壞寫法檢查＋根因修正指引）。
- **第 3 層真瀏覽器驗證與極簡巡檢**：
  - 新增 `ops/feature_map.md`、`scripts/verify_browser.py`（Playwright 真瀏覽器 `getComputedStyle` WCAG 對比度＋`1280x800`/`375x812` 全頁截圖）與 `scripts/check_live_site.py`。
  - 以最小權限 `.github/workflows/ci_verify.yml`（含截圖 artifact 上傳）取代舊版 `verify.yml`，新增極簡 `.github/workflows/daily_maintain.yml`（台北時間 08:30 巡檢，異常才開 `auto-patrol` Issue）。
- **第 4 層極簡憲法**：精簡重寫 `AGENTS.md`，並於 `robots.txt` 排除 `/AGENTS.md`、`/scripts/`、`/ops/`、`/.github/`。
- **既有 PR 狀態**：
  - PR #1（`chore/add-agents-rules`）：已合併至 `main`（`8717f01`）。
  - PR #2（`fix/hero-wrap-and-card-align`）：仍開啟（已被 PR #3 涵蓋取代）。
  - PR #3（`fix/ui-contrast-and-layout`）：仍開啟待合併（深藍訂閱卡對比＋白底 Kit 盒＋4 欄對齊＋孤字斷行修正）。

## 2026-12-23 — 初版上線與 PR #1 合併
- Commit `542ebff`：建置 SoloFlow AI 純靜態雙語網站（20 頁正式 HTML、5 條種子工作流、Kit 嵌入、SEO/AEO、`verify_site.py`）。
- PR #1（commit `8717f01`）：導入初版 `AGENTS.md`、補入禁詞與 `robots.txt` 規則。
