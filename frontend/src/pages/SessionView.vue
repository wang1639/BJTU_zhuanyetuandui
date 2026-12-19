<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ClueDetail from '../components/ClueDetail.vue'
import ClueList from '../components/ClueList.vue'
import MaterialUploader from '../components/MaterialUploader.vue'
import MediaLinkDialog from '../components/MediaLinkDialog.vue'
import ReviewPipeline from '../components/ReviewPipeline.vue'
import SessionHeader from '../components/SessionHeader.vue'
import SessionResources from '../components/SessionResources.vue'
import TimelinePanel from '../components/TimelinePanel.vue'
import { reviewService } from '../services'
import type {
  ClueStatus,
  Course,
  KnowledgePoint,
  MaterialItem,
  MediaLink,
  ReviewClue,
  ReviewClueListItem,
  Session,
  TimelineItem,
} from '../types'
import { errorMessage } from '../utils/errors'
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
const knowledgePoints = ref<KnowledgePoint[]>([])
const allClues = ref<ReviewClueListItem[]>([])
const filterStatus = ref<ClueStatus | 'all'>('all')
const selectedClueId = ref<string | null>(null)
const activeTime = ref<number | null>(null)
const pageLoading = ref(true)
const pageError = ref('')
const uploadOpen = ref(false)
const mediaDialogOpen = ref(false)
const detailKey = ref(0)
let loadSequence = 0

const filteredClues = computed(() =>
  filterStatus.value === 'all'
    ? allClues.value
    : allClues.value.filter((clue) => clue.status === filterStatus.value),
)

const processedClues = computed(
  () => allClues.value.filter((clue) => clue.status !== 'pending').length,
)

const pendingMaterialCount = computed(
  () => materials.value.filter((material) => material.status === 'pending').length,
)

function evidenceCount(clue: ReviewClueListItem): number {
  return Object.values(clue.evidence_summary).reduce((sum, count) => sum + count, 0)
}

function pickDefaultClue(): string | null {
  const pending = allClues.value.filter((clue) => clue.status === 'pending')
  const candidates = pending.length > 0 ? pending : allClues.value
  return [...candidates].sort((a, b) => evidenceCount(b) - evidenceCount(a))[0]?.id ?? null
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
  try {
    const { foundCourse, foundSession } = await resolveSession()
    const [loadedTimeline, loadedClues, loadedMaterials, loadedMediaLinks, loadedKnowledgePoints] =
      await Promise.all([
        reviewService.listTimeline(sessionId.value),
        reviewService.listReviewClues(sessionId.value),
        reviewService.listMaterials(sessionId.value),
        reviewService.listMediaLinks(sessionId.value),
        reviewService.listKnowledgePoints({ course_id: foundCourse.id }),
      ])
    if (sequence !== loadSequence) return

    course.value = foundCourse
    session.value = foundSession
    timeline.value = loadedTimeline
    allClues.value = loadedClues
    materials.value = loadedMaterials
    mediaLinks.value = loadedMediaLinks
    knowledgePoints.value = loadedKnowledgePoints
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
  } catch (error) {
    if (sequence !== loadSequence) return
    pageError.value = errorMessage(error, '课次加载失败，请稍后重试')
  } finally {
    if (sequence === loadSequence) pageLoading.value = false
  }
}

function handleClueUpdated(updated: ReviewClue): void {
  allClues.value = allClues.value.map((item) =>
    item.id === updated.id
      ? {
          ...item,
          clue: updated.prompt,
          reason: updated.reason,
          status: updated.status,
        }
      : item,
  )
}

function handleFocus(time: number | null): void {
  activeTime.value = time
}

function seek(time: number): void {
  activeTime.value = time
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

async function refreshTimeline(): Promise<void> {
  try {
    timeline.value = await reviewService.listTimeline(sessionId.value)
  } catch {
    // 时间轴刷新失败时保留当前已显示的内容。
  }
}

async function handleUploaded(): Promise<void> {
  await Promise.all([refreshResources(), refreshSessionMeta(), refreshTimeline()])
}

async function handleMediaCreated(): Promise<void> {
  mediaDialogOpen.value = false
  await refreshResources()
}

function goCourses(): void {
  router.push({ name: 'courses' })
}

watch([sessionId, courseIdQuery], loadPage, { immediate: true })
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
      <p class="loading-caption">正在整理这节课的时间轴与复习线索…</p>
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
        :processed-clues="processedClues"
        @upload="openUpload"
      />

      <ReviewPipeline
        :materials="materials"
        :media-links="mediaLinks"
        :timeline="timeline"
        :clues="allClues"
        :knowledge-points="knowledgePoints"
        :processed-count="processedClues"
      />

      <SessionResources
        :materials="materials"
        :media-links="mediaLinks"
        @open-media-dialog="mediaDialogOpen = true"
      />

      <div class="review-layout">
        <ClueList
          :clues="filteredClues"
          :all-clues="allClues"
          :selected-id="selectedClueId"
          :filter-status="filterStatus"
          :pending-material-count="pendingMaterialCount"
          @select="selectedClueId = $event"
          @filter="filterStatus = $event"
        />

        <ClueDetail
          :key="`${selectedClueId ?? 'none'}-${detailKey}`"
          :clue-id="selectedClueId"
          @updated="handleClueUpdated"
          @focus="handleFocus"
        />

        <TimelinePanel
          :items="timeline"
          :active-time="activeTime"
          :pending-material-count="pendingMaterialCount"
          @seek="seek"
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
      />
      <MediaLinkDialog
        :open="mediaDialogOpen"
        :session-id="session.id"
        @close="mediaDialogOpen = false"
        @created="handleMediaCreated"
      />
    </template>
  </div>
</template>
