<script setup>
import { computed, onMounted, nextTick } from 'vue'
import { usePageData } from './composables/usePageData.js'
import BrandHeader from './BrandHeader.vue'
import Home from './Home.vue'
import Catalog from './Catalog.vue'
import BottleDetail from './BottleDetail.vue'
import MakerList from './MakerList.vue'
import MakerDetail from './MakerDetail.vue'
import StoryList from './StoryList.vue'
import StoryDetail from './StoryDetail.vue'
import './isle.css'

defineEmits(['reset-age'])
const [, section, param] = location.pathname.split('/')
const id = param ? Number(param) : null
const labels = { stories: '品牌專欄', bottles: '酒款圖鑑', makers: '酒廠巡禮' }
const { page, failure, load, showStoryList, topics, topicStatus, topicHint, loadTopics } = usePageData(section, id)
const categoryLink = computed(() => '/bottles?' + new URLSearchParams({ kind: page.value.bottle.kind }))

onMounted(async () => {
  await load()
  if (!page.value) return

  const { maker, bottle, story } = page.value
  document.title = '嶼釀｜' + (bottle?.name || maker?.name || story?.title || labels[section] || '酒廠探索與品牌專欄')
  await nextTick()
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
})
</script>

<template>
  <div v-if="!page" class="center loading" role="status">
    <p>{{ failure || '嶼釀　·　載入中' }}</p><a v-if="failure" class="outline" href="/">回首頁</a>
  </div>
  <template v-else>
    <Home
      v-if="!section"
      :makers="page.makers"
      :by-kind="page.byKind"
      :daily="page.daily"
      :stories="page.stories"
    >
      <BrandHeader/>
    </Home>
    <div v-else id="inner">
      <BrandHeader/>
      <main class="wrap fade">
        <div class="crumb"><a href="/">首頁</a><i>／</i>
          <a :href="'/'+section">{{ labels[section] }}</a>
          <template v-if="page.bottle"><i>／</i><a :href="categoryLink">{{ page.bottle.kind }}</a></template>
          <template v-if="page.story"><i>／</i><a :href="'/stories?topic='+page.story.topicId">{{page.story.topic}}</a></template>
        </div>
        <BottleDetail
          v-if="page.bottle"
          :wine="page.bottle"
          :maker="page.maker"
          :recommendations="page.recommendations"
        />
        <Catalog v-else-if="section === 'bottles'" />
        <template v-if="section === 'makers'">
          <MakerDetail
            v-if="page.maker"
            :maker="page.maker"
            :bottles="page.bottles"
            :related-stories="page.relatedStories"
          />
          <MakerList v-else :makers="page.makers" />
        </template>
        <StoryDetail v-if="page.story" :story="page.story" />
      </main>
    </div>
    <StoryList
      v-if="showStoryList"
      :stories="page.stories"
      :topics="topics"
      :topic-status="topicStatus"
      :topic-hint="topicHint"
      @retry-topics="loadTopics"
    />
    <footer><nav><a href="/">首頁</a><a href="/makers">酒廠巡禮</a><a href="/bottles">酒款圖鑑</a><a href="/stories">品牌專欄</a>
      <button @click="$emit('reset-age')">重新確認年齡</button>
    </nav>嶼釀　 ·　禁止酒駕　未滿十八歲禁止飲酒</footer>
  </template>
</template>
