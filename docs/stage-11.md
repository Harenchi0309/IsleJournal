# 第十一階段開發心得 · 酒精濃度去哪了？

[作品首頁](../README.md) · [第十階段的發現](stage-10.md) · [共用驗證函式](../Client/src/api/isBottleCard.js)

## 11.1　HTTP 200，卡片卻顯示「威士忌 · %」

第十階段收尾時，AI 用 Chrome 攔截一次圖鑑搜尋回應，只移除第一款酒的 `abv`。正常 API 原本有回傳 46，這次是在模擬前後端資料格式不一致。

回應仍是合法 JSON。[useCatalog.js](../Client/src/composables/useCatalog.js) 的 `isPage()` 只檢查每張卡片的 ID、名稱和種類，所以整頁通過驗證。[BottleCard.vue](../Client/src/BottleCard.vue) 的 `{{ bottle.abv }}` 顯示空白，後面的百分號留在畫面上。因為沒有拋出錯誤，重試按鈕也沒出現。

### 我提出的修正

> 加上 `Number.isFinite(b.abv)`

這是我在討論時寫的第一版。

```js
function isPage(data, page) {
  return data?.page === page && data.pageSize === pageSize &&
    Number.isSafeInteger(data.totalCount) && data.totalCount >= 0 &&
    data.totalPages === Math.ceil(data.totalCount / pageSize) &&
    Array.isArray(data.items) && data.items.every(b =>
      Number.isInteger(b?.id) &&
      typeof b.name === 'string' &&
      typeof b.kind === 'string' &&
      Number.isFinite(b.abv))
}
```

### Code Review 與整合

AI 確認這個條件能保留 0 和小數，也能拒絕缺值、字串、`null`、`NaN` 和無限大。直接用 `if (!b.abv)` 會誤判 0。用 `typeof` 檢查數字則會放過 `NaN` 和無限大。

Code Review 另外提出兩點，由 AI 協助核對與實作。

1. **有限數值也可能超出範圍。** 例如 `Number.isFinite(150)` 會回傳 `true`。核對[後台表單](../Controllers/CatalogController.cs)的 `[Range(0,100)]` 後，前端也採用含兩端的 0 到 100。
2. **圖鑑與收藏收到相同的九欄 DTO。** 把單張卡片的格式檢查抽成 `isBottleCard()`。圖鑑繼續檢查分頁資訊，[收藏](../Client/src/favorites.js)另外檢查 ID 是否重複或未經請求，所有批次通過才快取。

只要一張卡片不合格，這次查詢就會進入既有的錯誤與重試流程。代價是其他正常卡片也暫時看不到，但能避免畫面上的商品數和分頁總數對不起來，也不會把缺值誤顯示成 0%。

### 實際驗證

| 檢查 | 結果 |
| --- | --- |
| 修正前先跑新增的 Chrome 測試 | 第一張卡片缺少 `abv`，預期不顯示卡片，實際仍顯示 6 張，測試失敗 |
| 修正後的圖鑑 | 分別模擬缺欄位、字串 `"46"`、`null`、−1 和 101，均顯示載入失敗。按重試只重送搜尋，第一張恢復 46% |
| 修正後的收藏 | 缺欄位和字串兩種回應都未被快取。按重試只重送收藏查詢，恢復 46%，本機收藏 ID 保留 |
| 單元測試 | 3 組通過，涵蓋 0、小數、100、無效值及逐一移除九個欄位。標準 JSON 無法直接表示 `NaN` 或無限大，因此用 JavaScript 測試 |

從專案根目錄執行 `node --test tests/bottle_card.test.mjs` 可重跑[單元測試](../tests/bottle_card.test.mjs)。[圖鑑與收藏回歸案例](../tests/catalog_flow.cjs)由 [Chrome 測試入口](../tests/entry_flow.cjs)執行，環境準備見 README。

## 11.2　十萬款酒，為什麼有索引還是慢？

這次由 AI 執行本機實驗，沒有修改正式資料表或索引。完成 Release 和 Vue 建置後，從專案根目錄執行 `python3 -B tests/catalog_benchmark.py` 可重跑[實驗](../tests/catalog_benchmark.py)。每組都使用新建的暫存 SQLite，保留 10 款示範酒，各增加 9,999 筆變體，共 100,000 款公開商品。測完自動清除。

### 本機實測

每個情境先暖機一次，再取 5 次本機 HTTP 請求的中位數，單位為毫秒。每次含計數、取頁及 JSON 解析，每頁 6 筆，使用預設推薦順序。五組回應逐一比對，總數、卡片與順序一致。

| 新增的實驗索引 | 第 1 頁 | 第 15,001 頁 | 琴酒 30,000 筆 | 搜尋「實驗批次」100 筆 | 資料庫 MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 無 | 23.35 | 59.60 | 18.79 | 135.62 | 29.01 |
| 只加名稱 | 23.93 | 60.57 | 19.42 | 135.50 | 32.02 |
| 分類＋推薦順序 | 82.51 | 131.41 | 12.56 | 191.59 | 31.11 |
| 上一組再加全站推薦順序 | 17.11 | 30.59 | 13.13 | 120.36 | 32.39 |
| 兩個推薦索引末尾都加 MakerId | 5.57 | 9.40 | 2.74 | 122.30 | 32.74 |

兩個推薦索引只收錄上架酒款，排序欄位依序為有上傳圖優先、有瓶身圖優先、Id 升冪。分類版在最前面多放 Kind。酒廠的上架條件仍由 JOIN 檢查。

### 讀懂查詢計畫

腳本擷取 EF Core 實際送出的兩條 SQL，用 Python SQLite 3.50.4 在同一資料庫重播，核對總數與 ID，再用 `EXPLAIN QUERY PLAN` 查看資料庫預計怎麼找資料。上表時間來自 API，計畫來自重播環境，兩者可能使用不同版本的 SQLite。

- `SCAN b` 代表循序掃描酒款表。搜尋只命中 100 筆，計數仍要檢查全部候選酒款。
- `SEARCH b USING INDEX bench_kind (Kind=?)` 能直接定位琴酒所在的區段，計數仍需檢查該區段。
- `SCAN b USING INDEX bench_order` 沿索引順序讀取，取頁時可省下另外排序。第 15,001 頁仍需跳過 90,000 筆。計數也要走完整個符合範圍的索引。
- `USE TEMP B-TREE FOR ORDER BY` 表示要額外建立排序用的暫存結構。只加分類索引時，不限分類的第一頁仍需額外排序，還改成沿分類索引掃描，實測反而變慢。

### 改善方向

兩個索引都放入 MakerId 後，檢查酒廠關聯時可直接從索引讀到該欄位，可能減少回查酒款表的成本。本次沒有分開計時兩條 SQL，尚不能把全部改善歸因於計數。這組多用 3.73 MiB，正式採用前還要量測寫入成本、不同上下架比例與濃度排序。

[關鍵字查詢](../Data/BottleSearch.cs) 將十個欄位串接、轉小寫再比對任意子字串。即使關鍵字刻意放在名稱，單欄名稱索引也無法直接定位這個運算結果。若搜尋是瓶頸，可另測預先整理搜尋文字與全文檢索，先確認中文、短詞、跨欄位及部分字串仍符合預期。這次的重複資料與單機循序請求不代表正式流量。
