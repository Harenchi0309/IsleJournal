# 第九階段開發心得 · 失效的分類網址為什麼會讓文章消失？

[作品首頁](../README.md) · [第八階段的發現](stage-8.md) · [StoryList.vue](../Client/src/StoryList.vue) · [瀏覽器測試](../tests/entry_flow.cjs)

在第八階段收尾時，AI 協助檢查分享網址，發現一個容易誤判的情境。開啟 `/stories?topic=99999`，前台顯示「尚無公開文章。」按一下「全部」，7 篇文章又出現了。

這次我先提出第一版 `watch` 程式碼，再依照 AI 的 Code Review 提出第二版網址處理方式。AI 負責整合、撰寫回歸測試、執行驗證及協助整理筆記。以下引文摘自當時的回答。

## 從畫面回頭追資料

| 檢查位置 | 舊版看到的結果 |
| --- | --- |
| `GET /api/stories` | HTTP 200，共 7 篇文章 |
| `GET /api/topics` | HTTP 200，公開分類 ID 為 1、2、3 |
| `selectedTopicId` | 從網址讀到 99999 |
| `articles` | 用 99999 篩選，得到空陣列。沒有任何分類按鈕被選取 |

問題出在前端信任了網址裡的 ID。**篩不到文章有兩種可能，分類已失效，或分類有效但暫時沒有文章。** 要區分這兩種情況，需要查公開分類清單。這也解釋了為什麼不能看到 `articles.length === 0` 就自動清除篩選。

## 第一版與 Code Review

> 會選擇用 **`watch`** 來監聽「分類載入狀態」與「分類清單」，等到分類 API 確實載入完成（`ready`）後，才進行驗證與修正

第一版用 `topics.some(...)` 判斷 ID 是否存在，不存在就重用 `selectTopic(0)`。保留 `immediate: true`，讓分類早於文章回來時，元件一建立就能驗證。

Code Review 在記憶體裡模擬後，發現兩個遺漏。

1. **數字轉換丟失了資訊。** `Number('abc') || 0` 會得到 0。第一版的 `if (!selectedTopicId.value) return` 也會跳過 `?topic=0` 和 `?topic=`。畫面雖然顯示全部，失效參數仍留在網址。
2. **舊的網址更新函式會清掉其他資訊。** 原本用 `location.pathname + query` 重建網址。呼叫 `selectTopic(0)` 會把 `/?topic=99999&from=demo#journal` 改成 `/`，連來源參數和頁內錨點都消失。

## 第二版怎麼改

> 我會用 new URL(window.location.href) 取得完整網址，透過 url.searchParams.has('topic') 判斷是否有指定分類。如果有指定但分類 ID 無效，就呼叫 selectTopic(0)，並在 selectTopic 裡使用 url.searchParams.delete('topic') 及 history.replaceState(null, '', url)，這樣就能保留其他參數和錨點，這樣理解對嗎？

整合時把工作分成三部分。

- `computed` 只計算要顯示的文章。分類載入中、失敗或重試時先顯示全部文章。
- `watch` 在分類就緒後才驗證網址。缺少 `topic` 時不處理，指定了失效分類才重置。分類 API 失敗時仍保留分享網址，讓重試有機會恢復原選擇。
- `selectTopic` 統一更新選取狀態與網址。切換分類用 `set`，回到「全部」用 `delete`。AI 整合時沿用 `history.state`，保留目前瀏覽紀錄的附加資料。

以首頁為例，修正後的網址會是 `/?from=demo#journal`。整個過程不需要重新抓文章。

## 先讓測試失敗，再驗證修正

先在舊版執行新增的 `checkTopicUrls`。第一個案例預期有 7 個文章連結，實際拿到 `[]`，測試失敗。整合第二版後，用相同測試和暫存 SQLite 重跑，前端建置與 13 組 Chrome 檢查均通過。

| 回歸情境 | 實測結果 |
| --- | --- |
| `/stories` 的 `topic` 為 `99999`、`abc`、`0` 或空字串 | 回到「全部」，清除參數，文章連結及順序與 API 一致 |
| 模擬分類 API 回傳有效的 99999，沒有文章屬於它 | 保留選取和網址，正確顯示 0 篇 |
| 首頁失效網址遇到分類 API 500 | 失敗時保留原網址。重試只請求一次分類，成功後才移除失效 ID |
| 首頁選取分類再按「全部」 | 兩次操作都保留 `from=demo` 和 `#journal` |
| 首頁和專欄頁使用有效分類，遇到延遲、斷線再恢復 | 暫時顯示全部，重試成功後恢復篩選 |

舊的首頁重試測試曾預期按「全部」後連 `#journal` 都消失。這次同步更新預期，明確檢查錨點保留。

### 額外對照實驗

另一個問題是 `immediate` 是否真的有用。AI 以 Vue 的響應式函式和模擬網址，在記憶體中讓分類一開始就處於 `ready`，用兩篇測試文章比較。關閉 `immediate` 時，99999 留在網址裡，結果為 0 篇。開啟後立即回到全部 2 篇。這是單次對照實驗，沒有更動工作目錄中的元件，也沒有算入上面的 13 組瀏覽器檢查。

重跑瀏覽器測試可依照 [README 的驗證方式](../README.md) 啟動本機示範網站，使用初始資料執行 `node tests/entry_flow.cjs`。
