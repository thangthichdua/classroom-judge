import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createCountdown, secondsLeft } from './countdown.js'

describe('đếm ngược 429', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('đếm theo Retry-After rồi tự dừng ở 0', () => {
    const ticks = []
    const c = createCountdown((s) => ticks.push(s))
    c.start(3)
    expect(ticks.at(-1)).toBe(3)
    vi.advanceTimersByTime(1000)
    expect(ticks.at(-1)).toBe(2)
    vi.advanceTimersByTime(2000)
    expect(ticks.at(-1)).toBe(0)
    const n = ticks.length
    vi.advanceTimersByTime(5000)
    expect(ticks).toHaveLength(n) // đã dừng hẳn
  })

  it('tab chạy nền bị trễ nhịp vẫn đếm đúng theo đồng hồ', () => {
    const ticks = []
    const c = createCountdown((s) => ticks.push(s))
    c.start(30)
    vi.setSystemTime(Date.now() + 20_000) // trình duyệt bỏ qua 20 giây nhịp hẹn giờ
    vi.advanceTimersByTime(250)
    expect(ticks.at(-1)).toBe(10)
  })

  it('bắt đầu lại thì thay mốc cũ', () => {
    const ticks = []
    const c = createCountdown((s) => ticks.push(s))
    c.start(30)
    c.start(5)
    vi.advanceTimersByTime(5000)
    expect(ticks.at(-1)).toBe(0)
  })

  it('làm tròn lên: còn 0.2 giây vẫn hiện 1', () => {
    expect(secondsLeft(1200, 1000)).toBe(1)
    expect(secondsLeft(1000, 1000)).toBe(0)
  })
})
