<script setup>
import { computed } from 'vue'
import BottleCard from './BottleCard.vue'
import Photo from './Photo.vue'

const props = defineProps({
  maker: { type: Object, required: true },
  bottles: { type: Array, required: true },
  stories: { type: Array, required: true }
})

const products = computed(() =>
  props.bottles.filter(bottle => bottle.makerId === props.maker.id)
)

const relatedStories = computed(() => {
  const bottleIds = new Set(products.value.map(bottle => bottle.id))
  return props.stories.filter(story => bottleIds.has(story.bottleId))
})
</script>

<template>
  <div class="cover">
    <Photo :index="maker.photo" :image-id="maker.imageId" />
    <small>{{ maker.english }}</small>
    <h1>{{ maker.name }}</h1>{{ maker.region }}
  </div>
  <div class="prose">
    <p class="lead">{{ maker.description }}</p>
    <h3 v-if="maker.heading">{{ maker.heading }}</h3>
    <p v-if="maker.history">{{ maker.history }}</p>
    <div v-if="maker.ingredient || maker.technique" class="spec">
      <span v-if="maker.ingredient"><b>原料</b>{{ maker.ingredient }}</span>
      <span v-if="maker.technique"><b>工藝</b>{{ maker.technique }}</span>
    </div>
    <p v-for="story in relatedStories" :key="story.id">
      <a :href="'/stories/' + story.id">專欄　・　{{ story.title }} ↗</a>
    </p>
  </div>
  <section v-if="products.length" class="block">
    <h2>代表酒款</h2>
    <div class="cards">
      <BottleCard v-for="bottle in products" :key="bottle.id" :bottle="bottle" :makers="[maker]" />
    </div>
  </section>
</template>
