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
