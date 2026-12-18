import { onScopeDispose, ref, watch } from 'vue'
import { getJson } from '../api/client.js'
import { createFavoriteSearch } from '../favorites.js'

const pageSize = 6
const debounceMs = 300
const maxOffset = 2_147_483_647 // EF Core Skip 接受 Int32
export const favorites = Symbol('favorites')

function initialPage(raw) {
  const page = Number(raw)
  return Number.isInteger(page) && page > 0 && (page - 1) * pageSize <= maxOffset ? page : 1
}

function updateUrl(params, saved) {
  const url = new URL(location.href)
  for (const key of ['kind', 'view', 'sort', 'q', 'page']) url.searchParams.delete(key)
  for (const [key, value] of params) url.searchParams.set(key, value)
  if (saved) url.searchParams.set('view', 'saved')
  if (url.href !== location.href) history.replaceState(history.state, '', url)
}

function isPage(data, page) {
  return data?.page === page && data.pageSize === pageSize &&
    Number.isSafeInteger(data.totalCount) && data.totalCount >= 0 &&
    data.totalPages === Math.ceil(data.totalCount / pageSize) &&
    Array.isArray(data.items) && data.items.every(b =>
      Number.isInteger(b?.id) && typeof b.name === 'string' && typeof b.kind === 'string')
}

export function useCatalog() {
  const params = new URLSearchParams(location.search)
  const kind = ref(params.get('view') === 'saved' ? favorites : params.get('kind') || '')
  const search = ref(params.get('q') || '')
  const sort = ref(['asc', 'desc'].includes(params.get('sort')) ? params.get('sort') : '')
  const page = ref(initialPage(params.get('page')))
  const kinds = ref([])
  const kindStatus = ref('idle')
  const result = ref(null)
  const failed = ref(false)
  const retry = ref(0)
  let searchFavorites = createFavoriteSearch()
  // 每次離開收藏就釋放結果，下次進入重新檢查公開狀態。
  watch(kind, (_, previous) => {
    if (previous === favorites) searchFavorites = createFavoriteSearch()
  })

  const kindController = new AbortController()
  onScopeDispose(() => kindController.abort())

  async function loadKinds() {
    if (kindStatus.value === 'loading') return
    kindStatus.value = 'loading'
    try {
      const data = await getJson('bottles/kinds', { signal: kindController.signal })
      if (kindController.signal.aborted) return
      if (!Array.isArray(data) || !data.every(name => typeof name === 'string' && name)) {
        throw new TypeError('Invalid bottle kinds')
      }
      kinds.value = data
      kindStatus.value = 'ready'
      // 成功取得清單後才能判定網址失效。舊網址曾用 kind=收藏 表示收藏頁。
      if (kind.value && kind.value !== favorites && !data.includes(kind.value)) {
        kind.value = kind.value === '收藏' ? favorites : ''
      }
    } catch {
      if (!kindController.signal.aborted) kindStatus.value = 'error'
    }
  }

  async function loadPage({ q, selected, order, number }, signal) {
    const saved = selected === favorites
    const query = new URLSearchParams()
    if (selected && !saved) query.set('kind', selected)
    if (q) query.set('q', q)
    if (order) query.set('sort', order)
    if (number > 1) query.set('page', number)

    try {
      updateUrl(query, saved)
      const data = saved
        ? await searchFavorites({ q, sort: order, page: number, pageSize }, signal)
        : await getJson('bottles/search' + (query.size ? '?' + query : ''), { signal })

      // 即使舊請求已進入 JSON 解析，也不能再更新畫面或修正頁碼。
      if (signal.aborted) return
      if (!isPage(data, number)) throw new TypeError('Invalid bottle page')
      const lastPage = Math.max(1, data.totalPages)
      if (number > lastPage) {
        page.value = lastPage
        return
      }
      result.value = data
    } catch {
      if (!signal.aborted) failed.value = true
    }
  }

  void loadKinds()
  watch([search, kind, sort], () => { page.value = 1 })

  watch([search, kind, sort, page, retry], ([input, selected, order, number], previous, onCleanup) => {
    const controller = new AbortController()
    const q = input.trim()
    const load = () => loadPage({ q, selected, order, number }, controller.signal)
    let timer

    // 輸入改變或元件卸載時，取消等待中的計時器及已送出的請求。
    onCleanup(() => {
      clearTimeout(timer)
      controller.abort()
    })

    result.value = null
    failed.value = false
    const typing = previous.length > 0 && input !== previous[0] && q !== ''
    if (typing) timer = setTimeout(load, debounceMs)
    else void load()
  }, { immediate: true })

  function clear() {
    kind.value = ''
    search.value = ''
    sort.value = ''
    page.value = 1
  }

  function retrySearch() {
    retry.value++
  }

  return { search, kind, sort, page, kinds, kindStatus, loadKinds, result, failed, retrySearch, clear }
}
