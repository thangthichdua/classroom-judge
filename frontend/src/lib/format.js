// Định dạng thời gian, trạng thái nộp, lưu nháp: các hàm nhỏ dùng ở nhiều màn hình.

const pad = (n) => String(n).padStart(2, '0')

/** Ngày giờ dạng dd/mm/yyyy hh:mm, không phụ thuộc ngôn ngữ của trình duyệt. */
export function formatDateTime(d) {
  const t = new Date(d)
  return `${pad(t.getDate())}/${pad(t.getMonth() + 1)}/${t.getFullYear()} ${pad(t.getHours())}:${pad(t.getMinutes())}`
}
export const formatExact = formatDateTime
export const formatShort = formatDateTime

/** "dd/mm/yyyy hh:mm" (giờ có thể bỏ trống thì lấy 00:00) -> "yyyy-mm-ddThh:mm" của ô datetime-local; sai thì null. */
export function parseDateTime(text) {
  const m = text.trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:\s+(\d{1,2})[:h](\d{2}))?$/)
  if (!m) return null
  const [, d, mo, y, h = '0', mi = '0'] = m
  const t = new Date(+y, +mo - 1, +d, +h, +mi)
  if (t.getDate() !== +d || t.getMonth() !== +mo - 1 || +h > 23 || +mi > 59) return null
  return `${y}-${pad(mo)}-${pad(d)}T${pad(h)}:${pad(mi)}`
}

const MIN = 60_000
const HOUR = 60 * MIN
const DAY = 24 * HOUR

/** "còn 2 ngày" (thường), "còn 3 giờ" (cam, dưới 24 giờ), "quá hạn" (đỏ). */
export function relativeDeadline(due, now = Date.now()) {
  const diff = new Date(due) - now
  if (diff < 0) {
    const ago = -diff
    const text = ago < HOUR ? 'vừa quá hạn' : ago < DAY ? `quá hạn ${Math.floor(ago / HOUR)} giờ` : `quá hạn ${Math.floor(ago / DAY)} ngày`
    return { text, tone: 'over' }
  }
  if (diff < HOUR) return { text: `còn ${Math.max(1, Math.floor(diff / MIN))} phút`, tone: 'soon' }
  if (diff < DAY) return { text: `còn ${Math.floor(diff / HOUR)} giờ`, tone: 'soon' }
  return { text: `còn ${Math.floor(diff / DAY)} ngày`, tone: 'normal' }
}

export const relativeTime = (d, now = Date.now()) => {
  const diff = now - new Date(d)
  if (diff < MIN) return 'vừa xong'
  if (diff < HOUR) return `${Math.floor(diff / MIN)} phút trước`
  if (diff < DAY) return `${Math.floor(diff / HOUR)} giờ trước`
  return formatShort(d)
}

/** Trạng thái nộp để hiển thị; "quá hạn chưa nộp" không có trong CSDL, suy ra từ hạn nộp. */
export function submissionStatus(businessStatus, due, now = Date.now()) {
  switch (businessStatus) {
    case 'TURNED_IN':
      return { key: 'done', text: 'Đã nộp' }
    case 'RESUBMITTED':
      return { key: 'done', text: 'Đã nộp lại' }
    case 'TURNED_IN_LATE':
      return { key: 'late', text: 'Nộp trễ' }
    case 'RETURNED':
      return { key: 'returned', text: 'Đã trả bài' }
    default:
      return new Date(due) < now ? { key: 'overdue', text: 'Quá hạn chưa nộp' } : { key: 'none', text: 'Chưa nộp' }
  }
}

/** Trạng thái nộp lúc tải trang có thể đã cũ sau khi nộp ngay trên trang này: suy lại từ lần nộp đầu. */
export function liveBusinessStatus(a, history) {
  if (a.business_status !== 'NOT_TURNED_IN' || !history?.length) return a.business_status
  return new Date(history.at(-1).submitted_at) > new Date(a.due_at) ? 'TURNED_IN_LATE' : 'TURNED_IN'
}

export const LANG_LABEL = { C: 'C', CPP: 'C++', PYTHON: 'Python 3' }
export const TYPE_LABEL = { CODING: 'Lập trình', ALGEBRA: 'Toán', REGULAR: 'Nộp tệp' }

export const classColor = (id) => `var(--c-class-${id % 6})`

export function formatBytes(n) {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}

/** Ghép tệp theo tên: 1.in + 1.out; tệp lẻ bị báo thiếu cặp. */
export function pairFiles(files) {
  const map = new Map()
  for (const f of files) {
    const m = f.name.match(/^(.*)\.(in|out)$/i)
    if (!m) continue
    const key = m[1]
    map.set(key, { key, weight: '1', sample: false, ...map.get(key), [m[2].toLowerCase()]: f })
  }
  return [...map.values()].sort((x, y) => x.key.localeCompare(y.key, 'vi', { numeric: true }))
}

/** localStorage có thể bị chặn (chế độ riêng tư) hoặc đầy: mọi lần đọc/ghi đều bọc try/catch. */
export const store = {
  get(key, fallback = null) {
    try {
      const v = localStorage.getItem(key)
      return v == null ? fallback : JSON.parse(v)
    } catch {
      return fallback
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value))
      return true
    } catch {
      return false
    }
  },
  remove(key) {
    try {
      localStorage.removeItem(key)
    } catch {
      /* bỏ qua */
    }
  },
}
