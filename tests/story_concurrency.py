"""Run two EF Core models in temporary directories. Requires the app's .NET SDK and packages."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r'''
using IsleJournal.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

bool protectedModel = bool.Parse(args[0]);
Console.WriteLine($"ConcurrencyCheck = {protectedModel}");
var commands = new List<string>();
var options = new DbContextOptionsBuilder<Journal>()
    .UseSqlite("Data Source=experiment.db;Pooling=False")
    .EnableSensitiveDataLogging() // Synthetic fixture only, to show original and new revisions.
    .LogTo(line => {
        if (line.Contains("UPDATE \"Stories\"")) commands.Add(line);
    }, new[] { RelationalEventId.CommandExecuted })
    .Options;

void Require(bool ok, string message)
{
    if (!ok) throw new InvalidOperationException(message);
}

await using (var seed = new Journal(options))
{
    await seed.Database.EnsureCreatedAsync();
    seed.Topics.Add(new Topic { Id = 1, Name = "Demo" });
    for (int id = 1; id <= 2; id++)
        seed.Stories.Add(new Story { Id = id, TopicId = 1, Revision = 3,
            Title = "Original", Body = "Original body", Summary = "Test" });
    await seed.SaveChangesAsync();
}

foreach (int id in new[] { 1, 2 })
{
    commands.Clear();
    await using var a = new Journal(options);
    await using var b = new Journal(options);
    // Both requests have read the same row before either writes.
    var first = (await a.Stories.FindAsync(id))!;
    var second = (await b.Stories.FindAsync(id))!;
    const int formRevision = 3;
    Require(first.Revision == formRevision && second.Revision == formRevision, "stale form");
    first.Title = "A";
    if (id == 1) second.Title = "B";
    else second.Body = "B body";
    first.Revision++;
    second.Revision++;
    Require(await a.SaveChangesAsync() == 1, "A failed");
    bool conflict = false;
    try
    {
        Require(await b.SaveChangesAsync() == 1, "B failed silently");
    }
    catch (DbUpdateConcurrencyException ex)
    {
        Require(ex.Entries.Single().Entity == second, "unexpected conflict");
        conflict = true;
        Console.WriteLine($"B: {ex.GetType().Name} {ex.Message}");
    }
    Require(conflict == protectedModel, "unexpected save outcome");
    Require(commands.Count == 2, "expected two UPDATE commands");
    foreach (var sql in commands)
    {
        Console.WriteLine(sql);
        var filter = sql.Split("WHERE ").Last().Split("RETURNING").First();
        Require(filter.Contains("\"Revision\"") == protectedModel, "unexpected SQL predicate");
    }
    await using var read = new Journal(options);
    var final = await read.Stories.AsNoTracking().SingleAsync(s => s.Id == id);
    Require(final.Title == (id == 1 && !protectedModel ? "B" : "A"), "wrong title");
    Require(final.Body == (id == 2 && !protectedModel ? "B body" : "Original body"), "wrong body");
    Require(final.Revision == 4, "wrong revision");
    Console.WriteLine($"PASS id={id} conflict={conflict} title={final.Title} body={final.Body} revision={final.Revision}");
}
'''


def run():
    model = (ROOT / 'Data/Journal.cs').read_text()
    marker = '[ConcurrencyCheck] public int Revision'
    if model.count(marker) != 1 or marker not in model.split('public class Topic')[0]:
        raise RuntimeError('Check the Story.Revision declaration before running this experiment')
    for protected in (True, False):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(ROOT / 'IsleJournal.csproj', folder / 'Lab.csproj')
            source = model if protected else model.replace(marker, 'public int Revision', 1)
            (folder / 'Journal.cs').write_text(source)
            (folder / 'Program.cs').write_text(PROGRAM)
            subprocess.run(['dotnet', 'restore', '-p:NuGetAudit=false', '--source', tmp],
                           cwd=folder, check=True)
            subprocess.run(['dotnet', 'run', '--no-restore', '-p:UseSharedCompilation=false',
                            '--', str(protected)], cwd=folder, check=True)


if __name__ == '__main__':
    run()
