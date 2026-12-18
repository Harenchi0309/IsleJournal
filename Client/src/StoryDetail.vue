<script setup>
import { computed } from 'vue'
import BottleCard from './BottleCard.vue'
import Photo from './Photo.vue'

const props = defineProps({
  story: { type: Object, required: true }
})

const publishedDate = computed(() =>
  new Date(props.story.publishedUtc).toLocaleDateString('zh-TW', { timeZone: 'Asia/Taipei' })
)
const lines = computed(() => props.story.body.split(/\r?\n/).filter(Boolean))
</script>

<template>
  <div class="reading">
    <small>ISLAND JOURNAL　/　{{ story.topic }}　·　{{ publishedDate }}</small>
    <h1>{{ story.title }}</h1>
    <Photo :index="story.photo" />
  </div>
  <div class="prose">
    <p class="lead">{{ story.summary }}</p>
    <template v-for="(line, index) in lines" :key="index">
      <h3 v-if="line.startsWith('## ')">{{ line.slice(3) }}</h3>
      <p v-else>{{ line }}</p>
    </template>
    <a v-if="story.maker" class="go" :href="'/makers/' + story.maker.id">
      <Photo :index="story.maker.photo" :image-id="story.maker.imageId" />
      <strong>{{ story.maker.name }}</strong>
      <em>酒廠故事 ↗</em>
    </a>
  </div>
  <section v-if="story.bottle" class="block">
    <h2>文中酒款</h2>
    <div class="cards">
      <BottleCard :bottle="story.bottle" :makers="story.maker ? [story.maker] : []" />
    </div>
  </section>
</template>
