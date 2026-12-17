<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { ClueStatus, Evidence, ReviewAction, ReviewClue } from '../types'
import { errorMessage } from '../utils/errors'
import { formatConfidence } from '../utils/format'
import ClueActionBar from './ClueActionBar.vue'
import EvidenceViewer from './EvidenceViewer.vue'
import RecallPrompt from './RecallPrompt.vue'
import StatusBadge from './StatusBadge.vue'

type BusyAction = 'confirm' | 'ignore' | 'complete' | 'reopen' | 'modify' | 'answer'
type DetailAction = 'confirm' | 'ignore' | 'complete' | 'reopen'

const props = defineProps<{
  clueId: string | null
}>()

const emit = defineEmits<{
  updated: [clue: ReviewClue]
  focus: [time: number | null]
}>()

const clue = ref<ReviewClue | null>(null)
const loading = ref(false)
const loadError = ref('')
const answer = ref('')
const answerError = ref('')
const actionError = ref('')
const savingAction = ref<BusyAction | null>(null)
const editing = ref(false)
const modifiedDraft = ref('')
const editError = ref('')

let loadSequence = 0

const evidenceVisible = computed(() => {
  if (!clue.value) return false
  return (
    clue.value.student_answer !== null ||
    clue.value.modified_text !== null ||
    clue.value.status !== 'pending'
  )
})
const busy = computed(() => savingAction.value !== null)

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

function applyDetail(detail: ReviewClue): void {
  clue.value = detail
  answer.value = detail.student_answer ?? ''
  modifiedDraft.value = detail.modified_text ?? detail.student_answer ?? ''
  answerError.value = ''
  editError.value = ''
}

async function loadDetail(): Promise<void> {
  const clueId = props.clueId
  const sequence = ++loadSequence
  loadError.value = ''
  actionError.value = ''
  editing.value = false
  answerError.value = ''
  editError.value = ''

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
    applyDetail(detail)
    emit('focus', focusTimeOf(detail.evidence))
  } catch (error) {
    if (sequence !== loadSequence) return
    loadError.value = errorMessage(error, '线索详情加载失败，请重试')
  } finally {
    if (sequence === loadSequence) loading.value = false
  }
}

watch(() => props.clueId, loadDetail, { immediate: true })

function updateAnswer(value: string): void {
  answer.value = value
  answerError.value = ''
}

function answerPatch(current: ReviewClue): Pick<ReviewAction, 'student_answer'> {
  const next = answer.value.trim()
  const existing = (current.student_answer ?? '').trim()
  if (next === existing) return {}
  return { student_answer: next ? next : null }
}

async function submitAnswer(): Promise<void> {
  if (!clue.value || busy.value) return
  if (!answer.value.trim()) {
    answerError.value = '请先写下你的回忆，再查看证据'
    return
  }
  const current = clue.value
  savingAction.value = 'answer'
  answerError.value = ''
  actionError.value = ''
  try {
    const updated = await reviewService.updateReviewClue(current.id, {
      status: current.status,
      student_answer: answer.value.trim(),
    })
    if (clue.value?.id === updated.id) applyDetail(updated)
    emit('updated', updated)
  } catch (error) {
    actionError.value = errorMessage(error, '回忆保存失败，你的输入已保留')
  } finally {
    savingAction.value = null
  }
}

async function runAction(action: DetailAction): Promise<void> {
  if (!clue.value || busy.value) return
  const current = clue.value
  const status: ClueStatus =
    action === 'confirm'
      ? 'confirmed'
      : action === 'ignore'
        ? 'ignored'
        : action === 'complete'
          ? 'completed'
          : 'pending'
  savingAction.value = action
  actionError.value = ''
  try {
    const updated = await reviewService.updateReviewClue(current.id, {
      status,
      ...answerPatch(current),
    })
    if (clue.value?.id === updated.id) applyDetail(updated)
    editing.value = false
    emit('updated', updated)
  } catch (error) {
    actionError.value = errorMessage(error, '状态更新失败，请重试')
  } finally {
    savingAction.value = null
  }
}

function openEditor(): void {
  if (!clue.value) return
  editing.value = true
  modifiedDraft.value = clue.value.modified_text ?? clue.value.student_answer ?? answer.value
  editError.value = ''
}

function closeEditor(): void {
  editing.value = false
  editError.value = ''
}

async function saveModification(): Promise<void> {
  if (!clue.value || busy.value) return
  const next = modifiedDraft.value.trim()
  if (!next) {
    editError.value = '修改内容不能为空；请写下你修正后的理解'
    return
  }
  const current = clue.value
  savingAction.value = 'modify'
  editError.value = ''
  actionError.value = ''
  try {
    const updated = await reviewService.updateReviewClue(current.id, {
      status: 'modified',
      modified_text: next,
      ...answerPatch(current),
    })
    if (clue.value?.id === updated.id) applyDetail(updated)
    editing.value = false
    emit('updated', updated)
  } catch (error) {
    editError.value = errorMessage(error, '修改保存失败，内容已保留')
  } finally {
    savingAction.value = null
  }
}
</script>

<template>
  <section class="panel detail-panel" aria-labelledby="clue-detail-heading">
    <div v-if="!clueId" class="detail-placeholder">
      <span class="placeholder-mark" aria-hidden="true">←</span>
      <h2>选择一条线索开始复盘</h2>
      <p>先写下自己的回忆，再对照课堂证据查看解释。</p>
    </div>

    <div v-else-if="loading" class="detail-loading" aria-live="polite">
      <span class="spinner spinner-large" aria-hidden="true"></span>
      <p>正在读取线索与课堂证据…</p>
    </div>

    <div v-else-if="loadError" class="detail-error" role="alert">
      <p>{{ loadError }}</p>
      <button type="button" class="button button-secondary" @click="loadDetail">重新加载</button>
    </div>

    <template v-else-if="clue">
      <header class="detail-head">
        <div>
          <p class="eyebrow">当前线索</p>
          <h2 id="clue-detail-heading">{{ clue.knowledge_point }}</h2>
          <div class="detail-tags">
            <span class="soft-tag">建议复核</span>
            <span v-if="clue.confidence !== null" class="soft-tag confidence-tag">
              候选置信度 {{ formatConfidence(clue.confidence) }}
            </span>
          </div>
        </div>
        <StatusBadge :status="clue.status" />
      </header>

      <RecallPrompt
        :prompt="clue.prompt"
        :model-value="answer"
        :saved="clue.student_answer !== null"
        :saving="savingAction === 'answer'"
        :disabled="busy && savingAction !== 'answer'"
        :error="answerError"
        @update:model-value="updateAnswer"
        @submit="submitAnswer"
      />

      <div v-if="!evidenceVisible" class="locked-evidence">
        <span class="lock-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <rect x="5" y="10" width="14" height="10" rx="2" stroke="currentColor" stroke-width="1.6" />
            <path d="M8 10V7.5a4 4 0 0 1 8 0V10" stroke="currentColor" stroke-width="1.6" />
          </svg>
        </span>
        <div>
          <strong>证据与解释将在提交回忆后展开</strong>
          <p>先留下你的理解，再回看课堂材料，复盘会更有针对性。</p>
        </div>
      </div>

      <template v-else>
        <section class="reason-card" aria-labelledby="reason-heading">
          <div class="section-heading">
            <div>
              <p class="eyebrow">为什么是这条</p>
              <h3 id="reason-heading">建议理由</h3>
            </div>
          </div>
          <p>{{ clue.reason }}</p>
        </section>

        <div v-if="clue.modified_text" class="saved-modification">
          <span class="saved-label">我的修改</span>
          <p>{{ clue.modified_text }}</p>
        </div>

        <EvidenceViewer :evidence="clue.evidence" @focus="emit('focus', $event)" />
      </template>

      <div v-if="actionError" class="inline-alert" role="alert">{{ actionError }}</div>

      <div v-if="editing" class="edit-card">
        <div class="section-heading">
          <div>
            <p class="eyebrow">补充自己的版本</p>
            <h3>修改 / 补记</h3>
          </div>
        </div>
        <label class="sr-only" for="modified-text">修改后的理解</label>
        <textarea
          id="modified-text"
          v-model="modifiedDraft"
          class="recall-textarea"
          rows="3"
          :disabled="busy"
          placeholder="把它改写成你更容易记住的表达…"
        ></textarea>
        <p v-if="editError" class="field-error" role="alert">{{ editError }}</p>
        <p class="editor-hint">修改只保存在个人复盘记录中，不会覆盖课堂原始材料。</p>
        <div class="editor-actions">
          <button
            type="button"
            class="button button-primary"
            :disabled="busy"
            @click="saveModification"
          >
            <span v-if="savingAction === 'modify'" class="spinner" aria-hidden="true"></span>
            保存修改
          </button>
          <button type="button" class="button button-quiet" :disabled="busy" @click="closeEditor">
            取消
          </button>
        </div>
      </div>

      <ClueActionBar
        :status="clue.status"
        :busy="busy"
        :locked="!evidenceVisible"
        :saving-action="savingAction"
        @confirm="runAction('confirm')"
        @ignore="runAction('ignore')"
        @complete="runAction('complete')"
        @reopen="runAction('reopen')"
        @modify="openEditor"
      />
    </template>
  </section>
</template>
