import type {
  Course,
  CourseCreateInput,
  KnowledgePoint,
  KnowledgeGraph,
  MaterialItem,
  MaterialType,
  MaterialUploadResponse,
  ReanalysisResult,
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
  VideoTranscriptTask,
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
  reanalyzeSession(sessionId: string): Promise<ReanalysisResult>
  getKnowledgeGraph(sessionId: string): Promise<KnowledgeGraph>
  listMaterials(sessionId: string): Promise<MaterialItem[]>
  deleteMaterial(sessionId: string, materialId: string): Promise<void>
  listMediaLinks(sessionId: string): Promise<MediaLink[]>
  createMediaLink(sessionId: string, input: MediaLinkCreateInput): Promise<MediaLink>
  deleteMediaLink(linkId: string): Promise<void>
  getOcr(materialId: string): Promise<OcrTask>
  startOcr(materialId: string): Promise<OcrTask>
  correctOcr(materialId: string, correctedText: string): Promise<OcrTask>
  getTranscript(linkId: string): Promise<VideoTranscriptTask>
  startTranscription(linkId: string): Promise<VideoTranscriptTask>
  cancelTranscription(linkId: string): Promise<VideoTranscriptTask>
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
