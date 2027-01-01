/**
 * 与 docs/api.md 保持一致的共享类型。
 * 时间统一为秒；状态和证据类型均使用后端约定的英文枚举值。
 */

export type ClueStatus =
  | 'pending'
  | 'confirmed'
  | 'ignored'
  | 'modified'
  | 'completed'

export type EvidenceType = 'transcript' | 'slide' | 'note' | 'question_mark'

export type MaterialType = 'audio' | 'transcript' | 'slide' | 'note'

export type MaterialStatus = 'pending' | 'completed'

export type TaskStatus = 'pending' | 'processing' | 'completed' | 'failed'

export interface Course {
  id: string
  name: string
  course_code: string
  session_count: number
}

export interface CourseCreateInput {
  name: string
  /** 留空时由后端生成 COURSE- 开头的编码。 */
  course_code?: string | null
}

export interface SessionCreateInput {
  title: string
  date: string
}

export interface Session {
  id: string
  title: string
  date: string
  material_status: MaterialStatus
}

export interface TranscriptEvidence {
  type: 'transcript'
  start_time: number | null
  end_time: number | null
  text: string
  media_link_id?: string | null
  video_url?: string | null
  confidence?: number | null
  needs_review?: boolean
}

export interface SlideEvidence {
  type: 'slide'
  page: number
  file_url: string
  text?: string | null
}

export interface NoteEvidence {
  type: 'note'
  text: string
  material_id?: string | null
  image_url?: string | null
  confidence?: number | null
  needs_review?: boolean
  corrected?: boolean
}

export interface QuestionMarkEvidence {
  type: 'question_mark'
  timestamp: number | null
  text: string
}

export type Evidence =
  | TranscriptEvidence
  | SlideEvidence
  | NoteEvidence
  | QuestionMarkEvidence

export interface TimelineItem {
  start_time: number | null
  end_time: number | null
  transcript: string | null
  slide_id: string | null
  page: number | null
  note_excerpt: string | null
  question_mark: string | null
  knowledge_point_ids: string[]
  slide_text?: string | null
  material_id?: string | null
  image_url?: string | null
  media_link_id?: string | null
  video_url?: string | null
  confidence?: number | null
  needs_review?: boolean
  corrected?: boolean
}

export interface EvidenceSummary {
  transcript: number
  slide: number
  note: number
  question_mark: number
}

export interface ReviewClueListItem {
  id: string
  clue: string
  reason: string
  status: ClueStatus
  evidence_summary: EvidenceSummary
}

export interface ReviewClue {
  id: string
  knowledge_point: string
  prompt: string
  reason: string
  status: ClueStatus
  confidence: number | null
  student_answer: string | null
  modified_text: string | null
  evidence: Evidence[]
}

/** PATCH /api/review-clues/{clue_id} 的请求体。 */
export interface ReviewAction {
  status: ClueStatus
  student_answer?: string | null
  modified_text?: string | null
}

export interface MaterialUploadResponse {
  material_id: string
  type: MaterialType
  filename: string
  status: MaterialStatus
}

export interface ReanalysisResult {
  reparsed_materials: number
  slides: number
  notes: number
  clues_created: number
  clues_removed: number
}

export type KnowledgeGraphNodeKind = 'root' | 'group' | 'concept' | 'detail'

export interface KnowledgeGraphNode {
  id: string
  label: string
  kind: KnowledgeGraphNodeKind
  description: string
  pages: number[]
  level: number
  order: number
  knowledge_point_id: string | null
  clue_kind: 'gap' | 'recognition' | null
}

export interface KnowledgeGraphEdge {
  source: string
  target: string
  relation: string
}

export interface KnowledgeGraph {
  nodes: KnowledgeGraphNode[]
  edges: KnowledgeGraphEdge[]
  slide_count: number
  source_name: string | null
}

export interface VideoPlaybackTarget {
  key: number
  url: string
  title: string
  startTime: number
  endTime: number | null
  text: string
}

export interface MaterialItem {
  material_id: string
  type: MaterialType
  filename: string
  status: MaterialStatus
  file_url: string | null
  caption: string | null
}

export type MediaLinkKind = 'video'

export interface MediaLink {
  id: string
  session_id: string
  kind: MediaLinkKind
  title: string
  url: string
}

export interface MediaLinkCreateInput {
  kind: MediaLinkKind
  title: string
  url: string
}

export interface RecognitionTaskBase {
  task_id: string
  status: TaskStatus
  progress: number
  retry_count: number
  updated_at: number
  error: ApiErrorBody | null
  needs_review: boolean
  confidence: number | null
}

export interface OcrTask extends RecognitionTaskBase {
  material_id: string
  image_url: string | null
  recognized_text: string | null
  corrected_text: string | null
}

export interface VideoTranscriptSegment {
  id: string
  material_id: string
  start_time: number
  end_time: number
  text: string
  confidence: number | null
  needs_review: boolean
}

export interface VideoTranscriptTask extends RecognitionTaskBase {
  link_id: string
  video_url: string
  segments: VideoTranscriptSegment[]
}

export interface KnowledgePoint {
  id: string
  name: string
  course_id: string
  chapter_id: string | null
}

export interface ReviewClueFilters {
  status?: ClueStatus
  knowledge_point_id?: string
}

export interface ApiErrorBody {
  detail: string
  code: string
}

/** 本地记录最近一次进入的课次，用于课程页的“继续复盘”入口。 */
export interface RecentReview {
  courseId: string
  courseName: string
  sessionId: string
  sessionTitle: string
  visitedAt: string
}
