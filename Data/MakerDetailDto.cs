namespace IsleJournal.Data;

public sealed record MakerDetailDto(
    MakerInfoDto Maker, List<BottleListItemDto> Bottles, List<MakerStoryDto> RelatedStories);

public sealed record MakerInfoDto(
    int Id, string Name, string English, string Region, int Photo, string? ImageId,
    string Description, string Heading, string History, string Ingredient, string Technique);

public sealed record MakerStoryDto(int Id, string Title);
