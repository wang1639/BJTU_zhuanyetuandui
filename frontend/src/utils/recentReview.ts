import type { RecentReview } from '../types'

const STORAGE_KEY = 'classroom-review-recent-v1'

/** 只用于本地导航便利，不承载线索状态；真实状态始终以后端为准。 */
export function readRecentReview(): RecentReview | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const value = JSON.parse(raw) as Partial<RecentReview>
    if (
      typeof value.courseId !== 'string' ||
      typeof value.courseName !== 'string' ||
      typeof value.sessionId !== 'string' ||
      typeof value.sessionTitle !== 'string' ||
      typeof value.visitedAt !== 'string'
    ) {
      return null
    }
    return value as RecentReview
  } catch {
    return null
  }
}

export function saveRecentReview(review: RecentReview): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(review))
  } catch {
    // 浏览器禁用本地存储时不影响复盘主流程。
  }
}
