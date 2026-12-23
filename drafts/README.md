# Drafts Staging Area（待審草稿暫存區）

本資料夾專供每日排程或編輯流程存放「尚未正式發布」的工作流草稿（例如 `YYYY-MM-DD-<slug>-zh.html`、`YYYY-MM-DD-<slug>-en.html` 或 Markdown 筆記）。

## 使用規範

1. `robots.txt` 已設定 `Disallow: /drafts/`，且 `scripts/verify_site.py` 預設排除 `/drafts/`，避免草稿階段影響正式站檢查與搜尋引擎索引。
2. 正式移入 `/workflows/<slug>/index.html` 與 `/en/workflows/<slug>/index.html` 前，請務必完成以下檢查：
   - 依 `/_templates/workflow-zh.html` 與 `/_templates/workflow-en.html` 填寫齊全 6 個 `data-section` 區塊。
   - 更新 `<meta name="last-verified" content="YYYY-MM-DD">` 與文中查證日期，確認無編造工具價格或額度。
   - 同步更新中英文首頁、對應分類頁與 `/sitemap.xml`。
   - 執行 `python3 scripts/verify_site.py` 確認全數通過（Exit Code `0`）後，再提交 Pull Request 或合併至 `main`。
