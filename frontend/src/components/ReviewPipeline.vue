<script setup lang="ts">
import { computed } from 'vue'
import { EVIDENCE_TYPE_LABELS } from '../constants'
import type {
  EvidenceType,
  KnowledgePoint,
  MaterialItem,
  MediaLink,
  ReviewClueListItem,
  TimelineItem,
} from '../types'

type StepState = 'done' | 'active' | 'pending'

interface PipelineStep {
  key: string
  title: string
  state: StepState
  stateLabel: string
  detail: string
}

const props = defineProps<{
  materials: MaterialItem[]
  mediaLinks: MediaLink[]
  timeline: TimelineItem[]
  clues: ReviewClueListItem[]
  knowledgePoints: KnowledgePoint[]
  processedCount: number
}>()

const evidenceOrder: EvidenceType[] = ['transcript', 'slide', 'note', 'question_mark']

const transcriptCount = computed(() => props.timeline.filter((item) => item.transcript).length)
const slideCount = computed(() => props.timeline.filter((item) => item.slide_id !== null).length)
const noteCount = computed(
  () => props.timeline.filter((item) => item.note_excerpt || item.question_mark).length,
)
const contentParsed = computed(() => transcriptCount.value + slideCount.value + noteCount.value > 0)
const pendingMaterials = computed(
  () => props.materials.filter((material) => material.status === 'pending').length,
)
const evidenceTypes = computed<EvidenceType[]>(() =>
  evidenceOrder.filter((type) =>
    props.clues.some((clue) => clue.evidence_summary[type] > 0),
  ),
)
const alignmentReady = computed(
  () =>
    evidenceTypes.value.length >= 2 &&
    props.timeline.some((item) => item.knowledge_point_ids.length > 0),
)

const steps = computed<PipelineStep[]>(() => {
  const materialCount = props.materials.length + props.mediaLinks.length
  const materialParts: string[] = []
  if (props.materials.length > 0) materialParts.push(`材料 ${props.materials.length} 份`)
  if (props.mediaLinks.length > 0) materialParts.push(`视频 ${props.mediaLinks.length} 个`)

  let parseState: StepState = 'pending'
  let parseLabel = '待开始'
  let parseDetail = '导入课堂录音、课件和笔记后开始'
  if (contentParsed.value && pendingMaterials.value > 0) {
    parseState = 'active'
    parseLabel = '部分待解析'
    parseDetail = `转写 ${transcriptCount.value} 段 · 课件 ${slideCount.value} 页 · 笔记 ${noteCount.value} 条 · 待解析 ${pendingMaterials.value} 份`
  } else if (contentParsed.value) {
    parseState = 'done'
    parseLabel = '已解析'
    parseDetail = `转写 ${transcriptCount.value} 段 · 课件 ${slideCount.value} 页 · 笔记 ${noteCount.value} 条`
  } else if (pendingMaterials.value > 0) {
    parseState = 'active'
    parseLabel = '待解析'
    parseDetail = `${pendingMaterials.value} 份材料等待后端解析`
  }

  const alignedLabel = alignmentReady.value
    ? '已对齐'
    : materialCount > 0 && (contentParsed.value || pendingMaterials.value > 0)
      ? '待对齐'
      : '待开始'
  const alignedState: StepState = alignmentReady.value
    ? 'done'
    : alignedLabel === '待对齐'
      ? 'active'
      : 'pending'
  const typeText = evidenceTypes.value
    .map((type) => EVIDENCE_TYPE_LABELS[type].replace('课堂', '').replace('个人', ''))
    .join('、')
  const alignedDetail = alignmentReady.value
    ? `${props.knowledgePoints.length} 个知识点 · 已关联 ${typeText}`
    : props.knowledgePoints.length > 0
      ? `${props.knowledgePoints.length} 个知识点 · 等待证据关联`
      : '等待知识点与课堂证据'

  const clueState: StepState = props.clues.length > 0
    ? 'done'
    : contentParsed.value || pendingMaterials.value > 0
      ? 'active'
      : 'pending'

  const feedbackState: StepState = props.clues.length === 0
    ? 'pending'
    : props.processedCount >= props.clues.length
      ? 'done'
      : 'active'

  return [
    {
      key: 'materials',
      title: '材料导入',
      state: materialCount > 0 ? 'done' : 'pending',
      stateLabel: materialCount > 0 ? '已导入' : '待导入',
      detail: materialCount > 0 ? materialParts.join(' · ') : '还没有课堂材料',
    },
    {
      key: 'parse',
      title: '内容解析',
      state: parseState,
      stateLabel: parseLabel,
      detail: parseDetail,
    },
    {
      key: 'align',
      title: '跨材料对齐',
      state: alignedState,
      stateLabel: alignedLabel,
      detail: alignedDetail,
    },
    {
      key: 'clues',
      title: '复习线索生成',
      state: clueState,
      stateLabel: props.clues.length > 0 ? '已生成' : clueState === 'active' ? '待生成' : '待开始',
      detail: props.clues.length > 0 ? `已生成 ${props.clues.length} 条建议复核` : '暂无线索',
    },
    {
      key: 'feedback',
      title: '学生复习反馈',
      state: feedbackState,
      stateLabel:
        props.clues.length === 0
          ? '待开始'
          : feedbackState === 'done'
            ? '已完成'
            : '进行中',
      detail: `${props.processedCount} / ${props.clues.length} 条已处理`,
    },
  ]
})
</script>

<template>
  <section class="pipeline-panel" aria-labelledby="pipeline-heading">
    <header class="pipeline-head">
      <div>
        <p class="eyebrow">复盘流程</p>
        <h2 id="pipeline-heading">从课堂材料到复习反馈</h2>
      </div>
      <p class="pipeline-note">以知识点与时间轴为锚点，关联课堂讲解、课件页和笔记；线索只是建议，不自动判定是否掌握。</p>
    </header>

    <ol class="pipeline-steps">
      <li
        v-for="(step, index) in steps"
        :key="step.key"
        :class="['pipeline-step', `state-${step.state}`]"
      >
        <div class="pipeline-step-top">
          <span class="pipeline-num" aria-hidden="true">{{ step.state === 'done' ? '✓' : index + 1 }}</span>
          <span class="pipeline-state">{{ step.stateLabel }}</span>
        </div>
        <strong>{{ step.title }}</strong>
        <small>{{ step.detail }}</small>
      </li>
    </ol>
  </section>
</template>
