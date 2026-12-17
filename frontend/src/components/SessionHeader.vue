<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { Session } from '../types'
import { formatDate } from '../utils/format'

defineProps<{
  session: Session
  courseName: string
  totalClues: number
  processedClues: number
}>()

const emit = defineEmits<{
  upload: []
}>()
</script>

<template>
  <section class="session-hero" aria-labelledby="session-title">
    <div class="session-hero-main">
      <nav class="breadcrumb" aria-label="面包屑导航">
        <RouterLink to="/courses">我的课程</RouterLink>
        <span aria-hidden="true">/</span>
        <span>{{ courseName }}</span>
        <span aria-hidden="true">/</span>
        <span class="current">{{ session.title }}</span>
      </nav>

      <p class="eyebrow">课次复盘</p>
      <h1 id="session-title">{{ session.title }}</h1>

      <div class="session-meta">
        <span class="meta-item">
          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="4" y="5.5" width="16" height="14.5" rx="2" stroke="currentColor" stroke-width="1.6" />
            <path d="M4 9.5h16M8 3.5v4m8-4v4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
          </svg>
          {{ formatDate(session.date) }}
        </span>
        <span :class="['material-pill', session.material_status === 'completed' ? 'ready' : 'pending']">
          <span class="status-dot" aria-hidden="true"></span>
          {{ session.material_status === 'completed' ? '材料已就绪' : '材料待补齐' }}
        </span>
      </div>
    </div>

    <div class="session-hero-side">
      <div class="session-progress" aria-label="线索处理进度">
        <span class="progress-caption">本次复盘进度</span>
        <strong>{{ processedClues }}<small> / {{ totalClues }}</small></strong>
        <span class="progress-sub">条线索已处理</span>
      </div>
      <button type="button" class="button button-secondary upload-trigger" @click="emit('upload')">
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M12 16V6m0 0L8.5 9.5M12 6l3.5 3.5M5 17.5v1A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5v-1" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        导入材料
      </button>
    </div>
  </section>
</template>
