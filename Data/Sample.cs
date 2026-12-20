using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

public static class Sample
{
    public static async Task Initialize(Journal db, DateTime now)
    {
        // An existing file may have a newer schema even if it has no application tables.
        if (File.Exists(db.Database.GetDbConnection().DataSource))
            await Upgrade.ReadSupportedVersion(db);
        await db.Database.EnsureCreatedAsync();
        await using var transaction = await db.Database.BeginTransactionAsync();
        // Recheck under the SQLite write lock before touching business data.
        var version = await Upgrade.ReadSupportedVersion(db);
        if (!await db.Topics.AnyAsync()) await SeedOriginal(db, now);
        await Upgrade.Apply(db, now, version);
        await transaction.CommitAsync();
    }

    private static async Task SeedOriginal(Journal db, DateTime now)
    {

        db.Topics.AddRange(
            new Topic { Id = 1, Name = "品飲筆記", Position = 1 },
            new Topic { Id = 2, Name = "釀造手記", Position = 2 },
            new Topic { Id = 3, Name = "產地散步", Position = 3 });
        db.Makers.AddRange(
            new Maker(1, "潮嶼蒸餾所", "東岸・海階台地", "從舊穀倉改建的熟成室，面朝太平洋。每年入冬，製桶師會沿著木板之間的細縫，一桶一桶記下空氣的濕度。", 2),
            new Maker(2, "青岫釀造室", "山城・茶園坡地", "茶園和蒸餾室只隔一條石階。季節更迭時，釀造師把剛採下的茶與柑橘皮分開浸泡，留下山裡短暫的花香。", 3));
        db.Bottles.AddRange(
            new Bottle(1, "潮汐・初桶", "威士忌", "蜜橙、烤杏仁、柔和的橡木尾韻。", 0, 1),
            new Bottle(2, "青岫・山柑", "琴酒", "杜松、青檸皮，尾段帶有一點白胡椒。", 1, 2),
            new Bottle(3, "海階・暮色", "威士忌", "烤吐司、熟梨與乾燥木質香氣。", 2, 1),
            new Bottle(4, "霧嶺・春摘", "琴酒", "白花香、春茶與清涼的薄荷。", 3, 2));

        void Add(int days, string title, string summary, string body, int topic, int bottle, int photo)
        {
            db.Stories.Add(new Story {
                Title = title, Summary = summary, Body = body, TopicId = topic, BottleId = bottle,
                Photo = photo, Stage = Stage.Published, PublishedUtc = now.AddDays(-days)
            });
        }

        Add(1, "一顆冰塊，改變一杯威士忌", "從第一縷橙皮香到最後一口木質尾韻，跟著冰塊融化的速度，讀懂杯中的變化。",
            "在窗邊擺一只厚底杯，放進一顆透明方冰。把酒沿著杯壁慢慢倒下，第一個浮出來的是烤杏仁的氣味。\n\n先別急著攪拌。等冰角慢慢變圓，把杯子稍微拿遠，原先藏在木頭後面的蜜橙氣息會更容易辨認。\n\n這一次我在筆記裡畫了三個小格，分別記下剛倒入、三分鐘後與十分鐘後的香氣。下一次換成小冰塊，便能看見自己偏好的那個瞬間。", 1, 1, 0);
        Add(4, "杜松之外，山柑的清香", "把一片青色果皮輕輕折起，聞見島嶼琴酒裡明亮的柑橘調。",
            "山柑的氣味從果皮開始。輕折果皮時散出的油霧很短暫，卻能讓人一下子記住那股青綠色的香氣。\n\n試著先聞杜松，再聞一片新鮮的柑橘皮。回到杯口時，原本混在一起的氣味有了前後次序，收尾還留著很淡的胡椒辛香。", 1, 2, 1);
        Add(8, "走進熟成倉，聽木桶呼吸", "同一批原酒，經過兩只木桶，如何走出不同的風味？",
            "靠窗的桶子先接到午後的陽光，走道底端則始終陰涼。倉管員把兩個不同位置的桶號抄在一起，準備下一次對照。\n\n這回兩份樣品的顏色接近，聞起來卻各有方向。第一杯像剛烤好的吐司，第二杯多了一點熟梨。桶齡、過去裝過什麼和存放的位置，都值得寫進同一張紀錄表。", 2, 3, 2);
        Add(12, "山霧散去，春茶入酒", "沿著茶園的小徑，拜訪藏在晨霧裡的青岫釀造室。",
            "清晨六點，山脊先亮起一條細線。茶園下方的屋子已經開了窗，長桌上攤著兩個竹篩，一邊是新鮮的葉子，一邊則是昨天的樣本。\n\n釀造師把兩份茶樣分開，逐一記下花香和青味出現的時間。春摘這一批最後保留了白花的前調，讓薄荷般的清涼感留在尾端。", 3, 4, 3);
        await db.SaveChangesAsync();
    }
}
