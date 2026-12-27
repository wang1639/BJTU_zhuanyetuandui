<script setup lang="ts">
import { computed } from 'vue'
import type { MediaLink, VideoTranscriptTask } from '../types'
import { formatTimeRange } from '../utils/format'
import {
  confidenceLabel,
  isRecognitionActive,
  recognitionErrorDetail,
  recognitionStatusLabel,
} from '../utils/recognition'

const props = defineProps<{
  link: MediaLink | null
  task: VideoTranscriptTask | null
}>()

const emit = defineEmits<{
  close: []
}>()

const active = computed(() => isRecognitionActive(props.task))
const statusLabel = computed(() =>
  props.task ? recognitionStatusLabel(props.task.status, 'video') : '尚未识别',
)
const errorDetail = computed(() => recognitionErrorDetail(props.task))
const confidence = computed(() => confidenceLabel(props.task?.confidence))
const segmentCount = computed(() => props.task?.segments.length ?? 0)

function close(): void {
  emit('close')
}
</script>

<template>
  <Teleport to="body">
    <div v-if="link" class="modal-layer" role="presentation" @mousedown.self="close">
      <section
        class="form-dialog recognition-dialog transcript-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="transcript-dialog-heading"
      >
        <header class="upload-head">
          <div>
            <p class="eyebrow">视频识别</p>
            <h2 id="transcript-dialog-heading">视频转写</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            aria-label="关闭视频转写"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <div class="form-dialog-body">
          <p class="recognition-source-name">{{ link.title }}</p>
          <div v-if="task" class="recognition-dialog-summary">
            <span :class="['task-badge', `task-${task.status}`]">{{ statusLabel }}</span>
            <span v-if="active" class="task-progress-text">进度 {{ task.progress }}%</span>
            <span v-if="task.status === 'completed' && confidence" class="confidence-text">{{ confidence }}</span>
            <span v-if="task.status === 'completed'" class="confidence-text">{{ segmentCount }} 段转写</span>
            <span v-if="task.needs_review" class="quality-flag review">需人工核对</span>
          </div>

          <div v-if="active" class="task-progress-track" aria-hidden="true">
            <span :style="{ width: `${task?.progress ?? 0}%` }"></span>
          </div>

          <div v-if="errorDetail" class="inline-alert" role="alert">{{ errorDetail }}</div>

          <p v-if="!task" class="form-hint">这个视频还没有发起转写。</p>
          <p v-else-if="active" class="form-hint">
            正在处理视频并生成带时间戳的转写；可以关闭此窗口，任务会继续运行，也可以回到课堂资源区取消。
          </p>

          <template v-if="task && task.status === 'completed'">
            <div v-if="task.segments.length === 0" class="empty-inline">
              <p>未识别到可用的转写文本。</p>
              <small>可以在课堂资源区重新发起转写，或继续使用其他材料。</small>
            </div>
            <div v-else class="transcript-segment-list">
              <article v-for="segment in task.segments" :key="segment.id" class="transcript-segment">
                <header class="transcript-segment-head">
                  <span class="transcript-time">
                    {{ formatTimeRange(segment.start_time, segment.end_time) }}
                  </span>
                  <span v-if="confidenceLabel(segment.confidence)" class="confidence-text">
                    {{ confidenceLabel(segment.confidence) }}
                  </span>
                  <span v-if="segment.needs_review" class="quality-flag review">需人工核对</span>
                </header>
                <p>{{ segment.text }}</p>
              </article>
            </div>
          </template>

          <p v-else-if="task && task.status === 'failed'" class="form-hint">
            本次转写未完成。关闭窗口后，可在课堂资源区重试转写。
          </p>

          <p v-if="link.url" class="transcript-source">
            <a class="text-button" :href="link.url" target="_blank" rel="noopener noreferrer">
              打开视频来源
            </a>
          </p>
        </div>

        <footer class="form-dialog-foot">
          <button type="button" class="button button-primary" @click="close">关闭</button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
