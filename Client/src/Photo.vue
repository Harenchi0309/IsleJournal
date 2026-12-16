<script setup>
defineProps({ index: Number, imageId: String })
</script>
<template>
  <span class="photo" :class="'p' + (index % 4)" aria-hidden="true">
    <img v-if="imageId" class="uploaded" :src="'/media/'+imageId" alt="" draggable="false">
    <img v-else :src="index >= 4 ? '/images/scenery.png' : '/images/journal.jpg'" alt="" draggable="false">
  </span>
</template>
