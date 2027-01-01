<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import type { VideoPlaybackTarget } from '../types'
import { formatClock, formatTimeRange } from '../utils/format'
import MediaPlayer from './MediaPlayer.vue'

const props = defineProps<{
  target: VideoPlaybackTarget | null
}>()

const emit = defineEmits<{
  close: []
}>()

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && props.target) emit('close')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="target" class="modal-layer" role="presentation" @mousedown.self="emit('close')">
      <section
        class="form-dialog evidence-video-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="evidence-video-heading"
      >
        <header class="upload-head">
          <div>
            <p class="eyebrow">回到课堂视频</p>
            <h2 id="evidence-video-heading">{{ target.title }}</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            aria-label="关闭视频"
            @click="emit('close')"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <div class="form-dialog-body">
          <p class="evidence-video-time">
            已定位到 <strong>{{ formatClock(target.startTime) }}</strong>
            <span v-if="target.endTime !== null"> · {{ formatTimeRange(target.startTime, target.endTime) }}</span>
          </p>
          <div class="evidence-video-player">
            <MediaPlayer
              :key="target.key"
              :url="target.url"
              :title="target.title"
              :start-time="target.startTime"
            />
          </div>
          <blockquote v-if="target.text" class="evidence-quote evidence-video-quote">
            {{ target.text }}
          </blockquote>
        </div>

        <footer class="form-dialog-foot">
          <button type="button" class="button button-secondary" @click="emit('close')">关闭</button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
