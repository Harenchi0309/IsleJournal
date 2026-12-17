# 嶼釀的技術決策

第七階段回顧。這份紀錄由 AI 協助整理，將現有程式和共同討論的方案分開。下列理由包含開發者在複習時提出的判斷，無法據此推定最初的實作過程。

## 01　酒廠下架時保留商品狀態｜已實作

[Journal.cs](../Data/Journal.cs) 的 `PublicBottles` 同時檢查酒款和酒廠是否上架。假設 A、B 上架，C、D 下架，酒廠停業後再開放，應只看見 A、B。批次改寫商品狀態容易丟失這個差異，還要逐筆更新。

代價是公開查詢都要考慮酒廠狀態。實際效能要看查詢計畫和資料量。驗證時除了列表，也要檢查單筆 API、文章關聯與[圖片存取](../Program.cs)。

## 02　列表和詳情分開回傳｜提案

目前 [API](../Program.cs) 直接回傳酒款實體，`Revision` 已有 `JsonIgnore`。建議在 `ToListAsync()` 前用 `Select` 明列公開欄位，避免新增內部欄位時意外公開。

- 列表暫定保留 `Id、Name、English、Kind、Notes、Photo、Label、MakerId、ImageId、Abv、Volume`。
- 詳情另含 `Process、Nose、Palate、Finish、Pairing`。兩者都不需要 `Listed` 和 `Revision`。

這會增加兩種回傳格式的維護成本。先完成搜尋遷移，再縮減列表，避免製程或風味關鍵字失效。

## 03　先搜尋再分頁｜提案

[Catalog.vue](../Client/src/Catalog.vue) 現在搜尋整份清單，涵蓋酒款、製程、風味、酒廠名稱和產區。只搜尋當頁會漏掉其他頁的命中結果。

建議後端在公開資料上先篩選。代價是輸入時可能連續發送請求，前台要避免舊回應蓋掉新結果。用只出現在第二頁酒款製程裡的字測試，搜尋後第一頁應能找到它。

## 04　頁碼分頁與穩定排序｜提案

前台目前每頁 6 筆。後端方案先對篩選後的查詢執行 `CountAsync()`，再依指定欄位排序，以唯一的 `Id` 打破平手，最後 `Skip((page - 1) * pageSize).Take(pageSize)`。限制 `page >= 1`、`1 <= pageSize <= 100`。

回傳 `items、totalCount、page、pageSize、totalPages`。例如 25 筆每頁 12 筆，第 3 頁應有 1 筆。頁碼方便跳頁，但深頁成本較高，跨請求有增刪時仍可能重複或漏項。

## 05　保留舊 API，分批遷移｜已選方案 B，尚未實作

[App.vue](../Client/src/App.vue) 目前依賴 `GET /api/bottles` 回傳陣列。暫定新增 `GET /api/bottles/search`，先讓圖鑑改用分頁結果。兩個入口共用 `PublicBottles`，降低公開條件不一致的風險。

代價是暫時維護兩種格式。逐一確認首頁、酒廠頁和推薦酒款的資料來源。驗收時在 Network 確認進圖鑑不會同時抓全量和分頁資料，再評估移除舊入口。

## 06　依收藏 ID 查詢｜提案

從 `localStorage` 的 `isle.favorites` 讀取 ID，去重後每批最多 100 筆。後端也要限制數量，從 `PublicBottles` 搭配 `Contains` 查詢。300 個不同 ID 需 3 次請求，合併後再整體排序。

這能避免為少量收藏下載完整目錄。多批請求可能部分失敗，應提示重試，保留尚未取得的收藏紀錄。

## 07　下架時隱藏收藏，保留 ID｜現行行為，決定沿用

[Catalog.vue](../Client/src/Catalog.vue) 用收藏 ID 篩選公開清單。酒款暫時消失時不清除 ID，重新公開後就能再顯示。代價是永久刪除的項目可能留下無效 ID。驗證時要分別檢查收藏畫面與瀏覽器儲存內容。
