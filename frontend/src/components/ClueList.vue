<script setup lang="ts">
import { computed } from 'vue'
import {
  CLUE_STATUS_LABELS,
  CLUE_STATUS_ORDER,
  EVIDENCE_TYPE_LABELS,
} from '../constants'
import type { ClueStatus, EvidenceType, ReviewClueListItem } from '../types'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{
  clues: ReviewClueListItem[]
  allClues: ReviewClueListItem[]
  selectedId: string | null
  filterStatus: ClueStatus | 'all'
  pendingMaterialCount: number
  recognitionActiveCount: number
  recognitionFailedCount: number
}>()

const emit = defineEmits<{
  select: [id: string]
  filter: [status: ClueStatus | 'all']
}>()

const filterOptions = computed(() => [
  { value: 'all' as const, label: '全部', count: props.allClues.length },
  ...CLUE_STATUS_ORDER.map((status) => ({
    value: status,
    label: CLUE_STATUS_LABELS[status],
    count: props.allClues.filter((clue) => clue.status === status).length,
  })),
])

const evidenceTypes: EvidenceType[] = ['transcript', 'slide', 'note', 'question_mark']

function evidenceItems(clue: ReviewClueListItem): Array<{ type: EvidenceType; label: string; count: number }> {
  return evidenceTypes
    .map((type) => ({
      type,
      label: EVIDENCE_TYPE_LABELS[type].replace('课堂', '').replace('个人', ''),
      count: clue.evidence_summary[type],
    }))
    .filter((item) => item.count > 0)
}

function clearFilter(): void {
  emit('filter', 'all')
}
</script>

<template>
  <section class="panel clue-panel" aria-labelledby="clue-list-heading">
    <header class="panel-heading">
      <div>
        <p class="eyebrow">建议复核</p>
        <h2 id="clue-list-heading">复习线索</h2>
      </div>
      <span class="panel-meta">{{ clues.length }} 条</span>
    </header>

    <div class="filter-chips" role="group" aria-label="按状态筛选线索">
      <button
        v-for="option in filterOptions"
        :key="option.value"
        type="button"
        :class="['filter-chip', { active: filterStatus === option.value }]"
        :aria-pressed="filterStatus === option.value"
        @click="emit('filter', option.value)"
      >
        {{ option.label }}<span>{{ option.count }}</span>
      </button>
    </div>

    <div v-if="allClues.length === 0" class="empty-inline">
      <p v-if="pendingMaterialCount > 0 || recognitionActiveCount > 0">材料尚待解析，暂未生成复习线索。</p>
      <p v-else-if="recognitionFailedCount > 0">识别尚未完成，暂未生成复习线索。</p>
      <p v-else>本节暂无可复核线索。</p>
      <small v-if="recognitionFailedCount > 0 && pendingMaterialCount === 0 && recognitionActiveCount === 0">
        可在课堂资源区重试识别或人工补录文字。
      </small>
      <small v-else-if="pendingMaterialCount > 0 || recognitionActiveCount > 0">
        <template v-if="pendingMaterialCount > 0">
          {{ pendingMaterialCount }} 份材料完成内容解析后，系统才会基于可用证据生成建议复核线索。
        </template>
        <template v-else>识别任务完成后，系统才会基于识别结果继续生成建议复核线索。</template>
      </small>
      <small v-else>系统不会在没有可用证据时贸然给出复习建议。</small>
    </div>

    <div v-else-if="clues.length === 0" class="empty-inline">
      <p>这个筛选条件下没有线索。</p>
      <button type="button" class="text-button" @click="clearFilter">查看全部线索</button>
    </div>

    <ul v-else class="clue-stack">
      <li v-for="clue in clues" :key="clue.id">
        <button
          type="button"
          :class="['clue-card', { selected: clue.id === selectedId }]"
          :aria-pressed="clue.id === selectedId"
          @click="emit('select', clue.id)"
        >
          <span class="clue-card-top">
            <StatusBadge :status="clue.status" />
            <span class="clue-card-arrow" aria-hidden="true">→</span>
          </span>
          <strong class="clue-card-title">{{ clue.clue }}</strong>
          <span class="clue-card-reason">{{ clue.reason }}</span>
          <span class="clue-card-footer">
            <span
              v-for="item in evidenceItems(clue)"
              :key="item.type"
              :class="['evidence-chip', `evidence-chip-${item.type}`]"
            >
              {{ item.label }} {{ item.count }}
            </span>
          </span>
        </button>
      </li>
    </ul>
  </section>
</template>
