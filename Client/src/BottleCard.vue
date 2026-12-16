<script setup>
import BottleImage from './BottleImage.vue'
defineProps({ bottle: Object, makers: Array })
</script>
<template>
  <a class="card" :href="'/bottles/' + bottle.id">
    <BottleImage :bottle="bottle" />
    <small>{{ bottle.kind }}　·　{{ bottle.abv }}%</small>
    <h3>{{ bottle.name }}</h3>
    <p>{{ makers.find(m => m.id === bottle.makerId)?.name }}　↗</p>
  </a>
</template>
