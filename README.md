# 嶼釀 · Isle Journal

酒廠合作暫停時，怎麼一次隱藏旗下商品，又不讓已停售的酒款在合作恢復時跟著上架？嶼釀是一個酒款探索與內容管理網站，從消費者找酒、營運調整上下架，到編輯協作，串起前台與後台的資料流。

**Vue 3 · ASP.NET Core 10 MVC · EF Core · SQLite · Bootstrap 5**

[本機啟動](#本機啟動) · [架構與 ER 圖](docs/architecture.md) · [API 對照](docs/api.md) · [測試方式](#驗證方式) · [個人貢獻與 AI 協作](docs/credits.md)

![首頁以酒廠小卡切換產地故事](docs/screenshots/home.jpg)

這是從團隊專題經驗延伸的個人重構，使用虛構品牌與示範資料，開發、測試與文件整理有 AI 協助。下列數字來自本機 Chrome 與暫存 SQLite 實測，未衡量實際銷售或人力效益。

## 01　顧客記得風味，卻不知道酒名

只搜尋商品名稱，會漏掉藏在製程或品飲筆記裡的線索。酒款圖鑑可以先選分類，再依關鍵字縮小範圍，依酒精濃度排序。篩選條件保留在網址，分享或重新整理後仍能看到相同條件。

| 指定酒廠，比較兩款威士忌 | 改用製程找酒 |
| --- | --- |
| [![搜尋霧嶺，酒精濃度由高至低](docs/screenshots/catalog-search.jpg)](docs/screenshots/catalog-search.jpg) | [![搜尋初填橡木桶，找到潮汐初桶](docs/screenshots/catalog-process.jpg)](docs/screenshots/catalog-process.jpg) |
| 「霧嶺」找到 2 款，48% 排在 46% 前面 | 「初填橡木桶」找到 1 款「潮汐・初桶」 |

**實測**　快速連續輸入「初」→「初填」→「初填橡木桶」，這三次輸入只發出 **1 次搜尋請求**。[Vue](Client/src/composables/useCatalog.js) 等輸入停頓 300 毫秒再查詢，取消過時請求並忽略舊回應。[EF Core](Data/BottleSearch.cs) 在資料庫篩選、排序與分頁，前台每頁顯示最多 6 款。[查看瀏覽器測試](tests/catalog_flow.cjs)

## 02　酒廠暫停合作，個別酒款的停售決定要保留

營運人員先將「霧嶺 夜航雪莉桶」設為停售，「霧嶺 12 年單一麥芽」仍在販售。若把旗下商品全部改成下架，日後就很難分辨哪一款應該恢復。

[公開查詢](Data/Journal.cs)要求酒廠與商品都上架。營運人員只需切換酒廠狀態，兩款商品各自的上架設定保持不變。

| Chrome 操作順序 | 夜航雪莉桶 | 12 年單一麥芽 | 前台符合筆數 |
| --- | --- | --- | --- |
| 篩選「霧嶺」與「威士忌」 | 可見 | 可見 | 2 |
| 單獨下架夜航雪莉桶 | 下架 | 可見 | 1 |
| 下架霧嶺蒸餾所 | 下架 | 隨酒廠隱藏 | 0 |
| 重新上架霧嶺蒸餾所 | 仍下架 | 恢復顯示 | 1 |

**後台實測**　同一個商品列表同時顯示「已下架」與「已上架／酒廠已下架，前台隱藏」。[查看酒廠恢復後的後台](docs/screenshots/stock-restored.jpg)

![酒廠下架時，後台仍保留兩款商品各自的設定](docs/screenshots/stock-hidden.jpg)

[前台下架時 0 款](docs/screenshots/public-hidden.jpg) · [恢復後只有 1 款](docs/screenshots/public-restored.jpg) · [上下架與圖片存取測試](tests/local_flow.py)

## 03　兩位編輯同時改稿，如何保住雙方的修改？

兩個分頁開啟同一篇文章。A 先儲存，B 繼續修改舊稿。直接採用最後一次送出的內容，會讓 A 的修改消失。

**實測**　兩個分頁都從第 0 版開始。A 儲存後，重新開啟看到第 1 版與 A 的標題。B 送出時收到「文章已更新」提示，畫面仍保留 B 的標題，方便複製與核對。

![編輯 B 送出舊版後收到衝突提示，表單仍保留編輯 B 的修訂](docs/screenshots/story-conflict.jpg)

[後台](Controllers/DeskController.cs)先比對表單版本。若兩個請求同時通過檢查，EF Core 還會把原始 Revision 放進 SQL 更新條件。另一個[並行實驗](docs/stage-12.md)移除版本檢查後重現了覆寫，恢復檢查後第二次更新影響 0 筆。

## 更多操作畫面

| 七格蜂巢與分類推薦 | 酒款規格與風味筆記 |
| --- | --- |
| [![七格蜂巢選單](docs/screenshots/discover.jpg)](docs/screenshots/discover.jpg) | [![霧嶺 12 年單一麥芽詳情](docs/screenshots/bottle.jpg)](docs/screenshots/bottle.jpg) |

| Bootstrap 內容管理 | 商品管理 | 酒廠管理 |
| --- | --- | --- |
| [![狀態、分類及排程](docs/screenshots/desk.jpg)](docs/screenshots/desk.jpg) | [![商品上下架](docs/screenshots/products.jpg)](docs/screenshots/products.jpg) | [![酒廠與旗下商品數](docs/screenshots/makers.jpg)](docs/screenshots/makers.jpg) |

<details>
<summary>品牌互動 · 年齡確認與黑熊果園（含手機版）</summary>

成年訪客可繼續前往原網址，未滿 18 歲則進入黑熊果園。這是訪客自行確認年齡的互動設計。

| 山嵐與流光描邊 | 黑熊果園彩蛋 |
| --- | --- |
| [![桌機年齡確認](docs/screenshots/age-gate.jpg)](docs/screenshots/age-gate.jpg) | [![桌機果園畫面](docs/screenshots/orchard.jpg)](docs/screenshots/orchard.jpg) |

手機版實測畫面

| 年齡確認 | 黑熊果園 | 首頁導覽 |
| --- | --- | --- |
| ![手機年齡確認](docs/screenshots/age-mobile.jpg) | ![手機果園](docs/screenshots/orchard-mobile.jpg) | ![手機導覽](docs/screenshots/menu-mobile.jpg) |

</details>

## 個人重構範圍

過去在團隊專題參與首頁小卡、捲動動畫、蜂巢導覽與貼文分類操作。這次依據這些互動經驗重新設計前後台，另建資料模型、排程服務、圖片處理與整合測試。共用版型與其他成員的功能分開列在[貢獻說明](docs/credits.md)。

| 設計問題 | 實作選擇 | 程式入口 |
| --- | --- | --- |
| 進站前如何避免提前載入內容 | 確認後才掛載內容元件，保留原本路徑、查詢與錨點。預設只在分頁保留，勾選後記住 30 天 | [Entry.vue](Client/src/Entry.vue) · [ageChoice.js](Client/src/composables/ageChoice.js) |
| 首頁怎麼保留即時切換 | 後端先選出酒廠小卡、各類酒款與每日推薦。Vue 切換蜂巢時直接使用已載入的資料 | [HomeQuery.cs](Data/HomeQuery.cs) · [Home.vue](Client/src/Home.vue) |
| 如何搜尋卡片沒顯示的製程 | EF Core 先篩選再分頁，僅回傳卡片欄位。Vue 保留網址條件，取消過期請求並忽略舊回應 | [BottleSearch.cs](Data/BottleSearch.cs) · [useCatalog.js](Client/src/composables/useCatalog.js) |
| 如何防止排程發布後舊表單覆蓋新內容 | 排程以狀態和時間為更新條件，發布時遞增修訂編號，儲存時檢查版本 | [Journal.cs](Data/Journal.cs) · [DeskController.cs](Controllers/DeskController.cs) |
| 下架如何影響文章和圖片 | 查詢時套用酒廠及商品的上架條件，保留原始關聯 | [Program.cs](Program.cs) · [CatalogController.cs](Controllers/CatalogController.cs) |
| 如何處理上傳檔 | 先檢查格式與像素，解碼、轉正、縮圖，重新編碼成 JPEG | [Picture.cs](Data/Picture.cs) |

## 其他技術決策

**兩次新增都回傳 302，怎麼知道資料只存了一次？** 在[重送測試](tests/http_duplicate_submits.py)中，先前同一份酒廠表單送兩次，連圖片都存了兩份。現在[後台儲存流程](Data/EditorWrite.cs)把操作紀錄、主資料與圖片放在同一筆交易。測試同時比對回傳 ID 和資料庫筆數，重啟後再送仍只有一間酒廠、一張圖片。獨立開啟的新表單各有自己的金鑰，仍能新增同名資料。[故障實驗與保留紀錄的取捨](docs/stage-13.md)

**酒精濃度為什麼只剩百分號？** 在 Chrome 模擬商品缺少 `abv` 時，圖鑑仍顯示六張卡片。我的第一版修正加入 `Number.isFinite(b.abv)`。經 AI 協助審查與整合，圖鑑和收藏現在共用 [isBottleCard](Client/src/api/isBottleCard.js)，依後台規則接受 0 到 100 的有限數值。收到不完整的卡片會顯示重試，避免收藏快取保留錯誤資料。[原始回答、修正過程與驗證](docs/stage-11.md)

**為什麼暫緩導入全文搜尋？** 用十款示範酒建立十萬筆暫存資料後，現行搜尋能找到 50,000 款含「橡木」的酒，直接用 FTS5 trigram 的 `MATCH` 卻找不到任何一款。保留短詞原查詢可以解決這個案例，但還要維護異動同步和重建流程。網站沿用子字串搜尋。候選索引及 FTS5 都只在[暫存實驗](docs/stage-11.md)中測試。

## 開發紀錄

| 想了解的問題 | 程式與實驗 |
| --- | --- |
| 兩人同時編輯，文章與圖片怎麼保留？ | [版本檢查與排程競爭](docs/stage-12.md) · [資料庫故障與防重複提交](docs/stage-13.md) |
| 分類停用後，另一個分頁改名會讓文章重新公開嗎？ | [修正前後與備份演練](docs/stage-14.md) · [雙編輯 HTTP 測試](tests/topic_concurrency.py) |
| 搜尋結果為什麼有時會跳回舊關鍵字？ | [請求順序與分頁](docs/stage-10.md) · [卡片驗證與十萬筆搜尋](docs/stage-11.md) |
| 如何追查圖片 404 與分類載入失敗？ | [圖片與上傳驗證](docs/development-notes.md) · [Vue 拆分與重試](docs/stage-8.md) · [失效網址](docs/stage-9.md) |

更多設計取捨見[技術決策](docs/decisions.md)。早期實驗保留當時觀察，後續修正以最新階段紀錄及回歸測試為準。

## 本機啟動

目前以 macOS 驗證。需要 .NET 10 SDK、Node.js 24、pnpm 11.25.0。第一次建置需取得 npm 與 NuGet 套件。在專案根目錄執行下列命令。

```sh
pnpm --dir Client install --frozen-lockfile
pnpm --dir Client run build
dotnet build -c Release
ISLE_DEMO=1 dotnet run --no-build -c Release
```

開啟 [首頁](http://127.0.0.1:5186/) 或 [編輯後台](http://127.0.0.1:5186/desk)，選「以示範編輯身分進入」。首次啟動會建立 3 個分類、7 篇專欄、7 間酒廠與 10 款商品。按 Control+C 停止服務。完成建置後也可用 [Mac 啟動檔](啟動嶼釀.command) 開啟示範模式。

- 只提供前台瀏覽時，省略 `ISLE_DEMO=1`。預設只監聽 `127.0.0.1:5186`，可用 `ISLE_PORT=5190` 更換連接埠。
- 修改 Vue 後重新執行前端建置。Vite 與 Bootstrap 產物放在 `wwwroot/app/`，由同一個 ASP.NET Core 服務提供。
- `Client/pnpm-workspace.yaml` 明確停用 esbuild 安裝腳本，建置使用鎖定的對應平台套件。安裝時請保留選用相依套件。
- 已有舊版資料時，啟動前請先停機備份。可參考[乾淨建置與 SQLite 備份復原演練](docs/stage-14.md)。新版啟動會自動[升級至 V5](Data/Upgrade.cs)，保留 V4 的操作紀錄並加入分類版本。
- 本機編輯會保留在 `App_Data/`。該目錄含資料庫、上傳圖片與 Data Protection 金鑰，已排除於 Git。示範登入直接授予編輯角色，**僅供本機展示**。公開部署前需另設正式身分驗證、HTTPS、權限管理與金鑰保護。

## 編輯操作

- [內容管理](http://127.0.0.1:5186/desk)可預覽、存草稿、排程、直接發布或下架。內文採純文字，行首加 `## ` 代表小標。已發布文章可直接修訂，重新排程前需先下架。
- [分類管理](http://127.0.0.1:5186/desk/topics)可新增、改名、停用和排序。拖曳或用箭頭改變順序後按「儲存排序」。若出現版本衝突，請比對未儲存的內容與最新資料再操作。停用會隱藏相關文章，排程仍會執行。
- 先在[酒廠管理](http://127.0.0.1:5186/desk/makers)填寫名稱、產區與介紹，再到[商品管理](http://127.0.0.1:5186/desk/bottles)指定酒廠、類別、濃度與容量。新增資料預設下架。自訂類別會出現在圖鑑，蜂巢保留固定的五種酒類入口。
- 酒廠建議橫圖，商品建議直圖。每張 JPG、PNG 或 WebP 上限 5 MiB，單邊上限 8192 像素，總像素上限 2,000 萬。編輯未選圖會保留舊圖，替換或移除時刪除舊的上傳圖。
- 若資料庫無法開啟，503 備援頁可複製送出的文字。先另開列表確認結果，避免重複新增。關閉頁面前請保存內容，圖片需重新選取。

## 驗證方式

完成 Release 建置後，可從根目錄執行 `python3 -B tests/story_concurrency.py`，比較有無版本檢查的實際 SQL。另有[五支並行與交易實驗的執行說明](docs/stage-12.md)，都使用獨立暫存資料庫，需另行手動執行。

在專案根目錄執行 `node --test tests/bottle_card.test.mjs tests/api_client.test.mjs` 可驗證酒款卡片欄位、濃度範圍及 503 查詢編號處理，不需要啟動網站。

後端整合測試需先完成 Release 建置，再用 Python 3.12 執行。測試用自己的連接埠、暫存資料庫和金鑰，可與展示網站同時執行。

```sh
python3 tests/local_flow.py
```

另有三組可獨立執行的後台 HTTP 回歸測試。完成 Release 建置後執行下列命令，測試會自行建立暫存資料庫與本機服務。

```sh
python3 -B tests/http_db_errors.py
python3 -B tests/http_duplicate_submits.py
python3 -B tests/topic_concurrency.py
```

第一組驗證寫入鎖、交易中止和表單保留。第二組驗證重送、同碼異內容、故障回滾與重啟。第三組驗證[分類並行編輯與排序回滾](docs/stage-14.md)。三組皆納入 CI。[Chrome 斷線測試與保存期限實驗](docs/stage-13.md)仍需手動執行。

整合測試涵蓋舊版模擬資料升級、重啟、示範登入開關、表單防偽、分類排序、排程、舊版編輯衝突、上下架連動、圖片替換及無效檔案。詳細流程見[架構文件](docs/architecture.md)。

[瀏覽器測試](tests/entry_flow.cjs) 需要本機 Google Chrome 和使用初始示範資料的網站。啟動網站後，在另一個終端機從專案根目錄安裝測試用的 Playwright 1.62.1 並執行測試。

```sh
pnpm --dir tests install --frozen-lockfile --ignore-scripts
node tests/entry_flow.cjs
```

另可執行 `python3 -B tests/browser_db_errors.py` 驗證後台與前台斷線復原，或執行 `python3 -B tests/backup_restore.py` 演練備份還原。兩者會自行啟動暫存服務。

前台瀏覽器測試可用 `ISLE_PORT` 指定本機連接埠。測試使用獨立瀏覽器環境，長標題及特殊分類透過測試用回應模擬，不寫入資料庫。設定 `ISLE_SHOTS=1` 可在 `bin/local-audit/` 產生截圖。

在 Git 工作目錄內安裝好 [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) 並放入 PATH 後，可另執行 `python3 tests/scan_candidates.py`。它檢查排除規則，把已追蹤與未被忽略的未追蹤檔案複製到暫存目錄，在本機掃描目前內容。歷史提交、暫存區獨有版本與圖片中的文字需另外檢查。

[GitHub Actions 工作流程](.github/workflows/verify.yml)在 macOS 上分步執行商品卡片與 API 錯誤測試、前後端建置、HTTP 整合測試、資料庫寫入故障、重複提交與分類並行測試。推送至 main、提出 Pull Request 或手動觸發時執行，不會部署網站。
