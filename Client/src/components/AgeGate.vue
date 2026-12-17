<script setup>
import { ref, onMounted } from 'vue'
import IsleMark from './IsleMark.vue'
defineEmits(['adult', 'decline'])
const remember = ref(false)
const heading = ref(null)
onMounted(() => heading.value.focus({ preventScroll: true }))
</script>

<template>
  <main class="gate" aria-labelledby="age-title">
    <div class="wordmark">
      <IsleMark/>
      <div>嶼釀<small>ISLE JOURNAL</small></div>
    </div>
    <div class="invitation">
      <svg class="tracing" aria-hidden="true">
        <rect x="1" y="1" rx="19" pathLength="100"/>
      </svg>
      <div class="seal" aria-hidden="true">
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor">
          <circle cx="50" cy="50" r="43" stroke-dasharray="1 3" />
          <circle cx="50" cy="50" r="38" />
          <path d="M50 1l3 6-3 6-3-6zM50 87l3 6-3 6-3-6z" fill="currentColor"/>
          <text x="50" y="60" text-anchor="middle" fill="currentColor" stroke="none">18+</text>
        </svg>
      </div>
      <h1 id="age-title" ref="heading" tabindex="-1">您已年滿 18 歲了嗎？</h1>
      <p>歡迎來到嶼釀。本站包含酒類資訊，<br>請先確認您的年齡。</p>
      <div class="choices">
        <button class="yes" @click="$emit('adult', remember)">已滿 18 歲 <span aria-hidden="true">→</span></button>
        <button @click="$emit('decline')">未滿 18 歲</button>
      </div>
      <label><input v-model="remember" type="checkbox">在此裝置記住我 30 天</label>
    </div>
    <div class="warning">禁止酒駕　<span>◇</span>　未滿十八歲禁止飲酒</div>
  </main>
</template>

<style scoped>
.gate {
  min-height:100svh; padding:clamp(24px,6svh,78px) 16px 26px; position:relative; isolation:isolate;
  display:grid; grid-template-rows:1fr auto 1fr; justify-items:center; gap:26px; overflow:hidden;
  background:#10221f; text-align:center; color:#fff9eb;
}
.gate::before,.gate::after {content:''; position:absolute; inset:0; z-index:-1}
.gate::before {
  background:linear-gradient(#0418106b,transparent 40%,#03151294),url('../assets/island-dawn.jpg') center / cover;
}
.gate::after {
  background:radial-gradient(ellipse 48% 10% at 34% 55%,#fcf5df24,transparent),
    radial-gradient(ellipse 46% 12% at 76% 45%,#d2eee81e,transparent);
}
.wordmark {
  display:flex; align-items:center; gap:14px; align-self:start; text-align:left;
  font:600 31px/1.3 var(--serif); letter-spacing:.2em; text-shadow:0 2px 10px #0009;
}
.wordmark small {display:block; font-size:10px; color:#fff0d3; letter-spacing:.22em; margin-top:3px}
.mark {width:46px; stroke:#ffdfa6}
.invitation {
  width:min(100%,532px); padding:clamp(28px,5svh,56px) clamp(22px,4.2vw,60px) clamp(22px,4svh,46px);
  position:relative; border-radius:20px; background:linear-gradient(155deg,#18332fec,#081b18e8);
  box-shadow:0 28px 80px #00100e70, inset 0 0 0 1px #efcd8c82; backdrop-filter:blur(13px);
}
.tracing {position:absolute; inset:0; width:100%; height:100%; pointer-events:none}
.tracing rect {
  width:calc(100% - 2px); height:calc(100% - 2px); fill:none; stroke:#ffe2a5;
  stroke-width:1.6; stroke-dasharray:9 41; filter:drop-shadow(0 0 4px #f2b861);
}
.seal {display:flex; align-items:center; justify-content:center; gap:16px; color:#eec586}
.seal::before,.seal::after {content:''; width:17%; height:1px; background:linear-gradient(90deg,transparent,#dbb67c)}
.seal::after {transform:rotate(180deg)}
.seal svg {width:clamp(74px,11svh,98px); font:31px Georgia,serif}
h1 {font-size:clamp(23px,4vw,34px); letter-spacing:.05em; margin:21px 0 12px; outline:none; text-wrap:balance}
p {font-size:15px; color:#e0e1d6; margin:0; line-height:1.85; letter-spacing:.07em}
.choices {display:grid; grid-template-columns:1fr 1fr; gap:14px; margin:32px 0 16px}
.choices button {
  padding:13px 4px; border:1px solid #ebc894aa; border-radius:6px; color:#f7dbb1;
  font-size:16px; letter-spacing:.06em; transition:background .2s,box-shadow .2s;
}
.choices .yes {background:#e9c18b; color:#132521; font-weight:600}
.yes span {margin-left:6px}
.choices button:hover {background:#ffffff12}
.choices .yes:hover {background:#ffda9c; box-shadow:0 0 28px #f9be5940}
button:focus-visible,input:focus-visible {outline:2px solid #fff2ce; outline-offset:4px}
label {display:inline-flex; align-items:center; gap:9px; color:#d2d7cb; cursor:pointer; letter-spacing:.05em; font-size:14px; min-height:40px}
input {accent-color:#f2c383; margin:0; width:16px; height:16px; cursor:pointer}
.warning {align-self:end; letter-spacing:.17em; text-shadow:0 1px 6px #000; font-size:14px}
.warning span {color:var(--brass)}
.arrival-leave-active {position:fixed; inset:0; z-index:10; pointer-events:none}
@media(prefers-reduced-motion:no-preference) {
  .gate::after {animation:mist 16s ease-in-out infinite alternate}
  .tracing rect {animation:trace 8s linear infinite}
  .invitation {animation:appear .55s ease-out}
  .arrival-leave-active {transition:opacity .52s .18s}
  .arrival-leave-to {opacity:0}
  .arrival-leave-active .invitation {animation:depart .44s ease-in both}
  .arrival-leave-active .tracing rect {stroke-dasharray:50 0}
}
@keyframes appear {from{opacity:0;transform:translateY(14px)}}
@keyframes trace {to{stroke-dashoffset:-100}}
@keyframes mist {from{transform:translateX(-17%)}to{transform:translateX(18%)}}
@keyframes depart {to{opacity:0; transform:translateY(-9px) scale(.97); box-shadow:0 0 60px #efbb7244}}
@media(max-width:600px) {
  .gate::before {background-position:12% center}
  .choices {gap:10px; margin-top:24px}
  .choices button {letter-spacing:0; font-size:15px}
  .warning {letter-spacing:.08em; font-size:13px}
  p {font-size:14px; letter-spacing:.02em}
}
@media(max-width:360px) {.choices{grid-template-columns:1fr}h1{font-size:21px}}
@media(max-height:640px) {.gate{padding-block:16px; gap:14px}.seal svg{width:60px}.invitation{padding-block:20px}}
</style>
