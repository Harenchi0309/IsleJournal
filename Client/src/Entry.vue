<script setup>
import { ref, onMounted, onUnmounted, watchEffect } from 'vue'
import App from './App.vue'
import AgeGate from './components/AgeGate.vue'
import UnderAge from './components/UnderAge.vue'
import { hasConfirmation, confirmAge, clearConfirmation } from './composables/ageChoice.js'

const screen = ref(hasConfirmation() ? 'journal' : 'gate')
watchEffect(() => {
  if (screen.value === 'gate') document.title = '年齡確認｜嶼釀'
  if (screen.value === 'orchard') document.title = '今天先喝果汁吧！'
})

function enter(remember) {
  confirmAge(remember)
  screen.value = 'journal'
}
function leave(next) {
  clearConfirmation()
  screen.value = next
  window.scrollTo(0, 0)
}
function restore(event) {
  if (event.persisted && screen.value === 'journal' && !hasConfirmation()) {
    screen.value = 'gate'
  }
}
onMounted(() => window.addEventListener('pageshow', restore))
onUnmounted(() => window.removeEventListener('pageshow', restore))
</script>

<template>
  <!-- Keep the original URL intact. Only mounting App starts the data requests. -->
  <App v-if="screen === 'journal'" @reset-age="leave('gate')" />
  <UnderAge v-else-if="screen === 'orchard'" @back="leave('gate')" />
  <Transition name="arrival" @before-leave="element => element.inert = true">
    <AgeGate v-if="screen === 'gate'" @adult="enter" @decline="leave('orchard')" />
  </Transition>
</template>
