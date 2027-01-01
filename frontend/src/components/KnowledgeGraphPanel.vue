<script setup lang="ts">
import dagre from '@dagrejs/dagre'
import { computed, ref, watch } from 'vue'
import type { KnowledgeGraph, KnowledgeGraphNode } from '../types'

const props = defineProps<{
  graph: KnowledgeGraph | null
  error: string
}>()

const NODE_WIDTH = 146
const NODE_HEIGHT = 44
const RANK_GAP = 52
const NODE_GAP = 14
const EDGE_GAP = 10
const PADDING = 18

const selectedNodeId = ref<string | null>(null)

const nodes = computed(() => props.graph?.nodes ?? [])
const edges = computed(() => props.graph?.edges ?? [])
const nodeById = computed(() => new Map(nodes.value.map((node) => [node.id, node])))
const layout = computed(() => {
  const graph = new dagre.graphlib.Graph()
  graph.setGraph({
    rankdir: 'LR',
    ranksep: RANK_GAP,
    nodesep: NODE_GAP,
    edgesep: EDGE_GAP,
    marginx: PADDING,
    marginy: PADDING,
    ranker: 'tight-tree',
    acyclicer: 'greedy',
  })
  graph.setDefaultEdgeLabel(() => ({}))
  for (const node of nodes.value) {
    graph.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT })
  }
  for (const edge of edges.value) {
    const source = nodeById.value.get(edge.source)
    const target = nodeById.value.get(edge.target)
    if (source && target && target.level > source.level) {
      graph.setEdge(edge.source, edge.target, { weight: 1, minlen: 1 })
    }
  }
  dagre.layout(graph)
  const positions = new Map<string, { x: number; y: number }>()
  for (const node of nodes.value) {
    const point = graph.node(node.id)
    positions.set(node.id, {
      x: point.x - NODE_WIDTH / 2,
      y: point.y - NODE_HEIGHT / 2,
    })
  }
  const routes = edges.value.map((edge) =>
    graph.hasEdge(edge.source, edge.target)
      ? graph.edge(edge.source, edge.target).points ?? []
      : [],
  )
  return {
    positions,
    routes,
    width: Math.max(1, Math.ceil(graph.graph().width ?? 0)),
    height: Math.max(1, Math.ceil(graph.graph().height ?? 0)),
  }
})

function smoothPath(points: Array<{ x: number; y: number }>): string {
  if (points.length < 2) return ''
  if (points.length === 2) return `M ${points[0].x} ${points[0].y} L ${points[1].x} ${points[1].y}`
  let path = `M ${points[0].x} ${points[0].y}`
  for (let index = 0; index < points.length - 1; index += 1) {
    const previous = points[index - 1] ?? points[index]
    const current = points[index]
    const next = points[index + 1]
    const after = points[index + 2] ?? next
    const control1x = current.x + (next.x - previous.x) / 6
    const control1y = current.y + (next.y - previous.y) / 6
    const control2x = next.x - (after.x - current.x) / 6
    const control2y = next.y - (after.y - current.y) / 6
    path += ` C ${control1x} ${control1y}, ${control2x} ${control2y}, ${next.x} ${next.y}`
  }
  return path
}

const drawnEdges = computed(() => edges.value.flatMap((edge, index) => {
  const points = layout.value.routes[index]
  const source = nodeById.value.get(edge.source)
  const target = nodeById.value.get(edge.target)
  const cross = Boolean(source && target && target.level <= source.level)
  let path = ''
  let labelX = 0
  let labelY = 0
  if (points && points.length >= 2) {
    path = smoothPath(points)
    labelX = (points[0].x + points[points.length - 1].x) / 2
    labelY = (points[0].y + points[points.length - 1].y) / 2 - 6
  } else if (cross && source && target) {
    const start = layout.value.positions.get(edge.source)
    const end = layout.value.positions.get(edge.target)
    if (!start || !end) return []
    const sourceY = start.y + NODE_HEIGHT / 2
    const targetY = end.y + NODE_HEIGHT / 2
    if (end.x > start.x + NODE_WIDTH / 2) {
      const startX = start.x + NODE_WIDTH
      const endX = end.x
      const bend = Math.max(38, Math.abs(endX - startX) * 0.42)
      path = `M ${startX} ${sourceY} C ${startX + bend} ${sourceY}, ${endX - bend} ${targetY}, ${endX} ${targetY}`
      labelX = (startX + endX) / 2
      labelY = (sourceY + targetY) / 2 - 6
    } else if (end.x + NODE_WIDTH < start.x) {
      const startX = start.x
      const endX = end.x + NODE_WIDTH
      const bend = Math.max(38, Math.abs(startX - endX) * 0.42)
      path = `M ${startX} ${sourceY} C ${startX - bend} ${sourceY}, ${endX + bend} ${targetY}, ${endX} ${targetY}`
      labelX = (startX + endX) / 2
      labelY = (sourceY + targetY) / 2 - 6
    } else {
      const startX = start.x + NODE_WIDTH
      const endX = end.x + NODE_WIDTH
      const sideX = startX + 34 + (index % 4) * 17
      path = `M ${startX} ${sourceY} C ${sideX} ${sourceY}, ${sideX} ${targetY}, ${endX} ${targetY}`
      labelX = sideX - 7
      labelY = (sourceY + targetY) / 2
    }
  }
  if (!path) return []
  return [{
    ...edge,
    index,
    cross,
    path,
    labelX,
    labelY,
  }]
}))

const selectedNode = computed(
  () => nodes.value.find((node) => node.id === selectedNodeId.value) ?? nodes.value[0] ?? null,
)
const connectedIds = computed(() => {
  const id = selectedNodeId.value
  if (!id) return new Set<string>()
  const connected = new Set<string>()
  for (const edge of edges.value) {
    if (edge.source === id) connected.add(edge.target)
    if (edge.target === id) connected.add(edge.source)
  }
  return connected
})
const connectedLabels = computed(() => {
  const id = selectedNodeId.value
  const labels = new Set<string>()
  for (const edge of edges.value) {
    if (edge.source !== id && edge.target !== id) continue
    const otherId = edge.source === id ? edge.target : edge.source
    const label = nodeById.value.get(otherId)?.label
    if (label) labels.add(label)
  }
  return [...labels].slice(0, 5)
})
const visiblePages = computed(() => selectedNode.value?.pages.slice(0, 10) ?? [])
const nodeKindLabels = {
  root: '主题',
  group: '分支',
  concept: '知识点',
  detail: '相关概念',
} as const

function chooseDefaultNode(): void {
  if (selectedNodeId.value && nodes.value.some((node) => node.id === selectedNodeId.value)) return
  selectedNodeId.value =
    nodes.value.find((node) => node.kind === 'root')?.id
    ?? nodes.value.find((node) => node.clue_kind === 'gap')?.id
    ?? nodes.value[0]?.id
    ?? null
}

function nodeStyle(node: KnowledgeGraphNode): Record<string, string> {
  const position = layout.value.positions.get(node.id)
  if (!position) return {}
  return {
    left: `${position.x}px`,
    top: `${position.y}px`,
    width: `${NODE_WIDTH}px`,
    height: `${NODE_HEIGHT}px`,
  }
}

watch(() => props.graph, chooseDefaultNode, { immediate: true })
</script>

<template>
  <section class="panel knowledge-graph-panel" aria-labelledby="knowledge-graph-heading">
    <header class="graph-heading">
      <div>
        <p class="eyebrow">课件知识图谱</p>
        <h2 id="knowledge-graph-heading">从 PPT 中提取的知识结构</h2>
        <p v-if="graph && graph.nodes.length" class="graph-subtitle">
          <template v-if="graph.source_name">{{ graph.source_name }} · </template>
          {{ graph.slide_count }} 页课件 · {{ graph.nodes.length }} 个节点 · {{ graph.edges.length }} 条关系
        </p>
      </div>
      <div v-if="graph && graph.nodes.length" class="graph-legend" aria-label="知识图谱图例">
        <span><i class="legend-dot gap"></i>疑似遗漏</span>
        <span><i class="legend-dot linked"></i>关联提示</span>
        <span><i class="legend-dot neutral"></i>课件概念</span>
      </div>
    </header>

    <div v-if="error" class="empty-inline warning-inline" role="alert">
      <p>{{ error }}</p>
      <small>课件解析完成后可重新分析，系统会再次生成图谱。</small>
    </div>

    <div v-else-if="!graph || graph.nodes.length === 0" class="empty-inline graph-empty">
      <p>上传 PDF 课件并解析后，系统会根据课件页面自动生成知识图谱。</p>
      <small>图谱会同时标出当前笔记中疑似遗漏的知识点和已有材料关联到的知识点。</small>
    </div>

    <details v-else class="graph-disclosure">
      <summary class="graph-summary">
        <span class="graph-summary-title">
          <span class="when-closed">展开知识图谱</span>
          <span class="when-open">收起知识图谱</span>
        </span>
        <span class="graph-summary-hint">分层布局，点击节点查看课件页码</span>
        <svg class="graph-summary-chevron" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="m6 9 6 6 6-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </summary>

      <div class="graph-layout">
        <div class="graph-canvas-scroll">
          <div
            class="graph-canvas"
            :style="{ width: `${layout.width}px`, height: `${layout.height}px` }"
          >
            <svg
              class="graph-edges"
              :width="layout.width"
              :height="layout.height"
              :viewBox="`0 0 ${layout.width} ${layout.height}`"
              aria-hidden="true"
            >
              <g
                v-for="edge in drawnEdges"
                :key="`${edge.source}-${edge.target}-${edge.index}`"
                :class="[
                  'graph-edge',
                  {
                    active: selectedNodeId === edge.source || selectedNodeId === edge.target,
                    muted: selectedNodeId && selectedNodeId !== edge.source && selectedNodeId !== edge.target,
                    cross: edge.cross,
                  },
                ]"
              >
                <path :d="edge.path" />
                <text :x="edge.labelX" :y="edge.labelY">{{ edge.relation }}</text>
              </g>
            </svg>

            <button
              v-for="node in nodes"
              :key="node.id"
              type="button"
              :class="[
                'graph-node',
                `graph-node-${node.kind}`,
                {
                  selected: selectedNode?.id === node.id,
                  'has-gap': node.clue_kind === 'gap',
                  'has-link': node.clue_kind === 'recognition',
                  neighbor: connectedIds.has(node.id),
                },
              ]"
              :style="nodeStyle(node)"
              :aria-pressed="selectedNode?.id === node.id"
              @click="selectedNodeId = node.id"
              @mouseenter="selectedNodeId = node.id"
              @focus="selectedNodeId = node.id"
            >
              <span class="graph-node-label">{{ node.label }}</span>
            </button>
          </div>
        </div>

        <aside class="graph-detail" aria-live="polite">
          <template v-if="selectedNode">
            <span class="soft-tag">{{ nodeKindLabels[selectedNode.kind] }}</span>
            <h3>{{ selectedNode.label }}</h3>
            <p>{{ selectedNode.description }}</p>

            <div v-if="selectedNode.clue_kind === 'gap'" class="graph-signal gap">
              <strong>疑似遗漏</strong>
              <span>自动分析认为当前笔记可能还没有覆盖这个知识点。</span>
            </div>
            <div v-else-if="selectedNode.clue_kind === 'recognition'" class="graph-signal linked">
              <strong>关联提示</strong>
              <span>这个知识点已在当前上传材料中被识别到。</span>
            </div>

            <div v-if="selectedNode.pages.length" class="graph-pages">
              <span class="graph-detail-label">课件位置</span>
              <div class="page-chips">
                <span v-for="page in visiblePages" :key="page" class="page-chip">第 {{ page }} 页</span>
                <span v-if="selectedNode.pages.length > visiblePages.length" class="page-chip more">
                  等 {{ selectedNode.pages.length }} 页
                </span>
              </div>
            </div>
            <p v-else class="graph-pages-empty">课件文字中暂时没有匹配到明确页码。</p>

            <div v-if="connectedLabels.length" class="graph-neighbors">
              <span class="graph-detail-label">关联概念</span>
              <p>{{ connectedLabels.join('、') }}</p>
            </div>
          </template>
        </aside>
      </div>
    </details>
  </section>
</template>
