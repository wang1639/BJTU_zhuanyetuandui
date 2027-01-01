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
  graphNodeCount: number
  graphEdgeCount: number
  recognitionActiveCount: number
  recognitionFailedCount: number
  recognitionReviewCount: number
  recognitionCompletedCount: number
  unstartedVideoCount: number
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
    props.knowledgePoints.length > 0 &&
    props.clues.length > 0 &&
    props.timeline.some((item) => item.knowledge_point_ids.length > 0),
)

const steps = computed<PipelineStep[]>(() => {
  const materialCount = props.materials.length + props.mediaLinks.length
  const materialParts: string[] = []
  if (props.materials.length > 0) materialParts.push(`材料 ${props.materials.length} 份`)
  if (props.mediaLinks.length > 0) materialParts.push(`视频 ${props.mediaLinks.length} 个`)

  const baseParseDetail = `转写 ${transcriptCount.value} 段 · 课件 ${slideCount.value} 页 · 笔记 ${noteCount.value} 条`
  const recognitionIssueParts: string[] = []
  if (props.recognitionFailedCount > 0) recognitionIssueParts.push(`${props.recognitionFailedCount} 项识别失败`)
  if (props.recognitionReviewCount > 0) recognitionIssueParts.push(`${props.recognitionReviewCount} 项结果需人工核对`)
  const recognitionIssues = recognitionIssueParts.join(' · ')
  let parseState: StepState = 'pending'
  let parseLabel = '待开始'
  let parseDetail = '导入课堂录音、课件和笔记后开始'
  if (props.recognitionActiveCount > 0) {
    parseState = 'active'
    parseLabel = '识别中'
    const parts: string[] = []
    if (contentParsed.value) parts.push(baseParseDetail)
    parts.push(`${props.recognitionActiveCount} 项识别任务进行中`)
    if (pendingMaterials.value > 0) parts.push(`另有 ${pendingMaterials.value} 份材料待解析`)
    if (recognitionIssues) parts.push(recognitionIssues)
    parseDetail = parts.join(' · ')
  } else if (pendingMaterials.value > 0 && contentParsed.value) {
    parseState = 'active'
    parseLabel = '部分待解析'
    parseDetail = `${baseParseDetail} · 待解析 ${pendingMaterials.value} 份${recognitionIssues ? ` · ${recognitionIssues}` : ''}`
  } else if (pendingMaterials.value > 0) {
    parseState = 'active'
    parseLabel = '待解析'
    parseDetail = `${pendingMaterials.value} 份材料等待后端解析${recognitionIssues ? ` · ${recognitionIssues}` : ''}`
  } else if (props.recognitionFailedCount > 0) {
    parseState = 'active'
    parseLabel = contentParsed.value ? '部分识别失败' : '识别失败'
    parseDetail = contentParsed.value
      ? `${baseParseDetail} · ${props.recognitionFailedCount} 项识别失败`
      : `${props.recognitionFailedCount} 项识别失败，可在课堂资源重试或人工补录`
  } else if (props.recognitionReviewCount > 0) {
    parseState = 'active'
    parseLabel = '待人工核对'
    parseDetail = contentParsed.value
      ? `${baseParseDetail} · ${props.recognitionReviewCount} 项结果需人工核对`
      : `${props.recognitionReviewCount} 项识别结果需人工核对`
  } else if (contentParsed.value || props.recognitionCompletedCount > 0) {
    parseState = 'done'
    parseLabel = '已解析'
    parseDetail = contentParsed.value ? baseParseDetail : '识别任务已完成，未发现可展示文本'
  } else if (props.unstartedVideoCount > 0) {
    parseState = 'pending'
    parseLabel = '待开始'
    parseDetail = `${props.unstartedVideoCount} 个视频尚未发起转写`
  }

  const parsingStarted = parseState !== 'pending'
  const alignedLabel = alignmentReady.value
    ? '已对齐'
    : materialCount > 0 && parsingStarted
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
    : parsingStarted
      ? 'active'
      : 'pending'
  const gapCount = props.clues.filter((clue) => clue.id.startsWith('gap-')).length
  const graphState: StepState = props.graphNodeCount > 0 ? 'done' : parsingStarted ? 'active' : 'pending'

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
      title: '遗漏分析',
      state: clueState,
      stateLabel: props.clues.length > 0 ? (gapCount > 0 ? '发现遗漏' : '有提示') : clueState === 'active' ? '分析中' : '待开始',
      detail: props.clues.length > 0
        ? `疑似遗漏 ${gapCount} 条 · 关联提示 ${props.clues.length - gapCount} 条`
        : '暂无自动分析结果',
    },
    {
      key: 'graph',
      title: '知识图谱',
      state: graphState,
      stateLabel: props.graphNodeCount > 0 ? '已生成' : graphState === 'active' ? '待生成' : '待开始',
      detail: props.graphNodeCount > 0
        ? `${props.graphNodeCount} 个概念 · ${props.graphEdgeCount} 条关系`
        : '等待课件解析后生成',
    },
  ]
})
</script>

<template>
  <section class="pipeline-panel" aria-labelledby="pipeline-heading">
    <header class="pipeline-head">
      <div>
        <p class="eyebrow">自动分析流程</p>
        <h2 id="pipeline-heading">上传材料后自动完成分析</h2>
      </div>
      <p class="pipeline-note">系统会自动解析内容、比对笔记遗漏并生成知识图谱，无需先完成回忆或自测。</p>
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
