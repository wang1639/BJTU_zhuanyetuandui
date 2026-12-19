<script setup lang="ts">
import { computed } from 'vue'
import { formatClock, formatTimeRange } from '../utils/format'
import type { TimelineItem } from '../types'

const props = defineProps<{
  items: TimelineItem[]
  activeTime: number | null
  pendingMaterialCount: number
}>()

const emit = defineEmits<{
  seek: [time: number]
}>()

const timedItems = computed(() => props.items.filter((item) => item.start_time !== null))

function isActive(item: TimelineItem): boolean {
  if (props.activeTime === null || item.start_time === null) return false
  const end = item.end_time ?? item.start_time
  return item.start_time <= props.activeTime && props.activeTime <= end
}

function hasContent(item: TimelineItem): boolean {
  return Boolean(item.transcript || item.note_excerpt || item.question_mark || item.slide_id)
}

function seek(item: TimelineItem): void {
  if (item.start_time !== null) emit('seek', item.start_time)
}
</script>

<template>
  <section class="panel timeline-panel" aria-labelledby="timeline-heading">
    <header class="panel-heading">
      <div>
        <p class="eyebrow">课堂轨迹</p>
        <h2 id="timeline-heading">时间轴</h2>
      </div>
      <span class="panel-meta">{{ items.length }} 条记录</span>
    </header>

    <div v-if="activeTime !== null" class="focus-strip">
      <span class="focus-dot" aria-hidden="true"></span>
      <div>
        <strong>当前定位 {{ formatClock(activeTime) }}</strong>
        <small>视频回放可在上方「课堂资源」中单独打开；时间码用于定位转写与笔记。</small>
      </div>
    </div>
    <p v-else class="timeline-hint">点击线索或时间码，可以定位到课堂里的对应位置。</p>

    <div v-if="items.length === 0" class="empty-inline">
      <p v-if="pendingMaterialCount > 0">已有 {{ pendingMaterialCount }} 份材料等待解析。</p>
      <p v-else>本节还没有可展示的时间轴记录。</p>
      <small v-if="pendingMaterialCount > 0">后端完成转写、课件解析后，时间轴记录会出现在这里。</small>
      <small v-else>导入转写、课件或笔记后，它们会出现在这里。</small>
    </div>

    <ol v-else class="timeline-list">
      <li v-for="(item, index) in items" :key="`${item.start_time}-${item.slide_id}-${index}`">
        <div :class="['timeline-row', { active: isActive(item) }]">
          <button
            v-if="item.start_time !== null"
            type="button"
            class="timeline-time"
            :aria-label="`定位到 ${formatClock(item.start_time)}`"
            @click="seek(item)"
          >
            {{ formatClock(item.start_time) }}
          </button>
          <span v-else class="timeline-time static">--:--</span>

          <button
            type="button"
            class="timeline-body"
            :disabled="item.start_time === null"
            :aria-current="isActive(item) ? 'time' : undefined"
            @click="seek(item)"
          >
            <span v-if="item.transcript" class="timeline-kind kind-transcript">课堂转写</span>
            <span v-else-if="item.slide_id" class="timeline-kind kind-slide">课件第 {{ item.page }} 页</span>
            <span v-else-if="item.note_excerpt" class="timeline-kind kind-note">个人笔记</span>
            <span v-else-if="item.question_mark" class="timeline-kind kind-question">疑问标记</span>

            <span v-if="item.transcript" class="timeline-text">{{ item.transcript }}</span>
            <span v-if="item.note_excerpt" class="timeline-text">{{ item.note_excerpt }}</span>
            <span v-if="item.question_mark" class="timeline-text">{{ item.question_mark }}</span>

            <small v-if="item.start_time !== null" class="timeline-range">
              {{ formatTimeRange(item.start_time, item.end_time) }}
            </small>
            <small v-else class="timeline-range">未标注时间码</small>
            <span v-if="!hasContent(item)" class="timeline-text muted">这条记录没有文字摘要。</span>
          </button>
        </div>
      </li>
    </ol>

    <p v-if="timedItems.length === 0 && items.length > 0" class="timeline-footnote">
      这些记录暂时没有时间码，仍可通过课件页与笔记查看。
    </p>
  </section>
</template>
