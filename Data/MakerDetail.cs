using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal static class MakerDetail
{
    public static async Task<IResult> GetDetail(Journal db, int id, CancellationToken ct)
    {
        var maker = await db.PublicMakers
            .Where(m => m.Id == id)
            .Select(m => new MakerInfoDto(
                m.Id, m.Name, m.English, m.Region, m.Photo, m.ImageId,
                m.Description, m.Heading, m.History, m.Ingredient, m.Technique))
            .SingleOrDefaultAsync(ct);
        if (maker is null) return Results.NotFound();

        // 共用公開條件，分開查詢兩份清單，避免每款酒都配上酒廠的每篇文章。
        var catalog = db.PublicCatalog.Where(x => x.Bottle.MakerId == id);
        var ordered = catalog
            .OrderByDescending(x => x.Bottle.ImageId != null)
            .ThenByDescending(x => x.Bottle.Label != null)
            .ThenBy(x => x.Bottle.Id);
        var bottles = await BottleSearch.Cards(ordered).ToListAsync(ct);

        var relatedStories = await (
            from story in db.Visible
            join item in catalog on story.BottleId equals item.Bottle.Id
            orderby story.PublishedUtc descending, story.Id descending
            select new MakerStoryDto(story.Id, story.Title)
        ).ToListAsync(ct);

        return Results.Ok(new MakerDetailDto(maker, bottles, relatedStories));
    }
}
