<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { Course, Session } from '../types'
import { formatShortDate } from '../utils/format'

defineProps<{
  courses: Course[]
  sessionsByCourse: Record<string, Session[]>
}>()

const emit = defineEmits<{
  'create-session': [course: Course]
}>()

function sessionsOf(
  course: Course,
  sessionsByCourse: Record<string, Session[]>,
): Session[] {
  return sessionsByCourse[course.id] ?? []
}

function materialsLabel(session: Session): string {
  return session.material_status === 'completed' ? '材料已就绪' : '材料待补齐'
}
</script>

<template>
  <div class="course-grid">
    <article v-for="course in courses" :key="course.id" class="course-card">
      <header class="course-card-head">
        <span class="course-code">{{ course.course_code }}</span>
        <span class="course-count">{{ course.session_count }} 个课次</span>
      </header>
      <h2>{{ course.name }}</h2>
      <p class="course-description">打开课次，回看时间轴、课堂证据与个人复盘记录。</p>

      <div v-if="sessionsOf(course, sessionsByCourse).length === 0" class="course-empty">
        这门课程还没有课次。
      </div>
      <div v-else class="session-list">
        <RouterLink
          v-for="session in sessionsOf(course, sessionsByCourse)"
          :key="session.id"
          class="session-row"
          :to="{
            name: 'session',
            params: { sessionId: session.id },
            query: { course: course.id },
          }"
        >
          <span class="session-date">{{ formatShortDate(session.date) }}</span>
          <span class="session-title">{{ session.title }}</span>
          <span :class="['session-material', session.material_status]">{{ materialsLabel(session) }}</span>
          <span class="session-arrow" aria-hidden="true">→</span>
        </RouterLink>
      </div>

      <div class="course-card-actions">
        <button type="button" class="text-button add-session-button" @click="emit('create-session', course)">
          <span aria-hidden="true">+</span> 新建课次
        </button>
      </div>
    </article>
  </div>
</template>
