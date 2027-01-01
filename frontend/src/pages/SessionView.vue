<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ClueDetail from '../components/ClueDetail.vue'
import ClueList from '../components/ClueList.vue'
import EvidenceVideoDialog from '../components/EvidenceVideoDialog.vue'
import KnowledgeGraphPanel from '../components/KnowledgeGraphPanel.vue'
import MaterialUploader from '../components/MaterialUploader.vue'
import ReviewPipeline from '../components/ReviewPipeline.vue'
import SessionHeader from '../components/SessionHeader.vue'
import SessionResources from '../components/SessionResources.vue'
import TimelineDialog from '../components/TimelineDialog.vue'
import { reviewService } from '../services'
import type {
  Course,
  KnowledgeGraph,
  KnowledgePoint,
  MaterialItem,
  MediaLink,
  OcrTask,
  ReviewClueListItem,
  Session,
  TimelineItem,
  TranscriptEvidence,
  VideoPlaybackTarget,
  VideoTranscriptTask,
} from '../types'
import { errorMessage } from '../utils/errors'
import { isTranscribableVideoUrl } from '../utils/recognition'
import { saveRecentReview } from '../utils/recentReview'

const route = useRoute()
const router = useRouter()

const sessionId = computed(() => String(route.params.sessionId ?? ''))
const courseIdQuery = computed(() =>
  typeof route.query.course === 'string' ? route.query.course : '',
)

const course = ref<Course | null>(null)
const session = ref<Session | null>(null)
const timeline = ref<TimelineItem[]>([])
const materials = ref<MaterialItem[]>([])
const mediaLinks = ref<MediaLink[]>([])
const ocrTasks = ref<Record<string, OcrTask>>({})
const videoTasks = ref<Record<string, VideoTranscriptTask>>({})
const knowledgePoints = ref<KnowledgePoint[]>([])
const allClues = ref<ReviewClueListItem[]>([])
const knowledgeGraph = ref<KnowledgeGraph | null>(null)
const graphError = ref('')
const filterKind = ref<'all' | 'gap' | 'link'>('gap')
const selectedClueId = ref<string | null>(null)
const activeTime = ref<number | null>(null)
const pageLoading = ref(true)
const pageError = ref('')
const uploadOpen = ref(false)
const timelineOpen = ref(false)
const videoPreview = ref<VideoPlaybackTarget | null>(null)
const recognitionActionError = ref('')
const reanalyzing = ref(false)
const analysisNotice = ref('')
const analysisError = ref('')
const detailKey = ref(0)
let loadSequence = 0
let recognitionTimer: number | null = null
let recognitionPolling = false
let videoPreviewKey = 0

const filteredClues = computed(() =>
  filterKind.value === 'all'
    ? allClues.value
    : filterKind.value === 'gap'
      ? allClues.value.filter((clue) => clue.id.startsWith('gap-'))
      : allClues.value.filter((clue) => !clue.id.startsWith('gap-')),
)

const pendingMaterialCount = computed(
  () => materials.value.filter((material) => material.status === 'pending').length,
)

const recognitionTaskList = computed(() => [
  ...Object.values(ocrTasks.value),
  ...Object.values(videoTasks.value),
])
const recognitionActiveCount = computed(
  () =>
    recognitionTaskList.value.filter(
      (task) => task.status === 'pending' || task.status === 'processing',
    ).length,
)
function hasManualOcrText(task: OcrTask | VideoTranscriptTask): boolean {
  return 'corrected_text' in task && Boolean(task.corrected_text)
}
const recognitionFailedCount = computed(
  () =>
    recognitionTaskList.value.filter(
      (task) => task.status === 'failed' && !hasManualOcrText(task),
    ).length,
)
const recognitionReviewCount = computed(
  () =>
    recognitionTaskList.value.filter(
      (task) => task.status === 'completed' && task.needs_review,
    ).length,
)
const recognitionCompletedCount = computed(
  () =>
    recognitionTaskList.value.filter(
      (task) => task.status === 'completed' || (task.status === 'failed' && hasManualOcrText(task)),
    ).length,
)
const unstartedVideoCount = computed(
  () =>
    mediaLinks.value.filter(
      (link) => isTranscribableVideoUrl(link.url) && !(link.id in videoTasks.value),
    ).length,
)

function evidenceCount(clue: ReviewClueListItem): number {
  return Object.values(clue.evidence_summary).reduce((sum, count) => sum + count, 0)
}

function pickDefaultClue(): string | null {
  return [...allClues.value]
    .sort((a, b) =>
      Number(b.id.startsWith('gap-')) - Number(a.id.startsWith('gap-'))
      || evidenceCount(b) - evidenceCount(a))
    [0]?.id ?? null
}

function isImageNoteMaterial(material: MaterialItem): boolean {
  return material.type === 'note' && /\.(jpe?g|png|webp)$/i.test(material.filename)
}

function setOcrTask(task: OcrTask): void {
  ocrTasks.value = { ...ocrTasks.value, [task.material_id]: task }
}

function setVideoTask(task: VideoTranscriptTask): void {
  videoTasks.value = { ...videoTasks.value, [task.link_id]: task }
}

async function loadRecognitionTasks(
  materialList: MaterialItem[],
  links: MediaLink[],
): Promise<{
  ocr: Record<string, OcrTask>
  video: Record<string, VideoTranscriptTask>
}> {
  const ocr: Record<string, OcrTask> = {}
  const video: Record<string, VideoTranscriptTask> = {}
  await Promise.all([
    ...materialList
      .filter(isImageNoteMaterial)
      .map(async (material) => {
        try {
          ocr[material.material_id] = await reviewService.getOcr(material.material_id)
        } catch {
          // 旧图片可能尚未创建 OCR 任务，资源区会提供“开始识别”入口。
        }
      }),
    ...links
      .filter((link) => isTranscribableVideoUrl(link.url))
      .map(async (link) => {
        try {
          video[link.id] = await reviewService.getTranscript(link.id)
        } catch {
          // 未发起转写的视频没有任务；这是正常状态。
        }
      }),
  ])
  return { ocr, video }
}

function stopRecognitionPolling(): void {
  if (recognitionTimer !== null) {
    window.clearInterval(recognitionTimer)
    recognitionTimer = null
  }
}

function ensureRecognitionPolling(): void {
  if (recognitionActiveCount.value === 0) {
    stopRecognitionPolling()
    return
  }
  if (recognitionTimer === null) {
    recognitionTimer = window.setInterval(() => {
      void pollRecognitionTasks()
    }, 1500)
  }
}

async function refreshRecognitionContent(): Promise<void> {
  const targetSession = sessionId.value
  try {
    const [loadedTimeline, loadedClues, loadedGraph] = await Promise.all([
      reviewService.listTimeline(targetSession),
      reviewService.listReviewClues(targetSession),
      reviewService.getKnowledgeGraph(targetSession).catch(() => null),
    ])
    if (targetSession !== sessionId.value) return
    timeline.value = loadedTimeline
    allClues.value = loadedClues
    if (filterKind.value === 'gap' && !loadedClues.some((clue) => clue.id.startsWith('gap-'))) {
      filterKind.value = 'all'
    }
    if (loadedGraph) {
      knowledgeGraph.value = loadedGraph
      graphError.value = ''
    } else if (!knowledgeGraph.value) {
      graphError.value = '知识图谱暂时无法生成，可点击「重新分析」重试。'
    }
    if (!selectedClueId.value || !loadedClues.some((clue) => clue.id === selectedClueId.value)) {
      selectedClueId.value = pickDefaultClue()
    }
  } catch {
    // 识别结果已保存；时间轴刷新失败时保留当前展示，下一次操作后可重试。
  }
}

async function pollRecognitionTasks(): Promise<void> {
  if (recognitionPolling) return
  const currentSession = sessionId.value
  const activeOcr = Object.values(ocrTasks.value).filter(
    (task) => task.status === 'pending' || task.status === 'processing',
  )
  const activeVideo = Object.values(videoTasks.value).filter(
    (task) => task.status === 'pending' || task.status === 'processing',
  )
  if (activeOcr.length === 0 && activeVideo.length === 0) {
    stopRecognitionPolling()
    return
  }

  recognitionPolling = true
  let contentChanged = false
  try {
    await Promise.all([
      ...activeOcr.map(async (task) => {
        try {
          const previousStatus = task.status
          const updated = await reviewService.getOcr(task.material_id)
          if (sessionId.value !== currentSession) return
          setOcrTask(updated)
          if (previousStatus !== 'completed' && updated.status === 'completed') contentChanged = true
        } catch {
          // 单次轮询失败不打断任务，下一轮继续查询。
        }
      }),
      ...activeVideo.map(async (task) => {
        try {
          const previousStatus = task.status
          const updated = await reviewService.getTranscript(task.link_id)
          if (sessionId.value !== currentSession) return
          setVideoTask(updated)
          if (previousStatus !== 'completed' && updated.status === 'completed') contentChanged = true
        } catch {
          // 单次轮询失败不打断任务，下一轮继续查询。
        }
      }),
    ])
    if (sessionId.value !== currentSession) return
    if (contentChanged) await refreshRecognitionContent()
    ensureRecognitionPolling()
  } finally {
    recognitionPolling = false
  }
}

async function refreshRecognitionTasks(): Promise<void> {
  const targetSession = sessionId.value
  const loaded = await loadRecognitionTasks(materials.value, mediaLinks.value)
  if (targetSession !== sessionId.value) return
  ocrTasks.value = loaded.ocr
  videoTasks.value = loaded.video
  ensureRecognitionPolling()
}

async function handleStartOcr(materialId: string): Promise<void> {
  recognitionActionError.value = ''
  try {
    const task = await reviewService.startOcr(materialId)
    setOcrTask(task)
    ensureRecognitionPolling()
  } catch (error) {
    recognitionActionError.value = errorMessage(error, '发起 OCR 识别失败，请稍后重试')
  }
}

async function handleStartTranscription(linkId: string): Promise<void> {
  recognitionActionError.value = ''
  try {
    const task = await reviewService.startTranscription(linkId)
    setVideoTask(task)
    ensureRecognitionPolling()
  } catch (error) {
    recognitionActionError.value = errorMessage(error, '发起视频转写失败，请稍后重试')
  }
}

async function handleCancelTranscription(linkId: string): Promise<void> {
  recognitionActionError.value = ''
  try {
    const task = await reviewService.cancelTranscription(linkId)
    setVideoTask(task)
    ensureRecognitionPolling()
  } catch (error) {
    recognitionActionError.value = errorMessage(error, '取消视频转写失败，请稍后重试')
  }
}

function handleOcrUpdated(task: OcrTask): void {
  setOcrTask(task)
  void refreshRecognitionContent()
}

async function handleDeleteMaterial(material: MaterialItem): Promise<void> {
  recognitionActionError.value = ''
  try {
    await reviewService.deleteMaterial(sessionId.value, material.material_id)
    await Promise.all([refreshResources(), refreshSessionMeta(), refreshRecognitionContent()])
    await refreshRecognitionTasks()
  } catch (error) {
    recognitionActionError.value = errorMessage(error, '删除材料失败，请稍后重试')
  }
}

async function handleDeleteMediaLink(link: MediaLink): Promise<void> {
  recognitionActionError.value = ''
  try {
    await reviewService.deleteMediaLink(link.id)
    await Promise.all([refreshResources(), refreshSessionMeta(), refreshRecognitionContent()])
    await refreshRecognitionTasks()
  } catch (error) {
    recognitionActionError.value = errorMessage(error, '删除视频失败，请稍后重试')
  }
}

async function handleReanalyze(): Promise<void> {
  if (reanalyzing.value) return
  const targetSession = sessionId.value
  reanalyzing.value = true
  analysisNotice.value = ''
  analysisError.value = ''
  try {
    const result = await reviewService.reanalyzeSession(targetSession)
    if (targetSession !== sessionId.value) return
    await Promise.all([refreshResources(), refreshSessionMeta(), refreshRecognitionContent()])
    await refreshRecognitionTasks()
    analysisNotice.value = `重新分析完成：课件 ${result.slides} 页 · 笔记 ${result.notes} 条 · 线索新增 ${result.clues_created} / 清理 ${result.clues_removed}`
  } catch (error) {
    if (targetSession === sessionId.value) {
      analysisError.value = errorMessage(error, '重新分析失败，请稍后重试')
    }
  } finally {
    reanalyzing.value = false
  }
}

watch(
  filteredClues,
  (list) => {
    if (selectedClueId.value && list.some((clue) => clue.id === selectedClueId.value)) return
    selectedClueId.value = list[0]?.id ?? null
  },
  { flush: 'post' },
)

async function resolveSession(): Promise<{ foundCourse: Course; foundSession: Session }> {
  const courses = await reviewService.listCourses()
  const preferred = courses.find((item) => item.id === courseIdQuery.value)
  const ordered = preferred
    ? [preferred, ...courses.filter((item) => item.id !== preferred.id)]
    : courses

  for (const candidate of ordered) {
    const sessions = await reviewService.listSessions(candidate.id)
    const found = sessions.find((item) => item.id === sessionId.value)
    if (found) return { foundCourse: candidate, foundSession: found }
  }
  throw new Error('没有找到这个课次，可能课程或课次已经更新。')
}

async function loadPage(): Promise<void> {
  const sequence = ++loadSequence
  pageLoading.value = true
  pageError.value = ''
  stopRecognitionPolling()
  recognitionActionError.value = ''
  analysisNotice.value = ''
  analysisError.value = ''
  timelineOpen.value = false
  videoPreview.value = null
  knowledgeGraph.value = null
  graphError.value = ''
  ocrTasks.value = {}
  videoTasks.value = {}
  try {
    const { foundCourse, foundSession } = await resolveSession()
    const [loadedTimeline, loadedClues, loadedMaterials, loadedMediaLinks, loadedKnowledgePoints, loadedGraph] =
      await Promise.all([
        reviewService.listTimeline(sessionId.value),
        reviewService.listReviewClues(sessionId.value),
        reviewService.listMaterials(sessionId.value),
        reviewService.listMediaLinks(sessionId.value),
        reviewService.listKnowledgePoints({ course_id: foundCourse.id }),
        reviewService.getKnowledgeGraph(sessionId.value).catch(() => null),
      ])
    const loadedRecognition = await loadRecognitionTasks(loadedMaterials, loadedMediaLinks)
    if (sequence !== loadSequence) return

    course.value = foundCourse
    session.value = foundSession
    timeline.value = loadedTimeline
    allClues.value = loadedClues
    filterKind.value = loadedClues.some((clue) => clue.id.startsWith('gap-')) ? 'gap' : 'all'
    materials.value = loadedMaterials
    mediaLinks.value = loadedMediaLinks
    ocrTasks.value = loadedRecognition.ocr
    videoTasks.value = loadedRecognition.video
    knowledgePoints.value = loadedKnowledgePoints
    knowledgeGraph.value = loadedGraph
    graphError.value = loadedGraph ? '' : '知识图谱暂时无法生成，可点击「重新分析」重试。'
    activeTime.value = null

    if (!selectedClueId.value || !loadedClues.some((clue) => clue.id === selectedClueId.value)) {
      selectedClueId.value = pickDefaultClue()
    }
    detailKey.value += 1

    saveRecentReview({
      courseId: foundCourse.id,
      courseName: foundCourse.name,
      sessionId: foundSession.id,
      sessionTitle: foundSession.title,
      visitedAt: new Date().toISOString(),
    })
    document.title = `${foundSession.title} · 复盘间`
    ensureRecognitionPolling()
  } catch (error) {
    if (sequence !== loadSequence) return
    stopRecognitionPolling()
    pageError.value = errorMessage(error, '课次加载失败，请稍后重试')
  } finally {
    if (sequence === loadSequence) pageLoading.value = false
  }
}

function handleFocus(time: number | null): void {
  activeTime.value = time
}

function openTimeline(): void {
  timelineOpen.value = true
}

function openTimelineAt(time: number): void {
  activeTime.value = time
  timelineOpen.value = true
}

function openVideoPreview(url: string, title: string, startTime: number, endTime: number | null, text: string): void {
  videoPreviewKey += 1
  videoPreview.value = {
    key: videoPreviewKey,
    url,
    title,
    startTime,
    endTime,
    text,
  }
}

function playEvidenceVideo(evidence: TranscriptEvidence): void {
  const startTime = evidence.start_time
  if (startTime === null) return
  const link = evidence.media_link_id
    ? mediaLinks.value.find((item) => item.id === evidence.media_link_id)
    : undefined
  const url = evidence.video_url || link?.url
  if (!url) {
    openTimelineAt(startTime)
    return
  }
  openVideoPreview(
    url, link?.title ?? '课堂视频', startTime, evidence.end_time, evidence.text,
  )
}

function handleTimelineSeek(time: number): void {
  activeTime.value = time
  const item = timeline.value.find(
    (row) => row.start_time === time && Boolean(row.media_link_id || row.video_url),
  )
  const link = item?.media_link_id
    ? mediaLinks.value.find((candidate) => candidate.id === item.media_link_id)
    : undefined
  const url = item?.video_url || link?.url
  if (!item || !url || item.start_time === null) return
  timelineOpen.value = false
  openVideoPreview(
    url, link?.title ?? '课堂视频', item.start_time, item.end_time, item.transcript ?? '',
  )
}

function openUpload(): void {
  if (session.value) uploadOpen.value = true
}

async function refreshResources(): Promise<void> {
  if (!session.value) return
  try {
    const [loadedMaterials, loadedMediaLinks] = await Promise.all([
      reviewService.listMaterials(sessionId.value),
      reviewService.listMediaLinks(sessionId.value),
    ])
    materials.value = loadedMaterials
    mediaLinks.value = loadedMediaLinks
  } catch {
    // 资源区刷新失败不影响已经完成的复盘操作。
  }
}

async function refreshSessionMeta(): Promise<void> {
  if (!course.value) return
  try {
    const sessions = await reviewService.listSessions(course.value.id)
    const refreshed = sessions.find((item) => item.id === sessionId.value)
    if (refreshed) session.value = refreshed
  } catch {
    // 课次元数据刷新失败不阻断已经成功的上传。
  }
}

async function handleUploaded(): Promise<void> {
  await Promise.all([refreshResources(), refreshSessionMeta(), refreshRecognitionContent()])
  await refreshRecognitionTasks()
}

async function handleMediaCreated(): Promise<void> {
  await refreshResources()
  await refreshRecognitionTasks()
}

function goCourses(): void {
  router.push({ name: 'courses' })
}

watch([sessionId, courseIdQuery], loadPage, { immediate: true })
onBeforeUnmount(stopRecognitionPolling)
</script>

<template>
  <div class="page session-page">
    <div v-if="pageLoading" class="session-loading" aria-live="polite">
      <div class="skeleton skeleton-hero"></div>
      <div class="review-layout">
        <div class="skeleton skeleton-panel"></div>
        <div class="skeleton skeleton-panel tall"></div>
        <div class="skeleton skeleton-panel tall"></div>
      </div>
      <p class="loading-caption">正在自动分析课堂材料并生成知识图谱…</p>
    </div>

    <section v-else-if="pageError" class="state-card" role="alert">
      <span class="state-mark error-mark" aria-hidden="true">!</span>
      <h2>这节课暂时打不开</h2>
      <p>{{ pageError }}</p>
      <div class="state-actions">
        <button type="button" class="button button-primary" @click="loadPage">重新加载</button>
        <button type="button" class="button button-quiet" @click="goCourses">返回课程</button>
      </div>
    </section>

    <template v-else-if="session && course">
      <SessionHeader
        :session="session"
        :course-name="course.name"
        :total-clues="allClues.length"
        :reanalyzing="reanalyzing"
        @reanalyze="handleReanalyze"
        @upload="openUpload"
      />

      <div
        v-if="analysisNotice || analysisError"
        :class="['session-analysis-notice', { error: Boolean(analysisError) }]"
        :role="analysisError ? 'alert' : 'status'"
      >
        <span>{{ analysisError || analysisNotice }}</span>
        <button type="button" class="text-button" @click="analysisNotice = ''; analysisError = ''">关闭</button>
      </div>

      <ReviewPipeline
        :materials="materials"
        :media-links="mediaLinks"
        :timeline="timeline"
        :clues="allClues"
        :knowledge-points="knowledgePoints"
        :graph-node-count="knowledgeGraph?.nodes.length ?? 0"
        :graph-edge-count="knowledgeGraph?.edges.length ?? 0"
        :recognition-active-count="recognitionActiveCount"
        :recognition-failed-count="recognitionFailedCount"
        :recognition-review-count="recognitionReviewCount"
        :recognition-completed-count="recognitionCompletedCount"
        :unstarted-video-count="unstartedVideoCount"
      />

      <SessionResources
        :materials="materials"
        :media-links="mediaLinks"
        :ocr-tasks="ocrTasks"
        :video-tasks="videoTasks"
        :action-error="recognitionActionError"
        @start-ocr="handleStartOcr"
        @delete-material="handleDeleteMaterial"
        @delete-media-link="handleDeleteMediaLink"
        @start-transcription="handleStartTranscription"
        @cancel-transcription="handleCancelTranscription"
        @open-timeline="openTimeline"
        @ocr-updated="handleOcrUpdated"
        @clear-action-error="recognitionActionError = ''"
      />

      <KnowledgeGraphPanel :graph="knowledgeGraph" :error="graphError" />

      <div class="review-layout">
        <ClueList
          :clues="filteredClues"
          :all-clues="allClues"
          :selected-id="selectedClueId"
          :filter-kind="filterKind"
          :pending-material-count="pendingMaterialCount"
          :recognition-active-count="recognitionActiveCount"
          :recognition-failed-count="recognitionFailedCount"
          @select="selectedClueId = $event"
          @filter="filterKind = $event"
        />

        <ClueDetail
          :key="`${selectedClueId ?? 'none'}-${detailKey}`"
          :clue-id="selectedClueId"
          @focus="handleFocus"
          @play-video="playEvidenceVideo"
          @open-timeline="openTimelineAt"
        />
      </div>

      <div class="session-back">
        <RouterLink to="/courses" class="text-button">← 返回课程列表</RouterLink>
      </div>

      <MaterialUploader
        :open="uploadOpen"
        :session-id="session.id"
        @close="uploadOpen = false"
        @uploaded="handleUploaded"
        @media-created="handleMediaCreated"
      />

      <TimelineDialog
        v-if="timelineOpen"
        :items="timeline"
        :active-time="activeTime"
        :pending-material-count="pendingMaterialCount"
        :recognition-active-count="recognitionActiveCount"
        :recognition-failed-count="recognitionFailedCount"
        :unstarted-video-count="unstartedVideoCount"
        @seek="handleTimelineSeek"
        @close="timelineOpen = false"
      />

      <EvidenceVideoDialog :target="videoPreview" @close="videoPreview = null" />
    </template>
  </div>
</template>
