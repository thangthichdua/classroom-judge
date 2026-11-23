// Theo dõi tiến trình chấm một bài nộp (thiết kế tuần 5): POST /ws-ticket lấy vé dùng một lần, mở /ws?ticket=...
// WebSocket chỉ để giảm độ trễ; khi chưa nối được hoặc bị rớt thì hỏi lại GET /submissions/{id} theo chu kỳ,
// và mỗi lần nối lại đều hỏi một lần để không bỏ lỡ sự kiện phát ra lúc đang mất kết nối.
import { useSyncExternalStore } from 'react'
import { isTerminal } from './judge.js'

// ---------------------------------------------------------------- trạng thái kết nối (cho dải "Đang kết nối lại…")
let reconnecting = 0
const listeners = new Set()
const emit = () => listeners.forEach((l) => l())
const setReconnecting = (delta) => {
  reconnecting = Math.max(0, reconnecting + delta)
  emit()
}
if (typeof window !== 'undefined') {
  window.addEventListener('online', emit)
  window.addEventListener('offline', emit)
}
const snapshot = () => (typeof navigator !== 'undefined' && !navigator.onLine) || reconnecting > 0
export const useReconnecting = () =>
  useSyncExternalStore((l) => (listeners.add(l), () => listeners.delete(l)), snapshot, () => false)

const POLL_MS = 2000

/**
 * onEvent(ev): sự kiện tiến trình {submission_id, judge_status, done?, total?, verdict?, auto_score?}
 * onSnapshot(sub): bản đầy đủ từ GET /submissions/{id}
 * Trả về hàm dừng theo dõi.
 */
export function watchSubmission(id, { api, onEvent, onSnapshot, WebSocketImpl = globalThis.WebSocket }) {
  let stopped = false
  let ws = null
  let pollTimer = null
  let retryTimer = null
  let retryDelay = 1000
  let degraded = false

  const markDegraded = (on) => {
    if (on !== degraded) {
      degraded = on
      setReconnecting(on ? 1 : -1)
    }
  }

  const stop = () => {
    if (stopped) return
    stopped = true
    markDegraded(false)
    clearTimeout(pollTimer)
    clearTimeout(retryTimer)
    if (ws) {
      ws.onclose = null
      ws.close()
    }
  }

  async function poll() {
    if (stopped) return
    try {
      const sub = await api.get(`/submissions/${id}`)
      if (stopped) return
      onSnapshot(sub)
      if (isTerminal(sub.judge_status)) return stop()
    } catch {
      /* mất mạng: hỏi lại ở lượt sau */
    }
    if (degraded && !stopped) pollTimer = setTimeout(poll, POLL_MS)
  }

  async function connect() {
    if (stopped) return
    if (!WebSocketImpl) {
      markDegraded(true)
      return poll()
    }
    try {
      const { ticket } = await api.post('/ws-ticket')
      if (stopped) return
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocketImpl(`${proto}://${location.host}/ws?ticket=${encodeURIComponent(ticket)}`)
    } catch {
      return lost()
    }
    ws.onopen = () => {
      retryDelay = 1000
      clearTimeout(pollTimer)
      markDegraded(false)
      poll() // đồng bộ một lần: sự kiện có thể đã phát trước khi socket mở
    }
    ws.onmessage = (m) => {
      let ev
      try {
        ev = JSON.parse(m.data)
      } catch {
        return
      }
      if (ev.submission_id !== id) return
      onEvent(ev)
      if (isTerminal(ev.judge_status)) {
        // sự kiện chỉ có phán quyết tổng; lấy bản đầy đủ (từng test, thông báo biên dịch) rồi dừng
        api.get(`/submissions/${id}`).then((sub) => !stopped && onSnapshot(sub)).catch(() => {}).finally(stop)
      }
    }
    ws.onclose = lost
  }

  function lost() {
    if (stopped) return
    ws = null
    const first = !degraded
    markDegraded(true)
    if (first) poll()
    retryTimer = setTimeout(connect, retryDelay)
    retryDelay = Math.min(retryDelay * 2, 15000)
  }

  connect()
  return stop
}
