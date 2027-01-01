import type {
  Course,
  CourseCreateInput,
  EvidenceSummary,
  KnowledgeGraph,
  KnowledgeGraphNode,
  MaterialItem,
  MaterialType,
  MediaLink,
  MediaLinkCreateInput,
  OcrTask,
  ReviewAction,
  ReviewClue,
  ReviewClueFilters,
  ReviewClueListItem,
  Session,
  SessionCreateInput,
  TimelineItem,
  VideoTranscriptSegment,
  VideoTranscriptTask,
} from '../types'
import { ApiError } from './apiClient'
import {
  mockClues,
  mockCourses,
  mockKnowledgePoints,
  mockMaterialsBySession,
  mockMediaLinksBySession,
  mockSessionsByCourse,
  mockTimelineBySession,
} from './mockData'
import type { ReviewService } from './reviewService'

const STORAGE_KEY = 'classroom-review-mock-clues-v2'
const COURSES_KEY = 'classroom-review-mock-courses-v1'
const SESSIONS_KEY = 'classroom-review-mock-sessions-v1'
const MEDIA_LINKS_KEY = 'classroom-review-mock-media-links-v1'
const mockUploadedMaterials: Record<string, MaterialItem[]> = {}
interface MockOcrState {
  task: OcrTask
  polls: number
  sessionId: string
  filename: string
  caption: string | null
}
interface MockVideoState {
  task: VideoTranscriptTask
  polls: number
  linkTitle: string
}
const mockOcrStates: Record<string, MockOcrState> = {}
const mockVideoStates: Record<string, MockVideoState> = {}
const CLUE_KNOWLEDGE_POINT_IDS: Record<string, string> = {
  'clue-ds-traversal': 'kp-ds-traversal',
  'clue-ds-recursion': 'kp-ds-recursion',
}

function wait(ms = 240): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

function readState(): ReviewClue[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return structuredClone(mockClues)
    const parsed = JSON.parse(raw) as ReviewClue[]
    return Array.isArray(parsed) ? parsed : structuredClone(mockClues)
  } catch {
    return structuredClone(mockClues)
  }
}

function writeState(clues: ReviewClue[]): void {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(clues))
}

function summaryOf(clue: ReviewClue): EvidenceSummary {
  const summary: EvidenceSummary = {
    transcript: 0,
    slide: 0,
    note: 0,
    question_mark: 0,
  }
  for (const evidence of clue.evidence) summary[evidence.type] += 1
  return summary
}

function toListItem(clue: ReviewClue): ReviewClueListItem {
  return {
    id: clue.id,
    clue: clue.prompt,
    reason: clue.reason,
    status: clue.status,
    evidence_summary: summaryOf(clue),
  }
}

function normalizeText(value: string | null | undefined): string | null {
  if (value === null || value === undefined) return null
  const text = value.trim()
  return text ? text : null
}

function mockId(prefix: string): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

function nowSeconds(): number {
  return Math.floor(Date.now() / 1000)
}

function findUploadedMaterial(materialId: string): { material: MaterialItem; sessionId: string } | null {
  for (const [sessionId, materials] of Object.entries(mockUploadedMaterials)) {
    const material = materials.find((item) => item.material_id === materialId)
    if (material) return { material, sessionId }
  }
  return null
}

function findMediaLink(linkId: string): MediaLink | null {
  for (const links of Object.values(readMediaLinksFromStorage())) {
    const link = links.find((item) => item.id === linkId)
    if (link) return link
  }
  return null
}

function createMockOcrTask(material: MaterialItem): OcrTask {
  return {
    task_id: mockId('ocr'),
    material_id: material.material_id,
    status: 'pending',
    progress: 0,
    retry_count: 0,
    updated_at: nowSeconds(),
    error: null,
    needs_review: false,
    confidence: null,
    image_url: material.file_url,
    recognized_text: null,
    corrected_text: null,
  }
}

function createMockVideoTask(link: MediaLink): VideoTranscriptTask {
  return {
    task_id: mockId('transcript'),
    link_id: link.id,
    video_url: link.url,
    status: 'pending',
    progress: 0,
    retry_count: 0,
    updated_at: nowSeconds(),
    error: null,
    needs_review: false,
    confidence: null,
    segments: [],
  }
}

function advanceMockOcr(entry: MockOcrState): void {
  const task = entry.task
  if (task.status !== 'pending' && task.status !== 'processing') return
  entry.polls += 1
  if (task.status === 'pending') {
    task.status = 'processing'
    task.progress = 34
    task.updated_at = nowSeconds()
    return
  }
  if (entry.polls < 4) {
    task.progress = Math.min(78, task.progress + 25)
    task.updated_at = nowSeconds()
    return
  }
  if (entry.filename.toLowerCase().includes('fail')) {
    task.status = 'failed'
    task.progress = 0
    task.error = {
      code: 'ENGINE_UNAVAILABLE',
      detail: '识别引擎暂不可用，可重试或人工补录笔记文字。',
    }
    task.needs_review = true
  } else {
    task.status = 'completed'
    task.progress = 100
    task.recognized_text = entry.caption?.trim() || '课堂笔记：先序遍历先访问根结点，再遍历左子树和右子树。'
    task.confidence = 0.58
    task.needs_review = true
  }
  task.updated_at = nowSeconds()
}

function mockTranscriptSegments(link: MediaLink): VideoTranscriptSegment[] {
  const title = link.title.trim() || '课堂回放'
  const materialId = `material-video-${link.id}`
  return [
    {
      id: mockId('video-segment'),
      material_id: materialId,
      start_time: 42.5,
      end_time: 69,
      text: `${title}：先序遍历先访问根结点，再遍历左子树和右子树。`,
      confidence: 0.58,
      needs_review: true,
    },
    {
      id: mockId('video-segment'),
      material_id: materialId,
      start_time: 74,
      end_time: 96,
      text: `${title}：中序遍历在左子树和右子树之间访问根结点，后序遍历最后访问根结点。`,
      confidence: 0.91,
      needs_review: false,
    },
  ]
}

function advanceMockVideo(entry: MockVideoState): void {
  const task = entry.task
  if (task.status !== 'pending' && task.status !== 'processing') return
  entry.polls += 1
  if (task.status === 'pending') {
    task.status = 'processing'
    task.progress = 28
    task.updated_at = nowSeconds()
    return
  }
  if (entry.polls < 4) {
    task.progress = Math.min(82, task.progress + 28)
    task.updated_at = nowSeconds()
    return
  }
  if (entry.linkTitle.toLowerCase().includes('fail')) {
    task.status = 'failed'
    task.progress = 0
    task.error = { code: 'TASK_TIMEOUT', detail: '读取视频地址超时，请重试。' }
    task.needs_review = true
  } else {
    task.status = 'completed'
    task.progress = 100
    task.segments = mockTranscriptSegments({ id: task.link_id, session_id: '', kind: 'video', title: entry.linkTitle, url: task.video_url })
    task.confidence = 0.74
    task.needs_review = true
  }
  task.updated_at = nowSeconds()
}

function mockRecognitionTimeline(sessionId: string): TimelineItem[] {
  const items: TimelineItem[] = []
  for (const entry of Object.values(mockOcrStates)) {
    if (entry.sessionId !== sessionId) continue
    const text = entry.task.corrected_text || entry.task.recognized_text
    if (!text) continue
    items.push({
      start_time: null,
      end_time: null,
      transcript: null,
      slide_id: null,
      page: null,
      note_excerpt: text,
      question_mark: null,
      knowledge_point_ids: [],
      material_id: entry.task.material_id,
      image_url: entry.task.image_url,
      confidence: entry.task.confidence,
      needs_review: entry.task.status === 'completed' && !entry.task.corrected_text && entry.task.needs_review,
      corrected: Boolean(entry.task.corrected_text),
    })
  }
  for (const entry of Object.values(mockVideoStates)) {
    if (entry.task.status !== 'completed') continue
    const link = findMediaLink(entry.task.link_id)
    for (const segment of entry.task.segments) {
      items.push({
        start_time: segment.start_time,
        end_time: segment.end_time,
        transcript: segment.text,
        slide_id: null,
        page: null,
        note_excerpt: null,
        question_mark: null,
        knowledge_point_ids: [],
        media_link_id: entry.task.link_id,
        video_url: link?.url ?? entry.task.video_url,
        confidence: segment.confidence,
        needs_review: segment.needs_review,
      })
    }
  }
  return items
}

function readCoursesFromStorage(): Course[] {
  try {
    const raw = window.localStorage.getItem(COURSES_KEY)
    if (!raw) return structuredClone(mockCourses)
    const parsed = JSON.parse(raw) as Course[]
    return Array.isArray(parsed) ? parsed : structuredClone(mockCourses)
  } catch {
    return structuredClone(mockCourses)
  }
}

function readSessionsFromStorage(): Record<string, Session[]> {
  try {
    const raw = window.localStorage.getItem(SESSIONS_KEY)
    if (!raw) return structuredClone(mockSessionsByCourse)
    const parsed = JSON.parse(raw) as Record<string, Session[]>
    return parsed && typeof parsed === 'object' ? parsed : structuredClone(mockSessionsByCourse)
  } catch {
    return structuredClone(mockSessionsByCourse)
  }
}

function sessionExists(sessionId: string): boolean {
  return Object.values(readSessionsFromStorage()).some((sessions) =>
    sessions.some((session) => session.id === sessionId),
  )
}

function readMediaLinksFromStorage(): Record<string, MediaLink[]> {
  try {
    const raw = window.localStorage.getItem(MEDIA_LINKS_KEY)
    if (!raw) return structuredClone(mockMediaLinksBySession)
    const parsed = JSON.parse(raw) as Record<string, MediaLink[]>
    return parsed && typeof parsed === 'object' ? parsed : structuredClone(mockMediaLinksBySession)
  } catch {
    return structuredClone(mockMediaLinksBySession)
  }
}

const mockService: ReviewService = {
  async listCourses() {
    await wait(180)
    return readCoursesFromStorage()
  },

  async createCourse(input: CourseCreateInput) {
    await wait(240)
    const name = input.name.trim()
    if (!name) throw new ApiError('课程名称不能为空', 'VALIDATION_ERROR', 422)
    const courses = readCoursesFromStorage()
    const code = input.course_code?.trim() || `COURSE-${Math.random().toString(36).slice(2, 10).toUpperCase()}`
    if (courses.some((course) => course.course_code === code)) {
      throw new ApiError('课程编码已存在', 'COURSE_CODE_EXISTS', 409)
    }
    const course: Course = {
      id: mockId('course'),
      name,
      course_code: code,
      session_count: 0,
    }
    courses.push(course)
    window.localStorage.setItem(COURSES_KEY, JSON.stringify(courses))
    const sessions = readSessionsFromStorage()
    sessions[course.id] = []
    window.localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions))
    return structuredClone(course)
  },

  async listSessions(courseId) {
    await wait(200)
    const sessions = readSessionsFromStorage()
    if (!(courseId in sessions)) {
      throw new ApiError('课程不存在', 'COURSE_NOT_FOUND', 404)
    }
    return structuredClone(sessions[courseId])
  },

  async createSession(courseId: string, input: SessionCreateInput) {
    await wait(240)
    const title = input.title.trim()
    if (!title) throw new ApiError('课次标题不能为空', 'VALIDATION_ERROR', 422)
    const sessions = readSessionsFromStorage()
    if (!(courseId in sessions)) {
      throw new ApiError('课程不存在', 'COURSE_NOT_FOUND', 404)
    }
    const session: Session = {
      id: mockId('session'),
      title,
      date: input.date,
      material_status: 'pending',
    }
    sessions[courseId].push(session)
    window.localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions))

    const courses = readCoursesFromStorage()
    const course = courses.find((item) => item.id === courseId)
    if (course) course.session_count += 1
    window.localStorage.setItem(COURSES_KEY, JSON.stringify(courses))
    return structuredClone(session)
  },

  async listTimeline(sessionId) {
    await wait(260)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    const items = [
      ...(mockTimelineBySession[sessionId] ?? []),
      ...mockRecognitionTimeline(sessionId),
    ]
    items.sort((left, right) => {
      const leftTime = left.start_time ?? Number.POSITIVE_INFINITY
      const rightTime = right.start_time ?? Number.POSITIVE_INFINITY
      return leftTime - rightTime
    })
    return structuredClone(items)
  },

  async reanalyzeSession(sessionId) {
    await wait(320)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    const materials = [
      ...(mockMaterialsBySession[sessionId] ?? []),
      ...(mockUploadedMaterials[sessionId] ?? []),
    ]
    return {
      reparsed_materials: materials.filter((item) => item.type === 'slide' || item.type === 'note').length,
      slides: materials.filter((item) => item.type === 'slide').length,
      notes: materials.filter((item) => item.type === 'note' && item.status === 'completed').length,
      clues_created: 0,
      clues_removed: 0,
    }
  },

  async getKnowledgeGraph(sessionId): Promise<KnowledgeGraph> {
    await wait(200)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    let courseId = ''
    for (const [id, sessions] of Object.entries(mockSessionsByCourse)) {
      if (sessions.some((session) => session.id === sessionId)) {
        courseId = id
        break
      }
    }
    const points = mockKnowledgePoints.filter((point) => point.course_id === courseId)
    const rootId = 'graph-mock-root'
    const nodes: KnowledgeGraphNode[] = [
      {
        id: rootId, label: '本课知识', kind: 'root',
        description: 'Mock 模式下的课程知识图谱。', pages: [],
        level: 0, order: 0, knowledge_point_id: null, clue_kind: null,
      },
      ...points.map((point, index) => ({
        id: point.id, label: point.name, kind: 'concept' as const,
        description: '课程知识点。', pages: [],
        level: 1, order: index, knowledge_point_id: point.id, clue_kind: null,
      })),
    ]
    return {
      nodes,
      edges: points.map((point) => ({ source: rootId, target: point.id, relation: '包含' })),
      slide_count: 0,
      source_name: null,
    }
  },

  async listMaterials(sessionId) {
    await wait(200)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    return structuredClone([
      ...(mockMaterialsBySession[sessionId] ?? []),
      ...(mockUploadedMaterials[sessionId] ?? []),
    ])
  },

  async deleteMaterial(sessionId, materialId) {
    await wait(180)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    const uploaded = mockUploadedMaterials[sessionId] ?? []
    const index = uploaded.findIndex((item) => item.material_id === materialId)
    if (index < 0) {
      throw new ApiError('示例材料暂不支持在 Mock 模式下删除', 'DELETE_UNSUPPORTED', 400)
    }
    uploaded.splice(index, 1)
    delete mockOcrStates[materialId]
  },

  async listMediaLinks(sessionId) {
    await wait(180)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    return structuredClone(readMediaLinksFromStorage()[sessionId] ?? [])
  },

  async createMediaLink(sessionId: string, input: MediaLinkCreateInput) {
    await wait(220)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    if (!/^https?:\/\//i.test(input.url)) {
      throw new ApiError('请输入以 http:// 或 https:// 开头的链接', 'VALIDATION_ERROR', 422)
    }
    const all = readMediaLinksFromStorage()
    const link: MediaLink = {
      id: mockId('media'),
      session_id: sessionId,
      kind: input.kind,
      title: input.title.trim(),
      url: input.url.trim(),
    }
    all[sessionId] = [...(all[sessionId] ?? []), link]
    window.localStorage.setItem(MEDIA_LINKS_KEY, JSON.stringify(all))
    return structuredClone(link)
  },

  async deleteMediaLink(linkId: string) {
    await wait(180)
    const all = readMediaLinksFromStorage()
    for (const links of Object.values(all)) {
      const index = links.findIndex((link) => link.id === linkId)
      if (index >= 0) {
        links.splice(index, 1)
        window.localStorage.setItem(MEDIA_LINKS_KEY, JSON.stringify(all))
        delete mockVideoStates[linkId]
        return
      }
    }
    throw new ApiError('视频链接不存在', 'MEDIA_LINK_NOT_FOUND', 404)
  },

  async getOcr(materialId: string) {
    await wait(180)
    const entry = mockOcrStates[materialId]
    if (!entry) throw new ApiError('图片尚未创建 OCR 任务', 'OCR_NOT_STARTED', 404)
    advanceMockOcr(entry)
    return structuredClone(entry.task)
  },

  async startOcr(materialId: string) {
    await wait(220)
    let entry = mockOcrStates[materialId]
    if (!entry) {
      const found = findUploadedMaterial(materialId)
      if (!found) throw new ApiError('图片材料不存在', 'MATERIAL_NOT_FOUND', 404)
      entry = {
        task: createMockOcrTask(found.material),
        polls: 0,
        sessionId: found.sessionId,
        filename: found.material.filename,
        caption: found.material.caption,
      }
      mockOcrStates[materialId] = entry
      return structuredClone(entry.task)
    }
    if (entry.task.status === 'failed' || entry.task.status === 'completed') {
      entry.task.status = 'pending'
      entry.task.progress = 0
      entry.task.retry_count += 1
      entry.task.error = null
      entry.task.needs_review = false
      entry.task.updated_at = nowSeconds()
      entry.polls = 0
    }
    return structuredClone(entry.task)
  },

  async correctOcr(materialId: string, correctedText: string) {
    await wait(240)
    const entry = mockOcrStates[materialId]
    if (!entry) throw new ApiError('图片尚未创建 OCR 任务', 'OCR_NOT_STARTED', 404)
    const text = correctedText.trim()
    if (!text) throw new ApiError('校正文字不能为空', 'VALIDATION_ERROR', 422)
    entry.task.corrected_text = text
    entry.task.needs_review = false
    entry.task.updated_at = nowSeconds()
    return structuredClone(entry.task)
  },

  async getTranscript(linkId: string) {
    await wait(180)
    const entry = mockVideoStates[linkId]
    if (!entry) throw new ApiError('视频尚未创建转写任务', 'TRANSCRIPT_NOT_STARTED', 404)
    advanceMockVideo(entry)
    return structuredClone(entry.task)
  },

  async startTranscription(linkId: string) {
    await wait(220)
    let entry = mockVideoStates[linkId]
    if (!entry) {
      const link = findMediaLink(linkId)
      if (!link) throw new ApiError('视频链接不存在', 'MEDIA_LINK_NOT_FOUND', 404)
      entry = {
        task: createMockVideoTask(link),
        polls: 0,
        linkTitle: link.title,
      }
      mockVideoStates[linkId] = entry
      return structuredClone(entry.task)
    }
    if (entry.task.status === 'failed') {
      entry.task.status = 'pending'
      entry.task.progress = 0
      entry.task.retry_count += 1
      entry.task.error = null
      entry.task.needs_review = false
      entry.task.confidence = null
      entry.task.segments = []
      entry.task.updated_at = nowSeconds()
      entry.polls = 0
    }
    return structuredClone(entry.task)
  },

  async cancelTranscription(linkId: string) {
    await wait(200)
    const entry = mockVideoStates[linkId]
    if (!entry) throw new ApiError('视频尚未创建转写任务', 'TRANSCRIPT_NOT_STARTED', 404)
    if (entry.task.status === 'completed') {
      throw new ApiError('视频转写已完成，无法取消。', 'TASK_ALREADY_COMPLETED', 409)
    }
    if (entry.task.status === 'pending' || entry.task.status === 'processing') {
      entry.task.status = 'failed'
      entry.task.error = { code: 'TASK_CANCELLED', detail: '视频转写已取消，可重新发起。' }
      entry.task.needs_review = true
      entry.task.updated_at = nowSeconds()
    }
    return structuredClone(entry.task)
  },

  async listReviewClues(sessionId, filters: ReviewClueFilters = {}) {
    await wait(280)
    if (!sessionExists(sessionId)) {
      throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    }
    const sessionClueIds = sessionId === 'session-ds-tree' ? Object.keys(CLUE_KNOWLEDGE_POINT_IDS) : []
    return readState()
      .filter((clue) => sessionClueIds.includes(clue.id))
      .filter((clue) => !filters.status || clue.status === filters.status)
      .filter(
        (clue) =>
          !filters.knowledge_point_id ||
          CLUE_KNOWLEDGE_POINT_IDS[clue.id] === filters.knowledge_point_id,
      )
      .map(toListItem)
  },

  async getReviewClue(clueId) {
    await wait(220)
    const clue = readState().find((item) => item.id === clueId)
    if (!clue) throw new ApiError('线索不存在或未发布', 'CLUE_NOT_FOUND', 404)
    return structuredClone(clue)
  },

  async updateReviewClue(clueId, action: ReviewAction) {
    await wait(320)
    const all = readState()
    const clue = all.find((item) => item.id === clueId)
    if (!clue) throw new ApiError('线索不存在或未发布', 'CLUE_NOT_FOUND', 404)

    const nextAnswer =
      'student_answer' in action ? normalizeText(action.student_answer) : clue.student_answer
    const nextModified =
      'modified_text' in action ? normalizeText(action.modified_text) : clue.modified_text
    if (action.status === 'modified' && !nextModified) {
      throw new ApiError('modified 状态需要非空 modified_text', 'VALIDATION_ERROR', 422)
    }

    clue.status = action.status
    clue.student_answer = nextAnswer
    clue.modified_text = nextModified
    writeState(all)
    return structuredClone(clue)
  },

  async listKnowledgePoints(params = {}) {
    await wait(160)
    return structuredClone(
      mockKnowledgePoints.filter(
        (point) =>
          (!params.course_id || point.course_id === params.course_id) &&
          (!params.chapter_id || point.chapter_id === params.chapter_id),
      ),
    )
  },

  async uploadMaterial(sessionId, type: MaterialType, file: File, onProgress, caption) {
    if (!sessionExists(sessionId)) {
      throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    }
    if (file.size === 0) throw new ApiError('文件为空', 'INVALID_FILE', 400)
    if (file.size > 50 * 1024 * 1024) {
      throw new ApiError('文件大小超过 50 MiB', 'FILE_TOO_LARGE', 413)
    }

    onProgress?.(8)
    for (const percent of [24, 48, 71, 92]) {
      await wait(160)
      onProgress?.(percent)
    }
    await wait(180)
    onProgress?.(100)
    const isImageNote = type === 'note' && /\.(jpe?g|png|webp)$/i.test(file.name)
    const material = {
      material_id: mockId('material'),
      type,
      filename: file.name,
      status: isImageNote ? 'completed' : 'pending',
    } as const
    const item: MaterialItem = {
      ...material,
      file_url: isImageNote ? URL.createObjectURL(file) : null,
      caption: isImageNote && caption?.trim() ? caption.trim() : null,
    }
    mockUploadedMaterials[sessionId] = [...(mockUploadedMaterials[sessionId] ?? []), item]
    if (isImageNote) {
      mockOcrStates[material.material_id] = {
        task: createMockOcrTask(item),
        polls: 0,
        sessionId,
        filename: file.name,
        caption: item.caption,
      }
    }
    return material
  },
}

export { mockService }
