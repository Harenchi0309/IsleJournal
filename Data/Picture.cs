using SkiaSharp;

namespace IsleJournal.Data;

internal static class Picture
{
    public const int MaxBytes = 5 * 1024 * 1024;
    private static readonly SemaphoreSlim Decoders = new(2);

    public static async Task<CatalogImage> Read(IFormFile file, CancellationToken ct)
    {
        if (file.Length is <= 0 or > MaxBytes)
            throw new InvalidDataException("請選擇 5 MB 以內的圖片。");
        var ext = Path.GetExtension(file.FileName).ToLowerInvariant();
        var format = ext switch {
            ".jpg" or ".jpeg" => SKEncodedImageFormat.Jpeg,
            ".png" => SKEncodedImageFormat.Png,
            ".webp" => SKEncodedImageFormat.Webp,
            _ => throw new InvalidDataException("僅支援 JPG、PNG 或 WebP。")
        };
        await Decoders.WaitAsync(ct);
        try
        {
            using var stream = new MemoryStream();
            await file.CopyToAsync(stream, ct);
            using var data = SKData.CreateCopy(stream.ToArray());
            using var codec = SKCodec.Create(data);
            if (codec == null || codec.EncodedFormat != format)
                throw new InvalidDataException("圖片格式與副檔名不符，或檔案毀損。");
            int w = codec.Info.Width, h = codec.Info.Height;
            if (w < 1 || h < 1 || w > 8192 || h > 8192 || (long)w*h > 20_000_000)
                throw new InvalidDataException("圖片長寬須在 8192 像素內，總像素不可超過 2,000 萬。");
            using var original = new SKBitmap(w, h, SKColorType.Rgba8888, SKAlphaType.Premul);
            if (codec.GetPixels(original.Info, original.GetPixels()) != SKCodecResult.Success)
                throw new InvalidDataException("圖片無法完整讀取，請更換檔案。");
            var scale = Math.Min(1d, 2048d / Math.Max(w,h));
            int width = Math.Max(1,(int)Math.Round(w*scale)), height = Math.Max(1,(int)Math.Round(h*scale));
            var orientation = codec.EncodedOrigin;
            bool swap = orientation is SKEncodedOrigin.LeftTop or SKEncodedOrigin.RightTop
                or SKEncodedOrigin.RightBottom or SKEncodedOrigin.LeftBottom;
            using var output = new SKBitmap(swap ? height : width, swap ? width : height);
            using var canvas = new SKCanvas(output);
            canvas.Clear(SKColors.White);
            canvas.Translate(output.Width / 2f, output.Height / 2f);
            switch (orientation)
            {
                case SKEncodedOrigin.TopRight: canvas.Scale(-1,1); break;
                case SKEncodedOrigin.BottomRight: canvas.RotateDegrees(180); break;
                case SKEncodedOrigin.BottomLeft: canvas.Scale(1,-1); break;
                case SKEncodedOrigin.LeftTop: canvas.RotateDegrees(90); canvas.Scale(1,-1); break;
                case SKEncodedOrigin.RightTop: canvas.RotateDegrees(90); break;
                case SKEncodedOrigin.RightBottom: canvas.RotateDegrees(90); canvas.Scale(-1,1); break;
                case SKEncodedOrigin.LeftBottom: canvas.RotateDegrees(-90); break;
            }
            using var image = SKImage.FromBitmap(original);
            canvas.DrawImage(image, SKRect.Create(-width/2f,-height/2f,width,height),
                new SKSamplingOptions(SKFilterMode.Linear));
            using var jpeg = output.Encode(SKEncodedImageFormat.Jpeg, 89);
            if (jpeg == null) throw new InvalidDataException("圖片轉檔失敗。");
            return new CatalogImage(Guid.NewGuid().ToString("N"),jpeg.ToArray());
        }
        finally { Decoders.Release(); }
    }
}
