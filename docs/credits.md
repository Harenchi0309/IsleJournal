# 個人貢獻、素材與授權

[作品首頁](../README.md) · [架構與 ER 圖](architecture.md) · [API 對照](api.md)

## 從團隊經驗到個人作品

作者帳號為 **Harenchi0309**。過去參與團隊專題，這次以「嶼釀」重新設計一個可在本機展示的品牌網站。下表將過去提交紀錄可辨識的參與範圍，與這份作品可直接檢視的程式分開說明。作品的設計、實作、文件與測試過程使用 AI 輔助。

| 主題 | 過去團隊專題中的參與部分 | 嶼釀的實作 |
| --- | --- | --- |
| 首頁 | 品牌區小卡切換修正、背景亮度與遮罩、圖示進場 | [Home.vue](../Client/src/Home.vue) 實作焦點卡、滑動、鍵盤切換及 IntersectionObserver。[isle.css](../Client/src/isle.css) 定義過場與版面。 |
| 蜂巢選單 | 七格元件、資料與互動邏輯、篩選導向 | [Home.vue](../Client/src/Home.vue) 顯示五種酒類、專欄與每日推薦。[Catalog.vue](../Client/src/Catalog.vue) 接續篩選與收藏，[BottleDetail.vue](../Client/src/BottleDetail.vue) 顯示酒款詳情。 |
| 內容管理 | 貼文列表、分類操作介面與導覽連結 | [DeskController.cs](../Controllers/DeskController.cs) 與 [Razor 頁面](../Views/Desk) 處理編輯、排序、預覽、排程與下架。 |

**進站流程的協作與重構**　原專題的年齡確認屬於團隊協作經驗，原始頁面與影片跳轉的提交由其他成員完成。本作品重新設計 [確認卡片](../Client/src/components/AgeGate.vue)、[黑熊果園](../Client/src/components/UnderAge.vue) 及 [進站流程](../Client/src/Entry.vue)，以站內互動取代外部影片。

**本次新增與延伸**　商品、酒廠、圖片上傳與上下架連動由 [CatalogController.cs](../Controllers/CatalogController.cs) 及 [管理頁面](../Views/Catalog) 組成。另建 SQLite 資料模型與升級流程、排程服務、圖片轉檔及跨前後台的 [HTTP 整合測試](../tests/local_flow.py)。這些功能是本次作品的展示範圍，未據此推定原團隊功能的作者。

**團隊合作界線**　原專題的整體首頁、共用後台版型及團隊整合成果涉及多人協作。會員、活動及點數等模組未納入本作品。這裡使用重新編排的 Bootstrap 介面與虛構資料，沒有附上私人專案連結、原始提交紀錄或原專題畫面。

## 素材

- [journal.jpg](../wwwroot/images/journal.jpg)、[scenery.png](../wwwroot/images/scenery.png) 及 [bottles.png](../wwwroot/images/bottles.png) 為 ImageGen 生成的示範圖，搭配虛構品牌、酒廠及酒款。首頁的原料圖示使用行內 SVG。
- [山嵐背景](../Client/src/assets/island-dawn.jpg)與[黑熊果園插畫](../Client/src/assets/orchard.jpg)為本作品使用 ImageGen 生成的素材。〈橘子晴天〉由元件內的音符序列與 Web Audio 即時產生，不載入外部影音。
- [桌機及手機版截圖](screenshots) 取自嶼釀本機展示網站。截圖中的文章、圖片與後台清單為示範內容。
- [Sample.cs](../Data/Sample.cs) 與 [Edition.cs](../Data/Edition.cs) 負責建立資料。個人上傳圖片與本機編輯紀錄留在 Git 排除的資料庫。

## 主要第三方套件

下表依本次建置所用套件的授權中繼資料整理。版本見 [package.json](../Client/package.json)、[pnpm-lock.yaml](../Client/pnpm-lock.yaml) 及 [IsleJournal.csproj](../IsleJournal.csproj)。

| 套件 | 本次版本 | 授權識別碼 | 用途 |
| --- | --- | --- | --- |
| Vue | 3.5.47 | MIT | 前台介面 |
| Bootstrap | 5.3.8 | MIT | 後台版面與互動元件 |
| Vite、@vitejs/plugin-vue | 7.3.8、6.1.1 | MIT | 前端建置 |
| Microsoft.EntityFrameworkCore.Sqlite | 10.0.9 | MIT | 資料存取 |
| SkiaSharp、SkiaSharp.NativeAssets.macOS | 3.119.4 | MIT | 圖片解碼與轉檔 |
| SQLitePCLRaw.lib.e_sqlite3 | 2.1.14 | Apache-2.0 | SQLite 原生套件 |

[bootstrap.mjs](../Client/bootstrap.mjs) 將 Bootstrap 的 LICENSE 與樣式、腳本一併複製到本機建置目錄。表格列出主要套件，未逐一列出所有間接相依套件。散布編譯產物前應另核對實際打包的程式庫與授權聲明。

本作品尚未指定原創程式與素材的對外授權條款。表中授權僅對應所列第三方套件。
