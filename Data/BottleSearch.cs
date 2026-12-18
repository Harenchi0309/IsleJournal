using Microsoft.EntityFrameworkCore;
using System.Text.Json.Serialization;

namespace IsleJournal.Data;

internal sealed record BottleIdsRequest(
    [property: JsonNumberHandling(JsonNumberHandling.Strict)] int[]? Ids, string? Q);

internal static class BottleSearch
{
    public static async Task<IResult> GetDetail(Journal db, int id, CancellationToken ct)
    {
        var detail = await db.PublicCatalog
            .Where(x => x.Bottle.Id == id)
            .Select(x => new
            {
                Bottle = new BottleInfoDto(
                    x.Bottle.Id, x.Bottle.Name, x.Bottle.English, x.Bottle.Kind, x.Bottle.Notes,
                    x.Bottle.Photo, x.Bottle.Label, x.Bottle.ImageId, x.Bottle.Abv, x.Bottle.Volume,
                    x.Bottle.Process, x.Bottle.Nose, x.Bottle.Palate, x.Bottle.Finish, x.Bottle.Pairing),
                Maker = new BottleMakerDto(
                    x.Maker.Id, x.Maker.Name, x.Maker.Region, x.Maker.Photo, x.Maker.ImageId)
            })
            .SingleOrDefaultAsync(ct);
        if (detail is null) return Results.NotFound();

        // 同類排在前面，保留其他類別作為不足三款時的候選。
        var kind = detail.Bottle.Kind;
        var candidates = db.PublicCatalog
            .Where(x => x.Bottle.Id != id)
            .OrderByDescending(x => x.Bottle.Kind == kind)
            .ThenByDescending(x => x.Bottle.ImageId != null)
            .ThenByDescending(x => x.Bottle.Label != null)
            .ThenBy(x => x.Bottle.Id)
            .Take(3);
        var recommendations = await Cards(candidates).ToListAsync(ct);
        return Results.Ok(new BottleDetailDto(detail.Bottle, detail.Maker, recommendations));
    }

    public static async Task<IResult> ByIds(Journal db, BottleIdsRequest request, CancellationToken ct)
    {
        // 先限制原始數量，避免重複 ID 繞過每批上限。
        var ids = request.Ids;
        if (ids is null || ids.Length > 100 || ids.Any(id => id <= 0))
            return Results.BadRequest(new { error = "每批請提供最多 100 個正整數商品 ID。" });
        if (ids.Length == 0) return Results.Ok(Array.Empty<BottleListItemDto>());

        var uniqueIds = ids.Distinct().ToArray();
        var query = db.PublicCatalog.Where(x => uniqueIds.Contains(x.Bottle.Id));
        var items = await Cards(Matching(query, request.Q).OrderBy(x => x.Bottle.Id))
            .ToListAsync(ct);
        return Results.Ok(items);
    }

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

        var query = Matching(db.PublicCatalog, q);

        if (!string.IsNullOrEmpty(kind))
            query = query.Where(x => x.Bottle.Kind == kind);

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

        var pageQuery = ordered
            .ThenByDescending(x => x.Bottle.Label != null)
            .ThenBy(x => x.Bottle.Id)
            .Skip((int)offset)
            .Take(pageSize);
        var items = await Cards(pageQuery).ToListAsync(ct);

        return Results.Ok(new BottlePageDto(items, totalCount, page, pageSize, totalPages));
    }

    private static IQueryable<BottleWithMaker> Matching(IQueryable<BottleWithMaker> query, string? q)
    {
        var term = q?.Trim();
        if (string.IsNullOrEmpty(term)) return query;

        // 欄位間保留一個空格，允許跨欄位搜尋。兩邊都用 SQLite 的 lower()。
        return query.Where(x =>
            (x.Bottle.Name + " " + x.Bottle.Kind + " " + x.Bottle.English + " " +
             x.Bottle.Notes + " " + x.Bottle.Nose + " " + x.Bottle.Palate + " " +
             x.Bottle.Finish + " " + x.Bottle.Process + " " + x.Maker.Name + " " +
             x.Maker.Region).ToLower().Contains(EF.Parameter(term).ToLower()));
    }

    internal static IQueryable<BottleListItemDto> Cards(IQueryable<BottleWithMaker> query) =>
        query.Select(x => new BottleListItemDto(
            x.Bottle.Id, x.Bottle.Name, x.Bottle.Kind, x.Bottle.Abv, x.Bottle.Photo,
            x.Bottle.Label, x.Bottle.ImageId, x.Bottle.MakerId, x.Maker.Name));
}
