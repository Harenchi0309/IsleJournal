import { postJson } from './api/client.js'

const batchSize = 100

export function readFavorites() {
  try {
    const ids = JSON.parse(localStorage.getItem('isle.favorites'))
    if (Array.isArray(ids)) {
      const valid = ids.filter(id => Number.isInteger(id) && id > 0 && id <= 2_147_483_647)
      return [...new Set(valid)]
    }
  } catch {
    // 儲存空間停用或資料損壞時，保留原始紀錄。
  }
  return []
}

function validBatch(items, ids) {
  if (!Array.isArray(items)) return false
  const expected = new Set(ids)
  for (const b of items) {
    // 可省略下架商品，但不能回傳重複或未要求的 ID。
    if (!expected.delete(b?.id)) return false
    if (typeof b.name !== 'string' || typeof b.kind !== 'string' ||
        typeof b.makerName !== 'string' || !Number.isInteger(b.makerId) ||
        !Number.isFinite(b.abv) || !Number.isInteger(b.photo) ||
        (b.label !== null && !Number.isInteger(b.label)) ||
        (b.imageId !== null && typeof b.imageId !== 'string')) return false
  }
  return true
}

async function fetchBatches(ids, q, signal) {
  const cards = []
  for (let start = 0; start < ids.length; start += batchSize) {
    const batch = ids.slice(start, start + batchSize)
    const items = await postJson('bottles/by-ids', { ids: batch, q }, { signal })
    signal.throwIfAborted()
    if (!validBatch(items, batch)) throw new TypeError('Invalid favorite batch')
    cards.push(...items)
  }
  return cards
}

// 與一般圖鑑一致，同濃度依上傳圖、瓶身圖和 ID 排序。
function recommended(a, b) {
  return Number(b.imageId != null) - Number(a.imageId != null) ||
    Number(b.label != null) - Number(a.label != null) ||
    a.id - b.id
}

export function createFavoriteSearch() {
  let cached
  return async function searchFavorites({ q, sort, page, pageSize }, signal) {
    const ids = readFavorites()
    const key = JSON.stringify([ids, q])
    // 同一組收藏與關鍵字只查一次。所有批次都成功才保留結果。
    if (cached?.key !== key) {
      const cards = await fetchBatches(ids, q, signal)
      signal.throwIfAborted()
      cached = { key, cards }
    }

    const direction = sort === 'asc' ? 1 : sort === 'desc' ? -1 : 0
    const matches = [...cached.cards].sort((a, b) => direction * (a.abv - b.abv) || recommended(a, b))
    const start = (page - 1) * pageSize
    return {
      items: matches.slice(start, start + pageSize),
      totalCount: matches.length, totalPages: Math.ceil(matches.length / pageSize), page, pageSize
    }
  }
}
