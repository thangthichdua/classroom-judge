import { describe, expect, it } from 'vitest'
import { initialJudge, judgeReducer, judgeSteps } from './judge.js'

const run = (actions, state = initialJudge) => actions.reduce(judgeReducer, state)
const queued = { id: 7, judge_status: 'QUEUED', verdict: null, auto_score: null, tests: [] }
const ev = (judge_status, extra = {}) => ({ type: 'progress', event: { submission_id: 7, judge_status, ...extra } })

describe('máy trạng thái chấm bài', () => {
  it('đi đủ QUEUED -> COMPILING -> RUNNING 3/10 -> JUDGED', () => {
    let s = run([{ type: 'submit' }])
    expect(s.submitting).toBe(true)
    s = run([{ type: 'accepted', submission: queued }, ev('COMPILING'), ev('RUNNING', { total: 10 }), ev('RUNNING', { done: 3 })], s)
    expect(s).toMatchObject({ submitting: false, status: 'RUNNING', done: 3, total: 10 })
    expect(judgeSteps(s).map((x) => x.state)).toEqual(['done', 'done', 'active'])
    expect(judgeSteps(s)[2].label).toBe('Đang chạy test 3/10')
    s = run([ev('JUDGED', { verdict: 'WA', auto_score: '3.33' })], s)
    expect(s).toMatchObject({ status: 'JUDGED', done: 10, sub: { verdict: 'WA', auto_score: '3.33' } })
  })

  it('không lùi trạng thái khi bản hỏi lại cũ đến sau sự kiện WebSocket', () => {
    const s = run([{ type: 'accepted', submission: queued }, ev('RUNNING', { total: 2, done: 1 }),
      { type: 'snapshot', submission: { ...queued, judge_status: 'COMPILING' } }, ev('RUNNING', { done: 0 })])
    expect(s).toMatchObject({ status: 'RUNNING', done: 1 })
  })

  it('bỏ qua sự kiện của bài nộp khác', () => {
    const s = run([{ type: 'accepted', submission: queued }, { type: 'progress', event: { submission_id: 8, judge_status: 'JUDGED' } }])
    expect(s.status).toBe('QUEUED')
  })

  it('bản đầy đủ sau khi chấm thay thế sự kiện tóm tắt', () => {
    const full = { ...queued, judge_status: 'JUDGED', verdict: 'AC', tests: [{ ordinal: 1 }, { ordinal: 2 }] }
    const s = run([{ type: 'accepted', submission: queued }, ev('JUDGED', { verdict: 'AC' }), { type: 'snapshot', submission: full }])
    expect(s.sub.tests).toHaveLength(2)
    expect(s).toMatchObject({ done: 2, total: 2 })
  })

  it('nộp bị từ chối (vd. 429) thì quay về như cũ', () => {
    const s = run([{ type: 'submit' }, { type: 'rejected' }])
    expect(s).toEqual(initialJudge)
  })

  it('lỗi biên dịch: bỏ qua bước chạy test', () => {
    const s = run([{ type: 'accepted', submission: queued }, ev('COMPILING'), ev('JUDGED', { verdict: 'CE' })])
    expect(judgeSteps(s).map((x) => x.state)).toEqual(['done', 'done', 'done'])
  })
})
