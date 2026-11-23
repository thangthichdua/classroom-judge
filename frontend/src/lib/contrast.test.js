// Mọi cặp chữ/nền dùng trong giao diện phải đạt WCAG AA (4.5:1 cho chữ thường).
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const css = readFileSync(new URL('../styles/tokens.css', import.meta.url), 'utf8')
const token = (name) => css.match(new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`, 'i'))[1]

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

// Màu lớp học chỉ dùng cho dải trang trí; tên lớp luôn là chữ navy trên nền sáng nên không có cặp ở đây
const PAIRS = [
  ['c-text', 'c-bg'], ['c-text', 'c-surface'], ['c-text-2', 'c-bg'], ['c-text-2', 'c-surface'],
  ['c-primary', 'c-surface'], ['c-primary', 'c-bg'], ['c-text-inverse', 'c-primary'],
  ['c-text-inverse', 'c-primary-hover'], ['c-primary', 'c-primary-soft'], ['c-accent-text', 'c-surface'],
  ['c-accent-text', 'c-accent-soft'], ['c-text', 'c-accent'], ['c-code-text', 'c-code-bg'],
  ...['ac', 'wa', 'tle', 'mle', 'rte', 'ce'].flatMap((v) => [[`c-${v}`, `c-${v}-soft`], [`c-${v}`, 'c-surface']]),
  ...['none', 'done', 'late', 'returned', 'overdue'].map((s) => [`c-st-${s}`, `c-st-${s}-soft`]),
]

describe('tương phản WCAG AA', () => {
  it.each(PAIRS)('%s trên %s >= 4.5', (fg, bg) => {
    expect(ratio(token(fg), token(bg))).toBeGreaterThanOrEqual(4.5)
  })
})
