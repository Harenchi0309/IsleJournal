namespace IsleJournal.Data;

public sealed record StoryDetailDto(
    int Id, string Title, string Summary, string Body, int Photo,
    DateTime? PublishedUtc, int TopicId, string Topic,
    StoryBottleDto? Bottle, StoryMakerDto? Maker);

public sealed record StoryBottleDto(
    int Id, string Name, string Kind, double Abv, int Photo,
    int? Label, string? ImageId, int MakerId);

public sealed record StoryMakerDto(int Id, string Name, int Photo, string? ImageId);
