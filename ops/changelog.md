# SoloFlow AI — 變更紀錄（Changelog）

## 2026-12-23 — 接齊外圈唯讀觀測管線（觀察與提報模式，PR 待審）
- **分支**：`feat/wire-outer-loop-pipes`（從 `main @ c9ebee2` 開出，完全維持 `ci_verify.yml` 全嚴格門檻與繁中 Kit `data-uid="86ac30884e"` 不變）
- **每週公開痛點採集（只開 `pain-points` Issue）**：新增 `ops/sources.json`（5 個實測 HTTP 200 公開來源）、純標準庫 `scripts/collect_pain_points.py` 與 `.github/workflows/weekly_collect.yml`（每週一台北時間 09:00）。
- **每週數據拉取待命管線（只開 `metrics` Issue）**：新增純標準庫 `scripts/pull_metrics.py`（未設 Secrets 時優雅待命 exit 0）與 `.github/workflows/weekly_metrics.yml`（每週一台北時間 09:30）。
- **輕量營運與變現追蹤檔**：新增 `ops/backlog.md`、`ops/monetization.json`（預設全 inactive），並於 `AGENTS.md` 補 3 行外圈 Issue 指標。

## 2026-12-23 — 雜草清理＋切換全嚴格硬門檻（PR #5）
- **分支**：`chore/cleanup-tokens-and-strict-ci`
- **第 1 層 Codebase 清理**：
  - 於 `assets/style.css` 補齊深底文字 Design Tokens（`--on-dark-heading`、`--on-dark-body`、`--on-dark-muted`）與間距 Token（`--space-back-nav`）。
  - 將全站 10 處 HTML 行內 `style="..."` 抽離為語意 class（`.directory-section-compact`、`.back-nav`）。
  - 拔除 `assets/style.css` 全部 `!important`，改以高權重作用域選擇器（`body main .subscribe-card .kit-embed-slot .formkit-form[data-uid]`）約束 Kit 注入表單。
  - 完整保留全站繁中頁官方 Kit 嵌入碼（`data-uid="86ac30884e"`）與繁中 `.hero h1` 無窄 `ch` 鎖寬設計。
- **第 2／3 層正式切換全嚴格門檻**：移除 `.github/workflows/ci_verify.yml` 的 `--warn-existing` 與 `--warn-contrast`，`verify_site.py`、`check_codebase_rules.py` 與 Playwright `verify_browser.py` 全數以硬門檻把關。

## 2026-12-23 — 合併 PR #4（倒立信任金字塔內圈版）與 PR #3（對比與排版修復）
- 合併 PR #4（`fa31961`）：導入 `check_codebase_rules.py`、`verify_browser.py`、`check_live_site.py`、`ops/feature_map.md`、`ci_verify.yml`、`daily_maintain.yml` 與精簡版 `AGENTS.md`，並刪除舊分支。
- 合併 PR #3（`02ad74a`）：修復深藍訂閱卡純白標題／淺灰白內文、白底圓角 Kit 內層卡、4 欄分類網格對齊、英文頁首切齊與孤字斷行；同步關閉已被取代的 PR #2 並刪除兩條舊分支。

## 2026-12-23 — 初版上線與 PR #1 合併
- Commit `542ebff`：建置 SoloFlow AI 純靜態雙語網站（20 頁正式 HTML、5 條種子工作流、Kit 嵌入、SEO/AEO、`verify_site.py`）。
- PR #1（commit `8717f01`）：導入初版 `AGENTS.md`、補入禁詞與 `robots.txt` 規則。
