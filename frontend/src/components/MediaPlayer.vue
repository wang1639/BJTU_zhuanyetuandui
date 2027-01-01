<script setup lang="ts">
import type HlsType from 'hls.js'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  url: string
  title: string
  startTime?: number | null
}>(), {
  startTime: null,
})

const videoEl = ref<HTMLVideoElement | null>(null)
const error = ref('')
let hls: HlsType | null = null
let setupSequence = 0
let pendingSeek: number | null = null

function isHlsUrl(url: string): boolean {
  return /\.m3u8(?:[?#]|$)/i.test(url)
}

function cleanup(): void {
  if (hls) {
    hls.destroy()
    hls = null
  }
  if (videoEl.value) {
    videoEl.value.removeAttribute('src')
    videoEl.value.load()
  }
}

async function setup(): Promise<void> {
  const sequence = ++setupSequence
  pendingSeek = props.startTime
  error.value = ''
  cleanup()
  await nextTick()
  if (sequence !== setupSequence) return

  const video = videoEl.value
  if (!video) return

  if (!isHlsUrl(props.url)) {
    video.src = props.url
    return
  }

  if (video.canPlayType('application/vnd.apple.mpegurl')) {
    video.src = props.url
    return
  }

  try {
    const { default: Hls } = await import('hls.js')
    if (sequence !== setupSequence) return
    if (!Hls.isSupported()) {
      error.value = '当前浏览器不支持 HLS 播放，请点击“打开链接”在原平台观看。'
      return
    }
    const instance = new Hls({ enableWorker: true })
    hls = instance
    instance.on(Hls.Events.ERROR, (_event, data) => {
      if (!data.fatal) return
      if (data.type === Hls.ErrorTypes.NETWORK_ERROR) {
        error.value = '视频流加载失败，可能受到跨域、网络或平台登录限制。'
      } else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
        error.value = '浏览器无法解码这段视频流。'
      } else {
        error.value = '视频播放器初始化失败，请点击“打开链接”重试。'
      }
    })
    instance.loadSource(props.url)
    instance.attachMedia(video)
  } catch {
    error.value = '视频播放器加载失败，请点击“打开链接”在原平台观看。'
  }
}

function onMediaError(): void {
  if (!error.value) {
    error.value = '视频无法播放，可能链接已失效或平台限制了跨域访问。'
  }
}

function applyStartTime(): void {
  const video = videoEl.value
  if (!video || pendingSeek === null || video.readyState < 1) return
  const duration = Number.isFinite(video.duration) ? video.duration : null
  const target = duration !== null && pendingSeek >= duration
    ? Math.max(0, duration - 0.1)
    : Math.max(0, pendingSeek)
  pendingSeek = null
  try {
    video.currentTime = target
  } catch {
    return
  }
  void video.play().catch(() => {
    // 浏览器可能阻止自动播放，保留视频控件供用户手动继续。
  })
}

watch(() => props.url, setup)
watch(() => props.startTime, (value) => {
  pendingSeek = value
  applyStartTime()
})
onMounted(setup)
onBeforeUnmount(() => {
  setupSequence += 1
  cleanup()
})
</script>

<template>
  <div class="media-player-frame">
    <video
      ref="videoEl"
      controls
      autoplay
      playsinline
      preload="metadata"
      :aria-label="`播放 ${title}`"
      @loadedmetadata="applyStartTime"
      @canplay="applyStartTime"
      @error="onMediaError"
    ></video>
    <p v-if="error" class="media-error" role="alert">{{ error }}</p>
  </div>
</template>
