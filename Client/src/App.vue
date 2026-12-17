<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import BrandHeader from './BrandHeader.vue'
import Home from './Home.vue'
import Photo from './Photo.vue'
import Catalog from './Catalog.vue'
import BottleCard from './BottleCard.vue'
import './isle.css'

defineEmits(['reset-age'])
const [, section, param] = location.pathname.split('/')
const id = param ? Number(param) : null
const labels={stories:'品牌專欄',bottles:'酒款圖鑑',makers:'酒廠巡禮'}
const makers=ref([]), bottles=ref([]), stories=ref([]), topics=ref([])
const ready=ref(false), failure=ref(''), story=ref(null)
const maker=computed(()=>makers.value.find(m=>m.id===(section==='stories'?story.value?.bottle?.makerId:id)))
const topic=ref(Number(new URLSearchParams(location.search).get('topic'))||0)
const articles=computed(()=>stories.value.filter(s=>!topic.value||s.topicId===topic.value))
const bottleKind = computed(() => bottles.value.find(b => b.id === id)?.kind)
const categoryLink = computed(() => '/bottles?' + new URLSearchParams({ kind: bottleKind.value }))
const products=computed(()=>bottles.value.filter(b=>b.makerId===id))
const related=computed(()=>stories.value.filter(s=>products.value.some(b=>b.id===s.bottleId)))
function selectTopic(value) {
  topic.value=value
  history.replaceState(null,'',location.pathname+(value?'?topic='+value:''))
}
async function read(path) {
  const response=await fetch('/api/'+path)
  if (!response.ok) throw new Error(response.status===404?'此內容尚未公開或已下架。':'資料載入失敗，請稍後再試。')
  return response.json()
}
onMounted(async()=>{
  try {
    const data=await Promise.all([read('makers'),read('bottles'),
      !section||section==='makers'||section==='stories'&&!id?read('stories'):[],
      !section||section==='stories'&&!id?read('topics'):[],
      section==='stories'&&id?read('stories/'+id):null])
    ;[makers.value,bottles.value,stories.value,topics.value,story.value]=data
    const entry=section==='makers'?maker.value:section==='bottles'?bottles.value.find(b=>b.id===id):story.value
    if(param && !entry)throw new Error('找不到這筆資料。')
    document.title='嶼釀｜'+(entry?.name||entry?.title||labels[section]||'酒廠探索與品牌專欄')
    ready.value=true
    await nextTick()
    if(location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView()
  }catch(err){failure.value=err.message}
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
        <template v-if="section==='makers'">
          <template v-if="maker">
            <div class="cover"><Photo :index="maker.photo" :image-id="maker.imageId"/><small>{{maker.english}}</small><h1>{{maker.name}}</h1>{{maker.region}}</div>
            <div class="prose">
              <p class="lead">{{maker.description}}</p><h3 v-if="maker.heading">{{maker.heading}}</h3><p v-if="maker.history">{{maker.history}}</p>
              <div v-if="maker.ingredient || maker.technique" class="spec"><span v-if="maker.ingredient"><b>原料</b>{{maker.ingredient}}</span><span v-if="maker.technique"><b>工藝</b>{{maker.technique}}</span></div>
              <p v-for="s in related" :key="s.id"><a :href="'/stories/'+s.id">專欄　・　{{s.title}} ↗</a></p>
            </div>
            <section v-if="products.length" class="block"><h2>代表酒款</h2><div class="cards"><BottleCard v-for="b in products" :key="b.id" :bottle="b" :makers="makers"/></div></section>
          </template>
          <template v-else>
            <small>THE MAKERS</small><h1>酒廠巡禮</h1>
            <p v-if="!makers.length" class="intro">目前沒有公開的酒廠。</p><div class="articles"><a v-for="m in makers" :key="m.id" :href="'/makers/'+m.id"><article><Photo :index="m.photo" :image-id="m.imageId"/><small>{{m.region}}</small><h3>{{m.name}}</h3><p>{{m.description}}</p></article></a></div>
          </template>
        </template>
        <template v-if="story">
          <div class="reading"><small>ISLAND JOURNAL　/　{{story.topic}}　·　{{new Date(story.publishedUtc).toLocaleDateString('zh-TW',{timeZone:'Asia/Taipei'})}}</small>
            <h1>{{story.title}}</h1><Photo :index="story.photo"/>
          </div>
          <div class="prose"><p class="lead">{{story.summary}}</p>
            <template v-for="(line,i) in story.body.split(/\r?\n/).filter(Boolean)" :key="i">
              <h3 v-if="line.startsWith('## ')">{{line.slice(3)}}</h3><p v-else>{{line}}</p>
            </template>
            <a v-if="maker" class="go" :href="'/makers/'+maker.id"><Photo :index="maker.photo" :image-id="maker.imageId"/><strong>{{maker.name}}</strong><em>酒廠故事 ↗</em></a>
          </div>
          <section v-if="story.bottle" class="block"><h2>文中酒款</h2><div class="cards"><BottleCard :bottle="story.bottle" :makers="makers"/></div></section>
        </template>
      </main>
    </div>
    <section v-if="!section||section==='stories'&&!id" id="journal">
      <div class="center"><small>ISLAND JOURNAL</small><h2>品牌專欄</h2></div>
      <div class="chips"><button :class="{chosen:!topic}" @click="selectTopic(0)">全部</button>
        <button v-for="t in topics" :key="t.id" :class="{chosen:t.id===topic}" @click="selectTopic(t.id)">{{t.name}}</button>
      </div>
      <div class="articles"><a v-for="s in articles" :key="s.id" :href="'/stories/'+s.id">
        <article><Photo :index="s.photo"/><small>{{s.topic}}</small><h3>{{s.title}}</h3><p>{{s.summary}}</p></article>
      </a></div><p v-if="!articles.length" class="center">尚無公開文章。</p>
    </section>
    <footer><nav><a href="/">首頁</a><a href="/makers">酒廠巡禮</a><a href="/bottles">酒款圖鑑</a><a href="/stories">品牌專欄</a>
      <button @click="$emit('reset-age')">重新確認年齡</button>
    </nav>嶼釀　 ·　禁止酒駕　未滿十八歲禁止飲酒</footer>
  </template>
</template>
