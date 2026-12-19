namespace IsleJournal.Data;

public sealed record HomeDto(
    List<HomeMakerDto> Makers,
    Dictionary<string, List<HomeBottleDto>> ByKind,
    List<HomeBottleDto> Daily);

public sealed record HomeMakerDto(
    int Id, string Name, string English, string Description, int Photo, string? ImageId);

public sealed class HomeBottleDto
{
    public required int Id { get; init; }
    public required string Name { get; init; }
    public required string Kind { get; init; }
    public required double Abv { get; init; }
    public required int Photo { get; init; }
    public int? Label { get; init; }
    public string? ImageId { get; init; }
    public required string MakerName { get; init; }
    public required string English { get; init; }
    public required string Notes { get; init; }
}
