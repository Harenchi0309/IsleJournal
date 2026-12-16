<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Photo from './Photo.vue'
import BottleCard from './BottleCard.vue'
const props = defineProps({ makers: Array, bottles: Array, stories: Array })
const slides = computed(() => props.makers.slice(0, 5))
const position = ref(0)
const current = computed(() => ((position.value % slides.value.length) + slides.value.length) % slides.value.length)
const steps = computed(() => {
  const count = slides.value.length
  return Array.from({length:count}, (_,i) => i-Math.floor((count-1)/2))
})
const selected = computed(() => slides.value[current.value])
const offset = (step) => (current.value + step + slides.value.length) % slides.value.length
function change(step) {
  if (step === 0) {
    location.assign('/makers/' + selected.value.id)
    return
  }
  position.value += step
}
let startX
function swipe(e) {
  const delta = e.changedTouches[0].clientX - startX
  if (Math.abs(delta) > 36) {
    e.preventDefault()
    change(delta > 0 ? -1 : 1)
  }
}
const modes = [
  ['旬味手記', 2, ''], ['橡木時光', 4, '威士忌'], ['一期一會', 3, ''],
  ['海島精魂', 1, '琴酒'], ['米麴之歌', 6, '清酒'], ['葡園絮語', 5, '葡萄酒'], ['麥浪泡沫', 7, '啤酒']
]
const active = ref(1)
const kind = computed(() => modes[active.value][2])
const picks = computed(() => {
  if (active.value === 2) {
    const day = Math.floor((Date.now() + 8*3600000) / 86400000)
    return props.bottles.map((_,i,a) => a[(i+day)%a.length]).slice(0,2)
  }
  return props.bottles.filter(b => b.kind === kind.value).slice(0,2)
})
const divider = ref(null), grid = ref(null)
let observer
onMounted(() => {
  observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      entry.target.classList.toggle('show', entry.isIntersecting)
      if (entry.isIntersecting && entry.target === grid.value) observer.unobserve(entry.target)
    }
  }, { threshold: .1 })
  observer.observe(divider.value)
  observer.observe(grid.value)
})
onUnmounted(() => observer?.disconnect())
</script>
<template>
  <template v-if="!selected"><slot/><p class="intro center">目前沒有公開的酒廠。</p></template>
  <section v-else class="hero" id="home">
    <Photo v-for="m in slides" :key="m.id" :index="m.photo" :image-id="m.imageId" :class="{on:m.id===selected.id}" />
    <slot/>
    <div class="copy" aria-live="polite">
      <div class="fade" :key="selected.id">
        <div class="en">0{{ current+1 }}　/　0{{ slides.length }}　　 {{ selected.english }}</div>
        <h1>{{ selected.name }}</h1><p>{{ selected.description }}</p>
        <a class="outline" :href="'/makers/'+selected.id">進入酒廠　　 ↗</a>
      </div>
    </div>
    <div class="deck" aria-label="切換酒廠" @touchstart="startX=$event.touches[0].clientX" @touchend="swipe"
      @keydown.left.prevent="change(-1)" @keydown.right.prevent="change(1)">
      <button v-if="slides.length>1" class="arrow" aria-label="上一間" @click="change(-1)">‹</button>
      <TransitionGroup name="slide">
        <button v-for="d in steps" :key="position+d" class="tile"
          :class="{active:!d}" :aria-current="!d" @click="change(d)">
          <Photo :index="slides[offset(d)].photo" :image-id="slides[offset(d)].imageId" /><span>{{ slides[offset(d)].name }}</span>
        </button>
      </TransitionGroup>
      <button v-if="slides.length>1" class="arrow" aria-label="下一間" @click="change(1)">›</button>
    </div>
    <a class="scroll en" href="#discover">SCROLL</a>
  </section>
  <section id="discover">
    <div class="divider" ref="divider">
      <svg v-for="n in 5" :key="n" viewBox="0 0 40 40" aria-hidden="true">
        <path v-if="n%2" d="M20 38V11Q15 6 20 1Q25 6 20 11M20 19Q11 18 11 10Q20 12 20 19M20 19Q29 18 29 10Q20 12 20 19M20 29Q11 28 11 20Q20 22 20 29M20 29Q29 28 29 20Q20 22 20 29"/>
        <g v-else><path d="M20 11Q19 2 28 2M20 10Q8 13 7 3Q18 2 20 10Z"/><circle v-for="([cx,cy],i) in [[12,16],[20,16],[28,16],[16,23],[24,23],[20,30]]" :key="i" :cx="cx" :cy="cy" r="4"/></g>
      </svg>
    </div>
    <div class="center"><small>EXPLORE THE SPIRITS</small><h2>酒品探索</h2></div>
    <div class="explore">
      <div class="grid" ref="grid">
        <button v-for="([name,photo],i) in modes" :key="name" class="hex" :class="{active:i===active}"
          :aria-pressed="i===active" @click="active=i">
          <Photo :index="photo"/><span>{{ name }}</span>
        </button>
      </div>
      <div class="panel" aria-live="polite">
        <div class="fade" :key="active">
          <div class="row"><h3>{{ modes[active][0] }}</h3>
            <a class="outline" :href="active===0?'/stories':kind?'/bottles?kind='+encodeURIComponent(kind):'/bottles'">全部{{ active===0?'文章':kind||'酒款' }} ↗</a>
          </div>
          <template v-if="active===0">
            <a class="featured" v-for="s in stories.slice(0,3)" :key="s.id" :href="'/stories/'+s.id">
              <Photo :index="s.photo"/><div><small>{{s.topic}}</small><h3>{{s.title}} ↗</h3></div>
            </a><p v-if="!stories.length">尚無已發布文章</p>
          </template>
          <div v-else class="cards mini">
            <p v-if="!picks.length">此分類暫無上架商品。</p>
            <BottleCard v-for="b in picks" :key="b.id" :bottle="b" :makers="makers"/>
            <div class="single" v-if="picks.length===1">
              <small>{{ picks[0].english }}</small><p>{{ picks[0].notes }}</p>
              <a :href="'/bottles/'+picks[0].id">查看酒款 ↗</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
