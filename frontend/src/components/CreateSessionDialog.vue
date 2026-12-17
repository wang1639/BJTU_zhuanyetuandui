<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { Course, Session } from '../types'
import { errorMessage } from '../utils/errors'

const props = defineProps<{
  open: boolean
  course: Course | null
}>()

const emit = defineEmits<{
  close: []
  created: [session: Session]
}>()

const title = ref('')
const date = ref('')
const submitting = ref(false)
const formError = ref('')
const titleInput = ref<HTMLInputElement | null>(null)

function today(): string {
  const now = new Date()
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 10)
}

function reset(): void {
  title.value = ''
  date.value = today()
  submitting.value = false
  formError.value = ''
}

function close(): void {
  if (!submitting.value) emit('close')
}

async function submit(): Promise<void> {
  if (submitting.value || !props.course) return
  const trimmedTitle = title.value.trim()
  if (!trimmedTitle) {
    formError.value = '请填写课次标题'
    titleInput.value?.focus()
    return
  }
  if (!date.value) {
    formError.value = '请选择课次日期'
    return
  }
  submitting.value = true
  formError.value = ''
  try {
    const created = await reviewService.createSession(props.course.id, {
      title: trimmedTitle,
      date: date.value,
    })
    emit('created', created)
  } catch (error) {
    formError.value = errorMessage(error, '课次创建失败，请稍后重试')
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
    nextTick(() => titleInput.value?.focus())
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-layer" role="presentation" @mousedown.self="close">
      <section class="form-dialog" role="dialog" aria-modal="true" aria-labelledby="create-session-heading">
        <header class="upload-head">
          <div>
            <p class="eyebrow">课程管理</p>
            <h2 id="create-session-heading">新建课次</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            :disabled="submitting"
            aria-label="关闭新建课次"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <form class="form-dialog-body" @submit.prevent="submit">
          <p v-if="course" class="form-course">
            为「<strong>{{ course.name }}</strong>」添加一节课
          </p>

          <div class="form-field">
            <label for="session-title">课次标题</label>
            <input
              id="session-title"
              ref="titleInput"
              v-model="title"
              class="text-input"
              type="text"
              maxlength="120"
              autocomplete="off"
              placeholder="例如：进程与线程"
              :disabled="submitting"
            />
          </div>

          <div class="form-field">
            <label for="session-date">上课日期</label>
            <input
              id="session-date"
              v-model="date"
              class="text-input"
              type="date"
              :disabled="submitting"
            />
          </div>

          <div v-if="formError" class="inline-alert form-alert" role="alert">{{ formError }}</div>

          <footer class="form-dialog-foot">
            <button type="button" class="button button-quiet" :disabled="submitting" @click="close">
              取消
            </button>
            <button type="submit" class="button button-primary" :disabled="submitting || !course">
              <span v-if="submitting" class="spinner" aria-hidden="true"></span>
              {{ submitting ? '创建中…' : '创建课次' }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>
