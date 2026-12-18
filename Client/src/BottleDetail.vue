<script setup>
import { computed, ref } from 'vue'
import BottleCard from './BottleCard.vue'
import BottleImage from './BottleImage.vue'
import Photo from './Photo.vue'
import { readFavorites } from './favorites.js'

const props = defineProps({
  wine: { type: Object, required: true },
  maker: { type: Object, required: true },
  recommendations: { type: Array, required: true }
})
const zoom = ref(null)
const saved = ref(readFavorites())
const favorite = computed(() => saved.value.includes(props.wine.id))

function toggle() {
  const id = props.wine.id
  saved.value = favorite.value ? saved.value.filter(n => n !== id) : [...saved.value, id]
  try {
    localStorage.setItem('isle.favorites', JSON.stringify(saved.value))
  } catch {
    // 瀏覽器停用儲存時，仍可在本頁切換收藏。
  }
}
</script>

<template>
  <div class="product">
    <div class="gallery">
      <BottleImage :bottle="wine" />
      <button class="zoom" aria-label="放大圖片" @click="zoom.showModal()">
        <svg viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="M15 15l6 6M10 6v8M6 10h8"/></svg>
      </button>
    </div>
    <div>
      <div class="row">
        <small>NO. {{ String(wine.id).padStart(2, '0') }}　/　{{ wine.kind }}</small>
        <button class="star" :aria-pressed="favorite" @click="toggle">
          <svg viewBox="0 0 24 24"><path d="M6 3h12v18l-6-4-6 4z"/></svg>
          {{ favorite ? '已收藏' : '收藏' }}
        </button>
      </div>
      <h1>{{ wine.name }}</h1>
      <div class="name">{{ wine.english }}</div>
      <p class="intro">{{ wine.notes }}</p>
      <span class="tag" v-for="n in wine.nose.split('、').filter(Boolean)" :key="n">{{ n }}</span>
      <div class="spec">
        <span><b>產區</b>{{ maker.region }}</span>
        <span><b>酒精濃度</b>{{ wine.abv }}% vol.</span>
        <span><b>容量</b>{{ wine.volume }} mL</span>
        <span v-if="wine.process"><b>製程特色</b>{{ wine.process }}</span>
      </div>
      <a class="go" :href="'/makers/' + maker.id">
        <Photo :index="maker.photo" :image-id="maker.imageId" />
        <strong>{{ maker.name }}</strong>
        <em>酒廠故事　↗</em>
      </a>
    </div>
  </div>
  <section v-if="wine.nose || wine.palate || wine.finish || wine.pairing" class="block">
    <small>TASTING NOTES</small>
    <h2>風味筆記</h2>
    <div class="notes">
      <div v-if="wine.nose"><small>01　NOSE</small><b>香氣</b><p>{{ wine.nose }}</p></div>
      <div v-if="wine.palate"><small>02　PALATE</small><b>口感</b><p>{{ wine.palate }}</p></div>
      <div v-if="wine.finish"><small>03　FINISH</small><b>尾韻</b><p>{{ wine.finish }}</p></div>
    </div>
    <div v-if="wine.pairing" class="pair"><small>搭餐建議</small>{{ wine.pairing }}</div>
  </section>
  <section v-if="recommendations.length" class="block">
    <div class="row"><h2>延伸探索</h2><a class="outline" href="/bottles">酒款圖鑑 ↗</a></div>
    <div class="cards">
      <BottleCard v-for="b in recommendations" :key="b.id" :bottle="b" />
    </div>
  </section>
  <dialog ref="zoom" :aria-label="wine.name">
    <div class="row">
      <small>ISLE JOURNAL</small>
      <button @click="zoom.close()"><span aria-hidden="true">✕</span> 關閉</button>
    </div>
    <BottleImage :bottle="wine" />
  </dialog>
</template>
