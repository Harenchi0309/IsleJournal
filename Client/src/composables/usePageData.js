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
