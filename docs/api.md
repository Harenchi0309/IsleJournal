# 公開 API 與後台表單

[作品首頁](../README.md) · [架構與 ER 圖](architecture.md)

預設服務位址為 `http://127.0.0.1:5186`。公開 JSON 查詢使用 GET，依 ID 批次查詢酒款使用 POST。資料採 camelCase。單筆資料使用整數 ID，圖片使用字串 ID。路由及回應可查閱 [Program.cs](../Program.cs)。

## Vue 實際呼叫

[Entry.vue](../Client/src/Entry.vue) 先判斷年齡確認狀態。確認頁及果園頁不呼叫下列 API。確認結果僅用於前台分流，不收集生日，也無法驗證身分或限制直接存取公開 API。後台的登入與角色檢查獨立運作。

[App.vue](../Client/src/App.vue) 解析網址，將頁面和 ID 傳給 [usePageData.js](../Client/src/composables/usePageData.js)。它決定要載入哪些資料，透過 [client.js](../Client/src/api/client.js) 發送請求。下表只統計初次載入的 JSON 請求，省略共同前綴 `/api/`。圖片請求另計。

| 前台頁面 | 讀取端點 | 前端處理 |
| --- | --- | --- |
| `/`、`/#discover` | `home`、`stories`、`topics` | 酒廠小卡、蜂巢與每日推薦直接切換。蜂巢和專欄共用文章清單 |
| `/stories` | `stories`、`topics` | 依網址的 topic 在已載入的清單篩選 |
| `/stories/{id}` | `stories/{id}` | 文章回應已包含酒款與酒廠摘要，沒有可見關聯時只顯示文章 |
| `/makers` | `makers` | 顯示酒廠列表 |
| `/makers/{id}` | `makers/{id}/detail` | 一次取得酒廠介紹、旗下公開酒款卡片與相關文章連結 |
| `/bottles` | `bottles/search`、`bottles/kinds` | 圖鑑同時載入當頁與分類。搜尋、排序和翻頁只重查當頁 |
| `/bottles?view=saved` | `bottles/kinds`，有有效收藏 ID 時另送 `POST bottles/by-ids` | 去重後每批最多 100 筆，合併全部卡片再排序、分頁 |
| `/bottles/{id}` | `bottles/{id}/detail` | 一次取得酒款詳情、酒廠摘要與最多 3 張推薦卡片 |

首頁由 `Promise.all` 一起等待 `home` 和 `stories`。`/stories` 只需等文章清單。兩頁都同步啟動分類請求，分類延遲或失敗時仍可瀏覽全部文章，按「重新載入分類」只重送 `GET /api/topics`。重試成功後重新套用網址的 `topic`。若文章清單本身載入失敗，兩頁都會顯示整頁錯誤提示。

兩頁都會等分類載入成功後才驗證網址。若 `topic` 無法對應到公開分類，會切回「全部」，只移除 `topic`，保留其他參數與錨點。有效分類即使沒有文章也會保持選取。詳見[失效分類網址的回歸測試](stage-9.md)。

[圖鑑查詢](../Client/src/composables/useCatalog.js) 從網址讀取 `kind`、`q`、`sort`、`page`，每頁 6 筆。輸入關鍵字後等 300 毫秒再搜尋，清空、換分類和排序都立即回到第一頁。頁碼超過最後一頁時會修正網址並查詢最後一頁。其他參數和錨點會保留。

分類暫時失敗時仍以網址指定的分類搜尋。分類重試成功後才判斷分類是否失效。搜尋失敗時可單獨重試，沒有符合條件的酒款時顯示空結果。網址使用 `view=saved` 表示收藏，`kind` 保留給實際分類。收藏紀錄儲存在瀏覽器的 `isle.favorites`，開啟收藏時將 ID 傳給本站查詢。

## 暫時無法讀取資料

[資料庫例外處理](../Data/DatabaseUnavailable.cs)在回應尚未送出時將指定的 SQLite 例外轉為 HTTP 503。API 使用 `application/problem+json`，提供 `traceId` 供查詢伺服器紀錄。Vue 只顯示本地提示和格式合格的編號，不直接顯示回應中的診斷內容。分類與酒款搜尋各自保留錯誤提示，重新請求便移除上次的編號。回應為 HTML、空白或 JSON 無法解析時，仍可看到一般提示。

## 讀取端點

| GET 路徑 | 回應內容與可見條件 |
| --- | --- |
| `/api/home` | `makers` 最多 5 間上架酒廠，`byKind` 各類最多 2 款公開酒，`daily` 最多 2 款當日推薦。 |
| `/api/topics` | 啟用分類陣列，欄位 id、name。先依 position，再依 id 升冪排列。 |
| `/api/stories?topic=1` | topic 為選填整數。回傳已發布且分類啟用的文章，依 publishedUtc、id 由新到舊排列。欄位有 id、title、summary、photo、publishedUtc、topicId、topic、bottleId。 |
| `/api/stories/{id}` | 同樣檢查發布與分類狀態。增加 body，以 bottle 和 maker 兩個摘要取代 bottleId。 |
| `/api/bottles` | 商品和所屬酒廠皆上架才列出。優先排列有上傳圖及有瓶身圖的商品。 |
| `/api/bottles/search` | 相同公開條件。回傳分頁資訊和酒款卡片，支援關鍵字、分類與酒精濃度排序。 |
| `/api/bottles/kinds` | 至少有一款公開酒款的分類名稱，去重後按名稱升冪回傳字串陣列。 |
| `/api/bottles/{id}` | 單一可見商品，包含 makerId、kind、notes、abv、volume、process、nose、palate、finish、pairing 等欄位。容量單位為 mL，abv 為百分數。 |
| `/api/bottles/{id}/detail` | 詳情頁使用的 `bottle`、`maker` 和 `recommendations`。商品或所屬酒廠未上架時回傳 404。 |
| `/api/makers` | 上架酒廠陣列，新增酒廠優先。與首頁共用排序規則。 |
| `/api/makers/{id}` | 單一上架酒廠，包含 region、description、heading、history、technique、ingredient 等欄位。 |
| `/api/makers/{id}/detail` | 酒廠詳情頁使用的 `maker`、`bottles` 和 `relatedStories`。酒廠不存在或已下架時回傳 404。 |
| `/media/{id}` | 仍被公開商品或酒廠使用的上傳圖。回傳 image/jpeg，設定 Cache-Control 為 no-store。 |

原有商品及酒廠陣列與單筆端點也包含 id、name、english、photo、imageId 與 listed。revision 保留在伺服器端。內建圖片由 photo 或商品 label 選取，imageId 有值時優先載入上傳圖。

**回應狀態**　成功為 200，查無符合項目時，原有列表回傳空陣列，分頁查詢回傳空的 `items`。單筆資料不存在或不公開時回傳 404。topic 若無法轉為整數，回傳 400。

### 首頁

`GET /api/home` 不需參數。`makers` 只回傳 id、name、english、description、photo、imageId。酒款卡片直接帶有 makerName，所屬酒廠不必出現在五張小卡中。單一酒款的面板另會使用 english 和 notes。

`byKind` 固定包含威士忌、琴酒、清酒、葡萄酒和啤酒，沒有公開酒款時該分類為空陣列。`daily` 依請求當下的台灣日期從全部公開酒款輪替，包含自訂分類。只有一款時不重複，沒有酒款時回傳空陣列。跨午夜停留在同一頁時，重新載入才取得新一日推薦。

### 商品分類

`GET /api/bottles/kinds` 不需參數。分類來自全部公開酒款，不受搜尋字詞、選取的分類、排序或頁碼影響。初始示範資料有 10 款酒，回應為 HTTP 200。

```json
["啤酒", "威士忌", "清酒", "琴酒", "葡萄酒"]
```

同一分類只要還有一款酒及其酒廠都上架，就會保留。沒有任何公開酒款時回傳 HTTP 200 和 `[]`。API 不會自行加入「全部」或「收藏」，若後台真的建立了同名分類，仍會照原名回傳。

### 商品搜尋與分頁

[`GET /api/bottles/search`](../Data/BottleSearch.cs) 接受以下選填參數。

| 參數 | 用法 |
| --- | --- |
| `q` | 去除頭尾空白後做連續字串比對，空白表示不限。依序以空格串接酒名、分類、英文名、簡介、香氣、口感、尾韻、製程、酒廠名、產區。保留 % 和 _ 的字面意義。 |
| `kind` | 完整比對分類，省略或空字串表示不限。「全部」和「收藏」都視為實際分類名稱。 |
| `sort` | 留空使用推薦順序，優先有上傳圖，再優先有瓶身圖，最後按 id 升冪。`asc` 與 `desc` 按酒精濃度升冪與降冪，同濃度沿用推薦順序。 |
| `page` | 從 1 開始，預設 1。 |
| `pageSize` | 1 到 100，預設 6。 |

非整數或超出範圍的分頁參數、超出 Int32 的跳過筆數、不支援的排序值都回傳 400。查無結果時 `totalPages` 為 0。超過最後一頁時保留請求頁碼及符合條件的總數，回傳空的 `items`。

下例在初始示範資料中搜尋含「桶」的威士忌，檢查[卡片欄位](../Data/BottleListItemDto.cs)及最後一頁。

```sh
curl -fsSG 'http://127.0.0.1:5186/api/bottles/search' \
  --data-urlencode 'q=桶' --data-urlencode 'kind=威士忌' \
  -d 'sort=desc&page=2&pageSize=3'
```

```json
{
  "items": [
    {
      "id": 1, "name": "潮汐・初桶", "kind": "威士忌", "abv": 45,
      "photo": 0, "label": null, "imageId": null, "makerId": 1, "makerName": "潮嶼蒸餾所"
    }
  ],
  "totalCount": 4, "page": 2, "pageSize": 3, "totalPages": 2
}
```

一般圖鑑和收藏共用 SQLite 的搜尋條件。內建 `lower()` 只處理 ASCII 大小寫，中文依字面比對，含重音的字母仍區分大小寫。

### 依 ID 批次查詢酒款

[`POST /api/bottles/by-ids`](../Data/BottleSearch.cs) 接受 `application/json`，只讀取公開資料，不會在伺服器建立收藏紀錄。以下範例使用初始示範資料。

```sh
curl -fsS 'http://127.0.0.1:5186/api/bottles/by-ids' \
  -H 'Content-Type: application/json' \
  -d '{"ids":[5,1,5,9999],"q":"初填橡木桶"}'
```

- `ids` 必填。每批原始陣列最多 100 個正整數，最大值為 2,147,483,647。缺少陣列、含無效 ID 或超過上限都回傳 400。空陣列回傳 200 和 `[]`，不執行 SQL。
- `q` 選填，沿用圖鑑的關鍵字比對。重複 ID 只查一次，酒款或所屬酒廠下架、找不到或不符合搜尋的 ID 都略過。範例只會取得 ID 1 的卡片。
- 回傳按 ID 升冪排列的卡片陣列，每筆與搜尋端點的 `items` 元素相同。[Vue](../Client/src/favorites.js) 依序請求各批，等全部成功後才套用圖鑑排序並分頁。任一批失敗時顯示重試，重試從第一批開始。

### 酒廠詳情、旗下酒款與相關文章

[`GET /api/makers/{id}/detail`](../Data/MakerDetail.cs) 使用 [MakerDetailDto](../Data/MakerDetailDto.cs)。原單筆端點 `GET /api/makers/{id}` 保留既有格式。

| 欄位 | 內容 |
| --- | --- |
| `maker` | id、name、english、region、photo、imageId、description、heading、history、ingredient、technique |
| `bottles` | 只列出該酒廠已上架的酒款，沿用圖鑑的 9 欄卡片及預設推薦順序 |
| `relatedStories` | 只回傳文章 id 與 title。依發布時間由新到舊，同一時間按 id 降冪排列 |

相關文章須已發布、分類啟用，且連結至該酒廠目前上架的酒款。下架酒款會移除這裡的文章連結，文章本身仍依專欄的公開規則顯示。已上架酒廠即使沒有公開酒款也會回傳 200，兩份清單均為空陣列。

### 酒款詳情與推薦

[`GET /api/bottles/{id}/detail`](../Data/BottleSearch.cs) 使用 [BottleDetailDto](../Data/BottleDetailDto.cs)。原單筆端點 `GET /api/bottles/{id}` 保留既有格式。

| 欄位 | 內容 |
| --- | --- |
| `bottle` | id、name、english、kind、notes、photo、label、imageId、abv、volume、process、nose、palate、finish、pairing |
| `maker` | id、name、region、photo、imageId |
| `recommendations` | 與圖鑑搜尋使用相同的 9 欄酒款卡片，最多 3 筆 |

推薦排除當前酒款，優先選同分類，其次依上傳圖、瓶身圖、ID 升冪排列。同分類不足時由其他分類補足。若只有當前酒款公開，仍回傳 200 和空的 `recommendations`，前台隱藏「延伸探索」。

### 文章詳情的欄位變更

[StoryDetailDto](../Data/StoryDetailDto.cs) 保留文章欄位，新增 `maker`，並將原本的完整 `bottle` 縮減為卡片所需欄位。若其他前端需要製程等詳細資料，請改讀 `/api/bottles/{id}`。

| 物件 | 欄位 |
| --- | --- |
| `bottle` | id、name、kind、abv、photo、label、imageId、makerId |
| `maker` | id、name、photo、imageId |

酒款和所屬酒廠都上架時才回傳兩個摘要。任一方下架或文章未連結酒款時，公開文章仍回傳 200，列表的 `bottleId`、詳情的 `bottle` 與 `maker` 都是 `null`。可參考[查詢設計與驗證](decisions.md)。

可在新建示範資料上執行以下讀取範例。

```sh
curl -fsS 'http://127.0.0.1:5186/api/topics'
curl -fsS 'http://127.0.0.1:5186/api/stories?topic=3'
curl -fsS 'http://127.0.0.1:5186/api/stories/5'
curl -fsS 'http://127.0.0.1:5186/api/bottles/5'
curl -fsS 'http://127.0.0.1:5186/api/bottles/5/detail'
curl -fsS 'http://127.0.0.1:5186/api/makers/3'
curl -fsS 'http://127.0.0.1:5186/api/makers/1/detail'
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
| POST | `/desk/topic`、`/desk/reorder` | 編輯既有分類需傳 revision。排序傳 listVersion 及完整、不重複的 ids。版本衝突回傳 409 |
| GET | `/desk/{section}`、`/desk/{section}/edit`、`/desk/{section}/edit/{id}` | section 可為 bottles 或 makers |
| POST | `/desk/{section}/save` | multipart/form-data，Upload 可選。ResetImage 可移除舊圖。單檔上限 5 MiB，請求上限 6 MiB。 |
| POST | `/desk/{section}/listing` | 傳入 id、revision、listed 變更上下架狀態 |
| GET | `/desk/media/{id}` | 編輯者可預覽尚未公開的上傳圖 |


新增文章、酒廠與商品使用表單提供的 `IdempotencyKey`。成功新增可從回應的 `X-Created-Id` 取得 ID，辨識為同一操作時另帶 `Idempotency-Replayed: true`，同碼異內容回傳 409。文章已排程發布後再提交原始新增表單，仍會回傳原 ID。詳見[交易測試](stage-13.md)及[排程到期後的重送](stage-14.md)。
