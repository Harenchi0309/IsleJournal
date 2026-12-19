# 第十二階段開發心得 · 兩位編輯都讀到第 3 版，最後誰的修改會留下？

[作品首頁](../README.md) · [文章模型](../Data/Journal.cs) · [文章儲存](../Controllers/DeskController.cs) · [商品與圖片儲存](../Controllers/CatalogController.cs)

兩位編輯各按一次儲存，最後文章版本是 4。光看這個數字，能確定第二位編輯被擋下來嗎？

實驗發現，移除版本檢查後，兩個人都可能儲存成功，最後版本一樣是 4。因為兩邊都從 3 加到 4。要判斷有沒有覆蓋，還需要比對 SQL 的更新條件、受影響筆數、例外，以及重新連線讀到的內容。

我在 12.1 提出了對版本比對的理解，並指定接下來要驗證的衝突情境。AI 協助審查、撰寫與執行測試、整理 SQL 和實測結果。這一階段保留現有網站的寫入邏輯，移除屬性、強制寫入失敗及縮短逾時等操作都只在暫存環境進行。

## 五個實驗怎麼讀

| 情境 | 主要觀察 | 可重跑的測試 |
| --- | --- | --- |
| 12.2　兩人同時改標題 | 兩邊都通過表單檢查後，SQL 仍須核對原始版本，否則後寫的標題會覆蓋前一筆 | [雙人編輯](../tests/story_concurrency.py) |
| 12.3　兩個服務同時發布 | 每輪一方更新 1 筆，另一方更新 0 筆。後者沒有例外，因為已沒有符合發布條件的文章 | [雙排程](../tests/publisher_concurrency.py) |
| 12.4　人工改期遇到自動發布 | 編輯先完成時，新時間尚未到期。排程先完成時，編輯讀到的版本已失效 | [排程與編輯](../tests/publisher_editor.py) |
| 12.5　兩位編輯同時換圖 | 版本衝突可能出現在主資料更新或舊圖刪除。須核對圖片 ID 與實際位元組 | [商品與酒廠](../tests/catalog_concurrency.py) |
| 12.6　寫入鎖定或交易中斷 | 同樣是儲存失敗，SQLite 錯誤 5 和 19 的原因不同。故障解除後才由測試腳本重新儲存 | [鎖定與回滾](../tests/sqlite_failure.py) |

### 驗證範圍

先依 README 完成 .NET 10 建置，保留本機 NuGet 快取。從專案根目錄以 `python3 -B tests/story_concurrency.py` 開始，其他腳本換成表中檔名即可。每支腳本在獨立暫存目錄編譯所需程式，並建立自己的 SQLite 檔案。

雙排程測試會同步放行兩條命令，編輯衝突則刻意控制先後順序，讓兩邊都讀到舊版本。這些測試驗證資料寫入與復原，沒有涵蓋多台主機、真實瀏覽器同時送出表單，或故障時使用者實際看到的 HTTP 回應。

## 12.1　兩次檢查保護不同的時間範圍

討論時我提出的判斷如下。

> 前面的 `if` 只能擋掉「拿舊頁面慢慢填、後來才送出」的單人／非同步衝突；真正能擋掉「兩個請求同時抵達」的最後一道防線，是 `[ConcurrencyCheck]` 在 SQL `WHERE` 條件裡做的原子性比對

Code Review 補充了時間點的差異。即使是多人編輯，只要 A 在 B 的儲存請求讀取文章前已經提交，B 的表單版本就會與資料庫版本不同，控制器的 `if` 已能發現。需要第二層檢查的情境是兩邊都已讀到第 3 版，A 在 B 寫入前才提交第 4 版。

## 12.2　同時編輯同一篇文章

AI 在兩個暫存目錄分別編譯目前的 Journal 模型，以及只移除 Story.Revision 上 `[ConcurrencyCheck]` 的副本。每組用兩個獨立 DbContext，確保雙方先讀取版本 3 並通過模擬的表單版本檢查，再依次提交 A、B。第三個 DbContext 重新讀取結果。這是固定寫入順序的 EF Core 實驗，沒有發送並行 HTTP 請求或測試 SQLite 鎖定。

兩人都改標題時，以下是 B 的實際 SQL。兩組的 @p0 為 4、@p1 為 B、@p2 為 1。啟用檢查時 @p3 是讀取時的原始版本 3。

```sql
-- 啟用檢查
UPDATE "Stories" SET "Revision" = @p0, "Title" = @p1
WHERE "Id" = @p2 AND "Revision" = @p3
RETURNING 1;

-- 移除檢查
UPDATE "Stories" SET "Revision" = @p0, "Title" = @p1
WHERE "Id" = @p2
RETURNING 1;
```

| A 改標題為 A，B 隨後儲存 | B 的結果 | 最終標題 | 最終內文 | Revision |
| --- | --- | --- | --- | ---: |
| 有檢查，B 改標題 | DbUpdateConcurrencyException | A | Original body | 4 |
| 無檢查，B 改標題 | 成功 | B | Original body | 4 |
| 有檢查，B 改內文 | DbUpdateConcurrencyException | A | Original body | 4 |
| 無檢查，B 改內文 | 成功 | A | B body | 4 |

有檢查時，B 預期更新一筆，實際更新零筆。網站的 Persist 會捕捉這個例外並提示重新開啟。沒有檢查時，B 只改內文的 SQL 只更新 Body 和 Revision，保留 A 的標題。兩人都從 3 算出 4，兩次成功儲存後版本仍停在 4。因此單看最終版本不足以判斷是否發生覆蓋。

先依 README 完成 .NET 10 建置，讓 NuGet 套件留在本機快取，再從專案根目錄執行 `python3 -B tests/story_concurrency.py`。腳本只在暫存測試中輸出合成資料的參數值。

## 12.3　兩個排程服務同時發布同一篇文章

AI 在暫存目錄編譯現有 [Publisher 與 PublishDue](../Data/Journal.cs)，同一程序內啟動兩個 Publisher，分別使用獨立的 DbContext 和 SQLite 連線。每輪只有一篇新文章到期，另有一篇未到期的對照文章。測試在兩個 UPDATE 即將執行時用 Barrier 同步放行。兩個測試時鐘刻意相差一秒，以便確認最後的發布時間屬於哪一方。

以下是攔截到的實際 SQL。Stage 的 1 表示 Scheduled，@p 為 2，表示 Published。各服務的 @p2 與 @now 都來自自己的同一次讀時。

```sql
UPDATE "Stories" AS "s"
SET "Stage" = @p,
    "PublishedUtc" = @p2,
    "DueUtc" = NULL,
    "Revision" = "s"."Revision" + 1
WHERE "s"."Stage" = 1 AND "s"."DueUtc" <= @now
```

最後一次執行共 10 輪。A 更新成功 7 次，B 成功 3 次，先後順序會變。每輪兩方的受影響筆數都是 1 和 0，沒有例外。第 1 輪 A 更新 1 筆，B 更新 0 筆，發布時間為 2026-01-01 12:00:00 UTC。第 6 輪 B 先成功，時間為 12:00:01 UTC。重新查詢確認每篇到期文章均為 Published、DueUtc 為 NULL、Revision 從 3 增至 4。每輪追加一次發布檢查都更新 0 筆。未到期文章維持 Scheduled 和版本 3。

與 12.2 的 SaveChangesAsync 不同，ExecuteUpdateAsync 直接執行條件更新。第一個寫入將狀態改為 Published，第二個更新便找不到符合 Scheduled 的資料。此處靠狀態和到期條件防止重複發布，Revision 遞增則讓先前開啟的編輯表單過期。測試只驗證單一 SQLite 資料庫的狀態轉換，沒有涵蓋寄信等外部操作。

完成 .NET 10 建置後可從根目錄執行 `python3 -B tests/publisher_concurrency.py` 重跑[雙排程實驗](../tests/publisher_concurrency.py)。

## 12.4　排程到期時，編輯也按了儲存

[實驗腳本](../tests/publisher_editor.py)在六份獨立暫存 SQLite 中，使用兩個 DbContext，直接呼叫 [DeskController.Save](../Controllers/DeskController.cs) 和排程使用的 [Journal.PublishDue](../Data/Journal.cs)。AI 用 EF Core 攔截器等到兩邊都準備好 UPDATE 才依序放行，確保人工編輯已通過表單版本檢查。這次控制提交順序，未測 HTTP 或資料庫鎖定。

每輪初始標題為 Original，狀態為 Scheduled，版本 3，於 12:00 UTC 到期。排程時鐘固定在 12:00:00，編輯時鐘為 12:00:01，方便分辨發布來源。編輯把標題改成 Edited，同時選擇改期、存草稿或立即發布。

### 改期案例的實際 SQL

```sql
UPDATE "Stories" AS "s"
SET "Stage" = @p,
    "PublishedUtc" = @p2,
    "DueUtc" = NULL,
    "Revision" = "s"."Revision" + 1
WHERE "s"."Stage" = 1 AND "s"."DueUtc" <= @now

UPDATE "Stories" SET "DueUtc" = @p0, "Revision" = @p1, "Title" = @p2
WHERE "Id" = @p3 AND "Revision" = @p4
RETURNING 1;
```

兩條命令各自綁定參數。排程將狀態從 1 更新為 2。人工改期的 @p0 是 13:00 UTC，@p1 是 4，@p2 是 Edited，@p3 是 1，@p4 是原始版本 3。改期前後都是 Scheduled，所以人工 SQL 沒有改寫 Stage。

| 先提交的一方 | 排程更新 | 人工儲存 | 最終標題 | 最終狀態 | 到期時間 UTC | 發布時間 UTC |
| --- | ---: | --- | --- | --- | --- | --- |
| 排程先行，人工三種操作各測一次 | 1 | 均觸發 DbUpdateConcurrencyException | Original | Published | NULL | 12:00:00 |
| 人工改期 | 0 | 成功 | Edited | Scheduled | 13:00:00 | NULL |
| 人工存草稿 | 0 | 成功 | Edited | Draft | NULL | NULL |
| 人工立即發布 | 0 | 成功 | Edited | Published | NULL | 12:00:01 |

六組都重新讀取資料庫，Revision 均為 4。排程先完成時，控制器捕捉例外並提示「文章已更新，請重新開啟以確認最新狀態。」人工先完成時，改期讓到期條件失效，另兩種操作讓狀態條件失效，排程回傳 0 且沒有例外。每次在 12:00:02 再執行一次發布檢查也都更新 0 筆。

先完成 .NET 10 建置，再從專案根目錄執行 `python3 -B tests/publisher_editor.py` 重跑。

## 12.5　兩位編輯同時換圖，舊圖會不會被誤刪？

AI 在各自的暫存 SQLite 中直接呼叫 [CatalogController](../Controllers/CatalogController.cs) 的 Save 或 Listing。兩個獨立 DbContext 都讀到版本 3，等雙方完成表單檢查與必要的圖片處理，停在 SaveChangesAsync 寫入前，再放行 A，等 A 提交後放行 B。這是可重現的交錯儲存，未測 HTTP 或同時爭用寫入鎖。

初始圖片為綠色，A、B 上傳同名的紅色和藍色合成 PNG，經 [Picture.Read](../Data/Picture.cs) 產生各自的 ID 與 JPEG。每次另開 DbContext 核對名稱、版本、上架狀態、公開商品筆數、圖片 ID、資料表筆數與 JPEG 位元組。

| A 先提交 | B 隨後嘗試 | 最後上架狀態 | Images 最後內容 |
| --- | --- | --- | --- |
| 編輯名稱 | 編輯名稱 | 上架 | 原圖 1 張 |
| 換圖 | 換圖 | 上架 | A 的新圖 1 張 |
| 重設圖片 | 換圖 | 上架 | 0 張，ImageId 為 NULL |
| 換圖 | 重設圖片 | 上架 | A 的新圖 1 張 |
| 下架 | 換圖 | 下架 | 原圖 1 張 |
| 換圖 | 下架 | 上架 | A 的新圖 1 張 |

商品和酒廠各測六組。全部由 A 成功，目標資料的 Revision 從 3 變成 4，另一筆關聯資料仍是 3。B 都觸發 DbUpdateConcurrencyException，控制器捕捉後提示「資料已變動，請重新開啟最新版本再操作。」沒有 B 的新圖殘留。

### 衝突可能出現在不同的 SQL

雙方都換商品圖片時，B 的第一條更新仍要求版本 3，影響零筆。這次 EF Core 尚未送出 B 的圖片刪除與新增。

```sql
UPDATE "Bottles" SET "ImageId" = @p0, "Name" = @p1, "Revision" = @p2
WHERE "Id" = @p3 AND "Revision" = @p4
RETURNING 1;
```

酒廠的命令順序不同。以下是 A 下架酒廠、B 換圖時，B 在同一交易內實際送出的命令。參數各自綁定。

```sql
DELETE FROM "Images"
WHERE "Id" = @p0
RETURNING 1;

UPDATE "Makers" SET "ImageId" = @p0, "Name" = @p1, "Revision" = @p2
WHERE "Id" = @p3 AND "Revision" = @p4
RETURNING 1;
```

此時舊圖仍在，B 先刪除舊圖，再因酒廠版本不符而失敗。紀錄只有 TransactionStarted 和 TransactionDisposed，沒有 TransactionCommitted。重新讀取後，原圖 ID 與位元組都保留，確認刪除沒有生效。若 A 已換掉舊圖，B 的 DELETE 就找不到舊圖，例外對應的實體是 CatalogImage，尚未執行酒廠更新。

版本檢查阻擋舊資料，交易讓同一次儲存的圖片與主資料一起成功或失敗。命令順序是這次觀察到的結果，測試主要驗證儲存結果。完成 .NET 10 建置後可執行 `python3 -B tests/catalog_concurrency.py` 重跑[實驗](../tests/catalog_concurrency.py)。

## 12.6　寫入鎖逾時與換圖中途失敗

AI 在臨時編譯的 Journal 模型中使用獨立 SQLite 連線。從專案根目錄執行 `python3 -B tests/sqlite_failure.py` 可重跑[實驗](../tests/sqlite_failure.py)。測試只在暫存檔設定一秒逾時，圖片用可比對的測試位元組，驗證範圍是 EF Core 寫入與交易，未經 HTTP 或圖片解碼。

| 情境 | 實際例外 | 新連線讀到的資料 |
| --- | --- | --- |
| A 修改商品後保持交易開啟，B 嘗試儲存 | 約 1.09 秒後 DbUpdateException，內層 SqliteException 5（SQLITE_BUSY，database is locked） | A 未提交的名稱不可見。A 主動回滾後仍為 Original、版本 3、舊圖 |
| 解除鎖定，以新 DbContext 重新讀取再儲存 | 成功 | Edited、版本 4、舊圖 |
| 換圖時強制最後一步失敗 | DbUpdateException，內層 SqliteException 19，延伸碼 1811（SQLITE_CONSTRAINT_TRIGGER） | Edited、版本 4、舊圖 ID 和位元組仍在，新圖沒有殘留 |
| 移除測試觸發器，重新讀取再換圖 | 成功 | Replaced、版本 5，只剩新圖，位元組符合預期 |

換圖時 EF Core 依序更新 Bottles、刪除舊 Images、插入新 Images。測試觸發器只有在交易內已看到版本 5、新 ImageId 和舊圖消失時，才用 RAISE(ABORT) 中止插入。ABORT 只中止該敘述，先前兩步也被撤銷，是因為整次 SaveChangesAsync 的交易未能提交。

[CatalogController.Persist](../Controllers/CatalogController.cs) 目前只特別捕捉 DbUpdateConcurrencyException。這兩種錯誤都不會進入該分支。後續可分別評估暫時忙碌時的提示、重新讀取和版本檢查，以及約束錯誤的紀錄。實驗中的重試由腳本明確執行，未新增網站自動重試。

## 下一步 · 從資料庫追到編輯畫面

查到舊圖還在，能證明交易保住了資料，但還不知道編輯是否看得懂失敗原因、能否保留未儲存的輸入。[分類儲存](../Controllers/DeskController.cs)目前會對所有 `DbUpdateException` 提示確認名稱是否重複。若實際原因是資料庫忙碌，改名也無法排除問題。

下一步優先在暫存環境經由 HTTP 重現這兩種失敗，記錄回應、畫面訊息及再次送出後的版本。先確認現況，再決定如何區分暫時忙碌、名稱重複和資料遭其他人修改。這些是待驗證事項。
