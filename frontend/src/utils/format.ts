/** 将秒数格式化为 mm:ss，供时间轴和证据时间使用。 */
export function formatClock(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return '--:--'
  const safe = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safe / 60)
  const rest = safe % 60
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
}

export function formatTimeRange(
  start: number | null | undefined,
  end: number | null | undefined,
): string {
  if (start === null || start === undefined) return '未标注时间'
  if (end === null || end === undefined || end === start) return formatClock(start)
  return `${formatClock(start)} – ${formatClock(end)}`
}

/** 2026-12-16 -> 2026 年 12 月 16 日。解析失败时保留原字符串。 */
export function formatDate(value: string | null | undefined): string {
  if (!value) return '日期未录入'
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) return value
  return `${match[1]} 年 ${Number(match[2])} 月 ${Number(match[3])} 日`
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return '日期未录入'
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
  if (!match) return value
  return `${match[2]}.${match[3]}`
}

export function formatConfidence(value: number | null | undefined): string {
  if (value === null || value === undefined) return ''
  return `${Math.round(value * 100)}%`
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}
