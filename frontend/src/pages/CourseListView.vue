<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import CourseList from '../components/CourseList.vue'
import CreateCourseDialog from '../components/CreateCourseDialog.vue'
import CreateSessionDialog from '../components/CreateSessionDialog.vue'
import { reviewService } from '../services'
import type { Course, RecentReview, Session } from '../types'
import { errorMessage } from '../utils/errors'
import { formatDateTime } from '../utils/format'
import { readRecentReview } from '../utils/recentReview'

const router = useRouter()
const courses = ref<Course[]>([])
const sessionsByCourse = ref<Record<string, Session[]>>({})
const loading = ref(true)
const error = ref('')
const recent = ref<RecentReview | null>(readRecentReview())
const courseDialogOpen = ref(false)
const sessionDialogOpen = ref(false)
const sessionCourse = ref<Course | null>(null)

const totalSessions = computed(() =>
  Object.values(sessionsByCourse.value).reduce((sum, sessions) => sum + sessions.length, 0),
)

const validRecent = computed(() => {
  if (!recent.value) return null
  const course = courses.value.find((item) => item.id === recent.value?.courseId)
  const session = sessionsByCourse.value[recent.value.courseId]?.find(
    (item) => item.id === recent.value?.sessionId,
  )
  if (!course || !session) return null
  return { ...recent.value, courseName: course.name, sessionTitle: session.title }
})

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const loadedCourses = await reviewService.listCourses()
    const sessionEntries = await Promise.all(
      loadedCourses.map(async (course) => {
        const sessions = await reviewService.listSessions(course.id)
        return [course.id, sessions] as const
      }),
    )
    courses.value = loadedCourses
    sessionsByCourse.value = Object.fromEntries(sessionEntries)
    recent.value = readRecentReview()
  } catch (caught) {
    error.value = errorMessage(caught, '课程加载失败，请检查后端服务后重试')
  } finally {
    loading.value = false
  }
}

function openCreateSession(course: Course): void {
  sessionCourse.value = course
  sessionDialogOpen.value = true
}

async function handleCourseCreated(created: Course): Promise<void> {
  courseDialogOpen.value = false
  await load()
  sessionCourse.value = courses.value.find((course) => course.id === created.id) ?? created
  sessionDialogOpen.value = true
}

async function handleSessionCreated(created: Session): Promise<void> {
  sessionDialogOpen.value = false
  const course = sessionCourse.value
  if (!course) return
  await router.push({
    name: 'session',
    params: { sessionId: created.id },
    query: { course: course.id },
  })
}

onMounted(load)
</script>

<template>
  <div class="page course-page">
    <section class="page-heading">
      <div>
        <p class="eyebrow">课程工作台</p>
        <h1>我的课程</h1>
        <p class="page-subtitle">导入课堂材料，沿着内容解析、证据对齐与线索反馈，完成一节课的复盘。</p>
      </div>
      <div v-if="!loading && !error" class="page-heading-actions">
        <div v-if="courses.length > 0" class="summary-pair">
          <span><strong>{{ courses.length }}</strong> 门课程</span>
          <span><strong>{{ totalSessions }}</strong> 个课次</span>
        </div>
        <button type="button" class="button button-primary" @click="courseDialogOpen = true">
          <span aria-hidden="true">+</span> 新建课程
        </button>
      </div>
    </section>

    <RouterLink
      v-if="validRecent"
      class="resume-banner"
      :to="{
        name: 'session',
        params: { sessionId: validRecent.sessionId },
        query: { course: validRecent.courseId },
      }"
    >
      <div>
        <p class="eyebrow">继续上次复盘</p>
        <h2>{{ validRecent.sessionTitle }}</h2>
        <p>{{ validRecent.courseName }} · 最近打开于 {{ formatDateTime(validRecent.visitedAt) }}</p>
      </div>
      <span class="resume-action">回到这节课 <span aria-hidden="true">→</span></span>
    </RouterLink>

    <div v-if="loading" class="course-grid" aria-live="polite" aria-label="正在加载课程">
      <article v-for="index in 2" :key="index" class="course-card skeleton-card">
        <span class="skeleton skeleton-line short"></span>
        <span class="skeleton skeleton-title"></span>
        <span class="skeleton skeleton-line"></span>
        <span class="skeleton skeleton-row"></span>
        <span class="skeleton skeleton-row"></span>
      </article>
    </div>

    <section v-else-if="error" class="state-card" role="alert">
      <span class="state-mark error-mark" aria-hidden="true">!</span>
      <h2>课程没有加载出来</h2>
      <p>{{ error }}</p>
      <button type="button" class="button button-primary" @click="load">重新加载</button>
    </section>

    <section v-else-if="courses.length === 0" class="state-card">
      <span class="state-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M5 6.5A2.5 2.5 0 0 1 7.5 4H19v15.5H7.5A2.5 2.5 0 0 0 5 20V6.5Z" stroke="currentColor" stroke-width="1.5" />
          <path d="M5 19.5A2.5 2.5 0 0 0 7.5 22H19v-2.5" stroke="currentColor" stroke-width="1.5" />
        </svg>
      </span>
      <h2>还没有可复盘的课程</h2>
      <p>创建一门课程并添加课次，或完成样例数据导入后开始复盘。</p>
      <div class="state-actions">
        <button type="button" class="button button-primary" @click="courseDialogOpen = true">
          新建课程
        </button>
        <button type="button" class="button button-quiet" @click="load">刷新课程</button>
      </div>
    </section>

    <CourseList
      v-else
      :courses="courses"
      :sessions-by-course="sessionsByCourse"
      @create-session="openCreateSession"
    />

    <CreateCourseDialog
      :open="courseDialogOpen"
      @close="courseDialogOpen = false"
      @created="handleCourseCreated"
    />
    <CreateSessionDialog
      :open="sessionDialogOpen"
      :course="sessionCourse"
      @close="sessionDialogOpen = false"
      @created="handleSessionCreated"
    />
  </div>
</template>
