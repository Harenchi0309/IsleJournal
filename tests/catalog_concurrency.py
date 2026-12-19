"""Exercise catalog conflicts and image cleanup in disposable SQLite databases."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r'''
using IsleJournal.Controllers;
using IsleJournal.Data;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ViewFeatures;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using SkiaSharp;

static FormFile Upload(SKColor color)
{
    using var bitmap = new SKBitmap(8, 8);
    bitmap.Erase(color);
    using var png = bitmap.Encode(SKEncodedImageFormat.Png, 100);
    var stream = new MemoryStream(png.ToArray());
    return new FormFile(stream, 0, stream.Length, "Upload", "same-name.png");
}

static CatalogController Editor(Journal db, string section)
{
    var editor = new CatalogController(db) {
        ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
        TempData = new TempDataDictionary(new DefaultHttpContext(), new MemoryTempData())
    };
    editor.ControllerContext.RouteData = new Microsoft.AspNetCore.Routing.RouteData();
    editor.RouteData.Values["section"] = section;
    return editor;
}

static Task<IActionResult> Submit(CatalogController editor, string action, string who)
{
    if (action == "hide") return editor.Listing(1, 3, false);
    return editor.Save(new CatalogForm {
        Id=1, Revision=3, Name=who, Description="Demo", Region="East", MakerId=1,
        Kind="Gin", Volume=700, Abv=40, Listed=true, ResetImage=action=="reset",
        Upload=action=="upload" ? Upload(who=="A" ? SKColors.Red : SKColors.Blue) : null
    }, CancellationToken.None);
}

var cases = new[] { ("edit","edit"), ("upload","upload"), ("reset","upload"),
                    ("upload","reset"), ("hide","upload"), ("upload","hide") };
var timeout = TimeSpan.FromSeconds(10);
foreach (var section in new[] { "bottles", "makers" })
foreach (var (first, second) in cases)
{
    var maker = section == "makers";
    string connection = $"Data Source={section}-{first}-{second}.db;Pooling=False";
    var options = new DbContextOptionsBuilder<Journal>().UseSqlite(connection).Options;
    var old = await Picture.Read(Upload(SKColors.Green), default);
    await using (var seed = new Journal(options))
    {
        await seed.Database.EnsureCreatedAsync();
        seed.Images.Add(old);
        seed.Makers.Add(new Maker(1,"Original","East","Demo",0) {
            Revision=3, ImageId=maker ? old.Id : null });
        seed.Bottles.Add(new Bottle(1,"Original","Gin","Demo",0,1) {
            Revision=3, ImageId=maker ? null : old.Id, Volume=700, Abv=40 });
        await seed.SaveChangesAsync();
    }

    var a = new SaveGate();
    var b = new SaveGate();
    Journal Open(SaveGate gate) => new Journal(new DbContextOptionsBuilder<Journal>(options)
        .AddInterceptors(gate).LogTo(gate.Log, new[] { RelationalEventId.CommandExecuted,
            RelationalEventId.TransactionStarted, RelationalEventId.TransactionCommitted,
            RelationalEventId.TransactionRolledBack, RelationalEventId.TransactionDisposed }).Options);
    await using var dbA = Open(a);
    await using var dbB = Open(b);
    using var editorA = Editor(dbA, section);
    using var editorB = Editor(dbB, section);
    var saveA = Submit(editorA, first, "A");
    var saveB = Submit(editorB, second, "B");
    // Both actions have checked Revision and loaded the old image before either writes.
    await Task.WhenAll(a.Ready.Task, b.Ready.Task).WaitAsync(timeout);
    a.Release.SetResult();
    await saveA.WaitAsync(timeout);
    b.Release.SetResult();
    await saveB.WaitAsync(timeout);
    if (a.Error != null || b.Error is not DbUpdateConcurrencyException conflict ||
        editorB.TempData["Notice"] as string != "資料已變動，請重新開啟最新版本再操作。")
        throw new Exception("Expected a handled concurrency conflict on B");
    if ((first=="upload") != (a.Image != null) || (second=="upload") != (b.Image != null))
        throw new Exception("Unexpected pending uploads");

    await using var read = new Journal(options);
    var m = await read.Makers.SingleAsync();
    var p = await read.Bottles.SingleAsync();
    var (name, revision, listed, imageId) = maker
        ? (m.Name,m.Revision,m.Listed,m.ImageId) : (p.Name,p.Revision,p.Listed,p.ImageId);
    var expected = first switch { "upload" => a.Image, "reset" => null, _ => old };
    var images = await read.Images.ToListAsync();
    if (name != (first=="hide" ? "Original" : "A") || revision != 4 || listed != (first!="hide") ||
        imageId != expected?.Id || images.Count != (expected==null ? 0 : 1) ||
        (expected != null && (images[0].Id != expected.Id || !images[0].Bytes.SequenceEqual(expected.Bytes))) ||
        images.Any(i => i.Id == b.Image?.Id) || (maker ? p.Revision : m.Revision) != 3 ||
        await read.PublicBottles.CountAsync() != (listed ? 1 : 0))
        throw new Exception($"Unexpected persisted state: {section} {first}/{second}");
    Console.WriteLine($"PASS {section} A={first} B={second} conflict={conflict.Entries.Single().Metadata.ClrType.Name} " +
        $"Revision={revision} Listed={listed} image={(expected==null ? "none" : expected==old ? "old" : "A")} rows={images.Count}");
    if (first=="upload" && second=="upload" || first=="hide")
        Console.WriteLine($"A:\n{a.Sql}B:\n{b.Sql}");
}

sealed class SaveGate : SaveChangesInterceptor
{
    public TaskCompletionSource Ready { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public CatalogImage? Image { get; private set; }
    public Exception? Error { get; private set; }
    public string Sql { get; private set; } = "";
    public void Log(string line)
    {
        if (line.Contains("RelationalEventId.Transaction"))
            Sql += line.Split("RelationalEventId.")[1].Split('[')[0] + "\n";
        foreach (var command in new[] {"UPDATE ", "DELETE FROM ", "INSERT INTO "})
        {
            int pos = line.IndexOf(command, StringComparison.Ordinal);
            if (pos >= 0) Sql += line[pos..] + "\n";
        }
    }
    public override async ValueTask<InterceptionResult<int>> SavingChangesAsync(
        DbContextEventData data, InterceptionResult<int> result, CancellationToken token = default)
    {
        Image = data.Context!.ChangeTracker.Entries<CatalogImage>()
            .SingleOrDefault(e => e.State == EntityState.Added)?.Entity;
        Ready.SetResult();
        await Release.Task.WaitAsync(TimeSpan.FromSeconds(15), token);
        return result;
    }
    public override ValueTask<InterceptionResult> ThrowingConcurrencyExceptionAsync(
        ConcurrencyExceptionEventData data, InterceptionResult result, CancellationToken token = default)
    {
        Error = data.Exception;
        return ValueTask.FromResult(result);
    }
}

sealed class MemoryTempData : ITempDataProvider
{
    public IDictionary<string, object> LoadTempData(HttpContext context) => new Dictionary<string, object>();
    public void SaveTempData(HttpContext context, IDictionary<string, object> values) { }
}
'''


def run():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for source in ('IsleJournal.csproj', 'Data/Journal.cs', 'Data/EditorWrite.cs', 'Data/Picture.cs', 'Controllers/CatalogController.cs'):
            shutil.copyfile(ROOT / source, folder / Path(source).name)
        (folder / 'Program.cs').write_text(PROGRAM)
        subprocess.run(['dotnet', 'restore', '-p:NuGetAudit=false', '--source', tmp],
                       cwd=folder, check=True)
        subprocess.run(['dotnet', 'run', '--no-restore', '-p:UseSharedCompilation=false'],
                       cwd=folder, check=True)


if __name__ == '__main__':
    run()
