# SoloFlow AI — Reader Feature Map（第 3 層驗證地圖）

從真實讀者視角定義核心功能與驗收基準；由 `scripts/verify_browser.py` 在真實瀏覽器（`1280x800` 與 `375x812`）實測並留存全頁截圖產物。

| 編號 | 讀者核心路徑 | 驗證頁 | 必須通過的真實結果 |
| :--- | :--- | :--- | :--- |
| `F1` | **繁中 ↔ EN 語系切換** | `/`、`/en/`、詳情頁 | 點擊頁首 `EN` / `繁中` 精準跳轉至對應語系同頁（無 404，英文頁不外露中文 Kit 表單） |
| `F2` | **分類篩選與關鍵字搜尋** | `/` | 點擊分類按鈕與輸入關鍵字（如 `Visualping`）即時過濾卡片，重設後恢復全部 5 張 |
| `F3` | **分類頁與工作流詳情頁導覽** | `/category/web-research/`、`/workflows/weekly-research-to-newsletter/` | 卡片點擊進入詳情頁 HTTP 200，6 大 `data-section` 與 `last_verified` 完整可見 |
| `F4` | **一鍵複製藍圖範本** | `/workflows/weekly-research-to-newsletter/` | 點擊「一鍵複製」按鈕後狀態文字切換為「已複製！」且按鈕在 375px 不擠壓變形 |
| `F5` | **Kit 訂閱卡與白底清晰度** | `/`、`/en/`、詳情頁 | 繁中頁保留 `data-uid="86ac30884e"`；深藍卡左側標題 `>= 3.0:1`、內文 `>= 4.5:1`，右側表單具高對比白底保護黑色 `Built with Kit` 標誌 |
| `F6` | **雙視窗版面無溢出與切齊** | `1280x800` & `375x812` | 全頁 `scrollWidth <= clientWidth`（含價格表與程式碼區塊），桌面頁首 `SF`／`EN` 與主卡片／4 欄分類網格左右切齊，手機漢堡選單可正常開合 |
