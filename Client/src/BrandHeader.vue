<script setup>
import { ref } from 'vue'
import IsleMark from './components/IsleMark.vue'
const open = ref(false)
const trigger = ref(null)
function closeMenu() {
  if (!open.value) return
  open.value = false
  trigger.value.focus()
}
</script>

<template>
  <header @keydown.esc="closeMenu" @focusout="$event.relatedTarget && !$event.currentTarget.contains($event.relatedTarget) && (open = false)">
    <a class="brand" href="/"><IsleMark/><div>嶼釀<small>ISLE JOURNAL</small></div></a>
    <button ref="trigger" class="menu" aria-controls="public-links" :aria-expanded="open" @click="open = !open">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="open ? 'M5 5L19 19M19 5L5 19' : 'M2 5H22M2 12H22M2 19H22'"/></svg>
      {{ open ? '關閉' : '選單' }}
    </button>
    <nav id="public-links" aria-label="主選單" :class="{open}" @click="open = false">
      <a href="/makers">酒廠巡禮</a><a href="/#discover">酒品探索</a><a href="/bottles">酒款圖鑑</a>
      <a href="/stories">品牌專欄</a><a class="outline" href="/desk">管理後台 ↗</a>
    </nav>
  </header>
</template>

<style scoped>
.menu {display:none}
@media(max-width:900px){
  .menu {display:flex; align-items:center; gap:9px; padding:12px 5px; font-size:15px}
  .menu svg {width:22px; stroke:var(--brass); stroke-width:1.5}
  nav {display:none; position:absolute; top:100%; right:0; width:min(320px,100%); padding:16px 24px;
    border:1px solid var(--line); background:#16211e; box-shadow:0 16px 45px #0005; border-radius:0 0 12px 12px}
  nav.open {display:grid; gap:0}
  nav a {padding:12px 0; font-size:16px}
  nav .outline {padding:10px 14px; margin:8px 0}
}
</style>
