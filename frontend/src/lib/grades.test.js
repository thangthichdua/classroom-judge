import { describe, expect, it } from 'vitest'
import { parseScore, showScore } from './grades.js'

describe('điểm', () => {
  it('nhận cả dấu phẩy lẫn dấu chấm, rỗng là xóa điểm', () => {
    expect(parseScore('7,5')).toBe('7.5')
    expect(parseScore(' 8 ')).toBe('8')
    expect(parseScore('')).toBe(null)
    expect(parseScore('7,555')).toBe(undefined)
    expect(parseScore('-1')).toBe(undefined)
    expect(parseScore('abc')).toBe(undefined)
  })

  it('hiện điểm kiểu Việt Nam', () => {
    expect(showScore(7.5)).toBe('7,5')
    expect(showScore('10.00')).toBe('10')
    expect(showScore(null)).toBe('–')
  })
})
