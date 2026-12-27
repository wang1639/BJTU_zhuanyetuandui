import { describe, expect, it } from 'vitest'
import {
  confidenceLabel,
  isRecognitionActive,
  isTranscribableVideoUrl,
  recognitionErrorDetail,
  recognitionStatusLabel,
} from './recognition'

describe('recognition helpers', () => {
  it('uses different labels for OCR and video tasks', () => {
    expect(recognitionStatusLabel('pending', 'ocr')).toBe('排队中')
    expect(recognitionStatusLabel('processing', 'ocr')).toBe('识别中')
    expect(recognitionStatusLabel('completed', 'ocr')).toBe('已识别')
    expect(recognitionStatusLabel('processing', 'video')).toBe('转写中')
    expect(recognitionStatusLabel('failed', 'video')).toBe('转写失败')
  })

  it('treats pending and processing tasks as active', () => {
    expect(isRecognitionActive({ status: 'pending' })).toBe(true)
    expect(isRecognitionActive({ status: 'processing' })).toBe(true)
    expect(isRecognitionActive({ status: 'completed' })).toBe(false)
    expect(isRecognitionActive({ status: 'failed' })).toBe(false)
    expect(isRecognitionActive(null)).toBe(false)
  })

  it('formats confidence and keeps unknown confidence empty', () => {
    expect(confidenceLabel(0.58)).toBe('置信度 58%')
    expect(confidenceLabel(0.905)).toBe('置信度 91%')
    expect(confidenceLabel(null)).toBe('')
    expect(confidenceLabel(undefined)).toBe('')
  })

  it('returns the backend error detail when a task fails', () => {
    expect(recognitionErrorDetail({ error: { code: 'ENGINE_UNAVAILABLE', detail: '请安装 tesseract' } })).toBe(
      '请安装 tesseract',
    )
    expect(recognitionErrorDetail({ error: null })).toBe('')
  })

  it('only offers transcription for supported direct video links', () => {
    expect(isTranscribableVideoUrl('https://example.com/lesson.mp4?token=1')).toBe(true)
    expect(isTranscribableVideoUrl('https://example.com/playlist.m3u8#part')).toBe(true)
    expect(isTranscribableVideoUrl('https://example.com/watch?v=abc')).toBe(false)
    expect(isTranscribableVideoUrl('https://example.com/lesson.mov')).toBe(false)
  })
})
