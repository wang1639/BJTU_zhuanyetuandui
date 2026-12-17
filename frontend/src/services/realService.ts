import { apiClient } from './apiClient'
import type { ReviewService } from './reviewService'

/** 对齐 FastAPI 后端的真实实现。 */
export const realService: ReviewService = {
  listCourses: () => apiClient.listCourses(),

  createCourse: (input) => apiClient.createCourse(input),

  listSessions: (courseId) => apiClient.listSessions(courseId),

  createSession: (courseId, input) => apiClient.createSession(courseId, input),

  listTimeline: (sessionId) => apiClient.listTimeline(sessionId),

  listMaterials: (sessionId) => apiClient.listMaterials(sessionId),

  listMediaLinks: (sessionId) => apiClient.listMediaLinks(sessionId),

  createMediaLink: (sessionId, input) => apiClient.createMediaLink(sessionId, input),

  listReviewClues: (sessionId, filters) => apiClient.listReviewClues(sessionId, filters),

  getReviewClue: (clueId) => apiClient.getReviewClue(clueId),

  updateReviewClue: (clueId, action) => apiClient.updateReviewClue(clueId, action),

  listKnowledgePoints: (params) => apiClient.listKnowledgePoints(params),

  uploadMaterial: (sessionId, type, file, onProgress, caption) =>
    apiClient.uploadMaterial(sessionId, type, file, onProgress, caption),
}
