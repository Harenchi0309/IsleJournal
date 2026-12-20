<script setup>
import { computed } from 'vue'
import BottleCard from './BottleCard.vue'
import { favorites, useCatalog } from './composables/useCatalog.js'

const {
  search, kind, sort, page, kinds, kindStatus, kindHint, loadKinds, result, failure, retrySearch, clear
} = useCatalog()

const filters = computed(() => [
  { value: '', label: '全部' },
  ...kinds.value.map(value => ({
    value, label: ['全部', '收藏'].includes(value) ? '類別・' + value : value
  })),
  { value: favorites, label: '收藏' }
])

// 大量商品時只建立目前頁碼附近的按鈕。
const pages = computed(() => {
  const total = result.value?.totalPages ?? 0
  const start = Math.max(1, Math.min(page.value - 2, total - 4))
  return Array.from({ length: Math.min(5, total) }, (_, i) => start + i)
})

function turn(number) {
  page.value = number
  window.scrollTo(0, 0)
}
</script>

<template>
  <small>THE COLLECTION</small>
  <h1>酒款圖鑑</h1>
  <div class="tools">
    <input type="search" placeholder="搜尋酒名、酒廠、風味" v-model="search" aria-label="搜尋酒款">
    <select v-model="sort" aria-label="排序">
      <option value="">推薦順序</option>
      <option value="asc">酒精濃度由低至高</option>
      <option value="desc">酒精濃度由高至低</option>
    </select>
  </div>
  <div class="chips">
    <button
      v-for="filter in filters"
      :key="filter.value"
      :class="{ chosen: kind === filter.value }"
      :aria-pressed="kind === filter.value"
      @click="kind = filter.value"
    >
      {{ filter.label }}
    </button>
  </div>
  <p v-if="kindStatus !== 'ready'" role="status" class="notice">
    <span v-if="kind && kind !== favorites">目前分類「{{ kind }}」　</span>
    <template v-if="kindStatus === 'error'">
      酒款分類載入失敗。{{ kindHint }}
      <button class="outline" @click="loadKinds">重新載入分類</button>
    </template>
    <template v-else>正在載入酒款分類…</template>
  </p>
  <p v-else-if="!kinds.length" role="status">目前尚無酒款分類。</p>

  <div class="intro">
    <span role="status">
      <template v-if="failure">{{ failure }}</template>
      <template v-else-if="!result">正在載入酒款…</template>
      <template v-else>{{ result.totalCount }} 款</template>
    </span>
    <button v-if="failure" class="outline" @click="retrySearch">重新載入酒款</button>
    <button @click="clear">清除篩選</button>
  </div>
  <template v-if="result">
    <p v-if="!result.items.length">目前沒有符合條件的酒款。</p>
    <div class="cards">
      <BottleCard v-for="b in result.items" :key="b.id" :bottle="b" />
    </div>
    <nav v-if="result.totalPages > 1" class="pages" aria-label="酒款分頁">
      <button v-if="pages[0] > 1" aria-label="第一頁" @click="turn(1)">«</button>
      <button
        v-for="n in pages"
        :key="n"
        :class="{ chosen: n === page }"
        :aria-current="n === page ? 'page' : undefined"
        @click="turn(n)"
      >{{ n }}</button>
      <button v-if="pages.at(-1) < result.totalPages" aria-label="最後一頁" @click="turn(result.totalPages)">»</button>
    </nav>
  </template>
</template>

<style scoped>
.notice { margin-top: 16px; overflow-wrap: anywhere }
.intro { display: flex; gap: 12px; align-items: center; flex-wrap: wrap }
.pages { padding-inline: 0; flex-wrap: wrap }
.pages button { width: auto; min-width: 38px; padding-inline: 6px; border-radius: 24px }
</style>
