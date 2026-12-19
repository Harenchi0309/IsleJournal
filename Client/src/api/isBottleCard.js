// 搜尋與收藏共用 BottleListItemDto，濃度範圍與後台表單一致。
export function isBottleCard(b) {
  return Number.isInteger(b?.id) &&
    typeof b.name === 'string' &&
    typeof b.kind === 'string' &&
    Number.isFinite(b.abv) && b.abv >= 0 && b.abv <= 100 &&
    Number.isInteger(b.photo) &&
    (b.label === null || Number.isInteger(b.label)) &&
    (b.imageId === null || typeof b.imageId === 'string') &&
    Number.isInteger(b.makerId) &&
    typeof b.makerName === 'string'
}
