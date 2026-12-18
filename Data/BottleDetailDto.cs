namespace IsleJournal.Data;

public sealed record BottleDetailDto(
    BottleInfoDto Bottle, BottleMakerDto Maker, List<BottleListItemDto> Recommendations);

public sealed record BottleInfoDto(
    int Id, string Name, string English, string Kind, string Notes,
    int Photo, int? Label, string? ImageId, double Abv, int Volume,
    string Process, string Nose, string Palate, string Finish, string Pairing);

public sealed record BottleMakerDto(
    int Id, string Name, string Region, int Photo, string? ImageId);
