import { ref } from 'vue'
import { ApiError, getJson } from '../api/client.js'

async function loadStory(id) {
  const story = await getJson('stories/' + id)
  if (!story.bottle) return { story, makers: [] }

  // 酒廠是補充資訊，查詢失敗時仍保留文章和文中酒款。
  try {
    const maker = await getJson('makers/' + story.bottle.makerId)
    return { story, makers: [maker] }
  } catch (error) {
    if (!(error instanceof ApiError)) throw error
    return { story, makers: [] }
  }
}

async function fetchPage(section, id) {
  if (id !== null && (!Number.isSafeInteger(id) || id <= 0)) return null

  if (!section) {
    const [makers, bottles, stories, topics] = await Promise.all([
      getJson('makers'), getJson('bottles'), getJson('stories'), getJson('topics')
    ])
    return { makers, bottles, stories, topics }
  }

  if (section === 'stories') {
    if (id !== null) return loadStory(id)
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

  async function load() {
    page.value = null
    failure.value = ''
    try {
      page.value = await fetchPage(section, id)
      if (!page.value) failure.value = '找不到這筆資料。'
    } catch (error) {
      failure.value = error instanceof ApiError ? error.message : '資料載入失敗，請稍後再試。'
    }
  }

  return { page, failure, load }
}
