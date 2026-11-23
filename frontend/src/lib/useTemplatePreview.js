import { useEffect, useState } from 'react'
import { api } from '../api.js'

export const randomSeed = () => Math.floor(Math.random() * 1e9)

/**
 * Xem trước mẫu đề như đồ án 1: máy chủ bốc tham số theo `seed`, tính các khối @...@ và dọn biểu thức
 * (bỏ 1x, ^1, \frac{..}{1}, .0) bằng đúng hàm sinh đề cho sinh viên. Gọi lại sau khi ngừng gõ `delay` ms.
 * Trả về { data: {statement, choices, params}, error, loading }.
 */
export function useTemplatePreview(draft, seed, delay = 400) {
  const key = JSON.stringify(draft)
  const [state, setState] = useState({ data: null, error: null, loading: true })
  useEffect(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true }))
    const t = setTimeout(async () => {
      try {
        const data = await api.post(`/algebra/render?seed=${seed}`, JSON.parse(key))
        if (alive) setState({ data, error: null, loading: false })
      } catch (err) {
        const msg = err.fields ? Object.values(err.fields).join('; ') : err.message
        if (alive) setState((s) => ({ data: s.data, error: msg, loading: false }))
      }
    }, delay)
    return () => {
      alive = false
      clearTimeout(t)
    }
  }, [key, seed, delay])
  return state
}

/** "a = 90, n = 2" như dòng "Đã bốc ngẫu nhiên" của đồ án 1. */
export const formatParams = (params) => Object.entries(params || {}).map(([k, v]) => `${k} = ${v}`).join(', ')
