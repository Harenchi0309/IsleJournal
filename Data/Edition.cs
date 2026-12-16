namespace IsleJournal.Data;

internal static class Edition
{
    public static void Add(Journal db, DateTime now, int[] topics)
    {
        db.Makers.Add(new Maker(3, "霧嶺蒸餾所", "台灣・宜蘭", "穿過山霧，銅製蒸餾器裡留著麥芽與橡木的暖香。", 4) {
            English = "MIST RIDGE", Heading = "山谷裡的兩座銅壺",
            History = "沿著宜蘭溪谷往上走，深色屋頂後方露出一截紅銅。霧嶺的兩座蒸餾器，一座矮胖，一座細長。酒廠在試驗室保留了歷年的樣品，記錄不同切酒時機留下的果香。\n\n倉庫的木架依桶型分成兩列。靠窗是波本桶，內側是雪莉桶。兩款代表作使用相同的麥芽配方，卻各有一種顏色。",
            Technique = "壺式蒸餾", Ingredient = "大麥麥芽" });
        db.Makers.Add(new Maker(4, "晴丘酒莊", "台灣・台中", "順著葡萄藤走向山丘，晚風捎來成熟果實的氣息。", 5) {
            English = "SUNLIT HILLS", Heading = "向陽坡地的黑后葡萄",
            History = "晴丘的葡萄園坐落在台中緩坡。東側先迎到晨光，西側有樹帶擋住午後的熱風，果農依坡向分開採收。\n\n酒莊讓不同地塊的葡萄先各自發酵，經過冬天的試飲，再決定當年的調配比例。",
            Technique = "小槽分區發酵", Ingredient = "黑后葡萄" });
        db.Makers.Add(new Maker(5, "雪川酒造", "日本・新潟", "雪融成水，冬日的米香在杉木梁下慢慢甦醒。", 6) {
            English = "SNOW RIVER", Heading = "雪下的杉木酒藏",
            History = "新潟入冬後，雪川酒造才迎來最忙碌的日子。屋簷下的杉玉剛換上新綠，木門後的蒸米已經冒起白煙。\n\n酒藏把一部分空間保留為傳統麴室。透過翻動米粒與控制濕度，藏人讓每盤米麴都能均勻生長。",
            Technique = "低溫發酵", Ingredient = "酒米與米麴" });
        db.Makers.Add(new Maker(6, "麥浪工坊", "台灣・台南", "從一束麥穗開始，尋找啤酒泡沫下的柑橘尾韻。", 7) {
            English = "GOLDEN TIDE", Heading = "海風經過的麥田",
            History = "麥浪工坊從台南一間小穀倉開始。長窗面向田地，工作檯上總有幾只裝著當季香料的玻璃罐。\n\n工坊以小批次釀造記錄每一季的風味。夏季以小麥和柑橘為主角，留下綿密泡沫與淡金酒色。",
            Technique = "小批次釀造", Ingredient = "小麥與大麥" });
        db.Makers.Add(new Maker(7, "島嶼酒室", "台灣・花蓮", "沿著杯中的琥珀色，讀一段島嶼的風土故事。", 2) {
            English = "ISLAND CELLAR", Heading = "把山林收進玻璃瓶",
            History = "島嶼酒室在花蓮海岸與山腳之間。工作桌一側擺著杜松子，另一側則是依採收月份整理的馬告、柚皮和香草。\n\n每一種植物都分開試蒸。調香師用滴管反覆比較比例，留下清楚的杜松輪廓，再讓柑橘與辛香收尾。",
            Technique = "植物分批蒸餾", Ingredient = "杜松子與馬告" });
        db.Bottles.Add(new Bottle(5, "霧嶺 12 年單一麥芽", "威士忌", "麥芽在銅壺中蒸餾兩次，再交給白橡木桶。先是烤梨與香草，稍放片刻，杯底浮起一絲堅果香。", 4, 3) {
            English = "Mist Ridge · 12 Year Old", Label = 0, Abv = 46, Volume = 700,
            Process = "波本桶熟成", Nose = "蜂蜜、熟梨、香草莢", Palate = "奶油太妃糖與烤杏仁，質地圓潤",
            Finish = "橡木與細緻的肉桂辛香", Pairing = "烤布蕾、鹽烤堅果" });
        db.Bottles.Add(new Bottle(6, "晴丘 紅韻", "葡萄酒", "黑后葡萄在午後採收，連皮發酵留下微酸的紅果風味。經過短期桶陳，單寧柔和，仍留著野莓的清新。", 5, 4) {
            English = "Sunlit Hills · Cuvée Rouge", Label = 1, Abv = 13.5, Volume = 750,
            Process = "法國橡木桶 9 個月", Nose = "黑櫻桃、紫羅蘭", Palate = "酸櫻桃與黑莓，細緻單寧",
            Finish = "可可與一抹黑胡椒", Pairing = "香煎鴨胸、燉牛肉" });
        db.Bottles.Add(new Bottle(7, "雪川 純米吟釀", "清酒", "以雪融水和當地酒米低溫發酵，香氣輕盈。清爽的梨香過後，細細的米甜在舌尖留下柔和弧線。", 6, 5) {
            English = "Snow River · Junmai Ginjo", Label = 2, Abv = 15, Volume = 720,
            Process = "精米步合 55%", Nose = "白桃、青梨、白花", Palate = "淡淡米甜，酸度明亮",
            Finish = "乾淨俐落的礦物感", Pairing = "干貝、鹽烤白身魚" });
        db.Bottles.Add(new Bottle(8, "麥浪 夏日小麥", "啤酒", "未過濾的小麥啤酒帶著淡淡雲霧。橙皮和芫荽籽在煮沸結束前入鍋，讓麥香多了一點清亮的尾音。", 7, 6) {
            English = "Golden Tide · Wheat Ale", Label = 3, Abv = 5, Volume = 330,
            Process = "上層發酵", Nose = "柳橙皮、丁香", Palate = "細緻泡沫與柔軟麵包香",
            Finish = "微苦的柑橘皮", Pairing = "香草烤雞、炸魚" });
        db.Bottles.Add(new Bottle(9, "島嶼 森林琴酒", "琴酒", "以杜松子作底，疊上馬告與新鮮柑橘皮。松針的冷冽和山林草木的清香，沿著舌尖慢慢展開。", 2, 7) {
            English = "Island Cellar · Forest Gin", Label = 4, Abv = 43, Volume = 500,
            Process = "草本浸漬再蒸餾", Nose = "杜松子、檸檬皮", Palate = "馬告與青綠草本",
            Finish = "乾爽的松木香氣", Pairing = "煙燻鮭魚、柑橘沙拉" });
        db.Bottles.Add(new Bottle(10, "霧嶺 夜航雪莉桶", "威士忌", "深琥珀色來自雪莉桶，果乾、黑巧克力與甜香料慢慢交疊。與同廠的波本桶酒款並排，最能看見木桶留下的痕跡。", 4, 3) {
            English = "Mist Ridge · Night Voyage", Label = 5, Abv = 48, Volume = 700,
            Process = "歐洲橡木雪莉桶", Nose = "無花果乾、黑糖", Palate = "黑巧克力與燉李子",
            Finish = "丁香與焙茶的微澀", Pairing = "熟成起司、黑巧克力" });
        db.Stories.Add(new Story {
            Title = "霧嶺，銅壺裡的麥芽香", TopicId = topics[2], BottleId = 5, Photo = 4,
            Stage = Stage.Published, PublishedUtc = now.AddHours(-1),
            Summary = "在宜蘭的晨霧中，跟著一批麥芽從銅壺走向木桶。",
            Body = "沿著溪流走進霧嶺，最先聽見的是穀粒落入磨麥機的聲音。清晨的陽光從高窗斜落，兩座銅壺的影子把地板一分為二。\n\n## 銅管裡的回程\n抬頭看壺頸，有一段向上揚起的管線。蒸氣在這裡冷凝，有些液滴重新落回壺裡。師傅指著那個彎角說，蒸餾所想留下的清亮果香，就和這段緩慢的回程有關。\n\n## 同一批原酒，兩種顏色\n倉庫裡，兩只木桶並肩而立。白橡木把蜂蜜和香草留給第一杯，雪莉桶則在第二杯裡畫下果乾與可可的深色線條。回到門外時，空氣裡仍有一點剛出爐麵包的氣味。" });
        db.Stories.Add(new Story {
            Title = "陽光落進葡萄園", TopicId = topics[0], BottleId = 6, Photo = 5,
            Stage = Stage.Published, PublishedUtc = now.AddHours(-2),
            Summary = "沿著同一列葡萄藤，尋找午後陽光留在果皮上的線索。",
            Body = "迎著晨光走上葡萄園，靠東的葉片已經乾了，另一側還掛著露水。隔著一條小徑，同一串黑后葡萄也能有兩種表情。\n\n## 咬一顆向陽的果實\n果農把剛採下的兩顆葡萄遞到手裡。向陽的一顆甜香明顯，藏在葉底的那顆多了一點清脆的酸。採收時要留下多少葉蔭，是酒莊每年都得重新回答的問題。\n\n## 等待果皮說話\n酒窖的發酵槽裡，果皮聚在液面上。輕輕壓下去時，紅色的果汁漫過木板，空氣裡像是剛打開一罐酸櫻桃果醬。這份酸香，後來也留在晴丘的紅酒裡。" });
        db.Stories.Add(new Story {
            Title = "雪季裡的清酒工藝", TopicId = topics[1], BottleId = 7, Photo = 6,
            Stage = Stage.Published, PublishedUtc = now.AddHours(-3),
            Summary = "從木盤裡的一粒蒸米，認識雪國酒藏的冬日節奏。",
            Body = "十二月的雪川，屋簷上的積雪吸走了街道的聲音。推開酒藏厚重的木門，白色蒸氣夾著熱米的甜味迎面而來。\n\n## 麴室裡的溫度\n藏人把蒸米攤平，手掌慢慢穿過米粒。靠近木盤中央的位置比較暖，邊緣較涼。把兩側翻到中間，是這個冬天每天重複的動作。\n\n## 一滴梨香\n隔壁的發酵槽安靜得多。靠近槽邊，細小的氣泡帶來淡淡梨香。窗外的雪又厚了一層，酒藏裡的日子則用米粒的觸感與香氣來計算。" });
    }
}
