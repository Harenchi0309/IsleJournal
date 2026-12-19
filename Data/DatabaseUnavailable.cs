using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Abstractions;
using Microsoft.Data.Sqlite;

namespace IsleJournal.Data;

public sealed class DatabaseUnavailable(RequestDelegate next, ILogger<DatabaseUnavailable> logger)
{
    public async Task InvokeAsync(HttpContext context)
    {
        try
        {
            await next(context);
        }
        catch (Exception error) when (!context.Response.HasStarted && IsUnavailable(error))
        {
            logger.LogError(error, "Database unavailable for {TraceId}", context.TraceIdentifier);
            var response = context.Response;
            response.StatusCode = StatusCodes.Status503ServiceUnavailable;
            response.Headers.CacheControl = "no-store";
            if (context.Request.Path.StartsWithSegments("/api"))
            {
                await Results.Problem(statusCode: response.StatusCode, title: "資料庫暫時無法使用",
                    detail: "請稍後再試。", extensions: new Dictionary<string, object?>
                    {
                        ["traceId"] = context.TraceIdentifier
                    }).ExecuteAsync(context);
                return;
            }

            var view = new ViewResult
            {
                ViewName = "~/Views/Shared/Unavailable.cshtml",
                StatusCode = response.StatusCode
            };
            await view.ExecuteResultAsync(new ActionContext(context, context.GetRouteData(), new ActionDescriptor()));
        }
    }

    // SQLITE_BUSY, LOCKED, IOERR, CANTOPEN. Do not mask query or constraint errors.
    internal static bool IsUnavailable(Exception error) =>
        error.GetBaseException() is SqliteException { SqliteErrorCode: 5 or 6 or 10 or 14 };
}
