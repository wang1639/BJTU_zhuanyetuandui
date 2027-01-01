<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import type { TimelineItem } from '../types'
import TimelinePanel from './TimelinePanel.vue'

const props = defineProps<{
  items: TimelineItem[]
  activeTime: number | null
  pendingMaterialCount: number
  recognitionActiveCount: number
  recognitionFailedCount: number
  unstartedVideoCount: number
}>()

const emit = defineEmits<{
  close: []
  seek: [time: number]
}>()

const keyword = ref('')
const dialogEl = ref<HTMLElement | null>(null)
const filteredItems = computed(() => {
  const term = keyword.value.trim().toLowerCase()
  if (!term) return props.items
  return props.items.filter((item) =>
    [item.transcript, item.note_excerpt, item.slide_text, item.question_mark]
      .some((text) => text?.toLowerCase().includes(term)),
  )
})

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  await nextTick()
  const active = dialogEl.value?.querySelector<HTMLElement>('.timeline-row.active')
  active?.scrollIntoView({ block: 'center' })
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div class="modal-layer" role="presentation" @mousedown.self="emit('close')">
      <section
        ref="dialogEl"
        class="form-dialog timeline-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="timeline-dialog-heading"
      >
        <header class="upload-head">
          <div>
            <p class="eyebrow">课堂轨迹</p>
            <h2 id="timeline-dialog-heading">完整时间轴</h2>
            <p class="timeline-dialog-subtitle">
              {{ items.length }} 条记录 · 点击时间码直接打开对应时间的视频
            </p>
          </div>
          <button
            type="button"
            class="icon-button"
            aria-label="关闭时间轴"
            @click="emit('close')"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <div class="timeline-dialog-tools">
          <label for="timeline-search">搜索时间轴</label>
          <input
            id="timeline-search"
            v-model="keyword"
            type="search"
            placeholder="输入转写、课件或笔记中的关键词…"
          />
          <span>{{ filteredItems.length }} / {{ items.length }} 条</span>
        </div>

        <div class="timeline-dialog-body">
          <div v-if="keyword.trim() && filteredItems.length === 0" class="empty-inline">
            <p>没有匹配到的时间轴记录。</p>
            <button type="button" class="text-button" @click="keyword = ''">清除搜索</button>
          </div>
          <TimelinePanel
            v-else
            :items="filteredItems"
            :active-time="activeTime"
            :pending-material-count="pendingMaterialCount"
            :recognition-active-count="recognitionActiveCount"
            :recognition-failed-count="recognitionFailedCount"
            :unstarted-video-count="unstartedVideoCount"
            @seek="emit('seek', $event)"
          />
        </div>

        <footer class="form-dialog-foot">
          <button type="button" class="button button-primary" @click="emit('close')">关闭</button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
