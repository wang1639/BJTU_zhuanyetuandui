<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { MaterialItem, OcrTask } from '../types'
import { errorMessage } from '../utils/errors'
import {
  confidenceLabel,
  isRecognitionActive,
  recognitionErrorDetail,
  recognitionStatusLabel,
} from '../utils/recognition'

const props = defineProps<{
  material: MaterialItem | null
  task: OcrTask | null
}>()

const emit = defineEmits<{
  close: []
  updated: [task: OcrTask]
  retry: []
}>()

const draft = ref('')
const saving = ref(false)
const saveError = ref('')

const active = computed(() => isRecognitionActive(props.task))
const canEdit = computed(() => Boolean(props.task && !active.value))
const imageUrl = computed(() => props.task?.image_url || props.material?.file_url || '')
const statusLabel = computed(() =>
  props.task ? recognitionStatusLabel(props.task.status, 'ocr') : '尚未识别',
)
const errorDetail = computed(() => recognitionErrorDetail(props.task))
const confidence = computed(() => confidenceLabel(props.task?.confidence))

watch(
  () => [
    props.material?.material_id,
    props.task?.task_id,
    props.task?.status,
    props.task?.recognized_text,
    props.task?.corrected_text,
  ],
  () => {
    draft.value = props.task?.corrected_text ?? props.task?.recognized_text ?? ''
    saveError.value = ''
  },
  { immediate: true },
)

function close(): void {
  if (!saving.value) emit('close')
}

function useRecognized(): void {
  if (props.task?.recognized_text) draft.value = props.task.recognized_text
}

function retry(): void {
  if (saving.value) return
  saveError.value = ''
  emit('retry')
}

async function save(): Promise<void> {
  if (!props.material || !props.task || saving.value) return
  const text = draft.value.trim()
  if (!text) {
    saveError.value = '请输入校正后的文字'
    return
  }
  saving.value = true
  saveError.value = ''
  try {
    const updated = await reviewService.correctOcr(props.material.material_id, text)
    emit('updated', updated)
    emit('close')
  } catch (error) {
    saveError.value = errorMessage(error, '保存校正文字失败，请稍后重试')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="material && task" class="modal-layer" role="presentation" @mousedown.self="close">
      <section
        class="form-dialog recognition-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ocr-dialog-heading"
      >
        <header class="upload-head">
          <div>
            <p class="eyebrow">图片笔记识别</p>
            <h2 id="ocr-dialog-heading">OCR 结果与校正</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            :disabled="saving"
            aria-label="关闭 OCR 结果"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <div class="form-dialog-body">
          <p class="recognition-source-name">{{ material.filename }}</p>
          <div class="recognition-dialog-summary">
            <span :class="['task-badge', `task-${task.status}`]">{{ statusLabel }}</span>
            <span v-if="active" class="task-progress-text">进度 {{ task.progress }}%</span>
            <span v-if="task.status === 'completed' && confidence" class="confidence-text">{{ confidence }}</span>
            <span v-if="task.corrected_text" class="quality-flag corrected">已人工校正</span>
            <span v-if="task.needs_review && task.status !== 'failed'" class="quality-flag review">需人工核对</span>
            <span v-else-if="task.status === 'failed'" class="quality-flag review">可人工补录</span>
          </div>

          <div v-if="active" class="task-progress-track" aria-hidden="true">
            <span :style="{ width: `${task.progress}%` }"></span>
          </div>

          <div v-if="errorDetail" class="inline-alert" role="alert">
            {{ errorDetail }}
          </div>

          <div v-if="imageUrl" class="ocr-dialog-image">
            <img :src="imageUrl" :alt="`图片笔记 ${material.filename}`" loading="lazy" />
          </div>

          <div v-if="task.status === 'completed'" class="ocr-text-block">
            <span class="eyebrow">识别原文</span>
            <p>{{ task.recognized_text || '未识别到可用文字，可在下方人工补录。' }}</p>
          </div>

          <div class="form-field ocr-edit-field">
            <label for="ocr-corrected-text">
              采用 / 校正后的文字
              <span>会作为笔记内容进入时间轴</span>
            </label>
            <textarea
              id="ocr-corrected-text"
              v-model="draft"
              class="text-input resource-textarea"
              rows="5"
              :disabled="!canEdit || saving"
              placeholder="识别完成后，可在这里核对并修改文字"
            ></textarea>
            <p v-if="task.status === 'failed'" class="form-hint">
              识别任务失败后仍可人工补录；保存后再重新识别时会保留这次校正。
            </p>
            <p v-else-if="active" class="form-hint">识别任务正在运行，完成后可核对或校正文字。</p>
            <p v-else-if="task.needs_review" class="form-hint">
              当前识别置信度较低，建议对照图片核对后再采用。
            </p>
            <button
              v-if="canEdit && task.recognized_text"
              type="button"
              class="text-button ocr-restore-button"
              :disabled="saving"
              @click="useRecognized"
            >
              恢复为识别原文
            </button>
          </div>

          <div v-if="saveError" class="inline-alert" role="alert">{{ saveError }}</div>
        </div>

        <footer class="form-dialog-foot">
          <button
            v-if="canEdit"
            type="button"
            class="button button-quiet recognition-retry-button"
            :disabled="saving"
            @click="retry"
          >
            重新识别
          </button>
          <button type="button" class="button button-quiet" :disabled="saving" @click="close">
            关闭
          </button>
          <button
            type="button"
            class="button button-primary"
            :disabled="saving || !canEdit || !draft.trim()"
            @click="save"
          >
            <span v-if="saving" class="spinner" aria-hidden="true"></span>
            {{ saving ? '保存中…' : '保存校正' }}
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
