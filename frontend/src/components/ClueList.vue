<script setup lang="ts">
import { computed } from 'vue'
import { EVIDENCE_TYPE_LABELS } from '../constants'
import type { EvidenceType, ReviewClueListItem } from '../types'

type AnalysisFilter = 'all' | 'gap' | 'link'

const props = defineProps<{
  clues: ReviewClueListItem[]
  allClues: ReviewClueListItem[]
  selectedId: string | null
  filterKind: AnalysisFilter
  pendingMaterialCount: number
  recognitionActiveCount: number
  recognitionFailedCount: number
}>()

const emit = defineEmits<{
  select: [id: string]
  filter: [kind: AnalysisFilter]
}>()

const filterOptions = computed(() => {
  const gapCount = props.allClues.filter((clue) => clue.id.startsWith('gap-')).length
  return [
    { value: 'all' as const, label: '全部', count: props.allClues.length },
    { value: 'gap' as const, label: '疑似遗漏', count: gapCount },
    { value: 'link' as const, label: '关联提示', count: props.allClues.length - gapCount },
  ]
})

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

function isGap(clue: ReviewClueListItem): boolean {
  return clue.id.startsWith('gap-')
}

function subjectOf(clue: ReviewClueListItem): string {
  return clue.clue.match(/「(.+?)」/)?.[1] ?? clue.clue
}

function clearFilter(): void {
  emit('filter', 'all')
}
</script>

<template>
  <section class="panel clue-panel" aria-labelledby="clue-list-heading">
    <header class="panel-heading">
      <div>
        <p class="eyebrow">自动分析结果</p>
        <h2 id="clue-list-heading">遗漏与关联提示</h2>
      </div>
      <span class="panel-meta">{{ clues.length }} 条</span>
    </header>

    <div class="filter-chips" role="group" aria-label="按分析类型筛选">
      <button
        v-for="option in filterOptions"
        :key="option.value"
        type="button"
        :class="['filter-chip', { active: filterKind === option.value }]"
        :aria-pressed="filterKind === option.value"
        @click="emit('filter', option.value)"
      >
        {{ option.label }}<span>{{ option.count }}</span>
      </button>
    </div>

    <div v-if="allClues.length === 0" class="empty-inline">
      <p v-if="pendingMaterialCount > 0 || recognitionActiveCount > 0">材料尚待解析，系统会自动生成分析结果。</p>
      <p v-else-if="recognitionFailedCount > 0">识别尚未完成，暂未生成分析结果。</p>
      <p v-else>上传材料和课件后，系统会自动检查遗漏与关联知识点。</p>
      <small v-if="recognitionFailedCount > 0 && pendingMaterialCount === 0 && recognitionActiveCount === 0">
        可在课堂资源区重试识别或人工补录文字。
      </small>
      <small v-else-if="pendingMaterialCount > 0 || recognitionActiveCount > 0">
        <template v-if="pendingMaterialCount > 0">
          {{ pendingMaterialCount }} 份材料完成内容解析后，系统会自动分析遗漏结果。
        </template>
        <template v-else>识别任务完成后，系统会自动继续检查遗漏与关联。</template>
      </small>
      <small v-else>系统会以当前上传材料为依据，不会凭空生成分析结果。</small>
    </div>

    <div v-else-if="clues.length === 0" class="empty-inline">
      <p>这个筛选条件下没有分析结果。</p>
      <button type="button" class="text-button" @click="clearFilter">查看全部</button>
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
            <span :class="['analysis-badge', isGap(clue) ? 'gap' : 'link']">
              {{ isGap(clue) ? '疑似遗漏' : '关联提示' }}
            </span>
            <span class="clue-card-arrow" aria-hidden="true">→</span>
          </span>
          <strong class="clue-card-title">{{ subjectOf(clue) }}</strong>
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
