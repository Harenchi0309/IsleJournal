import { ref } from 'vue'
import { ApiError, getJson } from '../api/client.js'

async function fetchPage(section, id) {
  if (id !== null && (!Number.isSafeInteger(id) || id <= 0)) return null

  if (!section) {
    const [makers, bottles, stories] = await Promise.all([
      getJson('makers'), getJson('bottles'), getJson('stories')
    ])
    return { makers, bottles, stories }
  }

  if (section === 'stories') {
    if (id !== null) return { story: await getJson('stories/' + id) }
    return { stories: await getJson('stories') }
  }

  if (section === 'makers') {
    if (id === null) return { makers: await getJson('makers') }
    const [maker, bottles, stories] = await Promise.all([
      getJson('makers/' + id), getJson('bottles'), getJson('stories')
    ])
    return { maker, bottles, stories }
  }

  if (section === 'bottles') {
    // 圖鑑由 Catalog 依篩選條件載入當頁，分類可單獨重試。
    if (id === null) return {}
    // 詳情頁也用公開清單選出推薦酒款。
    const [makers, bottles] = await Promise.all([getJson('makers'), getJson('bottles')])
    const bottle = bottles.find(item => item.id === id)
    return bottle ? { makers, bottles, bottle } : null
  }

  return null
}

export function usePageData(section, id) {
  const page = ref(null)
  const failure = ref('')
  const showStoryList = !section || (section === 'stories' && id === null)
  const topics = ref([])
  const topicStatus = ref('ready')

  async function loadTopics() {
    if (topicStatus.value === 'loading' || topicStatus.value === 'retrying') return
    topicStatus.value = topicStatus.value === 'error' ? 'retrying' : 'loading'
    try {
      const data = await getJson('topics')
      if (!Array.isArray(data) || !data.every(t => Number.isInteger(t?.id) && typeof t.name === 'string')) {
        throw new TypeError('Invalid topic list')
      }
      topics.value = data
      topicStatus.value = 'ready'
    } catch {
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
      failure.value = error instanceof ApiError ? error.message : '資料載入失敗，請稍後再試。'
    }
  }

  return { page, failure, load, showStoryList, topics, topicStatus, loadTopics }
}
