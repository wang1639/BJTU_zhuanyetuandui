<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { MATERIAL_OPTIONS, MAX_UPLOAD_BYTES, MATERIAL_TYPE_LABELS } from '../constants'
import { reviewService } from '../services'
import type { MaterialType, MaterialUploadResponse, MediaLink } from '../types'
import { errorMessage } from '../utils/errors'

const VIDEO_TAB = {
  label: '视频链接',
  hint: '粘贴课堂视频地址；直链 MP4 / WebM / M3U8 可在「课堂资源」中直接播放。',
  formats: 'MP4 / WEBM / M3U8',
}

const props = defineProps<{
  open: boolean
  sessionId: string
}>()

const emit = defineEmits<{
  close: []
  uploaded: [material: MaterialUploadResponse]
  'media-created': [link: MediaLink]
}>()

const fileInput = ref<HTMLInputElement | null>(null)
const materialType = ref<MaterialType>('transcript')
const selectedFile = ref<File | null>(null)
const caption = ref('')
const fileError = ref('')
const uploadError = ref('')
const uploadState = ref<'idle' | 'uploading' | 'success'>('idle')
const progress = ref(0)
const uploaded = ref<MaterialUploadResponse | null>(null)
const showVideoForm = ref(false)
const videoTitle = ref('')
const videoUrl = ref('')
const videoError = ref('')
const videoState = ref<'idle' | 'submitting' | 'success'>('idle')
const createdLink = ref<MediaLink | null>(null)

const activeOption = computed(
  () => MATERIAL_OPTIONS.find((option) => option.type === materialType.value) ?? MATERIAL_OPTIONS[0],
)
const isUploading = computed(() => uploadState.value === 'uploading')
const isVideoSubmitting = computed(() => videoState.value === 'submitting')
const isBusy = computed(() => isUploading.value || isVideoSubmitting.value)
const isImageNote = computed(
  () =>
    materialType.value === 'note' &&
    Boolean(selectedFile.value && /\.(jpe?g|png|webp)$/i.test(selectedFile.value.name)),
)
const uploadedIsImage = computed(
  () =>
    uploaded.value?.type === 'note' &&
    /\.(jpe?g|png|webp)$/i.test(uploaded.value.filename),
)
const uploadedIsAudio = computed(() => uploaded.value?.type === 'audio')
const uploadedIsParsedPdf = computed(
  () =>
    uploaded.value?.type === 'slide' &&
    uploaded.value.status === 'completed' &&
    /\.pdf$/i.test(uploaded.value.filename),
)
const uploadedIsTextNote = computed(
  () =>
    uploaded.value?.type === 'note' &&
    uploaded.value.status === 'completed' &&
    /\.(txt|md)$/i.test(uploaded.value.filename),
)
const canSubmit = computed(
  () =>
    Boolean(selectedFile.value) &&
    !fileError.value &&
    !isUploading.value &&
    uploadState.value !== 'success',
)

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function resetUpload(): void {
  fileError.value = ''
  uploadError.value = ''
  uploadState.value = 'idle'
  progress.value = 0
  uploaded.value = null
}

function resetVideo(): void {
  videoError.value = ''
  videoState.value = 'idle'
  createdLink.value = null
}

function resetAll(): void {
  materialType.value = 'transcript'
  showVideoForm.value = false
  selectedFile.value = null
  caption.value = ''
  videoTitle.value = ''
  videoUrl.value = ''
  resetUpload()
  resetVideo()
  if (fileInput.value) fileInput.value.value = ''
}

function validateFile(file: File): string {
  const option = activeOption.value
  const extension = `.${file.name.split('.').pop()?.toLowerCase() ?? ''}`
  const allowed = option.accept.split(',')
  if (!allowed.includes(extension)) {
    return `${option.label}支持 ${option.formats}，请更换文件`
  }
  if (file.size === 0) return '文件为空，请重新选择'
  if (file.size > MAX_UPLOAD_BYTES) return '单个文件不能超过 50 MiB'
  return ''
}

function chooseFile(file: File | null | undefined): void {
  if (!file) return
  resetUpload()
  caption.value = ''
  selectedFile.value = file
  fileError.value = validateFile(file)
}

function onFileChange(event: Event): void {
  const input = event.target as HTMLInputElement
  chooseFile(input.files?.[0])
  input.value = ''
}

function onDrop(event: DragEvent): void {
  if (isBusy.value) return
  const file = event.dataTransfer?.files?.[0]
  chooseFile(file)
}

function openPicker(): void {
  if (!isBusy.value) fileInput.value?.click()
}

function selectType(type: MaterialType): void {
  if (isBusy.value || (!showVideoForm.value && materialType.value === type)) return
  showVideoForm.value = false
  materialType.value = type
  selectedFile.value = null
  caption.value = ''
  resetUpload()
  resetVideo()
  if (fileInput.value) fileInput.value.value = ''
}

function selectVideoTab(): void {
  if (isBusy.value || showVideoForm.value) return
  showVideoForm.value = true
  selectedFile.value = null
  caption.value = ''
  resetUpload()
  resetVideo()
  if (fileInput.value) fileInput.value.value = ''
}

function validVideoUrl(value: string): boolean {
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

async function submitVideoLink(): Promise<void> {
  if (isVideoSubmitting.value) return
  const title = videoTitle.value.trim()
  const url = videoUrl.value.trim()
  if (!title) {
    videoError.value = '请填写视频标题'
    return
  }
  if (!validVideoUrl(url)) {
    videoError.value = '请输入以 http:// 或 https:// 开头的有效链接'
    return
  }
  videoState.value = 'submitting'
  videoError.value = ''
  try {
    const link = await reviewService.createMediaLink(props.sessionId, {
      kind: 'video',
      title,
      url,
    })
    createdLink.value = link
    videoState.value = 'success'
    emit('media-created', link)
  } catch (error) {
    videoState.value = 'idle'
    videoError.value = errorMessage(error, '视频链接保存失败，请稍后重试')
  }
}

async function upload(): Promise<void> {
  if (!selectedFile.value) {
    fileError.value = '请选择要导入的文件'
    return
  }
  if (fileError.value) return
  if (!canSubmit.value) return

  uploadState.value = 'uploading'
  uploadError.value = ''
  progress.value = 0
  try {
    const response = await reviewService.uploadMaterial(
      props.sessionId,
      materialType.value,
      selectedFile.value,
      (percent) => {
        progress.value = percent
      },
      caption.value,
    )
    uploaded.value = response
    uploadState.value = 'success'
    emit('uploaded', response)
  } catch (error) {
    uploadState.value = 'idle'
    progress.value = 0
    uploadError.value = errorMessage(error, '文件上传失败，文件已保留，可直接重试')
  }
}

function close(): void {
  if (!isBusy.value) emit('close')
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && props.open) close()
}

watch(
  () => props.open,
  (open) => {
    if (open) resetAll()
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-layer" role="presentation" @mousedown.self="close">
      <section
        class="upload-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-heading"
      >
        <header class="upload-head">
          <div>
            <p class="eyebrow">补充课堂材料</p>
            <h2 id="upload-heading">导入材料</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            :disabled="isBusy"
            aria-label="关闭导入材料"
            @click="close"
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="m7 7 10 10M17 7 7 17" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
            </svg>
          </button>
        </header>

        <div class="upload-body">
          <div class="material-tabs" role="tablist" aria-label="材料类型">
            <button
              v-for="option in MATERIAL_OPTIONS"
              :key="option.type"
              type="button"
              role="tab"
              :aria-selected="!showVideoForm && materialType === option.type"
              :class="['material-tab', { active: !showVideoForm && materialType === option.type }]"
              :disabled="isBusy"
              @click="selectType(option.type)"
            >
              <strong>{{ option.label }}</strong>
              <small>{{ option.formats }}</small>
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="showVideoForm"
              :class="['material-tab', { active: showVideoForm }]"
              :disabled="isBusy"
              @click="selectVideoTab"
            >
              <strong>{{ VIDEO_TAB.label }}</strong>
              <small>{{ VIDEO_TAB.formats }}</small>
            </button>
          </div>

          <p class="material-hint">{{ showVideoForm ? VIDEO_TAB.hint : activeOption.hint }}</p>

          <template v-if="!showVideoForm">
            <div v-if="uploadState === 'success' && uploaded" class="upload-success" role="status">
              <span class="success-mark" aria-hidden="true">✓</span>
              <div>
                <strong>材料已接收</strong>
                <p v-if="uploadedIsImage">
                  图片笔记「{{ uploaded.filename }}」已保存，已自动加入 OCR 识别队列。
                  可在本课次的「课堂资源」查看识别进度、核对或校正文字；识别结果会进入时间轴。
                </p>
                <p v-else-if="uploadedIsParsedPdf">
                  课件「{{ uploaded.filename }}」的页面文本已解析并进入时间轴，可在「课堂资源」查看原件，
                  在线索证据中查看页面文本。
                </p>
                <p v-else-if="uploadedIsTextNote">
                  笔记「{{ uploaded.filename }}」已提取文字并进入时间轴。系统会结合知识点检查当前笔记中缺失的内容。
                </p>
                <p v-else-if="uploadedIsAudio">
                  课堂录音「{{ uploaded.filename }}」已保存。语音识别（ASR）解析入口暂未接入，
                  后续会生成带时间戳的转写文本并进入时间轴。
                </p>
                <p v-else>
                  {{ MATERIAL_TYPE_LABELS[uploaded.type] }}「{{ uploaded.filename }}」已保存。
                  当前材料解析入口为占位，后续会进入时间轴与线索生成。
                </p>
                <small>材料编号：{{ uploaded.material_id }}</small>
              </div>
            </div>

            <template v-else>
              <div
                :class="['drop-zone', { dragging: false, disabled: isUploading, invalid: fileError }]"
                @dragover.prevent
                @drop.prevent="onDrop"
              >
                <input
                  ref="fileInput"
                  class="sr-only"
                  type="file"
                  :accept="activeOption.accept"
                  :disabled="isUploading"
                  @change="onFileChange"
                />
                <span class="drop-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <path d="M12 16V5m0 0L8 9m4-4 4 4M5 16.5v1.7A1.8 1.8 0 0 0 6.8 20h10.4a1.8 1.8 0 0 0 1.8-1.8v-1.7" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </span>
                <div v-if="selectedFile" class="chosen-file">
                  <strong>{{ selectedFile.name }}</strong>
                  <small>{{ formatSize(selectedFile.size) }} · {{ activeOption.label }}</small>
                </div>
                <div v-else>
                  <strong>拖入文件，或点击选择</strong>
                  <small>{{ activeOption.formats }}，单个文件不超过 50 MiB</small>
                </div>
                <button type="button" class="text-button" :disabled="isUploading" @click="openPicker">
                  {{ selectedFile ? '更换文件' : '选择文件' }}
                </button>
              </div>

              <p v-if="fileError" class="field-error" role="alert">{{ fileError }}</p>
              <p v-else-if="selectedFile" class="file-ok">文件格式检查通过，可以上传。</p>

              <div v-if="isImageNote && !fileError" class="form-field caption-field">
                <label for="note-caption">笔记摘要 <span>可选</span></label>
                <input
                  id="note-caption"
                  v-model="caption"
                  class="text-input"
                  type="text"
                  maxlength="200"
                  :disabled="isUploading"
                  placeholder="例如：这节课讲了三种遍历的访问顺序"
                />
                <p class="form-hint">图片会保存为笔记资源；摘要文字将作为这条笔记的文本内容。</p>
              </div>

              <div v-if="isUploading" class="upload-progress" aria-live="polite">
                <div class="progress-label">
                  <span>正在上传…</span>
                  <strong>{{ progress }}%</strong>
                </div>
                <div class="progress-track">
                  <span :style="{ width: `${progress}%` }"></span>
                </div>
              </div>

              <div v-if="uploadError" class="inline-alert" role="alert">{{ uploadError }}</div>
            </template>
          </template>

          <template v-else>
            <div v-if="videoState === 'success' && createdLink" class="upload-success" role="status">
              <span class="success-mark" aria-hidden="true">✓</span>
              <div>
                <strong>视频链接已保存</strong>
                <p>「{{ createdLink.title }}」已加入「课堂资源」，可在本课次直接播放。</p>
                <small>MP4 / WebM / M3U8 等直链可内嵌播放；其他平台链接提供打开入口。</small>
              </div>
            </div>

            <template v-else>
              <div class="form-field">
                <label for="upload-video-title">视频标题</label>
                <input
                  id="upload-video-title"
                  v-model="videoTitle"
                  class="text-input"
                  type="text"
                  maxlength="120"
                  autocomplete="off"
                  :disabled="isVideoSubmitting"
                  placeholder="例如：操作系统 2026-12-14 课堂回放"
                />
              </div>
              <div class="form-field">
                <label for="upload-video-url">视频链接</label>
                <input
                  id="upload-video-url"
                  v-model="videoUrl"
                  class="text-input"
                  type="url"
                  maxlength="2048"
                  autocomplete="off"
                  :disabled="isVideoSubmitting"
                  placeholder="https://example.com/lesson.mp4 或 .../playlist.m3u8"
                />
                <p class="form-hint">直链 MP4 / WebM / M3U8 可内嵌播放；其他平台链接会打开原页面。视频不要求上传文件。</p>
              </div>
              <div v-if="videoError" class="inline-alert" role="alert">{{ videoError }}</div>
            </template>
          </template>
        </div>

        <footer class="upload-foot">
          <template v-if="showVideoForm">
            <template v-if="videoState === 'success'">
              <button type="button" class="button button-primary" @click="close">完成</button>
            </template>
            <template v-else>
              <button type="button" class="button button-quiet" :disabled="isVideoSubmitting" @click="close">
                取消
              </button>
              <button
                type="button"
                class="button button-primary"
                :disabled="isVideoSubmitting"
                @click="submitVideoLink"
              >
                <span v-if="isVideoSubmitting" class="spinner" aria-hidden="true"></span>
                {{ isVideoSubmitting ? '保存中…' : '保存视频链接' }}
              </button>
            </template>
          </template>

          <template v-else-if="uploadState === 'success'">
            <button type="button" class="button button-primary" @click="close">完成</button>
          </template>
          <template v-else>
            <button type="button" class="button button-quiet" :disabled="isUploading" @click="close">
              取消
            </button>
            <button
              type="button"
              class="button button-primary"
              :disabled="!canSubmit"
              @click="upload"
            >
              <span v-if="isUploading" class="spinner" aria-hidden="true"></span>
              {{ isUploading ? '上传中…' : '开始上传' }}
            </button>
          </template>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
