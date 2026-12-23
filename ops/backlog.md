# SoloFlow AI — 輕量待辦與選題池（Backlog）

## 一、候選工作流選題池（`collect_pain_points.py` 去重基準）
- `invoice-receipt-auto-filing`｜一人公司發票與收據拍照自動歸檔對帳表（Gmail／Google Drive／Google Sheets）
- `client-onboarding-checklist-kit`｜接案新客戶簽約後自動發問卷、建資料夾與啟動清單（Tally／Make／Notion）
- `podcast-youtube-show-notes-pipeline`｜訪談音檔或影片自動產出章節時間軸、Show Notes 與金句圖卡
- `lead-magnet-delivery-segmentation`｜免費範本下載自動交付與電子報受眾分眾貼標（Kit／Canva）
- `weekly-kpi-digest-solo-store`｜微電商每週訂單、退換貨與廣告花費自動彙整一頁週報

## 二、回家後補第 2 步（一次性人工綁定清單）
- [ ] **建立英文版 Kit Inline 表單（`SoloFlow-en-Inline`）**：建立後將官方 `<script async data-uid="...">` 貼給 Agent，一次替換全站 `TODO: Replace with SoloFlow-en-Inline`（繁中頁 `data-uid="86ac30884e"` 維持不動）。
- [ ] **開啟 Cloudflare Web Analytics 並綁定唯讀 Secrets**：至 GitHub 倉儲 `Settings → Secrets and variables → Actions` 新增：
  - `CF_API_TOKEN`（僅開 Analytics Read 唯讀權限）
  - `CF_ACCOUNT_ID`
  - `CF_SITE_TAG`（選填，鎖定單一站點；未填時亦可填 `CF_HOST_FILTER=soloflow-ai.pages.dev`）
- [ ] **完成 Google Search Console（GSC）驗證與 Sitemap 提交**：取得 GSC HTML `<meta name="google-site-verification" ...>` 驗證碼貼給 Agent 加入首頁，並至 GSC 提交 `https://soloflow-ai.pages.dev/sitemap.xml`。
