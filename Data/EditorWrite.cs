using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal sealed record CreateOperation(Guid Key, string Kind, string Fingerprint, Func<int> ResultId)
{
    public static CreateOperation From(Guid key, string kind, object fields, Func<int> resultId)
    {
        var digest = SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(fields));
        return new(key, kind, Convert.ToHexString(digest), resultId);
    }
}

internal static class EditorWrite
{
    // Limit both SQL commands and implicit transaction startup for interactive writes.
    public static async Task<string?> Save(Journal db, HttpContext http, string conflict,
        CreateOperation? create = null, Func<Task<bool>>? prepareInTransaction = null)
    {
        var connection = (SqliteConnection)db.Database.GetDbConnection();
        var previous = connection.DefaultTimeout;
        var commandTimeout = db.Database.GetCommandTimeout();
        try
        {
            connection.DefaultTimeout = 3;
            db.Database.SetCommandTimeout(3);
            if (create != null) return await CreateOnce(db, http, create);
            // SQLite takes its write lock before we read the list or allocate the next position.
            await using var transaction = prepareInTransaction == null
                ? null : await db.Database.BeginTransactionAsync();
            if (prepareInTransaction != null && !await prepareInTransaction()) return conflict;
            await db.SaveChangesAsync();
            if (transaction != null) await transaction.CommitAsync();
            return null;
        }
        catch (DbUpdateConcurrencyException)
        {
            db.ChangeTracker.Clear();
            return conflict;
        }
        catch (Exception error) when (error is DbUpdateException or SqliteException)
        {
            var sqlite = error.GetBaseException() as SqliteException;
            // Let the outage handler render without querying dropdowns again.
            if (sqlite?.SqliteErrorCode is 10 or 14) throw;
            var duplicateTopic = sqlite?.SqliteExtendedErrorCode == 2067 &&
                error is DbUpdateException update && update.Entries.Any(e => e.Entity is Topic);
            db.ChangeTracker.Clear();
            if (duplicateTopic) return "分類名稱需唯一，請改用其他名稱。";

            var logger = http.RequestServices.GetRequiredService<ILogger<Journal>>();
            logger.LogError(error, "Editor write failed {TraceId}, SQLite {Code}/{ExtendedCode}",
                http.TraceIdentifier, sqlite?.SqliteErrorCode, sqlite?.SqliteExtendedErrorCode);
            return sqlite?.SqliteErrorCode is 5 or 6
                ? "資料庫忙碌中，請稍後再試。"
                : $"儲存失敗，請先確認資料狀態再重試。查詢編號 {http.TraceIdentifier}";
        }
        finally
        {
            db.Database.SetCommandTimeout(commandTimeout);
            connection.DefaultTimeout = previous;
        }
    }

    private static string EditorId(HttpContext http) =>
        http.User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value
        ?? http.User.Identity?.Name ?? throw new InvalidOperationException("Missing editor identity");

    // null = unseen, 0 = same key with different content, positive = original row ID.
    public static Task<int?> FindReceipt(Journal db, HttpContext http, CreateOperation op) =>
        db.Database.SqlQuery<int?>($"""
            SELECT CASE WHEN Fingerprint = {op.Fingerprint} THEN ResultId ELSE 0 END AS Value
            FROM CreateReceipts
            WHERE Editor = {EditorId(http)} AND Operation = {op.Kind} AND RequestKey = {op.Key.ToString("N")}
            """).SingleOrDefaultAsync();

    public static string? Replay(HttpContext http, int previous)
    {
        if (previous == 0)
        {
            http.Response.StatusCode = StatusCodes.Status409Conflict;
            return "此表單已送出其他內容。請先複製修改並核對列表，如需新增請開啟新表單。";
        }
        http.Response.Headers["Idempotency-Replayed"] = "true";
        http.Response.Headers["X-Created-Id"] = previous.ToString();
        return null;
    }

    private static async Task<string?> CreateOnce(Journal db, HttpContext http, CreateOperation op)
    {
        var editor = EditorId(http);
        var key = op.Key.ToString("N");
        await using var transaction = await db.Database.BeginTransactionAsync();
        // Reserve before writing the entity or its image. An uncommitted claim rolls back with both.
        var claimed = await db.Database.ExecuteSqlInterpolatedAsync($"""
            INSERT INTO CreateReceipts (Editor, Operation, RequestKey, Fingerprint, ResultId)
            VALUES ({editor}, {op.Kind}, {key}, {op.Fingerprint}, 0)
            ON CONFLICT (Editor, Operation, RequestKey) DO NOTHING
            """);
        if (claimed == 0)
        {
            db.ChangeTracker.Clear();
            var previous = await FindReceipt(db, http, op)
                ?? throw new InvalidOperationException("Missing creation receipt");
            return Replay(http, previous);
        }

        await db.SaveChangesAsync();
        var id = op.ResultId();
        var updated = await db.Database.ExecuteSqlInterpolatedAsync($"""
            UPDATE CreateReceipts SET ResultId = {id}
            WHERE Editor = {editor} AND Operation = {op.Kind} AND RequestKey = {key}
            """);
        if (updated != 1 || id <= 0) throw new InvalidOperationException("Missing creation result");
        await transaction.CommitAsync();
        http.Response.Headers["X-Created-Id"] = id.ToString();
        return null;
    }
}
