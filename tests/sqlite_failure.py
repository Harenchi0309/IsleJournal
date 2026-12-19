"""Verify EF Core busy timeout, atomic image replacement and recovery in temporary SQLite."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r'''
using IsleJournal.Data;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

var options = new DbContextOptionsBuilder<Journal>()
    .UseSqlite("Data Source=lab.db;Pooling=False;Default Timeout=1")
    .LogTo(line => {
        if (line.Contains("UPDATE ") || line.Contains("DELETE FROM ") || line.Contains("INSERT INTO "))
            Console.WriteLine(line.Split("CommandTimeout=").Last());
    }, new[] { RelationalEventId.CommandExecuted, RelationalEventId.CommandError }).Options;

await using (var db = new Journal(options))
{
    await db.Database.EnsureCreatedAsync();
    db.Makers.Add(new Maker(1, "Demo", "East", "Demo", 0));
    db.Images.Add(new CatalogImage("old", [1,2,3]));
    db.Bottles.Add(new Bottle(1, "Original", "Gin", "Demo", 0, 1) { Revision=3, ImageId="old" });
    await db.SaveChangesAsync();
}

async Task Verify(string name, int revision, string key, byte[] bytes)
{
    await using var db = new Journal(options);
    var b = await db.Bottles.SingleAsync();
    var image = await db.Images.SingleAsync();
    if (b.Name != name || b.Revision != revision || b.ImageId != key ||
        image.Id != key || !image.Bytes.SequenceEqual(bytes)) throw new Exception("Unexpected data");
    Console.WriteLine($"PASS name={name}, revision={revision}, only image={key}");
}

async Task Save(bool replace, int expectedCode = 0)
{
    await using var db = new Journal(options);
    var item = await db.Bottles.SingleAsync();
    db.Entry(item).Property(x => x.Name).CurrentValue = replace ? "Replaced" : "Edited";
    item.Revision++;
    if (replace)
    {
        db.Images.Remove(await db.Images.SingleAsync());
        db.Images.Add(new CatalogImage("new", [4,5,6]));
        item.ImageId = "new";
    }
    var watch = System.Diagnostics.Stopwatch.StartNew();
    try
    {
        await db.SaveChangesAsync();
        if (expectedCode != 0) throw new Exception("Expected failure");
    }
    catch (Exception ex) when (ex.GetBaseException() is SqliteException sql && sql.SqliteErrorCode == expectedCode)
    {
        Console.WriteLine($"{ex.GetType().Name} -> {sql.GetType().Name} {sql.SqliteErrorCode}/{sql.SqliteExtendedErrorCode} {sql.Message} {watch.ElapsedMilliseconds}ms");
    }
}

await using (var locker = new Journal(options))
{
    await using var tx = await locker.Database.BeginTransactionAsync();
    await locker.Database.ExecuteSqlRawAsync("UPDATE Bottles SET Name='Pending' WHERE Id=1");
    await Save(false, 5);
    await Verify("Original", 3, "old", [1,2,3]);
    await tx.RollbackAsync();
}
await Verify("Original", 3, "old", [1,2,3]);
await Save(false);
await Verify("Edited", 4, "old", [1,2,3]);

await using (var control = new Journal(options))
{
    // Fail only after the UPDATE and DELETE are visible inside this transaction.
    await control.Database.ExecuteSqlRawAsync("""
        CREATE TRIGGER reject_new BEFORE INSERT ON Images
        WHEN NEW.Id='new' AND NOT EXISTS (SELECT 1 FROM Images WHERE Id='old')
          AND EXISTS (SELECT 1 FROM Bottles WHERE Id=1 AND Revision=5 AND ImageId='new')
        BEGIN SELECT RAISE(ABORT, 'forced image failure'); END;
        """);
    await Save(true, 19);
    await Verify("Edited", 4, "old", [1,2,3]);
    await control.Database.ExecuteSqlRawAsync("DROP TRIGGER reject_new");
}
await Save(true);
await Verify("Replaced", 5, "new", [4,5,6]);
'''


def run():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copyfile(ROOT / 'IsleJournal.csproj', folder / 'Lab.csproj')
        shutil.copyfile(ROOT / 'Data/Journal.cs', folder / 'Journal.cs')
        (folder / 'Program.cs').write_text(PROGRAM)
        subprocess.run(['dotnet', 'restore', '-p:NuGetAudit=false', '--source', tmp],
                       cwd=folder, check=True)
        subprocess.run(['dotnet', 'run', '--no-restore', '-p:UseSharedCompilation=false'],
                       cwd=folder, check=True)


if __name__ == '__main__':
    run()
