<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { Evidence, ReviewClue, TranscriptEvidence } from '../types'
import { errorMessage } from '../utils/errors'
import { formatConfidence } from '../utils/format'
import EvidenceViewer from './EvidenceViewer.vue'

const props = defineProps<{
  clueId: string | null
}>()

const emit = defineEmits<{
  focus: [time: number | null]
  'play-video': [evidence: TranscriptEvidence]
  'open-timeline': [time: number]
}>()

const clue = ref<ReviewClue | null>(null)
const loading = ref(false)
const loadError = ref('')

let loadSequence = 0

const isGap = computed(() => clue.value?.id.startsWith('gap-') ?? false)
const suggestion = computed(() => clue.value?.prompt.replace(/^请回忆/, '建议复习') ?? '')

function focusTimeOf(evidence: Evidence[]): number | null {
  const transcript = evidence.find(
    (item) => item.type === 'transcript' && item.start_time !== null,
  )
  if (transcript && transcript.type === 'transcript') return transcript.start_time
  const question = evidence.find(
    (item) => item.type === 'question_mark' && item.timestamp !== null,
  )
  if (question && question.type === 'question_mark') return question.timestamp
  return null
}

async function loadDetail(): Promise<void> {
  const clueId = props.clueId
  const sequence = ++loadSequence
  loadError.value = ''

  if (!clueId) {
    clue.value = null
    loading.value = false
    emit('focus', null)
    return
  }

  loading.value = true
  clue.value = null
  emit('focus', null)
  try {
    const detail = await reviewService.getReviewClue(clueId)
    if (sequence !== loadSequence) return
    clue.value = detail
    emit('focus', focusTimeOf(detail.evidence))
  } catch (error) {
    if (sequence !== loadSequence) return
    loadError.value = errorMessage(error, '分析结果加载失败，请重试')
  } finally {
    if (sequence === loadSequence) loading.value = false
  }
}

watch(() => props.clueId, loadDetail, { immediate: true })
</script>

<template>
  <section class="panel detail-panel" aria-labelledby="clue-detail-heading">
    <div v-if="!clueId" class="detail-placeholder">
      <span class="placeholder-mark" aria-hidden="true">←</span>
      <h2>选择一项自动分析结果</h2>
      <p>系统会直接给出判断说明和对应证据，无需先完成回忆或自测。</p>
    </div>

    <div v-else-if="loading" class="detail-loading" aria-live="polite">
      <span class="spinner spinner-large" aria-hidden="true"></span>
      <p>正在读取分析结果与课件证据…</p>
    </div>

    <div v-else-if="loadError" class="detail-error" role="alert">
      <p>{{ loadError }}</p>
      <button type="button" class="button button-secondary" @click="loadDetail">重新加载</button>
    </div>

    <template v-else-if="clue">
      <header class="detail-head">
        <div>
          <p class="eyebrow">自动分析结果</p>
          <h2 id="clue-detail-heading">{{ clue.knowledge_point }}</h2>
          <div class="detail-tags">
            <span :class="['analysis-badge', isGap ? 'gap' : 'link']">
              {{ isGap ? '疑似遗漏' : '关联提示' }}
            </span>
            <span v-if="clue.confidence !== null" class="soft-tag confidence-tag">
              识别置信度 {{ formatConfidence(clue.confidence) }}
            </span>
          </div>
        </div>
      </header>

      <section class="analysis-suggestion" aria-labelledby="suggestion-heading">
        <p class="eyebrow">分析建议</p>
        <h3 id="suggestion-heading">{{ suggestion }}</h3>
      </section>

      <section class="reason-card" aria-labelledby="reason-heading">
        <div class="section-heading">
          <div>
            <p class="eyebrow">系统判断依据</p>
            <h3 id="reason-heading">为什么分析出这一项</h3>
          </div>
        </div>
        <p>{{ clue.reason }}</p>
      </section>

      <div v-if="clue.modified_text" class="saved-modification">
        <span class="saved-label">此前的个人补记</span>
        <p>{{ clue.modified_text }}</p>
      </div>

      <EvidenceViewer
        :evidence="clue.evidence"
        @play-video="emit('play-video', $event)"
        @open-timeline="emit('open-timeline', $event)"
      />
    </template>
  </section>
</template>
