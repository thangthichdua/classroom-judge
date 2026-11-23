import { describe, expect, it } from 'vitest'
import { formatDateTime, parseDateTime } from './format.js'

describe('ngày giờ dd/mm/yyyy hh:mm', () => {
  it('hiển thị theo dd/mm/yyyy hh:mm', () => {
    expect(formatDateTime(new Date(2026, 10, 5, 7, 3))).toBe('05/11/2026 07:03')
  })
  it('đọc chuỗi gõ tay thành giá trị datetime-local', () => {
    expect(parseDateTime('5/11/2026 7:03')).toBe('2026-11-05T07:03')
    expect(parseDateTime('05/11/2026')).toBe('2026-11-05T00:00')
    expect(parseDateTime(' 31/12/2026 23:59 ')).toBe('2026-12-31T23:59')
  })
  it('từ chối ngày giờ không tồn tại hoặc sai dạng', () => {
    for (const bad of ['31/02/2026 10:00', '2026-11-05', '05/13/2026 10:00', '05/11/2026 24:00', '05/11/2026 10:60', '']) {
      expect(parseDateTime(bad)).toBeNull()
    }
  })
  it('đi vòng được: định dạng rồi đọc lại', () => {
    const v = '2026-03-09T18:45'
    expect(parseDateTime(formatDateTime(v))).toBe(v)
  })
})
