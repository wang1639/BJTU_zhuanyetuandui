import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import EvidenceViewer from './EvidenceViewer.vue'
import TimelinePanel from './TimelinePanel.vue'
import type { Evidence, TimelineItem } from '../types'

const videoItem: TimelineItem = {
  start_time: 42,
  end_time: 69,
  transcript: '先序遍历先访问根结点。',
  slide_id: null,
  page: null,
  note_excerpt: null,
  question_mark: null,
  knowledge_point_ids: [],
  media_link_id: 'media-1',
  video_url: 'https://example.com/lesson.m3u8',
  confidence: 0.58,
  needs_review: true,
}

const ocrItem: TimelineItem = {
  start_time: null,
  end_time: null,
  transcript: null,
  slide_id: null,
  page: null,
  note_excerpt: '图片笔记：后序遍历最后访问根结点。',
  question_mark: null,
  knowledge_point_ids: [],
  material_id: 'material-note',
  image_url: '/files/material-note',
  confidence: 0.91,
  needs_review: false,
  corrected: true,
}

describe('recognition presentation', () => {
  it('labels video transcripts and OCR notes in the timeline', () => {
    const wrapper = mount(TimelinePanel, {
      props: {
        items: [videoItem, ocrItem],
        activeTime: null,
        pendingMaterialCount: 0,
        recognitionActiveCount: 0,
        recognitionFailedCount: 0,
        unstartedVideoCount: 0,
      },
    })
    expect(wrapper.text()).toContain('视频转写')
    expect(wrapper.text()).toContain('需人工核对')
    expect(wrapper.text()).toContain('图片笔记 OCR')
    expect(wrapper.text()).toContain('已人工校正')
    expect(wrapper.find('.timeline-thumb').attributes('src')).toBe('/files/material-note')
  })

  it('shows OCR image evidence and recognition quality markers', () => {
    const evidence: Evidence[] = [
      {
        type: 'transcript',
        start_time: 42,
        end_time: 69,
        text: '先序遍历先访问根结点。',
        video_url: 'https://example.com/lesson.m3u8',
        media_link_id: 'media-1',
        confidence: 0.58,
        needs_review: true,
      },
      {
        type: 'note',
        text: '图片笔记：后序遍历最后访问根结点。',
        material_id: 'material-note',
        image_url: '/files/material-note',
        confidence: 0.91,
        needs_review: false,
        corrected: true,
      },
    ]
    const wrapper = mount(EvidenceViewer, { props: { evidence } })
    expect(wrapper.text()).toContain('视频转写')
    expect(wrapper.text()).toContain('图片笔记 OCR')
    expect(wrapper.text()).toContain('需人工核对')
    expect(wrapper.text()).toContain('已人工校正')
    expect(wrapper.find('.evidence-image').attributes('src')).toBe('/files/material-note')
    expect(wrapper.find('a[href="https://example.com/lesson.m3u8"]').exists()).toBe(true)
  })

  it('shows text extracted from a parsed PDF slide', () => {
    const slideItem: TimelineItem = {
      start_time: null,
      end_time: null,
      transcript: null,
      slide_id: 'slide-pdf-1',
      page: 2,
      note_excerpt: null,
      question_mark: null,
      knowledge_point_ids: [],
      slide_text: 'Write an operating system from scratch',
    }
    const timeline = mount(TimelinePanel, {
      props: {
        items: [slideItem],
        activeTime: null,
        pendingMaterialCount: 0,
        recognitionActiveCount: 0,
        recognitionFailedCount: 0,
        unstartedVideoCount: 0,
      },
    })
    expect(timeline.text()).toContain('Write an operating system from scratch')

    const evidence = mount(EvidenceViewer, {
      props: {
        evidence: [{
          type: 'slide',
          page: 2,
          file_url: '/files/material-pdf',
          text: 'Write an operating system from scratch',
        }],
      },
    })
    expect(evidence.find('.slide-extracted-text').text()).toContain('Write an operating system from scratch')
  })

  it('opens the exact-timestamp video from transcript evidence', async () => {
    const wrapper = mount(EvidenceViewer, {
      props: {
        evidence: [{
          type: 'transcript',
          start_time: 42,
          end_time: 69,
          text: '先序遍历先访问根结点。',
          video_url: 'https://example.com/lesson.m3u8',
          media_link_id: 'media-1',
        }],
      },
    })
    await wrapper.find('.evidence-seek').trigger('click')
    expect(wrapper.emitted('play-video')?.[0]?.[0]).toMatchObject({
      start_time: 42,
      video_url: 'https://example.com/lesson.m3u8',
    })
  })
})
