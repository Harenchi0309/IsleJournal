<script setup>
import { computed, ref, watch } from 'vue'
import Photo from './Photo.vue'

const props = defineProps({
  stories: { type: Array, required: true },
  topics: { type: Array, required: true },
  topicHint: { type: String, default: '' },
  topicStatus: { type: String, default: 'ready' }
})
defineEmits(['retry-topics'])

const selectedTopicId = ref(Number(new URLSearchParams(location.search).get('topic')) || 0)
const articles = computed(() => {
  // 暫時顯示全部文章，保留網址的分類，重試成功後再套用。
  if (props.topicStatus !== 'ready' || !selectedTopicId.value) return props.stories
  return props.stories.filter(story => story.topicId === selectedTopicId.value)
})

function selectTopic(id) {
  selectedTopicId.value = id
  const url = new URL(window.location.href)
  if (id) url.searchParams.set('topic', id)
  else url.searchParams.delete('topic')
  history.replaceState(history.state, '', url)
}

watch(
  [() => props.topicStatus, () => props.topics],
  ([status, topics]) => {
    if (status !== 'ready') return

    // 沒有 topic 和無效的 topic 都可能被轉成 0，須回到網址判斷。
    const url = new URL(window.location.href)
    if (!url.searchParams.has('topic')) return

    const isValidTopic = topics.some(topic => topic.id === selectedTopicId.value)
    if (!isValidTopic) selectTopic(0)
  },
  { immediate: true }
)
</script>

<template>
  <section id="journal">
    <div class="center">
      <small>ISLAND JOURNAL</small>
      <h2>品牌專欄</h2>
    </div>
    <div v-if="topicStatus === 'ready'" class="chips">
      <button :class="{ chosen: !selectedTopicId }" @click="selectTopic(0)">全部</button>
      <button
        v-for="topic in topics"
        :key="topic.id"
        :class="{ chosen: topic.id === selectedTopicId }"
        @click="selectTopic(topic.id)"
      >
        {{ topic.name }}
      </button>
    </div>
    <div v-else class="chips topic-notice">
      <span role="status">
        <template v-if="topicStatus === 'error'">文章分類載入失敗，目前顯示全部文章。{{ topicHint }}</template>
        <template v-else-if="topicStatus === 'retrying'">正在重新載入分類…</template>
        <template v-else>正在載入文章分類…</template>
      </span>
      <button
        v-if="topicStatus !== 'loading'"
        type="button"
        :disabled="topicStatus === 'retrying'"
        @click="$emit('retry-topics')"
      >
        重新載入分類
      </button>
    </div>
    <div class="articles">
      <a v-for="story in articles" :key="story.id" :href="'/stories/' + story.id">
        <article>
          <Photo :index="story.photo" />
          <small>{{ story.topic }}</small>
          <h3>{{ story.title }}</h3>
          <p>{{ story.summary }}</p>
        </article>
      </a>
    </div>
    <p v-if="!articles.length" class="center">尚無公開文章。</p>
  </section>
</template>

<style scoped>
.topic-notice {
  align-items: center;
  text-align: center;
}
.topic-notice button:disabled {
  opacity: 0.65;
  cursor: wait;
}
</style>
