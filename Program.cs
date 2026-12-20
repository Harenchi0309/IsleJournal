using IsleJournal.Data;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.Net;

var builder = WebApplication.CreateBuilder(args);
var port = builder.Configuration.GetValue<int?>("ISLE_PORT") ?? 5186;
if (port is < 1024 or > 65535) throw new ArgumentOutOfRangeException(nameof(port));
builder.WebHost.UseUrls($"http://127.0.0.1:{port}");
var folder = Path.Combine(builder.Environment.ContentRootPath, "App_Data");
Directory.CreateDirectory(folder);
builder.Services.AddDbContext<Journal>(options =>
    options.UseSqlite($"Data Source={Path.Combine(folder, "journal.db")};Foreign Keys=True"));
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddHostedService<Publisher>();
builder.Services.AddControllersWithViews(options =>
    options.Filters.Add(new AutoValidateAntiforgeryTokenAttribute()));
builder.Services.AddDataProtection()
    .PersistKeysToFileSystem(new DirectoryInfo(Path.Combine(folder, "keys")))
    .SetApplicationName("IsleJournal");
builder.Logging.AddFilter("Microsoft.EntityFrameworkCore.Database.Command", LogLevel.Warning);
builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(options => {
        options.LoginPath = "/desk/login";
        options.Cookie.Name = "isle.editor";
        options.Cookie.SameSite = SameSiteMode.Strict;
        options.ExpireTimeSpan = TimeSpan.FromHours(2);
        // A previous local session can outlive a restart with demo mode disabled.
        options.Events.OnValidatePrincipal = context => {
            if (context.HttpContext.RequestServices.GetRequiredService<IConfiguration>()["ISLE_DEMO"] != "1")
                context.RejectPrincipal();
            return Task.CompletedTask;
        };
    });
builder.Services.AddAuthorization();

var app = builder.Build();
await using (var scope = app.Services.CreateAsyncScope())
{
    try
    {
        await Sample.Initialize(scope.ServiceProvider.GetRequiredService<Journal>(), DateTime.UtcNow);
    }
    catch (UnsupportedSchema error)
    {
        app.Logger.LogCritical("{Reason}", error.Message);
        Environment.ExitCode = 1;
        return;
    }
}

app.Use(async (context, next) => {
    var ip = context.Connection.RemoteIpAddress;
    if (ip == null || !IPAddress.IsLoopback(ip) ||
        context.Request.Host.Host is not ("localhost" or "127.0.0.1"))
    {
        context.Response.StatusCode = 403;
        return;
    }
    context.Response.Headers["X-Content-Type-Options"] = "nosniff";
    context.Response.Headers["Content-Security-Policy"] =
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
    await next();
});
app.UseStaticFiles();
app.UseMiddleware<DatabaseUnavailable>();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

var api = app.MapGroup("/api");
api.MapGet("/home", HomeQuery.GetHome);
api.MapGet("/topics", (Journal db) => db.Topics.AsNoTracking()
    .Where(t => t.Active).OrderBy(t => t.Position).ThenBy(t => t.Id)
    .Select(t => new { t.Id, t.Name }).ToListAsync());
api.MapGet("/stories", (Journal db, int? topic) => db.Visible
    .Where(s => topic == null || s.TopicId == topic)
    .OrderByDescending(s => s.PublishedUtc).ThenByDescending(s => s.Id)
    .Select(s => new { s.Id, s.Title, s.Summary, s.Photo, s.PublishedUtc, s.TopicId,
        BottleId = db.PublicBottles.Where(b => b.Id == s.BottleId).Select(b => (int?)b.Id).FirstOrDefault(), Topic = s.Topic.Name })
    .ToListAsync());
api.MapGet("/stories/{id:int}", async (Journal db, int id, CancellationToken ct) => {
    // 保留公開文章。酒廠只能透過仍公開的文中酒款取得。
    var query =
        from s in db.Visible
        where s.Id == id
        join b in db.PublicBottles on s.BottleId equals b.Id into bottles
        from bottle in bottles.DefaultIfEmpty()
        join m in db.PublicMakers on bottle.MakerId equals m.Id into makers
        from maker in makers.DefaultIfEmpty()
        select new StoryDetailDto(
            s.Id, s.Title, s.Summary, s.Body, s.Photo, s.PublishedUtc, s.TopicId, s.Topic.Name,
            bottle == null ? null : new StoryBottleDto(
                bottle.Id, bottle.Name, bottle.Kind, bottle.Abv, bottle.Photo,
                bottle.Label, bottle.ImageId, bottle.MakerId),
            maker == null ? null : new StoryMakerDto(maker.Id, maker.Name, maker.Photo, maker.ImageId));

    var story = await query.SingleOrDefaultAsync(ct);
    return story is null ? Results.NotFound() : Results.Ok(story);
});
api.MapGet("/bottles", (Journal db) => db.PublicBottles.OrderByDescending(b => b.ImageId != null).ThenByDescending(b => b.Label != null).ThenBy(b => b.Id).ToListAsync());
api.MapGet("/bottles/search", BottleSearch.GetPage);
api.MapGet("/bottles/{id:int}/detail", BottleSearch.GetDetail);
api.MapPost("/bottles/by-ids", BottleSearch.ByIds);
api.MapGet("/bottles/kinds", (Journal db, CancellationToken ct) => db.PublicBottles
    .Select(b => b.Kind)
    .Distinct()
    .OrderBy(kind => kind)
    .ToListAsync(ct));
api.MapGet("/makers", (Journal db) => db.OrderedMakers.ToListAsync());
api.MapGet("/makers/{id:int}/detail", MakerDetail.GetDetail);

api.MapGet("/bottles/{id:int}", async (Journal db, int id) =>
    await db.PublicBottles.FirstOrDefaultAsync(x => x.Id == id) is Bottle b ? Results.Ok(b) : Results.NotFound());
api.MapGet("/makers/{id:int}", async (Journal db, int id) =>
    await db.PublicMakers.FirstOrDefaultAsync(x => x.Id == id) is Maker m ? Results.Ok(m) : Results.NotFound());

app.MapGet("/media/{id}", async (string id, Journal db, HttpContext context) => {
    context.Response.Headers.CacheControl = "no-store";
    var image = await db.Images.AsNoTracking().Where(i => i.Id == id &&
        (db.PublicMakers.Any(m => m.ImageId == i.Id) || db.PublicBottles.Any(b => b.ImageId == i.Id)))
        .SingleOrDefaultAsync();
    return image is null ? Results.NotFound() : Results.File(image.Bytes, "image/jpeg");
});

foreach (var path in new[] { "/", "/stories", "/stories/{id:int}", "/bottles", "/bottles/{id:int}",
                             "/makers", "/makers/{id:int}" })
{
    app.MapGet(path, async (HttpContext context, Journal db) => {
        if (context.Request.RouteValues["id"] is string raw && int.TryParse(raw, out var id))
        {
            bool visible = path.StartsWith("/makers") ? await db.PublicMakers.AnyAsync(m => m.Id == id)
                : path.StartsWith("/bottles") ? await db.PublicBottles.AnyAsync(b => b.Id == id)
                : await db.Visible.AnyAsync(s => s.Id == id);
            if (!visible) context.Response.StatusCode = StatusCodes.Status404NotFound;
        }
        context.Response.ContentType = "text/html; charset=utf-8";
        context.Response.Headers.CacheControl = "no-store";
        await context.Response.SendFileAsync(Path.Combine(app.Environment.WebRootPath, "app", "index.html"));
    });
}
app.Run();
