"""Race two real Publisher instances against one disposable SQLite file."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r'''
using System.Data.Common;
using IsleJournal.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Logging.Abstractions;

const string connection = "Data Source=publish.db;Pooling=False";
var options = new DbContextOptionsBuilder<Journal>().UseSqlite(connection).Options;
var now = new DateTime(2026, 1, 1, 12, 0, 0, DateTimeKind.Utc);
var future = now.AddDays(1);
var timeout = TimeSpan.FromSeconds(4);
ThreadPool.GetMinThreads(out var workers, out var io);
ThreadPool.SetMinThreads(Math.Max(workers, 4), io);

Story Article(int id, Stage stage, DateTime due) => new Story {
    Id = id, TopicId = 1, Title = $"Demo {id}", Body = "Body", Summary = "Test",
    Stage = stage, DueUtc = due, Revision = 3
};
await using (var seed = new Journal(options))
{
    await seed.Database.EnsureCreatedAsync();
    seed.Topics.Add(new Topic { Id = 1, Name = "Demo" });
    seed.Stories.Add(Article(1, Stage.Scheduled, future));
    await seed.SaveChangesAsync();
}

for (int round = 1; round <= 10; round++)
{
    var id = round + 1;
    await using (var seed = new Journal(options))
    {
        seed.Stories.Add(Article(id, Stage.Scheduled, now.AddMinutes(-1)));
        await seed.SaveChangesAsync();
    }
    using var gate = new Barrier(2);
    var a = new Probe(gate);
    var b = new Probe(gate);
    async Task<int> RunWorker(Probe probe, DateTime time)
    {
        var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings { DisableDefaults = true });
        builder.Services.AddDbContext<Journal>(o => o.UseSqlite(connection).AddInterceptors(probe));
        using var host = builder.Build();
        using var service = new Publisher(host.Services.GetRequiredService<IServiceScopeFactory>(),
            new Clock(time), NullLogger<Publisher>.Instance);
        await service.StartAsync(CancellationToken.None);
        try { return await probe.Done.Task.WaitAsync(timeout); }
        finally { await service.StopAsync(CancellationToken.None); }
    }
    var counts = await Task.WhenAll(Task.Run(() => RunWorker(a, now)),
                                    Task.Run(() => RunWorker(b, now.AddSeconds(1))));
    if (counts.Sum() != 1 || counts.Min() != 0 || a.Attempts != 1 || b.Attempts != 1 ||
        a.Connection == b.Connection || a.Sql != b.Sql)
        throw new Exception("Expected independent connections and exactly one successful update");
    if (round == 1) Console.WriteLine($"{a.Sql}\nA: {a.Args}\nB: {b.Args}");
    var winnerTime = counts[0] == 1 ? now : now.AddSeconds(1);
    await using var read = new Journal(options);
    var result = await read.Stories.AsNoTracking().SingleAsync(s => s.Id == id);
    if (result.Stage != Stage.Published || result.Revision != 4 || result.DueUtc != null ||
        result.PublishedUtc != winnerTime || result.Title != $"Demo {id}")
        throw new Exception("Unexpected final article state");
    if (await read.PublishDue(now.AddSeconds(2), CancellationToken.None) != 0)
        throw new Exception("Retry re-published a story");
    Console.WriteLine($"PASS {round}: A={counts[0]} B={counts[1]} {result.Stage} Revision={result.Revision} " +
                      $"DueUtc=NULL PublishedUtc={result.PublishedUtc:O} retry=0");
}
await using var check = new Journal(options);
var untouched = await check.Stories.SingleAsync(s => s.Id == 1);
if (untouched.Stage != Stage.Scheduled || untouched.DueUtc != future ||
    untouched.Revision != 3 || untouched.PublishedUtc != null ||
    await check.Stories.CountAsync(s => s.Stage == Stage.Published && s.Revision == 4) != 10)
    throw new Exception("Unexpected final database state");
Console.WriteLine("PASS: 10 published exactly once, future control unchanged");

sealed class Clock(DateTime time) : TimeProvider
{
    public override DateTimeOffset GetUtcNow() => new DateTimeOffset(time);
}

sealed class Probe(Barrier gate) : DbCommandInterceptor
{
    public TaskCompletionSource<int> Done { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public int Attempts { get; private set; }
    public Guid Connection { get; private set; }
    public string? Sql { get; private set; }
    public string? Args { get; private set; }

    public override ValueTask<InterceptionResult<int>> NonQueryExecutingAsync(
        DbCommand command, CommandEventData data, InterceptionResult<int> result, CancellationToken token = default)
    {
        Attempts++;
        Connection = data.ConnectionId;
        Sql = command.CommandText;
        Args = string.Join(", ", command.Parameters.Cast<DbParameter>()
            .Select(p => $"{p.ParameterName}={p.Value}"));
        // Neither UPDATE can start until both connections have prepared their commands.
        if (!gate.SignalAndWait(TimeSpan.FromSeconds(3), token))
            throw new TimeoutException("Both publishers must reach the barrier");
        return ValueTask.FromResult(result);
    }

    public override ValueTask<int> NonQueryExecutedAsync(DbCommand command,
        CommandExecutedEventData data, int result, CancellationToken token = default)
    {
        Done.TrySetResult(result);
        return ValueTask.FromResult(result);
    }

    public override Task CommandFailedAsync(DbCommand command, CommandErrorEventData data,
        CancellationToken token = default)
    {
        Done.TrySetException(data.Exception);
        return Task.CompletedTask;
    }
}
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
