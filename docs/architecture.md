# 系統架構與資料關聯

[作品首頁](../README.md) · [API 對照](api.md) · [貢獻與素材](credits.md)

## 一個網站，兩種介面

ASP.NET Core 提供 Vue 建置產物、公開讀取端點和 Razor 編輯頁面。公開查詢和管理表單共用 EF Core 模型，管理表單在伺服器端檢查編輯身分、欄位與修訂編號。

```mermaid
flowchart LR
    Visitor["讀者"] --> Gate["年齡確認"]
    Gate -->|已滿 18 歲| Vue["Vue 3 前台"]
    Gate -->|未滿 18 歲| Orchard["黑熊果園與站內音樂"]
    Editor["示範編輯"] --> MVC["Razor 與 Bootstrap"]
    subgraph Host["ASP.NET Core 10"]
        Assets["靜態資源"] --> Vue
        Vue -->|GET| Read["JSON 與公開圖片"]
        Vue -->|POST 收藏 ID 查詢| Read
        MVC -->|表單| Auth["Cookie、角色與防偽驗證"]
        Auth --> Desk["文章與分類控制器"]
        Auth --> Catalog["商品與酒廠控制器"]
        Catalog -->|上傳| Image["SkiaSharp 解碼與重編碼"]
        Read --> EF["Journal / EF Core"]
        Desk --> EF
        Catalog --> EF
        Image --> EF
        Timer["Publisher 每 5 秒檢查"] --> EF
    end
    EF --> DB[("SQLite")]
```

[啟動與路由](../Program.cs)限定本機迴路位址。只有設定 `ISLE_DEMO=1` 時，訪客才能透過示範登入取得 Editor 角色。關閉示範模式後，舊編輯 Cookie 無法繼續授權。Data Protection 金鑰保存在本機目錄，未另設金鑰靜態加密。這套登入流程適合在個人電腦展示，公開服務需另設帳號與存取政策。

## ER 圖

以下列出影響查詢與狀態的主要欄位。完整定義見 [Data/Journal.cs](../Data/Journal.cs)。實線代表資料庫外鍵，虛線代表透過 ImageId 查找的選用圖片。圖片欄位沒有外鍵或唯一索引，由控制器維護替換與移除。

```mermaid
erDiagram
    Topics ||--o{ Stories : "歸類"
    Makers ||--o{ Bottles : "生產"
    Bottles o|--o{ Stories : "可被文章推薦"
    Images o|..o{ Makers : "酒廠照片"
    Images o|..o{ Bottles : "商品照片"
    Topics {
        int Id PK
        string Name UK
        int Position
        int Revision
        bool Active
    }
    Stories {
        int Id PK
        int TopicId FK
        int BottleId FK "可空"
        string Title
        int Photo
        int Stage
        datetime DueUtc
        datetime PublishedUtc
        int Revision
    }
    Makers {
        int Id PK
        string Name
        string Region
        bool Listed
        string ImageId
        int Revision
    }
    Bottles {
        int Id PK
        int MakerId FK
        string Name
        string Kind
        double Abv
        int Volume
        bool Listed
        string ImageId
        int Revision
    }
    CreateReceipts {
        string Editor PK
        string Operation PK
        string RequestKey PK
        string Fingerprint
        int ResultId
    }
    Images {
        string Id PK
        blob Bytes
    }
```

[CreateReceipts](../Data/EditorWrite.cs) 的前三欄組成複合主鍵。Operation 決定 ResultId 指的是文章、酒廠或商品，因此沒有單一資料表外鍵。操作紀錄與新增資料一起提交，目前不自動清除。

[分類管理](../Controllers/DeskController.cs)改名與啟停使用單筆 Revision。排序時用按分類 ID 排列的 ID 與版本配對核對清單，另以送出的 ID 順序決定新位置。比對與寫入在同一筆 SQLite 交易完成，位置變動的分類會遞增版本。新增分類也在交易內取得末位，避免兩筆新增使用相同位置。

## 編輯到發布

以「霧嶺，銅壺裡的麥芽香」為例，文章屬於一個分類，可選擇推薦一款酒。讀者看到哪些內容，由幾個彼此獨立的條件決定。

| 狀況 | 文章 | 關聯商品及其上傳圖 |
| --- | --- | --- |
| 已發布、分類啟用、酒廠與商品上架 | 顯示 | 顯示 |
| 草稿、未到期排程或下架文章 | 隱藏 | 仍依酒廠與商品狀態顯示於圖鑑 |
| 停用分類 | 隱藏，已設定的排程仍執行 | 圖鑑不受影響 |
| 下架酒廠或商品 | 已發布且分類啟用的文章保留正文 | 隱藏，列表及詳情的關聯值均為 null |

1. [編輯表單](../Controllers/DeskController.cs)按台北時間接收排程並轉存 UTC。草稿可留在停用分類。排程或發布時必須選擇啟用分類。
2. [Publisher](../Data/Journal.cs)啟動時及每五秒檢查到期排程。SQLite 用同一個條件更新將符合的 Scheduled 改成 Published，寫入實際發布時間、清除到期時間，並遞增 Revision。停機期間到期的文章於重啟後補發。
3. 已發布文章直接修訂會保留原發布時間。舊表單若遇到排程已發布或其他編輯已存檔，修訂編號不符時會提示重新載入。商品與酒廠同樣檢查修訂編號。
4. [商品與酒廠管理](../Controllers/CatalogController.cs)保留個別商品的上架值。酒廠重新上架時，先前自行下架的商品會繼續隱藏。文章內文屬於編輯撰寫的純文字，系統不會自動改寫其中提及的酒款名稱。

## 圖片與資料保存

[Picture.cs](../Data/Picture.cs)比對副檔名及實際格式，檢查檔案大小與像素上限，同時最多執行兩個解碼作業。圖片校正方向後長邊最多 2048 像素，透明處以白底呈現。資料庫只保存轉出的 JPEG。公開圖片端點會檢查是否仍有公開項目使用該圖，後台則可預覽已下架資料的照片。

首次啟動由 [Sample.cs](../Data/Sample.cs)建立種子資料，[Upgrade.cs](../Data/Upgrade.cs)在交易內依 SQLite 的 `user_version` 升級至 V5。V1 升級針對預期的原始種子結構設計，遇到不同的酒廠、商品編號組合會中止。這套升級程式只適用於嶼釀的本機版本。

## 驗證界線

[整合測試](../tests/local_flow.py)在暫存目錄啟動 Release 版服務，用 HTTP 操作真實表單和 API。從新建的示範資料製造 V1、V2、V3、V4 測試資料庫，升級後比對既有欄位、外鍵和資料筆數。另驗證重新啟動、舊 Cookie、分類排序、草稿與到期排程、舊版表單、圖片更新和上下架連動。

[瀏覽器測試](../tests/entry_flow.cjs)涵蓋進站分流、確認前的請求、停用儲存、深層連結、減少動態效果、手機導覽、長標題及分類篩選。觸控手勢及音色仍需實機驗收。可從首頁依序測試小卡左右切換、SCROLL、七格蜂巢、圖鑑篩選與詳情返回。
