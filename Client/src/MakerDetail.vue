<script setup>
import BottleCard from './BottleCard.vue'
import Photo from './Photo.vue'

defineProps({
  maker: { type: Object, required: true },
  bottles: { type: Array, required: true },
  relatedStories: { type: Array, required: true }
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
  <section v-if="bottles.length" class="block">
    <h2>代表酒款</h2>
    <div class="cards">
      <BottleCard v-for="bottle in bottles" :key="bottle.id" :bottle="bottle" />
    </div>
  </section>
</template>
