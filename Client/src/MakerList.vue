<script setup>
import Photo from './Photo.vue'

defineProps({
  makers: { type: Array, required: true }
})
</script>

<template>
  <small>THE MAKERS</small>
  <h1>酒廠巡禮</h1>
  <p v-if="!makers.length" class="intro">目前沒有公開的酒廠。</p>
  <div class="articles">
    <a v-for="maker in makers" :key="maker.id" :href="'/makers/' + maker.id">
      <article>
        <Photo :index="maker.photo" :image-id="maker.imageId" />
        <small>{{ maker.region }}</small>
        <h3>{{ maker.name }}</h3>
        <p>{{ maker.description }}</p>
      </article>
    </a>
  </div>
</template>
