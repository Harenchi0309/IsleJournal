<script setup>
import { computed, ref } from 'vue'
import Photo from './Photo.vue'

const props = defineProps({
  stories: { type: Array, required: true },
  topics: { type: Array, required: true }
})

const selectedTopicId = ref(Number(new URLSearchParams(location.search).get('topic')) || 0)
const articles = computed(() => {
  if (!selectedTopicId.value) return props.stories
  return props.stories.filter(story => story.topicId === selectedTopicId.value)
})

function selectTopic(id) {
  selectedTopicId.value = id
  const query = id ? '?topic=' + id : ''
  history.replaceState(null, '', location.pathname + query)
}
</script>

<template>
  <section id="journal">
    <div class="center">
      <small>ISLAND JOURNAL</small>
      <h2>品牌專欄</h2>
    </div>
    <div class="chips">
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
