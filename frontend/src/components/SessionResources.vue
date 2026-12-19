<script setup lang="ts">
import { ref } from 'vue'
import { MATERIAL_TYPE_LABELS } from '../constants'
import type { MaterialItem, MediaLink } from '../types'
import MediaPlayer from './MediaPlayer.vue'

const props = defineProps<{
  materials: MaterialItem[]
  mediaLinks: MediaLink[]
}>()

const emit = defineEmits<{
  'open-media-dialog': []
}>()

const playingId = ref<string | null>(null)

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
      <button type="button" class="button button-secondary compact-button" @click="emit('open-media-dialog')">
        <span aria-hidden="true">+</span> 添加视频链接
      </button>
    </header>

    <div v-if="materials.length === 0 && mediaLinks.length === 0" class="resources-empty">
      <p>还没有课堂资源。</p>
      <small>点击右上方「导入材料」上传课堂录音、课件、转写或图片笔记，也可以添加一个视频链接。</small>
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

            <a
              v-if="material.file_url && !isImageNote(material)"
              class="text-button resource-open"
              :href="material.file_url"
              target="_blank"
              rel="noopener noreferrer"
            >
              查看
            </a>
          </article>
        </div>
      </div>

      <div v-if="mediaLinks.length > 0" class="resource-group">
        <span class="resource-group-label">视频 {{ mediaLinks.length }}</span>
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
              </div>
            </header>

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
  </section>
</template>
