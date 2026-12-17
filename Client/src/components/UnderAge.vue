<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
defineEmits(['back'])
const heading = ref(null)
const playing = ref(false)
const error = ref('')
let audio
function stop() {
  audio?.close()
  audio = null
  playing.value = false
}
async function toggleMusic() {
  if (playing.value) return stop()
  error.value = ''
  try {
    const ctx = new AudioContext()
    audio = ctx
    playing.value = true
    await ctx.resume()
    if (audio !== ctx) return
    // A short music-box melody generated locally, one beat per slot.
    const notes = [64,67,69,0,67,64,62,60,62,64,67,0,64,62,60,0,
      67,69,72,76,74,72,69,0,67,64,62,67,60]
    notes.forEach((note, i) => {
      if (!note) return
      const start = ctx.currentTime + .04 + i * .31
      const tone = ctx.createOscillator()
      const gain = ctx.createGain()
      tone.frequency.value = 440 * 2 ** ((note - 69) / 12)
      gain.gain.setValueAtTime(0, start)
      gain.gain.linearRampToValueAtTime(.105, start + .014)
      gain.gain.exponentialRampToValueAtTime(.0001, start + 1.15)
      tone.connect(gain).connect(ctx.destination)
      if (i === notes.length - 1) tone.onended = () => { if (audio === ctx) stop() }
      tone.start(start)
      tone.stop(start + 1.2)
    })
  } catch {
    stop()
    error.value = '這個瀏覽器暫時無法播放音樂。'
  }
}
onMounted(() => {
  heading.value.focus({ preventScroll: true })
  window.addEventListener('pagehide', stop)
})
onUnmounted(() => {
  window.removeEventListener('pagehide', stop)
  stop()
})
</script>

<template>
  <main class="orchard" aria-labelledby="orchard-title">
    <div class="spread">
      <div class="picture" :class="{ playing }">
        <img src="../assets/orchard.jpg" alt="台灣黑熊坐在柑橘樹下，捧著一杯柳橙汁開懷大笑">
        <span v-if="playing" aria-hidden="true">♫</span>
      </div>
      <div class="message">
        <svg viewBox="0 0 88 70" aria-hidden="true">
          <path d="M45 25Q53 3 74 9Q67 28 45 25M44 26Q43 3 19 4Q24 25 44 26" fill="#496d45"/>
          <circle cx="44" cy="45" r="21" fill="#ef8b27"/><path d="M31 43q1-6 8-10" fill="none" stroke="#ffe5ab" stroke-width="3" stroke-linecap="round"/>
        </svg>
        <small>果 園 午 後</small>
        <h1 ref="heading" id="orchard-title" tabindex="-1">今天先喝果汁吧！</h1>
        <p>未滿十八歲禁止飲酒。<br>陪小黑熊坐一會，聽首小曲吧。</p>
        <button class="song" @click="toggleMusic"><span aria-hidden="true">{{ playing ? '■' : '♫' }}</span>
          {{ playing ? '停止播放' : '聽聽〈橘子晴天〉' }}
        </button>
        <p v-if="error" role="status">{{ error }}</p>
        <button class="back" @click="$emit('back')">返回年齡確認</button>
      </div>
    </div>
  </main>
</template>

<style scoped>
.orchard {
  min-height:100svh; display:grid; place-items:center; padding:28px;
  background:radial-gradient(ellipse at 80% 0,#fff3c9,transparent 68%),#d9e8d3;
  color:#234432; text-align:center;
}
.spread {
  width:min(100%,1020px); display:grid; grid-template-columns:1.1fr 1fr; background:#fffaf0;
  border-radius:24px; overflow:hidden; box-shadow:0 30px 90px #345a3526;
}
.picture {position:relative; min-height:100%; overflow:hidden; background:#eece85}
img {position:absolute; inset:0; width:100%; height:100%; object-fit:cover}
.picture span {position:absolute; top:16%; right:23%; color:#234432; font-size:38px; text-shadow:0 0 8px white}
.message {align-self:center; padding:48px 18px}
svg {width:64px}
small {display:block; color:#935019; letter-spacing:.18em; font:600 14px system-ui}
h1 {font:600 clamp(25px,3vw,38px)/1.4 var(--serif); margin:24px 0 16px; letter-spacing:.04em; outline:none}
p {font-size:16px; letter-spacing:.04em; line-height:2; margin:0 0 28px}
button {display:block; margin:auto; letter-spacing:.06em}
button:focus-visible {outline:3px solid #b64c11; outline-offset:4px}
.song {padding:12px 26px; border-radius:40px; background:#28563b; color:white; min-width:222px}
.song:hover {background:#173d2a}
.song span {margin-right:6px}
.back {margin-top:20px; font-size:14px; padding:10px; text-decoration:underline; text-underline-offset:5px}
.back:hover {color:#934422}
@media(prefers-reduced-motion:no-preference){
  .picture span {animation:music 1.2s infinite ease-out}
  .message svg {animation:sway 3s ease-in-out infinite alternate}
}
@keyframes music {from{opacity:0;transform:translate(-12px,15px)}35%{opacity:1}to{opacity:0;transform:translate(12px,-28px) rotate(12deg)}}
@keyframes sway {from{transform:rotate(-9deg)}to{transform:rotate(9deg)}}
@media(max-width:760px) {
  .orchard {padding:16px}
  .spread {grid-template-columns:1fr; max-width:440px}
  .picture {height:min(90vw,45svh); min-height:215px}
  img {object-position:50% 47%}
  .message {padding:24px 8px 14px}
  svg {display:none}
  h1 {margin:12px 0}
  p {font-size:14px; margin-bottom:18px}
  .back {margin-top:10px}
}
</style>
