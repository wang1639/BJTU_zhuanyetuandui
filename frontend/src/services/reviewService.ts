import type {
  Course,
  CourseCreateInput,
  KnowledgePoint,
  MaterialItem,
  MaterialType,
  MaterialUploadResponse,
  MediaLink,
  MediaLinkCreateInput,
  ReviewAction,
  ReviewClue,
  ReviewClueFilters,
  ReviewClueListItem,
  Session,
  SessionCreateInput,
  TimelineItem,
} from '../types'

/**
 * 页面只面向这一接口编程。
 * 真实 service 与 mock service 实现完全相同的字段和错误语义，
 * 因此切换后端时不需要修改页面业务逻辑。
 */
export interface ReviewService {
  listCourses(): Promise<Course[]>
  createCourse(input: CourseCreateInput): Promise<Course>
  listSessions(courseId: string): Promise<Session[]>
  createSession(courseId: string, input: SessionCreateInput): Promise<Session>
  listTimeline(sessionId: string): Promise<TimelineItem[]>
  listMaterials(sessionId: string): Promise<MaterialItem[]>
  listMediaLinks(sessionId: string): Promise<MediaLink[]>
  createMediaLink(sessionId: string, input: MediaLinkCreateInput): Promise<MediaLink>
  listReviewClues(
    sessionId: string,
    filters?: ReviewClueFilters,
  ): Promise<ReviewClueListItem[]>
  getReviewClue(clueId: string): Promise<ReviewClue>
  updateReviewClue(clueId: string, action: ReviewAction): Promise<ReviewClue>
  listKnowledgePoints(params?: {
    course_id?: string
    chapter_id?: string
  }): Promise<KnowledgePoint[]>
  uploadMaterial(
    sessionId: string,
    type: MaterialType,
    file: File,
    onProgress?: (percent: number) => void,
    caption?: string,
  ): Promise<MaterialUploadResponse>
}
