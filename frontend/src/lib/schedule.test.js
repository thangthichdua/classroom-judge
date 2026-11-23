import { describe, expect, it } from 'vitest'
import { dayMarks, sessionsOn, slotError, slotTime, slotToApi, slotToForm, weekdayOf } from './schedule.js'

const s = (weekday, period_from, period_to, start_time, end_time) => ({ weekday, period_from, period_to, start_time, end_time, room: 'D9-205' })
const room = {
  id: 1, status: 'ACTIVE',
  schedules: [s(2, 7, 9, '12:30:00', '14:55:00'), s(5, null, null, '18:00:00', '20:30:00')],
  makeups: [{ id: 9, session_date: '2026-11-28', replaces_date: '2026-11-23', period_from: 1, period_to: 4, start_time: '06:45:00', end_time: '10:05:00', room: 'D5-106' }],
}

describe('lịch học', () => {
  it('đánh số thứ như trường: thứ hai = 2, chủ nhật = 8', () => {
    expect(weekdayOf(new Date(2026, 10, 23))).toBe(2)
    expect(weekdayOf(new Date(2026, 10, 29))).toBe(8)
  })

  it('ghi tiết theo buổi sáng/chiều', () => {
    expect(slotTime(room.schedules[0])).toBe('Chiều, tiết 1 - 3 (12:30 - 14:55)')
    expect(slotTime(room.schedules[1])).toBe('18:00 - 20:30')
  })

  it('buổi được bù hiện là đã đổi, buổi bù hiện ở ngày bù', () => {
    expect(sessionsOn([room], '2026-11-23').map((x) => x.kind)).toEqual(['cancelled'])
    expect(sessionsOn([room], '2026-11-30').map((x) => x.kind)).toEqual(['regular'])
    expect(sessionsOn([room], '2026-11-28').map((x) => x.kind)).toEqual(['makeup'])
    expect(dayMarks([room], '2026-11-23')).toEqual({ regular: false, changed: true, makeup: false })
    expect(sessionsOn([{ ...room, status: 'ARCHIVED' }], '2026-11-30')).toEqual([])
  })

  it('chuyển qua lại giữa ô nhập và API', () => {
    expect(slotToApi(slotToForm(room.schedules[0]))).toEqual({ period_from: 7, period_to: 9, room: 'D9-205' })
    expect(slotToApi(slotToForm(room.schedules[1]))).toEqual({ start_time: '18:00', end_time: '20:30', room: 'D9-205' })
    expect(slotError(slotToForm(room.schedules[0], { room: 'd5 106' }))).toMatch('D5-106')
    expect(slotError(slotToForm(room.schedules[0], { room: 'd5-106' }))).toBe('')
  })
})
