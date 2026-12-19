import type { ClueStatus, EvidenceType, MaterialType } from './types'

export const CLUE_STATUS_ORDER: ClueStatus[] = [
  'pending',
  'confirmed',
  'ignored',
  'modified',
  'completed',
]

export const CLUE_STATUS_LABELS: Record<ClueStatus, string> = {
  pending: '待复核',
  confirmed: '已确认',
  ignored: '已忽略',
  modified: '已修改',
  completed: '已完成',
}

export const CLUE_STATUS_DESCRIPTIONS: Record<ClueStatus, string> = {
  pending: '还没有处理这条建议',
  confirmed: '已确认自己理解或掌握',
  ignored: '暂时不准备复习这条线索',
  modified: '已补充或修正自己的理解',
  completed: '这次复盘已经完成',
}

export const EVIDENCE_TYPE_LABELS: Record<EvidenceType, string> = {
  transcript: '课堂转写',
  slide: '课件',
  note: '个人笔记',
  question_mark: '疑问标记',
}

export const MATERIAL_TYPE_LABELS: Record<MaterialType, string> = {
  audio: '课堂录音',
  transcript: '转写',
  slide: '课件',
  note: '文本笔记',
}

export const MATERIAL_OPTIONS: Array<{
  type: MaterialType
  label: string
  accept: string
  hint: string
  formats: string
}> = [
  {
    type: 'transcript',
    label: '转写文本',
    accept: '.txt,.srt,.vtt',
    hint: '课堂讲解的转写文本，优先导入',
    formats: 'TXT / SRT / VTT',
  },
  {
    type: 'slide',
    label: '课程课件',
    accept: '.pdf,.ppt,.pptx',
    hint: '用于对照课件页查看重点；旧版 PPT 与 PPTX 不支持内嵌预览',
    formats: 'PDF / PPT / PPTX',
  },
  {
    type: 'note',
    label: '文本 / 图片笔记',
    accept: '.txt,.md,.jpg,.jpeg,.png,.webp',
    hint: '文本笔记、手写笔记照片；图片可填写一段摘要',
    formats: 'TXT / MD / JPG / PNG / WEBP',
  },
  {
    type: 'audio',
    label: '课堂录音',
    accept: '.mp3,.wav,.m4a',
    hint: '录音将用于语音识别，生成带时间戳的课堂转写文本',
    formats: 'MP3 / WAV / M4A',
  },
]

export const MAX_UPLOAD_BYTES = 50 * 1024 * 1024
