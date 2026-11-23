import { submissionStatus } from './format.js'

export const pct = (n, d) => (d ? Math.round((100 * n) / d) : 0)

/** Mọi con số của màn hình thống kê, tính từ sổ điểm GET /classrooms/{id}/gradebook. */
export function summarize(g, now = Date.now()) {
  const byKey = new Map(g.cells.map((c) => [`${c.assignment_id}:${c.student_id}`, c]))
  const perAssignment = g.assignments.map((a) => {
    const cells = g.cells.filter((c) => c.assignment_id === a.id)
    const count = (k) => cells.filter((c) => submissionStatus(c.business_status, a.due_at, now).key === k).length
    const onTime = count('done') + count('returned')
    return { a, total: cells.length, onTime, late: count('late'), missing: count('none') + count('overdue') }
  })
  const submitted = perAssignment.reduce((s, x) => s + x.onTime + x.late, 0)
  const onTime = perAssignment.reduce((s, x) => s + x.onTime, 0)
  // Quy về thang 10 để các bài có điểm tối đa khác nhau so được với nhau
  const maxOf = Object.fromEntries(g.assignments.map((a) => [a.id, Number(a.max_score)]))
  const scores = g.cells.filter((c) => c.score != null).map((c) => (10 * Number(c.score)) / maxOf[c.assignment_id])
  const bins = Array.from({ length: 10 }, (_, i) => scores.filter((s) => (i === 9 ? s >= 9 : s >= i && s < i + 1)).length)
  const average = scores.length ? scores.reduce((s, x) => s + x, 0) / scores.length : null
  return { byKey, perAssignment, submitted, onTime, bins, average, graded: scores.length }
}
