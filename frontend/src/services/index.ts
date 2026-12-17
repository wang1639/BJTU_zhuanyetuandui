import { mockService } from './mockService'
import { realService } from './realService'
import type { ReviewService } from './reviewService'

/**
 * 默认连接真实 FastAPI。
 * 需要脱离后端演示界面时，在 .env.local 中设置 VITE_USE_MOCK=true。
 */
export const reviewService: ReviewService =
  import.meta.env.VITE_USE_MOCK === 'true' ? mockService : realService

export type { ReviewService } from './reviewService'
export { ApiError } from './apiClient'
