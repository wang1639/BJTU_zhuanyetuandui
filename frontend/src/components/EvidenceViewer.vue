<script setup lang="ts">
import { formatClock, formatTimeRange } from '../utils/format'
import { confidenceLabel } from '../utils/recognition'
import type { Evidence, SlideEvidence, TranscriptEvidence } from '../types'

defineProps<{
  evidence: Evidence[]
}>()

const emit = defineEmits<{
  'play-video': [evidence: TranscriptEvidence]
  'open-timeline': [time: number]
}>()

function isPdf(url: string): boolean {
  return url.startsWith('data:application/pdf') || /\.pdf(?:[?#]|$)/i.test(url)
}

function isPptx(url: string): boolean {
  return url.startsWith('data:application/vnd.openxmlformats') || /\.pptx(?:[?#]|$)/i.test(url)
}

function isPpt(url: string): boolean {
  return (
    url.startsWith('data:application/vnd.ms-powerpoint') ||
    /\.ppt(?:[?#]|$)/i.test(url)
  )
}

function isPresentation(url: string): boolean {
  return isPptx(url) || isPpt(url)
}

function isEmbeddedData(url: string): boolean {
  return url.startsWith('data:')
}

function presentationBadge(url: string): string {
  if (isPptx(url)) return 'PPTX'
  if (isPpt(url)) return 'PPT'
  return '课件'
}

function slidePreviewUrl(evidence: SlideEvidence): string {
  if (!evidence.file_url) return ''
  if (!isPdf(evidence.file_url)) return ''
  if (evidence.file_url.includes('#')) return evidence.file_url
  return `${evidence.file_url}#page=${evidence.page}`
}

function slideDownloadName(evidence: SlideEvidence): string {
  const extension = isPdf(evidence.file_url)
    ? 'pdf'
    : isPptx(evidence.file_url)
      ? 'pptx'
      : isPpt(evidence.file_url)
        ? 'ppt'
        : 'bin'
  return `课件-第${evidence.page}页.${extension}`
}

function canPreview(evidence: SlideEvidence): boolean {
  return Boolean(evidence.file_url) && isPdf(evidence.file_url)
}

function openTime(evidence: Evidence): void {
  if (evidence.type === 'transcript' && evidence.start_time !== null) {
    if (evidence.video_url) {
      emit('play-video', evidence)
    } else {
      emit('open-timeline', evidence.start_time)
    }
    return
  }
  if (evidence.type === 'question_mark' && evidence.timestamp !== null) {
    emit('open-timeline', evidence.timestamp)
  }
}

function hasRecognitionMeta(evidence: Evidence): boolean {
  if (evidence.type === 'transcript') {
    return Boolean(evidence.needs_review || evidence.video_url || confidenceLabel(evidence.confidence))
  }
  if (evidence.type === 'note') {
    return Boolean(evidence.needs_review || evidence.corrected || confidenceLabel(evidence.confidence))
  }
  return false
}

function evidenceNeedsReview(evidence: Evidence): boolean {
  return (evidence.type === 'transcript' || evidence.type === 'note') && Boolean(evidence.needs_review)
}

function evidenceConfidence(evidence: Evidence): number | null | undefined {
  return evidence.type === 'transcript' || evidence.type === 'note' ? evidence.confidence : undefined
}

function evidenceTime(evidence: Evidence): string {
  if (evidence.type === 'transcript') {
    return formatTimeRange(evidence.start_time, evidence.end_time)
  }
  if (evidence.type === 'question_mark') {
    return evidence.timestamp === null ? '未标注时间' : formatClock(evidence.timestamp)
  }
  if (evidence.type === 'slide') return `第 ${evidence.page} 页`
  return ''
}
</script>

<template>
  <section class="evidence-section" aria-labelledby="evidence-heading">
    <div class="section-heading">
      <div>
        <p class="eyebrow">回到课堂</p>
        <h3 id="evidence-heading">关联证据</h3>
      </div>
      <span class="panel-meta">{{ evidence.length }} 个来源</span>
    </div>

    <div v-if="evidence.length === 0" class="empty-inline warning-inline">
      <p>这条分析结果暂时缺少可用证据。</p>
      <small>缺少来源时请人工核对，不把它当作确定结论。</small>
    </div>

    <div v-else class="evidence-stack">
      <article
        v-for="(item, index) in evidence"
        :key="`${item.type}-${index}`"
        :class="['evidence-card', `evidence-${item.type}`]"
      >
        <header class="evidence-head">
          <span class="evidence-glyph" aria-hidden="true">
            <template v-if="item.type === 'transcript'">转</template>
            <template v-else-if="item.type === 'slide'">课</template>
            <template v-else-if="item.type === 'note'">记</template>
            <template v-else>?</template>
          </span>
          <div>
            <strong v-if="item.type === 'transcript'">{{ item.video_url ? '视频转写' : '课堂转写' }}</strong>
            <strong v-else-if="item.type === 'slide'">课堂课件</strong>
            <strong v-else-if="item.type === 'note'">{{ item.image_url ? '图片笔记 OCR' : '个人笔记' }}</strong>
            <strong v-else>疑问标记</strong>
            <small>{{ evidenceTime(item) }}</small>
          </div>
          <button
            v-if="(item.type === 'transcript' && item.start_time !== null) || (item.type === 'question_mark' && item.timestamp !== null)"
            type="button"
            class="text-button evidence-seek"
            @click="openTime(item)"
          >
            定位时间
          </button>
        </header>

        <div v-if="hasRecognitionMeta(item)" class="evidence-meta">
          <span v-if="evidenceNeedsReview(item)" class="quality-flag review">需人工核对</span>
          <span v-if="item.type === 'note' && item.corrected" class="quality-flag corrected">已人工校正</span>
          <span v-if="confidenceLabel(evidenceConfidence(item))" class="confidence-text">
            {{ confidenceLabel(evidenceConfidence(item)) }}
          </span>
          <a
            v-if="item.type === 'transcript' && item.video_url"
            class="text-button"
            :href="item.video_url"
            target="_blank"
            rel="noopener noreferrer"
          >
            视频来源
          </a>
        </div>

        <template v-if="item.type === 'transcript'">
          <blockquote class="evidence-quote">{{ item.text }}</blockquote>
        </template>

        <template v-else-if="item.type === 'note'">
          <img
            v-if="item.image_url"
            class="evidence-image"
            :src="item.image_url"
            alt="图片笔记原文"
            loading="lazy"
          />
          <p class="evidence-text">{{ item.text }}</p>
        </template>

        <template v-else-if="item.type === 'question_mark'">
          <p class="question-mark-text">“{{ item.text }}”</p>
        </template>

        <template v-else>
          <div v-if="canPreview(item)" class="slide-preview">
            <iframe
              :src="slidePreviewUrl(item)"
              :title="`课件第 ${item.page} 页预览`"
              loading="lazy"
            ></iframe>
          </div>
          <div v-else class="slide-placeholder">
            <span aria-hidden="true">{{ presentationBadge(item.file_url) }}</span>
            <div>
              <strong>{{ isPresentation(item.file_url) ? `${presentationBadge(item.file_url)} 课件已关联` : item.file_url ? '课件已关联' : '暂未提供可预览的课件文件' }}</strong>
              <small v-if="isPresentation(item.file_url)">当前按课件页码索引展示，可下载或在新窗口打开，浏览器不支持内嵌预览。</small>
              <small v-else>请在原文件中查看第 {{ item.page }} 页。</small>
            </div>
          </div>
          <div v-if="item.file_url" class="slide-actions">
            <span class="slide-page">第 {{ item.page }} 页</span>
            <a
              v-if="isEmbeddedData(item.file_url)"
              class="text-button"
              :href="item.file_url"
              :download="slideDownloadName(item)"
            >
              下载课件
            </a>
            <a
              v-else
              class="text-button"
              :href="item.file_url"
              target="_blank"
              rel="noopener noreferrer"
            >
              在新窗口打开
            </a>
          </div>
          <div v-if="item.text" class="slide-extracted-text">
            <span class="eyebrow">页面文本</span>
            <p>{{ item.text }}</p>
          </div>
        </template>
      </article>
    </div>
  </section>
</template>
