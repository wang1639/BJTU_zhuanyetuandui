import type {
  Course,
  CourseCreateInput,
  EvidenceSummary,
  MaterialItem,
  MaterialType,
  MediaLink,
  MediaLinkCreateInput,
  ReviewAction,
  ReviewClue,
  ReviewClueFilters,
  ReviewClueListItem,
  Session,
  SessionCreateInput,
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
    return structuredClone(mockTimelineBySession[sessionId] ?? [])
  },

  async listMaterials(sessionId) {
    await wait(200)
    if (!sessionExists(sessionId)) throw new ApiError('课次不存在', 'SESSION_NOT_FOUND', 404)
    return structuredClone([
      ...(mockMaterialsBySession[sessionId] ?? []),
      ...(mockUploadedMaterials[sessionId] ?? []),
    ])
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
    return material
  },
}

export { mockService }
