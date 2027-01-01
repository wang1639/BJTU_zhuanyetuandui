<script setup lang="ts">
import { computed, ref } from 'vue'
import { MATERIAL_TYPE_LABELS } from '../constants'
import type { MaterialItem, MediaLink, OcrTask, VideoTranscriptTask } from '../types'
import {
  confidenceLabel,
  isRecognitionActive,
  isTranscribableVideoUrl,
  recognitionErrorDetail,
  recognitionStatusLabel,
} from '../utils/recognition'
import MediaPlayer from './MediaPlayer.vue'
import OcrDialog from './OcrDialog.vue'
import VideoTranscriptDialog from './VideoTranscriptDialog.vue'

const props = defineProps<{
  materials: MaterialItem[]
  mediaLinks: MediaLink[]
  ocrTasks: Record<string, OcrTask>
  videoTasks: Record<string, VideoTranscriptTask>
  actionError: string
}>()

const emit = defineEmits<{
  'start-ocr': [materialId: string]
  'delete-material': [material: MaterialItem]
  'delete-media-link': [link: MediaLink]
  'start-transcription': [linkId: string]
  'cancel-transcription': [linkId: string]
  'open-timeline': []
  'ocr-updated': [task: OcrTask]
  'clear-action-error': []
}>()

const playingId = ref<string | null>(null)
const selectedOcrMaterialId = ref<string | null>(null)
const selectedTranscriptLinkId = ref<string | null>(null)

const selectedOcrMaterial = computed(
  () => props.materials.find((item) => item.material_id === selectedOcrMaterialId.value) ?? null,
)
const selectedOcrTask = computed(
  () => (selectedOcrMaterialId.value ? props.ocrTasks[selectedOcrMaterialId.value] ?? null : null),
)
const selectedTranscriptLink = computed(
  () => props.mediaLinks.find((item) => item.id === selectedTranscriptLinkId.value) ?? null,
)
const selectedTranscriptTask = computed(
  () => (selectedTranscriptLinkId.value ? props.videoTasks[selectedTranscriptLinkId.value] ?? null : null),
)

function ocrTask(material: MaterialItem): OcrTask | null {
  return props.ocrTasks[material.material_id] ?? null
}

function videoTask(link: MediaLink): VideoTranscriptTask | null {
  return props.videoTasks[link.id] ?? null
}

function openOcr(material: MaterialItem): void {
  if (ocrTask(material)) selectedOcrMaterialId.value = material.material_id
}

function openTranscript(link: MediaLink): void {
  if (videoTask(link)) selectedTranscriptLinkId.value = link.id
}

function handleOcrUpdated(task: OcrTask): void {
  emit('ocr-updated', task)
}

function confirmDeleteMaterial(material: MaterialItem): void {
  if (window.confirm(`确定删除「${material.filename}」吗？相关识别结果、时间轴内容和证据也会一起移除。`)) {
    emit('delete-material', material)
  }
}

function confirmDeleteMediaLink(link: MediaLink): void {
  if (window.confirm(`确定删除视频「${link.title}」吗？对应的转写任务、转写内容和证据也会一起移除。`)) {
    emit('delete-media-link', link)
  }
}

function retrySelectedOcr(): void {
  if (selectedOcrMaterialId.value) emit('start-ocr', selectedOcrMaterialId.value)
}

function isImageNote(material: MaterialItem): boolean {
  return material.type === 'note' && /\.(jpe?g|png|webp)$/i.test(material.filename)
}

function materialGlyph(material: MaterialItem): string {
  if (isImageNote(material)) return '图'
  if (material.type === 'audio') return '音'
  if (material.type === 'transcript') return '转'
  if (material.type === 'slide') return '课'
  return '记'
}

function materialStatusLabel(material: MaterialItem): string {
  return material.status === 'completed' ? '已就绪' : '待解析'
}

function mediaHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

function isDirectMedia(link: MediaLink): boolean {
  return /\.(mp4|webm|mov|m4v|m3u8)(?:[?#]|$)/i.test(link.url)
}

function togglePlay(link: MediaLink): void {
  playingId.value = playingId.value === link.id ? null : link.id
}

function mediaBadge(): string {
  return '视频'
}
</script>

<template>
  <section class="resources-panel" aria-labelledby="resources-heading">
    <header class="resources-heading">
      <div>
        <p class="eyebrow">课堂资源</p>
        <h2 id="resources-heading">材料与视频</h2>
      </div>
    </header>

    <div v-if="actionError" class="inline-alert resource-action-error" role="alert">
      <span>{{ actionError }}</span>
      <button type="button" class="text-button" @click="emit('clear-action-error')">关闭</button>
    </div>

    <div v-if="materials.length === 0 && mediaLinks.length === 0" class="resources-empty">
      <p>还没有课堂资源。</p>
      <small>点击右上方「导入材料」上传课堂录音、课件、转写或图片笔记，也可以在同一个窗口中添加视频链接。</small>
    </div>

    <div v-else class="resources-layout">
      <div v-if="materials.length > 0" class="resource-group">
        <span class="resource-group-label">材料 {{ materials.length }}</span>
        <div class="resource-grid">
          <article
            v-for="material in materials"
            :key="material.material_id"
            :class="['resource-card', { 'resource-image-card': isImageNote(material) }]"
          >
            <div class="resource-card-main">
              <a
                v-if="isImageNote(material) && material.file_url"
                class="resource-image"
                :href="material.file_url"
                target="_blank"
                rel="noopener noreferrer"
                :aria-label="`打开图片笔记 ${material.filename}`"
              >
                <img :src="material.file_url" :alt="material.caption || material.filename" loading="lazy" />
              </a>
              <span v-else class="resource-glyph" aria-hidden="true">{{ materialGlyph(material) }}</span>

              <div class="resource-copy">
                <strong>{{ material.filename }}</strong>
                <small>
                  {{ MATERIAL_TYPE_LABELS[material.type] }} ·
                  <span :class="material.status === 'completed' ? 'resource-ready' : 'resource-pending'">
                    {{ materialStatusLabel(material) }}
                  </span>
                </small>
                <p v-if="material.caption" class="resource-caption">{{ material.caption }}</p>
              </div>

              <div class="resource-actions">
                <a
                  v-if="material.file_url && !isImageNote(material)"
                  class="text-button resource-open"
                  :href="material.file_url"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  查看
                </a>
                <button
                  type="button"
                  class="text-button resource-delete"
                  @click="confirmDeleteMaterial(material)"
                >
                  删除
                </button>
              </div>
            </div>

            <div v-if="isImageNote(material)" class="recognition-bar">
              <template v-if="ocrTask(material)">
                <span :class="['task-badge', `task-${ocrTask(material)?.status}`]">
                  {{ recognitionStatusLabel(ocrTask(material)!.status, 'ocr') }}
                </span>
                <span v-if="isRecognitionActive(ocrTask(material))" class="task-progress-text">
                  {{ ocrTask(material)?.progress }}%
                </span>
                <span
                  v-if="ocrTask(material)?.status === 'completed' && confidenceLabel(ocrTask(material)?.confidence)"
                  class="confidence-text"
                >
                  {{ confidenceLabel(ocrTask(material)?.confidence) }}
                </span>
                <span v-if="ocrTask(material)?.corrected_text" class="quality-flag corrected">已人工校正</span>
                <span
                  v-if="ocrTask(material)?.needs_review && !ocrTask(material)?.corrected_text"
                  class="quality-flag review"
                >
                  需人工核对
                </span>
                <span class="recognition-spacer"></span>
                <button type="button" class="text-button" @click="openOcr(material)">
                  {{ ocrTask(material)?.status === 'failed' ? '人工补录' : '查看 / 校正' }}
                </button>
                <button
                  v-if="ocrTask(material)?.status === 'failed'"
                  type="button"
                  class="text-button"
                  @click="emit('start-ocr', material.material_id)"
                >
                  重试识别
                </button>
              </template>
              <template v-else>
                <span class="task-hint">尚未识别</span>
                <span class="recognition-spacer"></span>
                <button type="button" class="text-button" @click="emit('start-ocr', material.material_id)">
                  开始识别
                </button>
              </template>
            </div>
            <p
              v-if="ocrTask(material)?.status === 'failed' && recognitionErrorDetail(ocrTask(material))"
              class="recognition-error"
            >
              {{ recognitionErrorDetail(ocrTask(material)) }}
            </p>
          </article>
        </div>
      </div>

      <div v-if="mediaLinks.length > 0" class="resource-group">
        <div class="resource-group-head">
          <span class="resource-group-label">视频 {{ mediaLinks.length }}</span>
          <button type="button" class="text-button timeline-open-button" @click="emit('open-timeline')">
            查看时间轴
          </button>
        </div>
        <div class="media-list">
          <article v-for="link in mediaLinks" :key="link.id" class="media-card">
            <header class="media-head">
              <span class="resource-glyph" aria-hidden="true">{{ link.kind === 'video' ? '▶' : '♪' }}</span>
              <div class="resource-copy">
                <strong>{{ link.title }}</strong>
                <small>{{ mediaBadge() }} · {{ mediaHost(link.url) }}</small>
              </div>
              <div class="media-actions">
                <button
                  v-if="isDirectMedia(link)"
                  type="button"
                  class="text-button"
                  @click="togglePlay(link)"
                >
                  {{ playingId === link.id ? '收起播放器' : '播放' }}
                </button>
                <a class="text-button" :href="link.url" target="_blank" rel="noopener noreferrer">
                  打开链接
                </a>
                <button
                  type="button"
                  class="text-button media-delete"
                  @click="confirmDeleteMediaLink(link)"
                >
                  删除
                </button>
              </div>
            </header>

            <div class="recognition-bar media-recognition-bar">
              <template v-if="videoTask(link)">
                <span :class="['task-badge', `task-${videoTask(link)?.status}`]">
                  {{ recognitionStatusLabel(videoTask(link)!.status, 'video') }}
                </span>
                <span v-if="isRecognitionActive(videoTask(link))" class="task-progress-text">
                  {{ videoTask(link)?.progress }}%
                </span>
                <span v-if="videoTask(link)?.status === 'completed'" class="confidence-text">
                  {{ videoTask(link)?.segments.length }} 段
                </span>
                <span
                  v-if="videoTask(link)?.status === 'completed' && confidenceLabel(videoTask(link)?.confidence)"
                  class="confidence-text"
                >
                  {{ confidenceLabel(videoTask(link)?.confidence) }}
                </span>
                <span v-if="videoTask(link)?.needs_review" class="quality-flag review">需人工核对</span>
                <span class="recognition-spacer"></span>
                <button
                  v-if="isRecognitionActive(videoTask(link))"
                  type="button"
                  class="text-button"
                  @click="emit('cancel-transcription', link.id)"
                >
                  取消转写
                </button>
                <button
                  v-if="videoTask(link)?.status === 'completed' || videoTask(link)?.status === 'failed'"
                  type="button"
                  class="text-button"
                  @click="openTranscript(link)"
                >
                  {{ videoTask(link)?.status === 'failed' ? '查看错误' : '查看转写' }}
                </button>
                <button
                  v-if="videoTask(link)?.status === 'failed'"
                  type="button"
                  class="text-button"
                  @click="emit('start-transcription', link.id)"
                >
                  重试转写
                </button>
              </template>
              <template v-else-if="isTranscribableVideoUrl(link.url)">
                <span class="task-hint">尚未识别</span>
                <span class="recognition-spacer"></span>
                <button type="button" class="text-button" @click="emit('start-transcription', link.id)">
                  识别视频
                </button>
              </template>
              <template v-else>
                <span class="task-hint">平台页面链接仅支持打开，不发起转写</span>
              </template>
            </div>
            <div
              v-if="isRecognitionActive(videoTask(link))"
              class="task-progress-track"
              aria-hidden="true"
            >
              <span :style="{ width: `${videoTask(link)?.progress ?? 0}%` }"></span>
            </div>
            <p
              v-if="videoTask(link)?.status === 'failed' && recognitionErrorDetail(videoTask(link))"
              class="recognition-error"
            >
              {{ recognitionErrorDetail(videoTask(link)) }}
            </p>

            <div v-if="playingId === link.id && isDirectMedia(link)" class="media-player">
              <MediaPlayer :url="link.url" :title="link.title" />
            </div>
            <p v-else-if="!isDirectMedia(link)" class="media-hint">
              该链接不是直链媒体，点击“打开链接”在平台中播放。
            </p>
          </article>
        </div>
      </div>
    </div>

    <OcrDialog
      :material="selectedOcrMaterial"
      :task="selectedOcrTask"
      @close="selectedOcrMaterialId = null"
      @updated="handleOcrUpdated"
      @retry="retrySelectedOcr"
    />
    <VideoTranscriptDialog
      :link="selectedTranscriptLink"
      :task="selectedTranscriptTask"
      @close="selectedTranscriptLinkId = null"
    />
  </section>
</template>
