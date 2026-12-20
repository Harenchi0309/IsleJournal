using Microsoft.EntityFrameworkCore;
using System.ComponentModel.DataAnnotations;

namespace IsleJournal.Data;

public enum Stage { Draft, Scheduled, Published, Withdrawn }

public class Story
{
    public int Id { get; set; }
    public required string Title { get; set; }
    public required string Summary { get; set; }
    public required string Body { get; set; }
    public int Photo { get; set; }
    public int TopicId { get; set; }
    public Topic Topic { get; set; } = null!;
    public int? BottleId { get; set; }
    public Bottle? Bottle { get; set; }
    public Stage Stage { get; set; }
    public DateTime? DueUtc { get; set; }
    public DateTime? PublishedUtc { get; set; }
    [ConcurrencyCheck] public int Revision { get; set; }
}

public class Topic
{
    public int Id { get; set; }
    public required string Name { get; set; }
    public int Position { get; set; }
    [ConcurrencyCheck, System.Text.Json.Serialization.JsonIgnore]
    public int Revision { get; set; }

    public static string ListVersion(IEnumerable<Topic> topics) =>
        string.Join(",", topics.OrderBy(t => t.Id).Select(t => $"{t.Id}:{t.Revision}"));
    public bool Active { get; set; } = true;
}

public record Maker(int Id, string Name, string Region, string Description, int Photo)
{
    public bool Listed { get; set; } = true;
    public string? ImageId { get; set; }
    [ConcurrencyCheck, System.Text.Json.Serialization.JsonIgnore]
    public int Revision { get; set; }
    public string English { get; set; } = "";
    public string Heading { get; set; } = "";
    public string History { get; set; } = "";
    public string Technique { get; set; } = "";
    public string Ingredient { get; set; } = "";
}

public record Bottle(int Id, string Name, string Kind, string Notes, int Photo, int MakerId)
{
    public bool Listed { get; set; } = true;
    public string? ImageId { get; set; }
    [ConcurrencyCheck, System.Text.Json.Serialization.JsonIgnore]
    public int Revision { get; set; }
    public string English { get; set; } = "";
    public string Process { get; set; } = "";
    public string Nose { get; set; } = "";
    public string Palate { get; set; } = "";
    public string Finish { get; set; } = "";
    public string Pairing { get; set; } = "";
    public int? Label { get; set; }
    public double Abv { get; set; }
    public int Volume { get; set; }
}


public record CatalogImage(string Id, byte[] Bytes);

internal sealed class BottleWithMaker
{
    public required Bottle Bottle { get; init; }
    public required Maker Maker { get; init; }
}

public class Journal(DbContextOptions<Journal> options) : DbContext(options)
{
    public DbSet<CatalogImage> Images => Set<CatalogImage>();
    public IQueryable<Maker> PublicMakers => Makers.AsNoTracking().Where(m => m.Listed);
    internal IOrderedQueryable<Maker> OrderedMakers => PublicMakers
        .OrderByDescending(m => m.Id > 7 ? m.Id : 0)
        .ThenByDescending(m => m.Id >= 3)
        .ThenBy(m => m.Id);
    internal IQueryable<BottleWithMaker> PublicCatalog =>
        from b in Bottles.AsNoTracking()
        join m in PublicMakers on b.MakerId equals m.Id
        where b.Listed
        select new BottleWithMaker { Bottle = b, Maker = m };
    public IQueryable<Bottle> PublicBottles => PublicCatalog.Select(x => x.Bottle);

    public DbSet<Story> Stories => Set<Story>();
    public DbSet<Topic> Topics => Set<Topic>();
    public DbSet<Bottle> Bottles => Set<Bottle>();
    public DbSet<Maker> Makers => Set<Maker>();

    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Topic>().HasIndex(t => t.Name).IsUnique();
        model.Entity<Story>().HasIndex(s => new { s.Stage, s.DueUtc });
        model.Entity<Story>().Property(s => s.PublishedUtc).HasConversion(
            value => value, value => value.HasValue
                ? DateTime.SpecifyKind(value.Value, DateTimeKind.Utc) : (DateTime?)null);
        model.Entity<Bottle>().HasOne<Maker>().WithMany().HasForeignKey(x => x.MakerId);
    }

    public IQueryable<Story> Visible => Stories.AsNoTracking()
        .Where(s => s.Stage == Stage.Published && s.Topic.Active);

    // The state predicate and update run together in SQLite, even if two workers overlap.
    public Task<int> PublishDue(DateTime now, CancellationToken token) =>
        Stories.Where(s => s.Stage == Stage.Scheduled && s.DueUtc <= now)
            .ExecuteUpdateAsync(update => update
                .SetProperty(s => s.Stage, Stage.Published)
                .SetProperty(s => s.PublishedUtc, now)
                .SetProperty(s => s.DueUtc, (DateTime?)null)
                .SetProperty(s => s.Revision, s => s.Revision + 1), token);
}

public class Publisher(IServiceScopeFactory scopes, TimeProvider clock, ILogger<Publisher> logger)
    : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken token)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(5), clock);
        do
        {
            try
            {
                await using var scope = scopes.CreateAsyncScope();
                var db = scope.ServiceProvider.GetRequiredService<Journal>();
                await db.PublishDue(clock.GetUtcNow().UtcDateTime, token);
            }
            catch (Exception ex) when (!token.IsCancellationRequested)
            {
                logger.LogError(ex, "本輪排程未完成，下一輪將重新檢查。");
            }
        } while (await timer.WaitForNextTickAsync(token));
    }
}
