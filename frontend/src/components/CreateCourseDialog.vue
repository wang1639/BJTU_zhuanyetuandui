<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { Course } from '../types'
import { errorMessage } from '../utils/errors'

const props = defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
  created: [course: Course]
}>()

const name = ref('')
const courseCode = ref('')
const submitting = ref(false)
const formError = ref('')
const nameInput = ref<HTMLInputElement | null>(null)

function reset(): void {
  name.value = ''
  courseCode.value = ''
  submitting.value = false
  formError.value = ''
}

function close(): void {
  if (!submitting.value) emit('close')
}

async function submit(): Promise<void> {
  if (submitting.value) return
  const trimmedName = name.value.trim()
  if (!trimmedName) {
    formError.value = '请填写课程名称'
    nameInput.value?.focus()
    return
  }
  submitting.value = true
  formError.value = ''
  try {
    const created = await reviewService.createCourse({
      name: trimmedName,
      course_code: courseCode.value.trim() || null,
    })
    emit('created', created)
  } catch (error) {
    formError.value = errorMessage(error, '课程创建失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && props.open) close()
}

watch(
  () => props.open,
  (open) => {
    if (!open) return
    reset()
    nextTick(() => nameInput.value?.focus())
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-layer" role="presentation" @mousedown.self="close">
      <section class="form-dialog" role="dialog" aria-modal="true" aria-labelledby="create-course-heading">
        <header class="upload-head">
          <div>
            <p class="eyebrow">课程管理</p>
            <h2 id="create-course-heading">新建课程</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            :disabled="submitting"
            aria-label="关闭新建课程"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <form class="form-dialog-body" @submit.prevent="submit">
          <div class="form-field">
            <label for="course-name">课程名称</label>
            <input
              id="course-name"
              ref="nameInput"
              v-model="name"
              class="text-input"
              type="text"
              maxlength="80"
              autocomplete="off"
              placeholder="例如：操作系统"
              :disabled="submitting"
            />
          </div>

          <div class="form-field">
            <label for="course-code">课程编码 <span>可选</span></label>
            <input
              id="course-code"
              v-model="courseCode"
              class="text-input"
              type="text"
              maxlength="40"
              autocomplete="off"
              placeholder="例如：CS-OS"
              :disabled="submitting"
            />
            <p class="form-hint">用于区分课程；留空会自动生成，已有编码不能重复。</p>
          </div>

          <div v-if="formError" class="inline-alert form-alert" role="alert">{{ formError }}</div>

          <footer class="form-dialog-foot">
            <button type="button" class="button button-quiet" :disabled="submitting" @click="close">
              取消
            </button>
            <button type="submit" class="button button-primary" :disabled="submitting">
              <span v-if="submitting" class="spinner" aria-hidden="true"></span>
              {{ submitting ? '创建中…' : '创建课程' }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>
