import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import KnowledgeGraphPanel from './KnowledgeGraphPanel.vue'
import type { KnowledgeGraph } from '../types'

const graph: KnowledgeGraph = {
  slide_count: 68,
  source_name: 'C3-Processes.pdf',
  nodes: [
    {
      id: 'root', label: '进程', kind: 'root', description: '程序的一次执行。',
      pages: [7, 11], level: 0, order: 0, knowledge_point_id: null, clue_kind: null,
    },
    {
      id: 'group', label: '进程基础', kind: 'group', description: '进程概念与控制信息。',
      pages: [16, 18], level: 1, order: 0, knowledge_point_id: null, clue_kind: null,
    },
    {
      id: 'state', label: '进程的状态', kind: 'concept', description: '新建、就绪、运行、阻塞、终止。',
      pages: [16, 17], level: 2, order: 0, knowledge_point_id: 'kp-state', clue_kind: 'gap',
    },
    {
      id: 'pcb', label: '进程控制块', kind: 'detail', description: '保存进程现场。',
      pages: [18, 19], level: 2, order: 1, knowledge_point_id: null, clue_kind: null,
    },
  ],
  edges: [
    { source: 'root', target: 'group', relation: '包含' },
    { source: 'group', target: 'state', relation: '描述' },
    { source: 'group', target: 'pcb', relation: '管理' },
  ],
}

describe('KnowledgeGraphPanel', () => {
  it('keeps the graph collapsed by default and shows the root overview', () => {
    const wrapper = mount(KnowledgeGraphPanel, { props: { graph, error: '' } })
    expect(wrapper.findAll('.graph-node')).toHaveLength(4)
    expect(wrapper.findAll('.graph-edge')).toHaveLength(3)
    expect(wrapper.text()).toContain('68 页课件')
    expect(wrapper.text()).toContain('进程的状态')
    expect(wrapper.find('.graph-summary').text()).toContain('展开知识图谱')
    expect(wrapper.find('.graph-disclosure').attributes('open')).toBeUndefined()
    expect(wrapper.find('.graph-detail h3').text()).toBe('进程')
    expect(wrapper.find('.graph-detail').text()).toContain('程序的一次执行')
  })

  it('updates the detail and highlights a suspected omission when it is selected', async () => {
    const wrapper = mount(KnowledgeGraphPanel, { props: { graph, error: '' } })
    const state = wrapper.findAll('.graph-node').find((node) => node.text() === '进程的状态')
    await state!.trigger('click')
    expect(wrapper.find('.graph-detail h3').text()).toBe('进程的状态')
    expect(wrapper.find('.graph-detail').text()).toContain('疑似遗漏')
    expect(wrapper.find('.graph-detail').text()).toContain('第 16 页')
  })

  it('shows a helpful empty state before a PDF is parsed', () => {
    const wrapper = mount(KnowledgeGraphPanel, { props: { graph: null, error: '' } })
    expect(wrapper.find('.graph-empty').text()).toContain('上传 PDF 课件')
  })
})
