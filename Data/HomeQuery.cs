using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal static class HomeQuery
{
    private static readonly string[] Kinds = ["威士忌", "琴酒", "清酒", "葡萄酒", "啤酒"];

    public static async Task<HomeDto> GetHome(Journal db, TimeProvider clock, CancellationToken ct)
    {
        var makers = await db.OrderedMakers.Take(5)
            .Select(m => new HomeMakerDto(m.Id, m.Name, m.English, m.Description, m.Photo, m.ImageId))
            .ToListAsync(ct);

        var cards = db.PublicCatalog.Select(x => new HomeBottleDto
        {
            Id = x.Bottle.Id, Name = x.Bottle.Name, Kind = x.Bottle.Kind,
            Abv = x.Bottle.Abv, Photo = x.Bottle.Photo, Label = x.Bottle.Label,
            ImageId = x.Bottle.ImageId, MakerName = x.Maker.Name,
            English = x.Bottle.English, Notes = x.Bottle.Notes
        });

        // 五個固定分類一次查完。單一酒款的面板還會顯示英文名和簡介。
        var groups = await cards.Where(b => Kinds.Contains(b.Kind))
            .GroupBy(b => b.Kind)
            .Select(g => new
            {
                Kind = g.Key,
                Picks = g.OrderByDescending(b => b.ImageId != null)
                    .ThenByDescending(b => b.Label != null)
                    .ThenBy(b => b.Id)
                    .Take(2).ToList()
            })
            .ToListAsync(ct);
        var byKind = Kinds.ToDictionary(kind => kind, _ => new List<HomeBottleDto>());
        foreach (var group in groups) byKind[group.Kind] = group.Picks;

        var daily = await DailyPicks(cards, clock.GetUtcNow(), ct);
        return new HomeDto(makers, byKind, daily);
    }

    private static async Task<List<HomeBottleDto>> DailyPicks(
        IQueryable<HomeBottleDto> cards, DateTimeOffset now, CancellationToken ct)
    {
        var count = await cards.CountAsync(ct);
        if (count == 0) return [];

        // 沿用舊版從 1970-01-01 起算的台灣日序。自訂分類也參加輪替。
        var day = (now.ToUnixTimeSeconds() + 8 * 3600) / 86400;
        var start = (int)(day % count);
        var ordered = cards.OrderByDescending(b => b.ImageId != null)
            .ThenByDescending(b => b.Label != null)
            .ThenBy(b => b.Id);
        var picks = await ordered.Skip(start).Take(2).ToListAsync(ct);
        if (count > 1 && picks.Count == 1)
        {
            var first = await ordered.FirstOrDefaultAsync(ct);
            if (first != null && first.Id != picks[0].Id) picks.Add(first);
        }
        return picks;
    }
}
