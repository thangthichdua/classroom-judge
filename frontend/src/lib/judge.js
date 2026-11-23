// Máy trạng thái chấm bài lập trình: QUEUED -> COMPILING -> RUNNING (done/total) -> JUDGED | SYSTEM_ERROR.
// Nhận sự kiện từ ba nguồn có thể đến lệch thứ tự (phản hồi POST, WebSocket, hỏi lại GET) nên chỉ cho
// trạng thái tiến lên, không bao giờ lùi.

export const RANK = { PENDING: 0, QUEUED: 1, COMPILING: 2, RUNNING: 3, JUDGED: 4, SYSTEM_ERROR: 4 }
export const isTerminal = (status) => status === 'JUDGED' || status === 'SYSTEM_ERROR'

export const initialJudge = { submitting: false, sub: null, status: null, done: 0, total: 0 }

function advance(state, status) {
  return state.status == null || RANK[status] >= RANK[state.status]
}

export function judgeReducer(state, action) {
  switch (action.type) {
    case 'submit':
      return { ...state, submitting: true }
    case 'rejected':
      return { ...state, submitting: false }
    case 'accepted':
    case 'show': {
      const sub = action.submission
      return { ...initialJudge, sub, status: sub.judge_status, total: sub.tests?.length ?? 0, done: sub.tests?.length ?? 0 }
    }
    case 'progress': {
      const ev = action.event
      if (!state.sub || ev.submission_id !== state.sub.id || !advance(state, ev.judge_status)) return state
      const total = ev.total ?? state.total
      const done = ev.judge_status === 'RUNNING' ? Math.max(state.done, ev.done ?? 0) : state.done
      const sub = { ...state.sub, judge_status: ev.judge_status }
      if (ev.verdict) Object.assign(sub, { verdict: ev.verdict, auto_score: ev.auto_score })
      return { ...state, sub, status: ev.judge_status, total, done: isTerminal(ev.judge_status) ? total : done }
    }
    case 'snapshot': {
      const sub = action.submission
      if (!state.sub || sub.id !== state.sub.id || !advance(state, sub.judge_status)) return state
      const n = sub.tests?.length ?? 0
      return {
        ...state, sub, status: sub.judge_status,
        total: Math.max(state.total, n), done: isTerminal(sub.judge_status) ? Math.max(state.total, n) : state.done,
      }
    }
    default:
      return state
  }
}

/** Ba bước hiển thị trên thanh tiến trình. */
export function judgeSteps({ status, done, total }) {
  const rank = RANK[status] ?? -1
  const running = total ? `Đang chạy test ${done}/${total}` : 'Đang chạy test'
  const steps = [
    { key: 'QUEUED', label: rank > 1 ? 'Đã nhận bài' : 'Đang xếp hàng' },
    { key: 'COMPILING', label: rank > 2 ? 'Đã biên dịch' : 'Đang biên dịch' },
    { key: 'RUNNING', label: rank > 3 ? 'Đã chạy xong' : running },
  ]
  return steps.map((s) => {
    const r = RANK[s.key]
    const state = rank > r ? 'done' : rank === r ? 'active' : 'todo'
    let progress = state === 'done' ? 100 : 0
    if (state === 'active') progress = s.key === 'RUNNING' && total ? Math.max(8, (100 * done) / total) : 40
    return { ...s, state, progress }
  })
}

export const VERDICT_TEXT = {
  AC: 'Chấp nhận',
  WA: 'Sai kết quả',
  TLE: 'Quá thời gian',
  MLE: 'Quá bộ nhớ',
  RTE: 'Lỗi khi chạy',
  CE: 'Lỗi biên dịch',
}
