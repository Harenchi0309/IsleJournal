using IsleJournal.Data;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.ComponentModel.DataAnnotations;
using System.Security.Claims;

namespace IsleJournal.Controllers;

public class StoryForm
{
    public int Id { get; set; }
    public bool Published { get; set; }
    public int Revision { get; set; }
    [Required, StringLength(80)] public string Title { get; set; } = "";
    [Required, StringLength(180)] public string Summary { get; set; } = "";
    [Required, StringLength(12000)] public string Body { get; set; } = "";
    [Range(0, 7)] public int Photo { get; set; }
    public int TopicId { get; set; }
    public int? BottleId { get; set; }
    public DateTime? Schedule { get; set; }
}

[Authorize(Roles = "Editor")]
[Route("desk")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public class DeskController(Journal db, TimeProvider clock, IConfiguration settings) : Controller
{
    [AllowAnonymous, HttpGet("login")]
    public IActionResult Login() => View(settings["ISLE_DEMO"] == "1");

    [AllowAnonymous, HttpPost("login")]
    public async Task<IActionResult> Enter()
    {
        // Explicitly enabled local preview. The server accepts loopback traffic only.
        if (settings["ISLE_DEMO"] != "1") return NotFound();
        var identity = new ClaimsIdentity(new[] {
            new Claim(ClaimTypes.Name, "Local demo"),
            new Claim(ClaimTypes.Role, "Editor")
        }, CookieAuthenticationDefaults.AuthenticationScheme);
        await HttpContext.SignInAsync(new ClaimsPrincipal(identity));
        return RedirectToAction(nameof(Index));
    }

    [HttpPost("logout")]
    public async Task<IActionResult> Logout()
    {
        await HttpContext.SignOutAsync();
        return Redirect("/");
    }

    [HttpGet("")]
    public async Task<IActionResult> Index()
    {
        ViewBag.Topics = await db.Topics.OrderBy(t => t.Position).ThenBy(t => t.Id).ToListAsync();
        return View(await db.Stories.Include(s => s.Topic).OrderByDescending(s => s.Id).ToListAsync());
    }

    [HttpGet("topics")]
    public async Task<IActionResult> Topics() =>
        View(await db.Topics.OrderBy(t => t.Position).ThenBy(t => t.Id).ToListAsync());

    private IActionResult TopicNotice(string message)
    {
        TempData["Notice"] = message;
        return RedirectToAction(nameof(Topics));
    }

    [HttpPost("reorder")]
    public async Task<IActionResult> Reorder(int[] ids)
    {
        var topics = await db.Topics.ToDictionaryAsync(t => t.Id);
        if (!ModelState.IsValid || ids.Length != topics.Count || !topics.Keys.ToHashSet().SetEquals(ids))
            return TopicNotice("分類清單有變動，請重新排序。");
        for (int i = 0; i < ids.Length; i++) topics[ids[i]].Position = i + 1;
        await db.SaveChangesAsync();
        return TopicNotice("分類順序已儲存。");
    }

    [HttpPost("topic")]
    public async Task<IActionResult> Topic(int id, string? name, int position, bool active)
    {
        name = name?.Trim();
        if (!ModelState.IsValid || string.IsNullOrEmpty(name) || name.Length > 24 ||
            position is < 0 or > 999 || await db.Topics.AnyAsync(t => t.Id != id && t.Name == name))
            return TopicNotice("分類名稱需唯一且在 24 字內，排序範圍為 0 至 999。");

        var topic = id == 0 ? new Topic { Name = name } : await db.Topics.FindAsync(id);
        if (topic == null) return NotFound();
        if (id == 0) db.Topics.Add(topic);
        topic.Name = name;
        topic.Position = position;
        topic.Active = active;
        try { await db.SaveChangesAsync(); }
        catch (DbUpdateException) { return TopicNotice("無法儲存分類，請確認名稱是否重複。"); }
        return TopicNotice("分類已更新。");
    }

    [HttpGet("edit/{id:int?}")]
    public async Task<IActionResult> Edit(int id = 0)
    {
        if (id == 0) return await Editor(new StoryForm());
        var s = await db.Stories.FindAsync(id);
        if (s == null) return NotFound();

        return await Editor(new StoryForm {
            Id = id, Published = s.Stage == Stage.Published, Revision = s.Revision, Title = s.Title, Summary = s.Summary,
            Body = s.Body, Photo = s.Photo, TopicId = s.TopicId, BottleId = s.BottleId,
            Schedule = s.DueUtc?.AddHours(8)
        });
    }

    private async Task<IActionResult> Editor(StoryForm form)
    {
        ViewBag.Topics = await db.Topics.OrderBy(t => t.Position).ToListAsync();
        ViewBag.Bottles = await db.Bottles.OrderBy(b => b.Id).ToListAsync();
        ViewBag.VisibleBottleIds = await db.PublicBottles.Select(b => b.Id).ToHashSetAsync();
        return View("Edit", form);
    }

    [HttpPost("save")]
    public async Task<IActionResult> Save(StoryForm form, string actionType)
    {
        var story = form.Id == 0 ? new Story { Title = "", Summary = "", Body = "" }
            : await db.Stories.FindAsync(form.Id);
        if (story == null) return NotFound();
        form.Published = story.Stage == Stage.Published;
        if (story.Revision != form.Revision || (form.Published && actionType != "publish"))
            return ConflictNotice();
        var now = clock.GetUtcNow().UtcDateTime;
        DateTime? due = null;
        if (actionType == "schedule")
        {
            if (form.Schedule is DateTime local && local.Year >= 2000)
                due = DateTime.SpecifyKind(local, DateTimeKind.Unspecified).AddHours(-8);
            if (due == null || due <= now)
                ModelState.AddModelError("", "請選擇未來的台北時間。");
        }
        else if (actionType is not ("draft" or "publish")) return BadRequest();

        if (!await db.Topics.AnyAsync(t => t.Id == form.TopicId && (t.Active || actionType == "draft")))
            ModelState.AddModelError("", "請指定有效分類，發布與排程須使用啟用中的分類。");
        if (form.BottleId != null && !await db.Bottles.AnyAsync(b => b.Id == form.BottleId))
            ModelState.AddModelError("", "找不到選擇的酒款。");
        if (!ModelState.IsValid) return await Editor(form);

        if (form.Id == 0) db.Stories.Add(story);
        story.Title = form.Title.Trim();
        story.Summary = form.Summary.Trim();
        story.Body = form.Body.Trim();
        story.Photo = form.Photo;
        story.TopicId = form.TopicId;
        story.BottleId = form.BottleId;
        story.Stage = actionType switch {
            "publish" => Stage.Published, "schedule" => Stage.Scheduled, _ => Stage.Draft
        };
        story.DueUtc = due;
        if (!form.Published) story.PublishedUtc = story.Stage == Stage.Published ? now : null;
        story.Revision++;
        return await Persist("文章已儲存。");
    }

    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw(int id, int revision)
    {
        var story = await db.Stories.FindAsync(id);
        if (story == null) return NotFound();
        if (story.Revision != revision || story.Stage != Stage.Published) return ConflictNotice();
        story.Stage = Stage.Withdrawn;
        story.Revision++;
        return await Persist("文章已下架，可重新編輯。");
    }

    private async Task<IActionResult> Persist(string message)
    {
        try { await db.SaveChangesAsync(); }
        catch (DbUpdateConcurrencyException) { return ConflictNotice(); }
        return Notice(message);
    }

    private IActionResult ConflictNotice() => Notice("文章已更新，請重新開啟以確認最新狀態。");

    private IActionResult Notice(string message)
    {
        TempData["Notice"] = message;
        return RedirectToAction(nameof(Index));
    }
}
