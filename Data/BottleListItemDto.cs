namespace IsleJournal.Data;

public sealed record BottleListItemDto(
    int Id, string Name, string Kind, double Abv, int Photo,
    int? Label, string? ImageId, int MakerId, string MakerName);

public sealed record BottlePageDto(
    List<BottleListItemDto> Items, int TotalCount, int Page, int PageSize, int TotalPages);
