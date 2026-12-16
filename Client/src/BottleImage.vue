<script setup>
import Photo from './Photo.vue'
defineProps({ bottle: Object })
</script>
<template>
  <span class="bottle">
    <img v-if="bottle.imageId" class="uploaded" :src="'/media/'+bottle.imageId" :alt="bottle.name">
    <Photo v-else-if="bottle.label == null" :index="bottle.photo" />
    <img v-else :src="'/images/bottles.png'" :class="'label-' + bottle.label" :alt="bottle.name + ' 酒瓶'">
  </span>
</template>
