# SoloFlow AI — 一人事業 AI 工作流實戰目錄

純靜態中英雙語（繁體中文 `zh-Hant` / English `en`）AI 工作流目錄網站，專為不會寫程式的一人公司、自由工作者、微電商與創作者打造。全站無需 `npm build` 或任何前端編譯框架，可直接透過 **GitHub + Cloudflare Pages** 零設定自動部署。

## Cloudflare Pages 零設定部署參數

- **Framework preset**：`None`
- **Build command**：留空
- **Build output directory**：`/`
- **Production branch**：`main`

## 資料夾結構

```text
/
├── index.html                                # 繁體中文首頁（含 Hero 下方與頁尾前 Kit 訂閱區塊）
├── en/index.html                             # 英文首頁（預留 SoloFlow-en-Inline 替換註解）
├── category/
│   ├── content-newsletter/index.html         # 內容與電子報自動化
│   ├── video-social/index.html               # 社群短影音與多平台分發
│   ├── ops-admin/index.html                  # 客服信件、預約與行政省時
│   └── web-research/index.html               # 零成本個人網站與研究監控
├── en/category/<cat>/index.html              # 對應英文 4 個分類頁
├── workflows/<slug>/index.html               # 繁體中文工作流詳情頁（固定 6 大區塊 + JSON-LD）
├── en/workflows/<slug>/index.html            # 對應英文工作流詳情頁
├── assets/
│   ├── style.css                             # 全站共用樣式（支援 375px 手機直式無橫向溢出）
│   └── app.js                                # 極簡原生 JS（分類篩選、搜尋、複製藍圖、手機選單）
├── _templates/
│   ├── workflow-zh.html                      # 繁體中文新增工作流範本
│   └── workflow-en.html                      # 英文新增工作流範本
├── drafts/
│   └── README.md                             # 每日排程待審草稿暫存區說明
├── scripts/
│   └── verify_site.py                        # 零第三方套件自動檢查腳本（Python 3 標準函式庫）
├── .github/workflows/
│   └── verify.yml                            # Push / PR 自動執行 verify_site.py
├── robots.txt                                # 搜尋引擎爬蟲規則
├── sitemap.xml                               # 全站中英文與 hreflang 對應索引
└── .nojekyll                                 # 避免靜態託管誤觸發 Jekyll 處理
```

## 後續維護與快速更新指南

### 1. 新增一篇雙語工作流卡片

1. 先於 `/drafts/` 整理草稿並查證各工具官方定價與免費額度（查不到的金額一律標註「待確認／請以官方最新頁為準」）。
2. 複製 `/_templates/workflow-zh.html` 到 `/workflows/<slug>/index.html`，複製 `/_templates/workflow-en.html` 到 `/en/workflows/<slug>/index.html`。
3. 確認每頁齊全 6 個 `data-section` 區塊（`pain-time`、`tools-cost`、`steps`、`pitfalls`、`blueprint`、`sources`）、`<meta name="last-verified" content="YYYY-MM-DD">`、有效 `HowTo` 與 `FAQPage` JSON-LD（內容須與可見文字一致）。
4. 將卡片加入 `/index.html`、`/en/index.html` 以及對應的中英文分類頁，並將網址與 `xhtml:link` `hreflang` 補入 `/sitemap.xml`。
5. 推送前務必先執行自動驗證腳本：

```bash
python3 scripts/verify_site.py
```

確認全部項目 `PASS`（Exit Code `0`）後再推送或合併至 `main`。

### 2. 更換正式網域（若 Cloudflare Pages 分配不同子網域或綁定自訂網域）

目前全站預設網域為 `https://soloflow-ai.pages.dev`。若未來取得不同子網域或自訂網域，只要在全專案搜尋並批次替換 `https://soloflow-ai.pages.dev`（涵蓋所有 HTML 的 `canonical`、`hreflang`、`og:url`，以及 `robots.txt`、`sitemap.xml`），再跑一次 `python3 scripts/verify_site.py` 即可。

### 3. 啟用英文版 Kit 訂閱表單

目前所有英文頁面（`/en/` 與 `/_templates/workflow-en.html`）皆保留以下統一標記：

```html
<!-- TODO: Replace with SoloFlow-en-Inline Kit JS embed code -->
```

待英文電子報表單準備完成後，搜尋 `TODO: Replace with SoloFlow-en-Inline` 即可一次替換所有英文頁的占位區塊為官方 Kit 嵌入碼。
