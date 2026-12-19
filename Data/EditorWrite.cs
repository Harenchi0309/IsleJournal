using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Data;

internal static class EditorWrite
{
    // Limit both SQL commands and implicit transaction startup for interactive writes.
    public static async Task<string?> Save(Journal db, HttpContext http, string conflict)
    {
        var connection = (SqliteConnection)db.Database.GetDbConnection();
        var previous = connection.DefaultTimeout;
        var commandTimeout = db.Database.GetCommandTimeout();
        try
        {
            connection.DefaultTimeout = 3;
            db.Database.SetCommandTimeout(3);
            await db.SaveChangesAsync();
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
}
