import { ref } from 'vue'
import { ApiError, getJson, traceHint } from '../api/client.js'

function isHomeSelection(items, kind) {
  return Array.isArray(items) && items.length <= 2 && items.every(b =>
    Number.isInteger(b?.id) && typeof b.name === 'string' && typeof b.makerName === 'string' &&
    typeof b.kind === 'string' && (!kind || b.kind === kind) && Number.isFinite(b.abv) &&
    typeof b.english === 'string' && typeof b.notes === 'string')
}

async function fetchHome() {
  const { makers, byKind, daily } = await getJson('home')
  const validMakers = Array.isArray(makers) && makers.length <= 5 && makers.every(m =>
    Number.isInteger(m?.id) && typeof m.name === 'string' && typeof m.english === 'string' &&
    typeof m.description === 'string')
  if (!validMakers ||
      !byKind || typeof byKind !== 'object' || Array.isArray(byKind) ||
      !Object.entries(byKind).every(([kind, items]) => isHomeSelection(items, kind)) ||
      !isHomeSelection(daily)) {
    throw new TypeError('Invalid home data')
  }
  return { makers, byKind, daily }
}

async function fetchPage(section, id) {
  if (id !== null && (!Number.isSafeInteger(id) || id <= 0)) return null

  if (!section) {
    // 蜂巢與下方專欄共用文章清單，分類仍獨立載入。
    const [home, stories] = await Promise.all([fetchHome(), getJson('stories')])
    return { ...home, stories }
  }

  if (section === 'stories') {
    if (id !== null) return { story: await getJson('stories/' + id) }
    return { stories: await getJson('stories') }
  }

  if (section === 'makers') {
    if (id === null) return { makers: await getJson('makers') }
    const { maker, bottles, relatedStories } = await getJson('makers/' + id + '/detail')
    if (maker?.id !== id || typeof maker.name !== 'string' ||
        !Array.isArray(bottles) || !bottles.every(b => Number.isInteger(b?.id) && b.makerId === id) ||
        !Array.isArray(relatedStories) || !relatedStories.every(s => Number.isInteger(s?.id) && typeof s.title === 'string')) {
      throw new TypeError('Invalid maker detail')
    }
    return { maker, bottles, relatedStories }
  }

  if (section === 'bottles') {
    // 圖鑑由 Catalog 依篩選條件載入當頁，分類可單獨重試。
    if (id === null) return {}
    const { bottle, maker, recommendations } = await getJson('bottles/' + id + '/detail')
    if (bottle?.id !== id || typeof bottle.name !== 'string' || typeof bottle.nose !== 'string' ||
        !Number.isInteger(maker?.id) || typeof maker.name !== 'string' ||
        !Array.isArray(recommendations) || !recommendations.every(b => Number.isInteger(b?.id))) {
      throw new TypeError('Invalid bottle detail')
    }
    return { bottle, maker, recommendations }
  }

  return null
}

export function usePageData(section, id) {
  const page = ref(null)
  const failure = ref('')
  const showStoryList = !section || (section === 'stories' && id === null)
  const topics = ref([])
  const topicStatus = ref('ready')
  const topicHint = ref('')

  async function loadTopics() {
    if (topicStatus.value === 'loading' || topicStatus.value === 'retrying') return
    topicHint.value = ''
    topicStatus.value = topicStatus.value === 'error' ? 'retrying' : 'loading'
    try {
      const data = await getJson('topics')
      if (!Array.isArray(data) || !data.every(t => Number.isInteger(t?.id) && typeof t.name === 'string')) {
        throw new TypeError('Invalid topic list')
      }
      topics.value = data
      topicStatus.value = 'ready'
    } catch (error) {
      topicHint.value = traceHint(error)
      topicStatus.value = 'error'
    }
  }

  async function load() {
    page.value = null
    failure.value = ''
    // 文章列表可先顯示全部文章，不必等待分類。
    if (showStoryList) void loadTopics()
    try {
      page.value = await fetchPage(section, id)
      if (!page.value) failure.value = '找不到這筆資料。'
    } catch (error) {
      failure.value = error instanceof ApiError ? error.message + traceHint(error) : '資料載入失敗，請稍後再試。'
    }
  }

  return { page, failure, load, showStoryList, topics, topicStatus, topicHint, loadTopics }
}
