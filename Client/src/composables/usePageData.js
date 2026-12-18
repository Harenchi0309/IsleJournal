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
    const [stories, topics] = await Promise.all([getJson('stories'), getJson('topics')])
    return { stories, topics }
  }

  if (section === 'makers') {
    if (id === null) return { makers: await getJson('makers') }
    const [maker, bottles, stories] = await Promise.all([
      getJson('makers/' + id), getJson('bottles'), getJson('stories')
    ])
    return { maker, bottles, stories }
  }

  if (section === 'bottles') {
    // 詳情頁也用公開清單選出推薦酒款。
    const [makers, bottles] = await Promise.all([getJson('makers'), getJson('bottles')])
    if (id === null) return { makers, bottles }
    const bottle = bottles.find(item => item.id === id)
    return bottle ? { makers, bottles, bottle } : null
  }

  return null
}

export function usePageData(section, id) {
  const page = ref(null)
  const failure = ref('')
  const homeTopics = ref([])
  const topicStatus = ref('ready')

  async function loadHomeTopics() {
    if (topicStatus.value === 'loading' || topicStatus.value === 'retrying') return
    topicStatus.value = topicStatus.value === 'error' ? 'retrying' : 'loading'
    try {
      const topics = await getJson('topics')
      if (!Array.isArray(topics)) throw new TypeError('Expected a topic list')
      homeTopics.value = topics
      topicStatus.value = 'ready'
    } catch {
      topicStatus.value = 'error'
    }
  }

  async function load() {
    page.value = null
    failure.value = ''
    // 分類與首頁主內容同時載入，主內容不必等待分類。
    if (!section) void loadHomeTopics()
    try {
      page.value = await fetchPage(section, id)
      if (!page.value) failure.value = '找不到這筆資料。'
    } catch (error) {
      failure.value = error instanceof ApiError ? error.message : '資料載入失敗，請稍後再試。'
    }
  }

  return { page, failure, load, homeTopics, topicStatus, loadHomeTopics }
}
