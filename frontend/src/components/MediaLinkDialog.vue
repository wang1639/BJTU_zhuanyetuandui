<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { reviewService } from '../services'
import type { MediaLink } from '../types'
import { errorMessage } from '../utils/errors'

const props = defineProps<{
  open: boolean
  sessionId: string
}>()

const emit = defineEmits<{
  close: []
  created: [link: MediaLink]
}>()

const title = ref('')
const url = ref('')
const submitting = ref(false)
const formError = ref('')
const titleInput = ref<HTMLInputElement | null>(null)

function reset(): void {
  title.value = ''
  url.value = ''
  submitting.value = false
  formError.value = ''
}

function close(): void {
  if (!submitting.value) emit('close')
}

function validUrl(value: string): boolean {
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

async function submit(): Promise<void> {
  if (submitting.value) return
  const trimmedTitle = title.value.trim()
  const trimmedUrl = url.value.trim()
  if (!trimmedTitle) {
    formError.value = '请填写视频标题'
    titleInput.value?.focus()
    return
  }
  if (!validUrl(trimmedUrl)) {
    formError.value = '请输入以 http:// 或 https:// 开头的有效链接'
    return
  }
  submitting.value = true
  formError.value = ''
  try {
    const created = await reviewService.createMediaLink(props.sessionId, {
      kind: 'video',
      title: trimmedTitle,
      url: trimmedUrl,
    })
    emit('created', created)
  } catch (error) {
    formError.value = errorMessage(error, '链接保存失败，请稍后重试')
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
      <section class="form-dialog" role="dialog" aria-modal="true" aria-labelledby="media-link-heading">
        <header class="upload-head">
          <div>
            <p class="eyebrow">可选视频源</p>
            <h2 id="media-link-heading">添加视频链接</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            :disabled="submitting"
            aria-label="关闭添加视频链接"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <form class="form-dialog-body" @submit.prevent="submit">
          <div class="form-field">
            <label for="media-title">标题</label>
            <input
              id="media-title"
              ref="titleInput"
              v-model="title"
              class="text-input"
              type="text"
              maxlength="120"
              autocomplete="off"
              placeholder="例如：二叉树遍历录播"
              :disabled="submitting"
            />
          </div>

          <div class="form-field">
            <label for="media-url">链接</label>
            <input
              id="media-url"
              v-model="url"
              class="text-input"
              type="url"
              maxlength="2048"
              autocomplete="off"
              placeholder="https://example.com/lesson.mp4 或 .../playlist.m3u8"
              :disabled="submitting"
            />
            <p class="form-hint">直链 MP4 / WebM / M3U8 / MP3 可内嵌播放；其他平台链接会打开原页面。视频不要求上传文件。</p>
          </div>

          <div v-if="formError" class="inline-alert form-alert" role="alert">{{ formError }}</div>

          <footer class="form-dialog-foot">
            <button type="button" class="button button-quiet" :disabled="submitting" @click="close">
              取消
            </button>
            <button type="submit" class="button button-primary" :disabled="submitting">
              <span v-if="submitting" class="spinner" aria-hidden="true"></span>
              {{ submitting ? '保存中…' : '保存链接' }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>
