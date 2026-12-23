# SoloFlow AI — 倒立信任金字塔運作規範（AGENTS.md）

## 1. 定位與硬性邊界
- **網站**：SoloFlow AI（一人事業 AI 工作流實戰目錄，`https://soloflow-ai.pages.dev`），純靜態雙語（`/` 繁體中文、`en/` 英文），Cloudflare Pages 輸出 `/`。
- **隱私與安全**：本地 `git config --local user.email` 一律設為 `372554253+garylzch-a11y@users.noreply.github.com`；公開倉儲嚴禁寫入 API Key、密碼、真實信箱、訂戶名單或私密營運資料。
- **領域禁區**：統一遵守 `ops/banned_topics.txt`（禁美甲、設備租賃、融資借貸等）並排除純工程師底層教學與空泛 50 提示詞清單；不得觸碰本倉儲以外的專案。
- **保護核心資產**：不得破壞 `index.html`、`en/`、`assets/style.css`、`sitemap.xml` 及繁中頁 Kit 嵌入碼（`data-uid="86ac30884e"`）；價格與額度須查證官方頁並標記 `last_verified: YYYY-MM-DD`，查不到一律標「待確認／請以官方最新頁為準」。

## 2. 必過驗證（第 2 層確定性規則＋第 3 層真瀏覽器）
每次新增頁面或修改樣式，送審前皆須跑過：
1. `python3 scripts/verify_site.py`（隱私、禁詞、Kit、雙語配對、SEO、6 區塊、JSON-LD、站內連結）
2. `python3 scripts/check_codebase_rules.py`（禁 HTML 行內 `style`、禁 CSS `!important`、禁未白名單逃生註解、禁繁中 `.hero h1` 窄 `ch` 鎖寬、確保表格／程式碼 375px 防溢出與 Kit 完整）
3. `python3 scripts/verify_browser.py`（依 `ops/feature_map.md` 以真實 Chromium 執行 `getComputedStyle` 計算 WCAG 對比度：內文 `>= 4.5:1`、大標 `>= 3.0:1`，確認 `1280x800` 與 `375x812` 無橫向溢出 `scrollWidth <= clientWidth`，並輸出全頁截圖至 `/tmp/` 或 CI artifact，絕不將截圖提交進網站根目錄）

## 3. 協作與上線運作模式（第 4 層最小閘門）
1. **發現問題或變更提案**：開獨立分支，整理**白話編號提報單**並附上真瀏覽器實測數據／截圖證據與 PR 連結（等 `ci_verify.yml` 綠燈，**暫不合併 `main`**）。
2. **等待拍板**：未獲老闆明確回覆「**同意**」，嚴禁合併 `main`、對外發送電子報或啟用收款／聯盟連結。
3. **獲「同意」後閉環執行**：由 Agent 自行完成修改、重跑第 2／3 層驗證、等 CI 綠燈、合併 `main`、刪除暫存分支、更新 `ops/changelog.md`，並以真瀏覽器／`scripts/check_live_site.py` 確認正式站 `https://soloflow-ai.pages.dev` 生效。

## 4. 維護、外圈排程與參考索引
- 讀者核心路徑：`ops/feature_map.md`｜領域禁區：`ops/banned_topics.txt`｜變更紀錄：`ops/changelog.md`｜選題池：`ops/backlog.md`｜變現門檻（預設關閉）：`ops/monetization.json`
- **外圈唯讀排程（只開 Issue，絕不直改 `main` 或發信）**：
  - `auto-patrol`（每日 08:30 `daily_maintain.yml`）：異常時重現定位、開修復分支並附截圖與白話編號提報單等「同意」。
  - `pain-points`（每週一 09:00 `weekly_collect.yml`）：按需挑題對照 `ops/backlog.md` 交白話編號選題提報單，獲「同意」再產出雙語草稿 PR。
  - `metrics`（每週一 09:30 `weekly_metrics.yml`，未設 Secrets 時待命）：有數據時彙整摘要與 1 項小改動建議，交白話提報單等「同意」再動手。
