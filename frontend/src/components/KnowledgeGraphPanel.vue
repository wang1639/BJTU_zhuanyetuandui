<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { KnowledgeGraph, KnowledgeGraphNode } from '../types'

const props = defineProps<{
  graph: KnowledgeGraph | null
  error: string
}>()

const NODE_WIDTH = 146
const NODE_HEIGHT = 46
const COLUMN_GAP = 68
const ROW_GAP = 12
const PAD_X = 18
const PAD_Y = 16

const selectedNodeId = ref<string | null>(null)

const nodes = computed(() => props.graph?.nodes ?? [])
const edges = computed(() => props.graph?.edges ?? [])
const columns = computed(() => {
  const levels = [...new Set(nodes.value.map((node) => node.level))].sort((a, b) => a - b)
  return levels.map((level) =>
    [...nodes.value].filter((node) => node.level === level).sort((a, b) => a.order - b.order),
  )
})
const maxRows = computed(() => Math.max(1, ...columns.value.map((column) => column.length)))
const layout = computed(() => {
  const positions = new Map<string, { x: number; y: number }>()
  const contentHeight = maxRows.value * NODE_HEIGHT + (maxRows.value - 1) * ROW_GAP
  const height = PAD_Y * 2 + contentHeight
  columns.value.forEach((column, columnIndex) => {
    const columnHeight = column.length * NODE_HEIGHT + Math.max(0, column.length - 1) * ROW_GAP
    const startY = PAD_Y + (contentHeight - columnHeight) / 2
    column.forEach((node, rowIndex) => {
      positions.set(node.id, {
        x: PAD_X + columnIndex * (NODE_WIDTH + COLUMN_GAP),
        y: startY + rowIndex * (NODE_HEIGHT + ROW_GAP),
      })
    })
  })
  const width = PAD_X * 2 + columns.value.length * NODE_WIDTH
    + Math.max(0, columns.value.length - 1) * COLUMN_GAP
  return { positions, width, height }
})

const drawnEdges = computed(() => edges.value.flatMap((edge, index) => {
  const source = layout.value.positions.get(edge.source)
  const target = layout.value.positions.get(edge.target)
  if (!source || !target) return []
  const sx = source.x + NODE_WIDTH
  const sy = source.y + NODE_HEIGHT / 2
  const tx = target.x
  const ty = target.y + NODE_HEIGHT / 2
  const bend = Math.max(32, Math.abs(tx - sx) * 0.42)
  return [{
    ...edge,
    index,
    path: `M ${sx} ${sy} C ${sx + bend} ${sy}, ${tx - bend} ${ty}, ${tx} ${ty}`,
    labelX: (sx + tx) / 2,
    labelY: (sy + ty) / 2 - 5,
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
  const labels = edges.value.flatMap((edge) => {
    if (edge.source === id || edge.target === id) {
      const otherId = edge.source === id ? edge.target : edge.source
      return nodes.value.find((node) => node.id === otherId)?.label ?? []
    }
    return []
  })
  return [...new Set(labels)].slice(0, 5)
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
    nodes.value.find((node) => node.clue_kind === 'gap')?.id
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

    <div v-else class="graph-layout">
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
  </section>
</template>
