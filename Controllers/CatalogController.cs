using System.ComponentModel.DataAnnotations;
using IsleJournal.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace IsleJournal.Controllers;

public record CatalogRow(int Id, string Name, string Detail, string Category, bool Listed,
    int Revision, int Photo, int? Label, string? ImageId, bool ParentListed = true);

public class CatalogForm
{
    [Range(0,int.MaxValue)] public int Id { get; set; }
    public Guid IdempotencyKey { get; set; }
    public int Revision { get; set; }
    [Required(ErrorMessage = "請填寫名稱。"), StringLength(60)] public string Name { get; set; } = "";
    [StringLength(90)] public string? English { get; set; }
    [Required(ErrorMessage = "請填寫介紹。"), StringLength(500)] public string Description { get; set; } = "";
    [Range(0,7)] public int Photo { get; set; }
    public bool Listed { get; set; }
    [System.Text.Json.Serialization.JsonIgnore]
    public IFormFile? Upload { get; set; }
    public bool ResetImage { get; set; }
    [StringLength(60)] public string? Region { get; set; }
    [StringLength(100)] public string? Heading { get; set; }
    [StringLength(5000)] public string? History { get; set; }
    [StringLength(100)] public string? Technique { get; set; }
    [StringLength(100)] public string? Ingredient { get; set; }
    public int? MakerId { get; set; }
    [StringLength(24)] public string? Kind { get; set; }
    [Range(0,100,ErrorMessage="酒精濃度須為 0 到 100。")] public decimal? Abv { get; set; }
    [Range(1,100000,ErrorMessage="容量須為 1 到 100000 mL。")] public int? Volume { get; set; }
    [StringLength(120)] public string? Process { get; set; }
    [StringLength(160)] public string? Nose { get; set; }
    [StringLength(160)] public string? Palate { get; set; }
    [StringLength(160)] public string? Finish { get; set; }
    [StringLength(160)] public string? Pairing { get; set; }
}

[Authorize(Roles="Editor")]
[ResponseCache(NoStore=true, Location=ResponseCacheLocation.None)]
[Route("desk")]
public class CatalogController(Journal db) : Controller
{
    private bool IsMaker => RouteData.Values["section"]?.ToString() == "makers";
    private string AreaPath => IsMaker ? "/desk/makers" : "/desk/bottles";
    private string EntityName => IsMaker ? "酒廠" : "商品";

    [HttpGet("media/{id}")]
    public async Task<IActionResult> Image(string id)
    {
        var image = await db.Images.FindAsync(id);
        return image == null ? NotFound() : File(image.Bytes, "image/jpeg");
    }

    [HttpGet("{section:regex(^(makers|bottles)$)}")]
    public async Task<IActionResult> Index()
    {
        ViewBag.IsMaker = IsMaker;
        var rows = IsMaker
            ? await db.Makers.AsNoTracking().OrderByDescending(m => m.Id)
                .Select(m => new CatalogRow(m.Id,m.Name,m.Region,
                    db.Bottles.Count(b=>b.MakerId==m.Id)+" 款商品",m.Listed,m.Revision,m.Photo,null,m.ImageId,true))
                .ToListAsync()
            : await (from b in db.Bottles.AsNoTracking()
                     join m in db.Makers on b.MakerId equals m.Id
                     orderby b.Id descending
                     select new CatalogRow(b.Id,b.Name,m.Name,b.Kind,b.Listed,b.Revision,
                         b.Photo,b.Label,b.ImageId,m.Listed)).ToListAsync();
        return View(rows);
    }

    [HttpGet("{section:regex(^(makers|bottles)$)}/edit/{id:int?}")]
    public async Task<IActionResult> Edit(int id=0)
    {
        if (id == 0) return await Editor(new CatalogForm { IdempotencyKey=Guid.NewGuid(), Photo=IsMaker?4:0 });
        if (IsMaker)
        {
            var m = await db.Makers.FindAsync(id);
            if (m == null) return NotFound();
            return await Editor(new CatalogForm {
                Id=id, Revision=m.Revision, Name=m.Name, English=m.English, Photo=m.Photo,
                Region=m.Region, Heading=m.Heading, History=m.History, Description=m.Description,
                Technique=m.Technique, Ingredient=m.Ingredient, Listed=m.Listed
            },m.ImageId);
        }
        var b = await db.Bottles.FindAsync(id);
        if (b == null) return NotFound();
        return await Editor(new CatalogForm {
            Id=id, Revision=b.Revision, Name=b.Name, English=b.English, Photo=b.Photo,
            Kind=b.Kind, Abv=(decimal)b.Abv, Volume=b.Volume, Description=b.Notes,
            MakerId=b.MakerId, Process=b.Process, Nose=b.Nose, Palate=b.Palate,
            Finish=b.Finish, Pairing=b.Pairing, Listed=b.Listed
        },b.ImageId,b.Label);
    }

    private async Task<IActionResult> Editor(CatalogForm form, string? imageId=null, int? label=null)
    {
        ViewBag.IsMaker=IsMaker;
        ViewBag.ImageId=imageId;
        ViewBag.Label=label;
        if (!IsMaker)
        {
            ViewBag.Makers=await db.Makers.AsNoTracking().OrderBy(m=>m.Name).ToListAsync();
            ViewBag.Kinds=await db.Bottles.Select(b=>b.Kind).Distinct().OrderBy(x=>x).ToListAsync();
        }
        return View("Edit",form);
    }

    [HttpPost("{section:regex(^(makers|bottles)$)}/save")]
    [RequestSizeLimit(6*1024*1024)]
    public async Task<IActionResult> Save(CatalogForm form, CancellationToken ct)
    {
        if (form.Id == 0 && form.IdempotencyKey == Guid.Empty)
            ModelState.AddModelError("", "缺少有效的新增識別碼，請複製內容並重新開啟表單。");
        Maker? maker=null;
        Bottle? bottle=null;
        if (form.Id!=0)
        {
            if(IsMaker) maker=await db.Makers.FindAsync(form.Id);
            else bottle=await db.Bottles.FindAsync(form.Id);
            if(maker==null && bottle==null) return NotFound();
            if((maker?.Revision ?? bottle!.Revision)!=form.Revision)
                return await Redisplay(form, maker?.ImageId ?? bottle?.ImageId, bottle?.Label, ConflictMessage);
        }
        if(IsMaker)
        {
            if(string.IsNullOrWhiteSpace(form.Region)) ModelState.AddModelError("Region","請填寫產區。");
        }
        else
        {
            if(string.IsNullOrWhiteSpace(form.Kind)) ModelState.AddModelError("Kind","請填寫酒款類別。");
            if(form.Volume==null || form.Abv==null) ModelState.AddModelError("Volume","請填寫容量和酒精濃度。");
            if(!await db.Makers.AnyAsync(m=>m.Id==form.MakerId,ct))
                ModelState.AddModelError("MakerId","請指定酒廠。");
        }
        var oldImage=maker?.ImageId ?? bottle?.ImageId;
        CatalogImage? image=null;
        if(ModelState.IsValid && form.Upload!=null)
        {
            try { image=await Picture.Read(form.Upload,ct); }
            catch(InvalidDataException e) { ModelState.AddModelError("Upload",e.Message); }
        }
        if(!ModelState.IsValid) return await Editor(form,oldImage,bottle?.Label);
        var imageId=image?.Id ?? (form.ResetImage ? null : oldImage);
        if(image!=null) db.Images.Add(image);
        if(oldImage!=null && oldImage!=imageId && await db.Images.FindAsync(oldImage) is CatalogImage old)
            db.Images.Remove(old);

        CreateOperation? create = null;
        var imageHash = form.Id == 0 && image != null
            ? Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(image.Bytes)) : null;
        static string Clean(string? value) => value?.Trim() ?? "";
        if(IsMaker)
        {
            var item=new Maker(form.Id,Clean(form.Name),Clean(form.Region),Clean(form.Description),form.Photo) {
                English=Clean(form.English), Heading=Clean(form.Heading), History=Clean(form.History),
                Ingredient=Clean(form.Ingredient), Technique=Clean(form.Technique),
                ImageId=imageId, Listed=form.Listed, Revision=form.Revision+1
            };
            if (maker == null)
            {
                db.Makers.Add(item);
                create = CreateOperation.From(form.IdempotencyKey, "maker", new { form, imageHash }, () => item.Id);
            }
            else db.Entry(maker).CurrentValues.SetValues(item);
        }
        else
        {
            var item=new Bottle(form.Id,Clean(form.Name),Clean(form.Kind),Clean(form.Description),
                form.Photo,form.MakerId!.Value) {
                English=Clean(form.English), Abv=(double)form.Abv!.Value, Volume=form.Volume!.Value,
                Process=Clean(form.Process), Nose=Clean(form.Nose), Palate=Clean(form.Palate),
                Finish=Clean(form.Finish), Pairing=Clean(form.Pairing), Label=bottle?.Label,
                ImageId=imageId, Listed=form.Listed, Revision=form.Revision+1
            };
            if (bottle == null)
            {
                db.Bottles.Add(item);
                create = CreateOperation.From(form.IdempotencyKey, "bottle", new { form, imageHash }, () => item.Id);
            }
            else db.Entry(bottle).CurrentValues.SetValues(item);
        }
        return await Persist(EntityName+"已儲存。", form, oldImage, bottle?.Label, create);
    }

    [HttpPost("{section:regex(^(makers|bottles)$)}/listing")]
    public async Task<IActionResult> Listing(int id, int? revision, bool? listed)
    {
        if(!ModelState.IsValid || listed==null || revision==null) return BadRequest();
        if(IsMaker)
        {
            var m=await db.Makers.FindAsync(id);
            if(m==null) return NotFound();
            if(m.Revision!=revision) return Notice(ConflictMessage);
            m.Listed=listed.Value;
            m.Revision++;
        }
        else
        {
            var b=await db.Bottles.FindAsync(id);
            if(b==null) return NotFound();
            if(b.Revision!=revision) return Notice(ConflictMessage);
            b.Listed=listed.Value;
            b.Revision++;
        }
        return await Persist(EntityName+(listed.Value?"已上架。":"已下架。"));
    }

    private const string ConflictMessage = "資料已變動，請重新開啟最新版本再操作。";

    private Task<IActionResult> Redisplay(CatalogForm form, string? imageId, int? label, string error)
    {
        TempData["Notice"] = error;
        if (form.Upload != null) ModelState.AddModelError("Upload", "請重新選擇上傳圖片。");
        return Editor(form, imageId, label);
    }

    private async Task<IActionResult> Persist(string message, CatalogForm? form = null,
        string? imageId = null, int? label = null, CreateOperation? create = null)
    {
        var error = await EditorWrite.Save(db, HttpContext, ConflictMessage, create);
        if (error != null && form != null) return await Redisplay(form, imageId, label, error);
        return Notice(error ?? message);
    }

    private IActionResult Notice(string message)
    {
        TempData["Notice"] = message;
        return Redirect(AreaPath);
    }
}
