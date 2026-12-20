using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal sealed class UnsupportedSchema(int version, int supported) : InvalidOperationException(
    $"資料庫版本 V{version} 超出本程式支援的 V{supported}，已停止啟動。請先備份，再使用相容版本開啟。");

internal static class Upgrade
{
    private const int SupportedVersion = 5;

    public static async Task<int> ReadSupportedVersion(Journal db)
    {
        var versions = await db.Database.SqlQueryRaw<int>("PRAGMA user_version").ToListAsync();
        var version = versions.Single();
        if (version > SupportedVersion) throw new UnsupportedSchema(version, SupportedVersion);
        return version;
    }

    public static async Task Apply(Journal db, DateTime now, int version)
    {
        if (version == SupportedVersion) return;
        if (version < 4) await UpgradeToV4(db, now, version);

        // EnsureCreated already includes Revision on new installations.
        var columns = await db.Database.SqlQueryRaw<string>(
            "SELECT name FROM pragma_table_info('Topics')").ToListAsync();
        if (!columns.Contains("Revision"))
            await db.Database.ExecuteSqlRawAsync("ALTER TABLE Topics ADD COLUMN Revision INTEGER NOT NULL DEFAULT 0");
        await db.Database.ExecuteSqlRawAsync("PRAGMA user_version = 5");
    }

    private static async Task UpgradeToV4(Journal db, DateTime now, int version)
    {
        if (version < 3) await UpgradeToV3(db, now, version);
        await db.Database.ExecuteSqlRawAsync("""
            CREATE TABLE CreateReceipts (
                Editor TEXT NOT NULL, Operation TEXT NOT NULL, RequestKey TEXT NOT NULL,
                Fingerprint TEXT NOT NULL, ResultId INTEGER NOT NULL,
                PRIMARY KEY (Editor, Operation, RequestKey)
            );
            PRAGMA user_version = 4;
            """);
    }

    private static async Task UpgradeToV3(Journal db, DateTime now, int version)
    {
        var columns = await db.Database.SqlQueryRaw<string>(
            "SELECT name FROM pragma_table_info('Makers')").ToListAsync();
        // V1 seed expansion reads full EF entities, so add the latest fields first.
        if (!columns.Contains("Listed"))
        {
            await db.Database.ExecuteSqlRawAsync("""
                ALTER TABLE Makers ADD COLUMN Listed INTEGER NOT NULL DEFAULT 1;
                ALTER TABLE Makers ADD COLUMN ImageId TEXT NULL;
                ALTER TABLE Makers ADD COLUMN Revision INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE Bottles ADD COLUMN Listed INTEGER NOT NULL DEFAULT 1;
                ALTER TABLE Bottles ADD COLUMN ImageId TEXT NULL;
                ALTER TABLE Bottles ADD COLUMN Revision INTEGER NOT NULL DEFAULT 0;
                CREATE TABLE Images (Id TEXT NOT NULL PRIMARY KEY, Bytes BLOB NOT NULL);
                """);
        }
        if (version < 2) await AddEdition(db, now);
        await db.Database.ExecuteSqlRawAsync("PRAGMA user_version = 3");
    }

    private static async Task AddEdition(Journal db, DateTime now)
    {

        var old = await db.Database.SqlQueryRaw<string>(
            "SELECT name FROM pragma_table_info('Bottles')").ToListAsync();
        if (!old.Contains("Abv"))
        {
            await db.Database.ExecuteSqlRawAsync("""
                ALTER TABLE Makers ADD COLUMN English TEXT NOT NULL DEFAULT '';
                ALTER TABLE Makers ADD COLUMN Heading TEXT NOT NULL DEFAULT '';
                ALTER TABLE Makers ADD COLUMN History TEXT NOT NULL DEFAULT '';
                ALTER TABLE Makers ADD COLUMN Technique TEXT NOT NULL DEFAULT '';
                ALTER TABLE Makers ADD COLUMN Ingredient TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN English TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Process TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Nose TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Palate TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Finish TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Pairing TEXT NOT NULL DEFAULT '';
                ALTER TABLE Bottles ADD COLUMN Label INTEGER NULL;
                ALTER TABLE Bottles ADD COLUMN Abv REAL NOT NULL DEFAULT 0;
                ALTER TABLE Bottles ADD COLUMN Volume INTEGER NOT NULL DEFAULT 0;
                """);
        }
        var makers = await db.Makers.OrderBy(m => m.Id).ToListAsync();
        var bottles = await db.Bottles.OrderBy(b => b.Id).ToListAsync();
        var topics = await db.Topics.OrderBy(t => t.Id).Select(t => t.Id).Take(3).ToArrayAsync();
        if (!makers.Select(m => m.Id).SequenceEqual([1,2]) ||
            !bottles.Select(b => b.Id).SequenceEqual([1,2,3,4]) || topics.Length != 3)
            throw new InvalidOperationException("資料庫與原始嶼釀版本不同，已停止自動升級。");

        (makers[0].English, makers[0].Heading, makers[0].History, makers[0].Technique, makers[0].Ingredient) =
            ("TIDE ISLE", "風穿過舊穀倉", "木桶沿著舊穀倉的樑柱排列。每隔一季，製桶師會把靠海和背風兩側的樣品放在一起，記錄海風與溫差帶來的變化。", "海岸桶陳", "大麥麥芽");
        (makers[1].English, makers[1].Heading, makers[1].History, makers[1].Technique, makers[1].Ingredient) =
            ("GREEN RIDGE", "採茶人的蒸餾室", "山風帶著茶園的清香吹進工作間。春茶低溫浸泡，山柑則趁新鮮削下果皮。兩者分批蒸餾，依季節調整比例。", "分批蒸餾", "杜松子、山柑與茶葉");

        void Profile(int index, string en, double abv, string process, string nose, string palate, string finish, string pairing)
        {
            var b = bottles[index];
            (b.English, b.Abv, b.Volume, b.Process, b.Nose, b.Palate, b.Finish, b.Pairing) =
                (en, abv, b.Kind == "琴酒" ? 500 : 700, process, nose, palate, finish, pairing);
        }
        Profile(0, "First Tide", 45, "初填橡木桶", "蜜橙、杏仁", "溫潤堅果與奶糖", "柔和橡木香", "焦糖布丁");
        Profile(1, "Mountain Citrus", 42, "果皮浸漬", "杜松、青檸", "柑橘與新鮮香草", "輕柔白胡椒", "烤檸檬魚");
        Profile(2, "Coastal Dusk", 48, "橡木桶陳", "麵包、熟梨", "焦糖果香", "乾燥木質香", "燻乳酪");
        Profile(3, "Spring Harvest", 40, "春茶蒸餾", "白花、春茶", "清爽茶韻", "薄荷涼感", "白桃塔");
        Edition.Add(db, now, topics);
        await db.SaveChangesAsync();

    }
}
