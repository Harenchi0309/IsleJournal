# 公開 API 與後台表單

[作品首頁](../README.md) · [架構與 ER 圖](architecture.md)

預設服務位址為 `http://127.0.0.1:5186`。公開 JSON 端點均使用 GET，資料採 camelCase。單筆資料使用整數 ID，圖片使用字串 ID。路由及回應可查閱 [Program.cs](../Program.cs)。

## Vue 實際呼叫

下表以 [App.vue](../Client/src/App.vue) 的初次載入流程為準。[Entry.vue](../Client/src/Entry.vue) 先判斷年齡確認狀態。確認頁及果園頁不呼叫下列 API。確認結果僅用於前台分流，不收集生日，也無法驗證身分或限制直接存取公開 API。後台的登入與角色檢查獨立運作。

確認後所有內容頁面都讀取 `/api/makers` 及 `/api/bottles`。如有上傳圖片，[Photo.vue](../Client/src/Photo.vue) 與 [BottleImage.vue](../Client/src/BottleImage.vue) 會使用圖片網址。

| 前台頁面 | 另外讀取 | 前端處理 |
| --- | --- | --- |
| `/`、`/#discover` | `/api/stories`、`/api/topics` | 五張焦點酒廠卡、七格主題、專欄分類 |
| `/stories` | `/api/stories`、`/api/topics` | 依網址的 topic 在已載入的清單篩選 |
| `/stories/{id}` | `/api/stories/{id}` | 讀取全文與可見商品，再比對酒廠 |
| `/makers`、`/makers/{id}` | `/api/stories` | 以酒廠 ID 取得所屬商品，再找相關文章 |
| `/bottles`、`/bottles/{id}` | 無其他 JSON 請求 | 以列表找單筆，依 kind、view、q、sort、page 篩選與分頁 |

後端另提供酒廠和商品單筆查詢，Vue 現行頁面直接使用列表。圖鑑排序支援 `asc`、`desc`，依酒精濃度排列。網址使用 `view=saved` 表示收藏，`kind` 保留給自訂分類。收藏只存於瀏覽器的 `isle.favorites`。若將來資料量增加，可考慮改用伺服器端分頁和單筆端點。

## 讀取端點

| GET 路徑 | 回應內容與可見條件 |
| --- | --- |
| `/api/topics` | 啟用分類陣列，欄位 id、name。先依 position，再依 id 升冪排列。 |
| `/api/stories?topic=1` | topic 為選填整數。回傳已發布且分類啟用的文章，依 publishedUtc、id 由新到舊排列。欄位有 id、title、summary、photo、publishedUtc、topicId、topic、bottleId。 |
| `/api/stories/{id}` | 同樣檢查發布與分類狀態。增加 body，以 bottle 物件取代 bottleId。無可見關聯時回傳 null。 |
| `/api/bottles` | 商品和所屬酒廠皆上架才列出。優先排列有上傳圖及有瓶身圖的商品。 |
| `/api/bottles/{id}` | 單一可見商品，包含 makerId、kind、notes、abv、volume、process、nose、palate、finish、pairing 等欄位。容量單位為 mL，abv 為百分數。 |
| `/api/makers` | 上架酒廠陣列，新增酒廠優先。首頁最多使用前五筆。 |
| `/api/makers/{id}` | 單一上架酒廠，包含 region、description、heading、history、technique、ingredient 等欄位。 |
| `/media/{id}` | 仍被公開商品或酒廠使用的上傳圖。回傳 image/jpeg，設定 Cache-Control 為 no-store。 |

商品與酒廠也包含 id、name、english、photo、imageId 與 listed。revision 保留在伺服器端。內建圖片由 photo 或商品 label 選取，imageId 有值時優先載入上傳圖。

**回應狀態**　成功為 200，查無符合項目的列表回傳空陣列。單筆資料不存在或不公開時回傳 404。topic 若無法轉為整數，回傳 400。公開文章連到下架商品時，文章仍為 200，列表的 bottleId 與詳情的 bottle 均為 null。

可在新建示範資料上執行以下讀取範例。

```sh
curl -fsS 'http://127.0.0.1:5186/api/topics'
curl -fsS 'http://127.0.0.1:5186/api/stories?topic=3'
curl -fsS 'http://127.0.0.1:5186/api/stories/5'
curl -fsS 'http://127.0.0.1:5186/api/bottles/5'
curl -fsS 'http://127.0.0.1:5186/api/makers/3'
```

初始分類回應如下。變更排序或停用分類後，結果會跟著改變。

```json
[
  {"id": 1, "name": "品飲筆記"},
  {"id": 2, "name": "釀造手記"},
  {"id": 3, "name": "產地散步"}
]
```

## 編輯後台

[內容管理](../Controllers/DeskController.cs) 和 [商品與酒廠管理](../Controllers/CatalogController.cs) 使用 MVC 表單。GET 回傳頁面或受保護的圖片，POST 成功後通常重新導向，驗證未通過時可能回到含錯誤訊息的編輯頁。每個 POST 包含防偽權杖，缺少時回傳 400。登入入口可匿名存取，其餘操作要求 Editor 角色。

| 方法 | 路徑 | 用途 |
| --- | --- | --- |
| GET、POST | `/desk/login` | 檢視登入頁或進入示範身分。示範關閉時，通過防偽檢查的登入請求回傳 404。 |
| POST | `/desk/logout` | 登出 |
| GET | `/desk`、`/desk/edit`、`/desk/edit/{id}` | 內容清單、新增、編輯 |
| POST | `/desk/save`、`/desk/withdraw` | actionType 為 draft、schedule 或 publish。下架另傳 id 與 revision。 |
| GET | `/desk/topics` | 分類管理 |
| POST | `/desk/topic`、`/desk/reorder` | 儲存分類或依序傳入完整且不重複的 ids |
| GET | `/desk/{section}`、`/desk/{section}/edit`、`/desk/{section}/edit/{id}` | section 可為 bottles 或 makers |
| POST | `/desk/{section}/save` | multipart/form-data，Upload 可選。ResetImage 可移除舊圖。單檔上限 5 MiB，請求上限 6 MiB。 |
| POST | `/desk/{section}/listing` | 傳入 id、revision、listed 變更上下架狀態 |
| GET | `/desk/media/{id}` | 編輯者可預覽尚未公開的上傳圖 |
