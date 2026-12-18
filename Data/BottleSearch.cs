using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal static class BottleSearch
{
    public static async Task<IResult> GetPage(
        Journal db, CancellationToken ct, string? q, string? kind, string? sort,
        int page = 1, int pageSize = 6)
    {
        if (page < 1 || pageSize is < 1 or > 100)
            return Results.BadRequest(new { error = "頁碼至少為 1，每頁筆數須為 1 到 100。" });
        if (sort is not (null or "" or "asc" or "desc"))
            return Results.BadRequest(new { error = "排序請使用 asc、desc 或留空。" });

        var offset = (long)(page - 1) * pageSize;
        if (offset > int.MaxValue)
            return Results.BadRequest(new { error = "頁碼超出可查詢範圍。" });

        var query = db.PublicCatalog;

        if (!string.IsNullOrEmpty(kind))
            query = query.Where(x => x.Bottle.Kind == kind);

        var term = q?.Trim();
        if (!string.IsNullOrEmpty(term))
        {
            // 與圖鑑相同，欄位間保留一個空格，允許跨欄位搜尋。
            // EF.Parameter 讓 SQLite 對欄位和搜尋詞都執行 lower()，避免兩邊使用不同的大小寫規則。
            query = query.Where(x =>
                (x.Bottle.Name + " " + x.Bottle.Kind + " " + x.Bottle.English + " " +
                 x.Bottle.Notes + " " + x.Bottle.Nose + " " + x.Bottle.Palate + " " +
                 x.Bottle.Finish + " " + x.Bottle.Process + " " + x.Maker.Name + " " +
                 x.Maker.Region).ToLower().Contains(EF.Parameter(term).ToLower()));
        }

        var totalCount = await query.CountAsync(ct);
        var totalPages = (int)Math.Ceiling((double)totalCount / pageSize);

        // 酒精濃度相同時，沿用圖鑑的推薦順序，最後以唯一的 Id 固定分頁。
        var byAbv = sort switch
        {
            "asc" => query.OrderBy(x => x.Bottle.Abv),
            "desc" => query.OrderByDescending(x => x.Bottle.Abv),
            _ => null
        };
        var ordered = byAbv is null
            ? query.OrderByDescending(x => x.Bottle.ImageId != null)
            : byAbv.ThenByDescending(x => x.Bottle.ImageId != null);

        var items = await ordered
            .ThenByDescending(x => x.Bottle.Label != null)
            .ThenBy(x => x.Bottle.Id)
            .Skip((int)offset)
            .Take(pageSize)
            .Select(x => new BottleListItemDto(
                x.Bottle.Id, x.Bottle.Name, x.Bottle.Kind, x.Bottle.Abv, x.Bottle.Photo,
                x.Bottle.Label, x.Bottle.ImageId, x.Bottle.MakerId, x.Maker.Name))
            .ToListAsync(ct);

        return Results.Ok(new BottlePageDto(items, totalCount, page, pageSize, totalPages));
    }
}
