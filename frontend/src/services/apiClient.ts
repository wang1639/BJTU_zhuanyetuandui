import type {
  ApiErrorBody,
  Course,
  CourseCreateInput,
  KnowledgePoint,
  KnowledgeGraph,
  MaterialItem,
  MaterialType,
  MaterialUploadResponse,
  MediaLink,
  MediaLinkCreateInput,
  OcrTask,
  ReanalysisResult,
  ReviewAction,
  ReviewClue,
  ReviewClueFilters,
  ReviewClueListItem,
  Session,
  SessionCreateInput,
  TimelineItem,
  VideoTranscriptTask,
} from '../types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
const REQUEST_TIMEOUT = 20_000
const UPLOAD_TIMEOUT = 180_000

/** 统一的接口错误。页面只依赖 code，不依赖临时错误文案。 */
export class ApiError extends Error {
  readonly code: string
  readonly status: number

  constructor(message: string, code: string, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
}

function parseErrorBody(payload: unknown): ApiErrorBody | null {
  if (!payload || typeof payload !== 'object') return null
  const detail = (payload as { detail?: unknown }).detail
  const code = (payload as { code?: unknown }).code
  if (typeof detail === 'string' && detail.trim() && typeof code === 'string' && code.trim()) {
    return { detail, code }
  }
  return null
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT)
  const headers: Record<string, string> = { Accept: 'application/json' }
  const init: RequestInit = {
    method: options.method ?? 'GET',
    headers,
    signal: controller.signal,
  }

  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(options.body)
  }

  try {
    const response = await fetch(`${API_BASE}${path}`, init)
    const text = await response.text()
    let payload: unknown = null
    if (text) {
      try {
        payload = JSON.parse(text)
      } catch {
        payload = null
      }
    }

    if (!response.ok) {
      const body = parseErrorBody(payload)
      const fallback = response.status >= 500 ? '服务暂时不可用，请稍后再试' : '请求未能完成，请检查后重试'
      throw new ApiError(body?.detail ?? fallback, body?.code ?? 'HTTP_ERROR', response.status)
    }

    return payload as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('请求超时，请检查网络后重试', 'NETWORK_TIMEOUT')
    }
    throw new ApiError('网络连接失败，请检查后端服务是否已启动', 'NETWORK_ERROR')
  } finally {
    window.clearTimeout(timeout)
  }
}

function queryString(params: Record<string, string | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  const value = search.toString()
  return value ? `?${value}` : ''
}

function encodeId(value: string): string {
  return encodeURIComponent(value)
}

function parseNetworkUploadError(status: number, payload: unknown): ApiError {
  const body = parseErrorBody(payload)
  const fallback = status >= 500 ? '文件上传失败，请稍后重试' : '文件上传失败，请检查文件后重试'
  return new ApiError(body?.detail ?? fallback, body?.code ?? 'UPLOAD_FAILED', status)
}

/**
 * 上传使用 XHR 而不是 fetch，以便展示真实的上传进度并保留失败后的文件。
 * 路径仍然集中在本 service 层，页面不拼接 URL。
 */
function uploadMaterial(
  sessionId: string,
  type: MaterialType,
  file: File,
  onProgress?: (percent: number) => void,
  caption?: string,
): Promise<MaterialUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/sessions/${encodeId(sessionId)}/materials`)
    xhr.timeout = UPLOAD_TIMEOUT
    xhr.setRequestHeader('Accept', 'application/json')

    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable) return
      onProgress?.(Math.round((event.loaded / event.total) * 100))
    }
    xhr.onload = () => {
      let payload: unknown = null
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        payload = null
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100)
        resolve(payload as MaterialUploadResponse)
        return
      }
      reject(parseNetworkUploadError(xhr.status, payload))
    }
    xhr.onerror = () => {
      reject(new ApiError('网络中断，文件上传失败；可保留文件后重试', 'NETWORK_ERROR'))
    }
    xhr.ontimeout = () => {
      reject(new ApiError('上传超时，请检查网络后重试', 'UPLOAD_TIMEOUT'))
    }
    xhr.onabort = () => {
      reject(new ApiError('上传已取消', 'UPLOAD_ABORTED'))
    }

    const form = new FormData()
    form.append('type', type)
    form.append('file', file)
    if (caption?.trim()) form.append('caption', caption.trim())
    xhr.send(form)
  })
}

/** 与 docs/api.md 一一对应的真实接口封装。 */
export const apiClient = {
  listCourses: () => request<Course[]>('/courses'),

  createCourse: (input: CourseCreateInput) =>
    request<Course>('/courses', {
      method: 'POST',
      body: input,
    }),

  listSessions: (courseId: string) =>
    request<Session[]>(`/courses/${encodeId(courseId)}/sessions`),

  createSession: (courseId: string, input: SessionCreateInput) =>
    request<Session>(`/courses/${encodeId(courseId)}/sessions`, {
      method: 'POST',
      body: input,
    }),

  listTimeline: async (sessionId: string): Promise<TimelineItem[]> => {
    const data = await request<{ timeline_items: TimelineItem[] }>(
      `/sessions/${encodeId(sessionId)}/timeline`,
    )
    return data.timeline_items
  },

  reanalyzeSession: (sessionId: string) =>
    request<ReanalysisResult>(`/sessions/${encodeId(sessionId)}/reanalyze`, {
      method: 'POST',
    }),

  getKnowledgeGraph: (sessionId: string) =>
    request<KnowledgeGraph>(`/sessions/${encodeId(sessionId)}/knowledge-graph`),

  listMaterials: (sessionId: string) =>
    request<MaterialItem[]>(`/sessions/${encodeId(sessionId)}/materials`),

  deleteMaterial: (sessionId: string, materialId: string) =>
    request<void>(`/sessions/${encodeId(sessionId)}/materials/${encodeId(materialId)}`, {
      method: 'DELETE',
    }),

  listMediaLinks: (sessionId: string) =>
    request<MediaLink[]>(`/sessions/${encodeId(sessionId)}/media-links`),

  createMediaLink: (sessionId: string, input: MediaLinkCreateInput) =>
    request<MediaLink>(`/sessions/${encodeId(sessionId)}/media-links`, {
      method: 'POST',
      body: input,
    }),

  deleteMediaLink: (linkId: string) =>
    request<void>(`/media-links/${encodeId(linkId)}`, {
      method: 'DELETE',
    }),

  getOcr: (materialId: string) =>
    request<OcrTask>(`/materials/${encodeId(materialId)}/ocr`),

  startOcr: (materialId: string) =>
    request<OcrTask>(`/materials/${encodeId(materialId)}/ocr`, {
      method: 'POST',
    }),

  correctOcr: (materialId: string, correctedText: string) =>
    request<OcrTask>(`/materials/${encodeId(materialId)}/ocr`, {
      method: 'PATCH',
      body: { corrected_text: correctedText },
    }),

  getTranscript: (linkId: string) =>
    request<VideoTranscriptTask>(`/media-links/${encodeId(linkId)}/transcript`),

  startTranscription: (linkId: string) =>
    request<VideoTranscriptTask>(`/media-links/${encodeId(linkId)}/transcribe`, {
      method: 'POST',
    }),

  cancelTranscription: (linkId: string) =>
    request<VideoTranscriptTask>(`/media-links/${encodeId(linkId)}/transcribe`, {
      method: 'DELETE',
    }),

  listReviewClues: (sessionId: string, filters: ReviewClueFilters = {}) =>
    request<ReviewClueListItem[]>(
      `/sessions/${encodeId(sessionId)}/review-clues${queryString({
        status: filters.status,
        knowledge_point_id: filters.knowledge_point_id,
      })}`,
    ),

  getReviewClue: (clueId: string) =>
    request<ReviewClue>(`/review-clues/${encodeId(clueId)}`),

  updateReviewClue: (clueId: string, action: ReviewAction) =>
    request<ReviewClue>(`/review-clues/${encodeId(clueId)}`, {
      method: 'PATCH',
      body: action,
    }),

  listKnowledgePoints: (params: { course_id?: string; chapter_id?: string } = {}) =>
    request<KnowledgePoint[]>(`/knowledge-points${queryString(params)}`),

  uploadMaterial,
}
