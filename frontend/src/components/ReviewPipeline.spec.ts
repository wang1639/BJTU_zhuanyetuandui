import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import ReviewPipeline from './ReviewPipeline.vue'

const baseProps = {
  materials: [],
  mediaLinks: [],
  timeline: [],
  clues: [],
  knowledgePoints: [],
  processedCount: 0,
  recognitionActiveCount: 0,
  recognitionFailedCount: 0,
  recognitionReviewCount: 0,
  recognitionCompletedCount: 0,
  unstartedVideoCount: 0,
}

describe('ReviewPipeline', () => {
  it('shows the five stages before any materials are imported', () => {
    const wrapper = mount(ReviewPipeline, { props: baseProps })
    expect(wrapper.findAll('.pipeline-step')).toHaveLength(5)
    expect(wrapper.findAll('.pipeline-step')[0]?.text()).toContain('待导入')
    expect(wrapper.findAll('.pipeline-step')[1]?.text()).toContain('待开始')
    expect(wrapper.text()).toContain('学生复习反馈')
  })

  it('shows OCR / video recognition progress in the parsing stage', () => {
    const wrapper = mount(ReviewPipeline, {
      props: {
        ...baseProps,
        materials: [
          {
            material_id: 'material-note',
            type: 'note',
            filename: 'notes.png',
            status: 'completed',
            file_url: '/files/material-note',
            caption: null,
          },
        ],
        recognitionActiveCount: 1,
      },
    })
    const parse = wrapper.findAll('.pipeline-step')[1]
    expect(parse?.text()).toContain('识别中')
    expect(parse?.text()).toContain('1 项识别任务进行中')
    expect(parse?.classes()).toContain('state-active')
  })

  it('distinguishes failed and low-confidence results', () => {
    const failed = mount(ReviewPipeline, {
      props: { ...baseProps, recognitionFailedCount: 1 },
    })
    expect(failed.findAll('.pipeline-step')[1]?.text()).toContain('识别失败')
    expect(failed.findAll('.pipeline-step')[1]?.text()).toContain('可在课堂资源重试或人工补录')

    const review = mount(ReviewPipeline, {
      props: { ...baseProps, recognitionReviewCount: 1 },
    })
    expect(review.findAll('.pipeline-step')[1]?.text()).toContain('待人工核对')
  })

  it('marks content parsing complete when timeline evidence exists', () => {
    const wrapper = mount(ReviewPipeline, {
      props: {
        ...baseProps,
        timeline: [
          {
            start_time: 0,
            end_time: 20,
            transcript: '先序遍历先访问根结点。',
            slide_id: null,
            page: null,
            note_excerpt: null,
            question_mark: null,
            knowledge_point_ids: ['kp-1'],
          },
        ],
      },
    })
    const parse = wrapper.findAll('.pipeline-step')[1]
    expect(parse?.text()).toContain('已解析')
    expect(parse?.text()).toContain('转写 1 段')
    expect(parse?.classes()).toContain('state-done')
  })

  it('explains when a video has not started transcription', () => {
    const wrapper = mount(ReviewPipeline, {
      props: {
        ...baseProps,
        mediaLinks: [
          {
            id: 'media-1',
            session_id: 'session-1',
            kind: 'video',
            title: '课堂回放',
            url: 'https://example.com/lesson.m3u8',
          },
        ],
        unstartedVideoCount: 1,
      },
    })
    expect(wrapper.findAll('.pipeline-step')[1]?.text()).toContain('1 个视频尚未发起转写')
  })

  it('mentions a failed recognition task alongside pending materials', () => {
    const wrapper = mount(ReviewPipeline, {
      props: {
        ...baseProps,
        materials: [
          {
            material_id: 'material-slide',
            type: 'slide',
            filename: 'lesson.pdf',
            status: 'pending',
            file_url: '/files/material-slide',
            caption: null,
          },
        ],
        recognitionFailedCount: 1,
      },
    })
    const parse = wrapper.findAll('.pipeline-step')[1]?.text()
    expect(parse).toContain('1 份材料等待后端解析')
    expect(parse).toContain('1 项识别失败')
  })
})
