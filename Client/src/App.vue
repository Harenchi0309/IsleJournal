<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { ApiError, getJson } from './api/client.js'
import BrandHeader from './BrandHeader.vue'
import Home from './Home.vue'
import Catalog from './Catalog.vue'
import MakerList from './MakerList.vue'
import MakerDetail from './MakerDetail.vue'
import StoryList from './StoryList.vue'
import StoryDetail from './StoryDetail.vue'
import './isle.css'

defineEmits(['reset-age'])
const [, section, param] = location.pathname.split('/')
const id = param ? Number(param) : null
const labels={stories:'品牌專欄',bottles:'酒款圖鑑',makers:'酒廠巡禮'}
const makers=ref([]), bottles=ref([]), stories=ref([]), topics=ref([])
const ready=ref(false), failure=ref(''), story=ref(null)
const maker = computed(() => makers.value.find(m => m.id === id))
const bottleKind = computed(() => bottles.value.find(b => b.id === id)?.kind)
const categoryLink = computed(() => '/bottles?' + new URLSearchParams({ kind: bottleKind.value }))

onMounted(async () => {
  try {
    const data = await Promise.all([
      getJson('makers'),
      getJson('bottles'),
      !section || section === 'makers' || (section === 'stories' && !id) ? getJson('stories') : [],
      !section || (section === 'stories' && !id) ? getJson('topics') : [],
      section === 'stories' && id ? getJson('stories/' + id) : null
    ])
    ;[makers.value, bottles.value, stories.value, topics.value, story.value] = data
    const entry = section === 'makers' ? maker.value
      : section === 'bottles' ? bottles.value.find(b => b.id === id)
      : story.value
    if (param && !entry) {
      failure.value = '找不到這筆資料。'
      return
    }
    document.title = '嶼釀｜' + (entry?.name || entry?.title || labels[section] || '酒廠探索與品牌專欄')
    ready.value = true
    await nextTick()
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
  } catch (error) {
    failure.value = error instanceof ApiError ? error.message : '資料載入失敗，請稍後再試。'
  }
})
</script>

<template>
  <div v-if="!ready" class="center loading" role="status">
    <p>{{ failure || '嶼釀　·　載入中' }}</p><a v-if="failure" class="outline" href="/">回首頁</a>
  </div>
  <template v-else>
    <Home v-if="!section" :makers="makers" :bottles="bottles" :stories="stories"><BrandHeader/></Home>
    <div v-else id="inner">
      <BrandHeader/>
      <main class="wrap fade">
        <div class="crumb"><a href="/">首頁</a><i>／</i>
          <a :href="'/'+section">{{ labels[section] }}</a>
          <template v-if="section==='bottles' && id"><i>／</i><a :href="categoryLink">{{ bottleKind }}</a></template>
          <template v-if="story"><i>／</i><a :href="'/stories?topic='+story.topicId">{{story.topic}}</a></template>
        </div>
        <Catalog v-if="section==='bottles'" :id="id" :makers="makers" :bottles="bottles"/>
        <template v-if="section === 'makers'">
          <MakerDetail v-if="maker" :maker="maker" :bottles="bottles" :stories="stories" />
          <MakerList v-else :makers="makers" />
        </template>
        <StoryDetail v-if="story" :story="story" :makers="makers" />
      </main>
    </div>
    <StoryList
      v-if="!section || (section === 'stories' && !id)"
      :stories="stories"
      :topics="topics"
    />
    <footer><nav><a href="/">首頁</a><a href="/makers">酒廠巡禮</a><a href="/bottles">酒款圖鑑</a><a href="/stories">品牌專欄</a>
      <button @click="$emit('reset-age')">重新確認年齡</button>
    </nav>嶼釀　 ·　禁止酒駕　未滿十八歲禁止飲酒</footer>
  </template>
</template>
