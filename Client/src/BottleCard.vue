<script setup>
import { computed } from 'vue'
import BottleImage from './BottleImage.vue'

const props = defineProps({ bottle: Object, makers: Array })
const makerName = computed(() =>
  props.bottle.makerName ?? props.makers?.find(m => m.id === props.bottle.makerId)?.name
)
</script>
<template>
  <a class="card" :href="'/bottles/' + bottle.id">
    <BottleImage :bottle="bottle" />
    <small>{{ bottle.kind }}　·　{{ bottle.abv }}%</small>
    <h3>{{ bottle.name }}</h3>
    <p v-if="makerName">{{ makerName }}　↗</p>
  </a>
</template>
