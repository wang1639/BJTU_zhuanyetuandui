import type { RecognitionTaskBase, TaskStatus } from '../types'

export type RecognitionKind = 'ocr' | 'video'

const STATUS_LABELS: Record<RecognitionKind, Record<TaskStatus, string>> = {
  ocr: {
    pending: '排队中',
    processing: '识别中',
    completed: '已识别',
    failed: '识别失败',
  },
  video: {
    pending: '排队中',
    processing: '转写中',
    completed: '已转写',
    failed: '转写失败',
  },
}

export function recognitionStatusLabel(status: TaskStatus, kind: RecognitionKind): string {
  return STATUS_LABELS[kind][status]
}

export function isRecognitionActive(task: Pick<RecognitionTaskBase, 'status'> | null): boolean {
  return Boolean(task && (task.status === 'pending' || task.status === 'processing'))
}

export function recognitionErrorDetail(task: Pick<RecognitionTaskBase, 'error'> | null): string {
  return task?.error?.detail ?? ''
}

export function confidenceLabel(confidence: number | null | undefined): string {
  if (confidence === null || confidence === undefined) return ''
  return `置信度 ${Math.round(confidence * 100)}%`
}

export function isTranscribableVideoUrl(url: string): boolean {
  return /\.(mp4|webm|m3u8)(?:[?#]|$)/i.test(url)
}
