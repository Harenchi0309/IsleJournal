<script setup>
import { computed } from 'vue'
import BottleImage from './BottleImage.vue'

const props = defineProps({ bottle: Object, makers: Array })
const maker = computed(() => props.makers.find(m => m.id === props.bottle.makerId))
</script>
<template>
  <a class="card" :href="'/bottles/' + bottle.id">
    <BottleImage :bottle="bottle" />
    <small>{{ bottle.kind }}　·　{{ bottle.abv }}%</small>
    <h3>{{ bottle.name }}</h3>
    <p v-if="maker">{{ maker.name }}　↗</p>
  </a>
</template>
