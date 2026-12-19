"""Overlap the real editor Save action and PublishDue using disposable SQLite."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = r'''
using System.Data.Common;
using IsleJournal.Controllers;
using IsleJournal.Data;
using Microsoft.AspNetCore.Mvc.ViewFeatures;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

var now = new DateTime(2026, 1, 1, 12, 0, 0, DateTimeKind.Utc);
var timeout = TimeSpan.FromSeconds(10);
var id = 0;
foreach (var action in new[] { "schedule", "draft", "publish" })
foreach (bool publisherFirst in new[] { true, false })
{
    id++;
    string connection = $"Data Source=case-{id}.db;Pooling=False";
    var options = new DbContextOptionsBuilder<Journal>().UseSqlite(connection).Options;
    await using (var seed = new Journal(options))
    {
        await seed.Database.EnsureCreatedAsync();
        seed.Topics.Add(new Topic { Id = 1, Name = "Demo" });
        seed.Stories.Add(new Story { Id = 1, TopicId = 1, Title = "Original", Summary = "Summary",
            Body = "Body", Stage = Stage.Scheduled, DueUtc = now, Revision = 3 });
        await seed.SaveChangesAsync();
    }

    // Hold each UPDATE at the command boundary. Both operations must have started.
    var worker = new Gate();
    var editor = new Gate();
    var observer = new ConflictObserver();
    await using var job = new Journal(new DbContextOptionsBuilder<Journal>(options)
        .AddInterceptors(worker).Options);
    await using var edit = new Journal(new DbContextOptionsBuilder<Journal>(options)
        .AddInterceptors(editor, observer).Options);
    using var controller = new DeskController(edit, new Clock(now.AddSeconds(1)), new ConfigurationBuilder().Build())
    {
        TempData = new TempDataDictionary(new DefaultHttpContext(), new MemoryTempData())
    };
    var form = new StoryForm { Id = 1, TopicId = 1, Title = "Edited", Summary = "Summary",
        Body = "Body", Revision = 3, Schedule = now.AddHours(9) }; // Taipei 21:00 = UTC 13:00
    var save = controller.Save(form, action);
    var publish = job.PublishDue(now, CancellationToken.None);
    await Task.WhenAll(editor.Ready.Task, worker.Ready.Task).WaitAsync(timeout);
    if (publisherFirst)
    {
        worker.Release.SetResult();
        await publish.WaitAsync(timeout);
        editor.Release.SetResult();
    }
    else
    {
        editor.Release.SetResult();
        await save.WaitAsync(timeout);
        worker.Release.SetResult();
    }
    await Task.WhenAll(save, publish).WaitAsync(timeout);
    var count = await publish;
    var message = controller.TempData["Notice"] as string;
    var conflict = observer.Error is DbUpdateConcurrencyException;
    if (count != (publisherFirst ? 1 : 0) || conflict != publisherFirst ||
        message != (publisherFirst ? "文章已更新，請重新開啟以確認最新狀態。" : "文章已儲存。"))
        throw new Exception($"Unexpected outcome: {count}, {observer.Error}, {message}");

    await using var read = new Journal(options);
    var row = await read.Stories.AsNoTracking().SingleAsync();
    var stage = publisherFirst || action == "publish" ? Stage.Published :
                action == "draft" ? Stage.Draft : Stage.Scheduled;
    DateTime? due = stage == Stage.Scheduled ? now.AddHours(1) : null;
    DateTime? published = stage == Stage.Published ? (publisherFirst ? now : now.AddSeconds(1)) : null;
    if (row.Revision != 4 || row.Title != (publisherFirst ? "Original" : "Edited") ||
        row.Stage != stage || row.PublishedUtc != published || row.DueUtc != due)
        throw new Exception("Unexpected persisted story");
    if (await read.PublishDue(now.AddSeconds(2), CancellationToken.None) != 0)
        throw new Exception("Unexpected repeat publication");
    if (id == 1) Console.WriteLine("Publisher: " + worker.Sql);
    if (publisherFirst) Console.WriteLine("Editor: " + editor.Sql);
    Console.WriteLine($"PASS {action} publisherFirst={publisherFirst} rows={count} " +
        $"exception={observer.Error?.GetType().Name ?? "none"} notice={message} " +
        $"title={row.Title} stage={row.Stage} revision={row.Revision} due={row.DueUtc:O} published={row.PublishedUtc:O}");
}

sealed class Gate : DbCommandInterceptor
{
    public TaskCompletionSource Ready { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
    public string Sql { get; private set; } = "";

    async Task Pause(DbCommand command)
    {
        if (!command.CommandText.StartsWith("UPDATE ")) return;
        Sql = command.CommandText + " " + string.Join(", ", command.Parameters.Cast<DbParameter>()
            .Select(p => $"{p.ParameterName}={p.Value}"));
        Ready.SetResult();
        await Release.Task.WaitAsync(TimeSpan.FromSeconds(15));
    }

    public override async ValueTask<InterceptionResult<DbDataReader>> ReaderExecutingAsync(
        DbCommand command, CommandEventData data, InterceptionResult<DbDataReader> result, CancellationToken ct = default)
    {
        await Pause(command);
        return result;
    }

    public override async ValueTask<InterceptionResult<int>> NonQueryExecutingAsync(
        DbCommand command, CommandEventData data, InterceptionResult<int> result, CancellationToken ct = default)
    {
        await Pause(command);
        return result;
    }
}

sealed class ConflictObserver : SaveChangesInterceptor
{
    public Exception? Error { get; private set; }
    public override ValueTask<InterceptionResult> ThrowingConcurrencyExceptionAsync(
        ConcurrencyExceptionEventData data, InterceptionResult result, CancellationToken ct = default)
    {
        Error = data.Exception;
        return ValueTask.FromResult(result);
    }
}

sealed class Clock(DateTime time) : TimeProvider
{
    public override DateTimeOffset GetUtcNow() => new DateTimeOffset(time);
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
        for source in ('IsleJournal.csproj', 'Data/Journal.cs', 'Data/EditorWrite.cs', 'Controllers/DeskController.cs'):
            shutil.copyfile(ROOT / source, folder / Path(source).name)
        (folder / 'Program.cs').write_text(PROGRAM)
        subprocess.run(['dotnet', 'restore', '-p:NuGetAudit=false', '--source', tmp],
                       cwd=folder, check=True)
        subprocess.run(['dotnet', 'run', '--no-restore', '-p:UseSharedCompilation=false'],
                       cwd=folder, check=True)


if __name__ == '__main__':
    run()
