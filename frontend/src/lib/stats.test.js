import { describe, expect, it } from 'vitest'
import { summarize } from './stats.js'

const g = {
  assignments: [
    { id: 1, max_score: '10', due_at: '2030-01-01T00:00:00Z' },
    { id: 2, max_score: '1', due_at: '2020-01-01T00:00:00Z' }, // đã quá hạn
  ],
  cells: [
    { assignment_id: 1, student_id: 1, business_status: 'TURNED_IN', score: '10.00' },
    { assignment_id: 1, student_id: 2, business_status: 'TURNED_IN_LATE', score: '4.50' },
    { assignment_id: 2, student_id: 1, business_status: 'RETURNED', score: '0.50' },
    { assignment_id: 2, student_id: 2, business_status: 'NOT_TURNED_IN', score: null },
  ],
}

describe('thống kê sổ điểm', () => {
  it('tỷ lệ nộp đúng hạn, trễ, chưa nộp theo bài', () => {
    const s = summarize(g, Date.parse('2026-11-18'))
    expect(s.perAssignment.map(({ onTime, late, missing }) => [onTime, late, missing])).toEqual([[1, 1, 0], [1, 0, 1]])
    expect([s.submitted, s.onTime]).toEqual([3, 2])
  })

  it('phân bố điểm quy về thang 10; điểm tối đa rơi vào khoảng 9–10', () => {
    const s = summarize(g)
    expect(s.bins).toEqual([0, 0, 0, 0, 1, 1, 0, 0, 0, 1]) // 4.5, 5.0 (0.5/1), 10
    expect(s.average).toBeCloseTo((10 + 4.5 + 5) / 3)
  })

  it('lớp chưa có điểm: trung bình là null, không chia cho 0', () => {
    const s = summarize({ assignments: g.assignments, cells: [] })
    expect(s.average).toBeNull()
    expect(s.graded).toBe(0)
  })
})
