import { getJson } from './api/client.js'

export function readFavorites() {
  try {
    const ids = JSON.parse(localStorage.getItem('isle.favorites'))
    if (Array.isArray(ids)) return ids.filter(id => Number.isSafeInteger(id) && id > 0)
  } catch {
    // 儲存空間停用或資料損壞時，保留原始紀錄。
  }
  return []
}

// 收藏跨越多個分頁。在依 ID 查詢的端點完成前，只有開啟非空收藏才讀舊清單。
export function createFavoriteSearch() {
  let saved
  return async function searchFavorites({ q, sort, page, pageSize }, signal) {
    if (!saved) {
      const ids = new Set(readFavorites())
      if (!ids.size) saved = []
      else {
        const [bottles, makers] = await Promise.all([
          getJson('bottles', { signal }), getJson('makers', { signal })
        ])
        if (signal.aborted) return
        const byId = new Map(makers.map(m => [m.id, m]))
        saved = bottles.filter(b => ids.has(b.id)).map(b => ({
          ...b, makerName: byId.get(b.makerId)?.name, region: byId.get(b.makerId)?.region
        }))
      }
    }

    const term = q.toLowerCase()
    const matches = saved.filter(b => [
      b.name, b.kind, b.english, b.notes, b.nose, b.palate, b.finish, b.process, b.makerName, b.region
    ].join(' ').toLowerCase().includes(term))
    if (sort === 'asc') matches.sort((a, b) => a.abv - b.abv)
    if (sort === 'desc') matches.sort((a, b) => b.abv - a.abv)
    const start = (page - 1) * pageSize
    return {
      items: matches.slice(start, start + pageSize),
      totalCount: matches.length, totalPages: Math.ceil(matches.length / pageSize), page, pageSize
    }
  }
}
