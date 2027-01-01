import { apiClient } from './apiClient'
import type { ReviewService } from './reviewService'

/** 对齐 FastAPI 后端的真实实现。 */
export const realService: ReviewService = {
  listCourses: () => apiClient.listCourses(),

  createCourse: (input) => apiClient.createCourse(input),

  listSessions: (courseId) => apiClient.listSessions(courseId),

  createSession: (courseId, input) => apiClient.createSession(courseId, input),

  listTimeline: (sessionId) => apiClient.listTimeline(sessionId),

  reanalyzeSession: (sessionId) => apiClient.reanalyzeSession(sessionId),

  getKnowledgeGraph: (sessionId) => apiClient.getKnowledgeGraph(sessionId),

  listMaterials: (sessionId) => apiClient.listMaterials(sessionId),

  deleteMaterial: (sessionId, materialId) => apiClient.deleteMaterial(sessionId, materialId),

  listMediaLinks: (sessionId) => apiClient.listMediaLinks(sessionId),

  createMediaLink: (sessionId, input) => apiClient.createMediaLink(sessionId, input),

  deleteMediaLink: (linkId) => apiClient.deleteMediaLink(linkId),

  getOcr: (materialId) => apiClient.getOcr(materialId),

  startOcr: (materialId) => apiClient.startOcr(materialId),

  correctOcr: (materialId, correctedText) => apiClient.correctOcr(materialId, correctedText),

  getTranscript: (linkId) => apiClient.getTranscript(linkId),

  startTranscription: (linkId) => apiClient.startTranscription(linkId),

  cancelTranscription: (linkId) => apiClient.cancelTranscription(linkId),

  listReviewClues: (sessionId, filters) => apiClient.listReviewClues(sessionId, filters),

  getReviewClue: (clueId) => apiClient.getReviewClue(clueId),

  updateReviewClue: (clueId, action) => apiClient.updateReviewClue(clueId, action),

  listKnowledgePoints: (params) => apiClient.listKnowledgePoints(params),

  uploadMaterial: (sessionId, type, file, onProgress, caption) =>
    apiClient.uploadMaterial(sessionId, type, file, onProgress, caption),
}
