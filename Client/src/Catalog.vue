<script setup>
import { ref, computed, watch } from 'vue'
import BottleCard from './BottleCard.vue'
import BottleImage from './BottleImage.vue'
import Photo from './Photo.vue'
const props = defineProps({ makers:Array, bottles:Array, id:Number })
const wine = computed(() => props.bottles.find(b=>b.id===props.id))
const maker = computed(() => props.makers.find(m=>m.id===wine.value?.makerId))
const others = computed(() => props.bottles.filter(b=>b.id!==props.id)
  .sort((a,b)=>Number(b.kind===wine.value.kind)-Number(a.kind===wine.value.kind)).slice(0,3))
const zoom = ref(null)
const saved = ref([])
try {
  const ids=JSON.parse(localStorage.getItem('isle.favorites'))
  if(Array.isArray(ids)) saved.value=ids.filter(Number.isInteger)
} catch {}
const favorite=computed(()=>saved.value.includes(props.id))
function toggle(){
  saved.value=favorite.value?saved.value.filter(n=>n!==props.id):[...saved.value,props.id]
  try { localStorage.setItem('isle.favorites',JSON.stringify(saved.value)) } catch {}
}
const params=new URLSearchParams(location.search)
const all = Symbol('all')
const favorites = Symbol('favorites')
const categories = [...new Set(props.bottles.map(b => b.kind))]
const filters = [
  { value: all, label: '全部' },
  ...categories.map(value => ({ value, label: ['全部', '收藏'].includes(value) ? '類別・' + value : value })),
  { value: favorites, label: '收藏' }
]
const requested = params.get('kind')
function initialCategory() {
  if (params.get('view') === 'saved') return favorites
  if (categories.includes(requested)) return requested
  return requested === '收藏' ? favorites : all
}
const kind = ref(initialCategory())
const search=ref(params.get('q')||'')
const sort=ref(params.get('sort')||'')
const page=ref(1)
const matches=computed(()=>props.bottles.filter(b=>{
  const m=props.makers.find(x=>x.id===b.makerId)
  return (kind.value===all || kind.value===b.kind || (kind.value===favorites && saved.value.includes(b.id))) &&
    [b.name,b.kind,b.english,b.notes,b.nose,b.palate,b.finish,b.process,m?.name,m?.region].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())
}).sort((a,b)=>sort.value==='asc'?a.abv-b.abv:sort.value==='desc'?b.abv-a.abv:0))
const count=computed(()=>Math.ceil(matches.value.length/6))
page.value=Math.max(1,Math.min(count.value,parseInt(params.get('page'))||1))
watch([kind,search,sort],()=>page.value=1)
watch([kind,search,sort,page],()=>{
  const query=new URLSearchParams()
  if(kind.value===favorites) query.set('view','saved')
  else if(kind.value!==all) query.set('kind',kind.value)
  if(search.value) query.set('q',search.value)
  if(sort.value) query.set('sort',sort.value)
  if(page.value>1) query.set('page',page.value)
  history.replaceState(null,'','/bottles'+(query.size?'?'+query:''))
})
function turn(i){page.value=i;window.scrollTo(0,0)}
</script>
<template>
  <template v-if="!id">
    <small>THE COLLECTION</small><h1>酒款圖鑑</h1>
    <div class="tools">
      <input type="search" placeholder="搜尋酒名、酒廠、風味" v-model="search" aria-label="搜尋酒款">
      <select v-model="sort" aria-label="排序"><option value="">推薦順序</option><option value="asc">酒精濃度由低至高</option><option value="desc">酒精濃度由高至低</option></select>
    </div>
    <div class="chips"><button v-for="filter in filters" :key="filter.value" :class="{chosen:kind===filter.value}" :aria-pressed="kind===filter.value" @click="kind=filter.value">{{filter.label}}</button></div>
    <p class="intro">{{ matches.length }} 款　<button @click="kind=all;search='';sort='';page=1">清除篩選</button></p>
    <p v-if="!matches.length">目前沒有符合條件的酒款。</p>
    <div class="cards"><BottleCard v-for="b in matches.slice((page-1)*6,page*6)" :key="b.id" :bottle="b" :makers="makers"/></div>
    <div class="pages" v-if="count>1"><button v-for="n in count" :key="n" :class="{chosen:n===page}" @click="turn(n)">{{n}}</button></div>
  </template>
  <template v-else-if="wine && maker">
    <div class="product">
      <div class="gallery"><BottleImage :bottle="wine"/>
        <button class="zoom" aria-label="放大圖片" @click="zoom.showModal()"><svg viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="M15 15l6 6M10 6v8M6 10h8"/></svg></button>
      </div>
      <div>
        <div class="row"><small>NO. {{ String(id).padStart(2,'0') }}　/　{{wine.kind}}</small>
          <button class="star" :aria-pressed="favorite" @click="toggle"><svg viewBox="0 0 24 24"><path d="M6 3h12v18l-6-4-6 4z"/></svg>{{ favorite?'已收藏':'收藏' }}</button>
        </div>
        <h1>{{ wine.name }}</h1><div class="name">{{wine.english}}</div><p class="intro">{{wine.notes}}</p>
        <span class="tag" v-for="n in wine.nose.split('、').filter(Boolean)" :key="n">{{n}}</span>
        <div class="spec"><span><b>產區</b>{{maker.region}}</span><span><b>酒精濃度</b>{{wine.abv}}% vol.</span><span><b>容量</b>{{wine.volume}} mL</span><span v-if="wine.process"><b>製程特色</b>{{wine.process}}</span></div>
        <a class="go" :href="'/makers/'+maker.id"><Photo :index="maker.photo" :image-id="maker.imageId"/><strong>{{maker.name}}</strong><em>酒廠故事　↗</em></a>
      </div>
    </div>
    <section v-if="wine.nose||wine.palate||wine.finish||wine.pairing" class="block">
      <small>TASTING NOTES</small><h2>風味筆記</h2>
      <div class="notes">
        <div v-if="wine.nose"><small>01　NOSE</small><b>香氣</b><p>{{wine.nose}}</p></div>
        <div v-if="wine.palate"><small>02　PALATE</small><b>口感</b><p>{{wine.palate}}</p></div>
        <div v-if="wine.finish"><small>03　FINISH</small><b>尾韻</b><p>{{wine.finish}}</p></div>
      </div>
      <div v-if="wine.pairing" class="pair"><small>搭餐建議</small>{{wine.pairing}}</div>
    </section>
    <section v-if="others.length" class="block"><div class="row"><h2>延伸探索</h2><a class="outline" href="/bottles">酒款圖鑑 ↗</a></div>
      <div class="cards"><BottleCard v-for="b in others" :key="b.id" :bottle="b" :makers="makers"/></div>
    </section>
    <dialog ref="zoom"><div class="row"><small>ISLE JOURNAL</small><button @click="zoom.close()">✕ 關閉</button></div><BottleImage :bottle="wine" /></dialog>
  </template>
</template>
