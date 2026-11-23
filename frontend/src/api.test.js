import { describe, expect, it, vi } from 'vitest'
import { createClient, translateError } from './api.js'

const json = (status, body, headers = {}) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers })

/** Backend giả: token hợp lệ là "t<n>"; refresh xoay vòng, gửi lại token cũ thì thu hồi mọi phiên. */
function fakeBackend({ refreshOk = true } = {}) {
  const state = { valid: 'old', refreshCalls: 0, revokedAll: false }
  const fetchImpl = vi.fn(async (path, init) => {
    if (path === '/auth/refresh') {
      state.refreshCalls += 1
      await new Promise((r) => setTimeout(r, 5))
      if (!refreshOk || state.refreshCalls > 1) {
        state.revokedAll = state.refreshCalls > 1
        return json(401, { detail: 'Phiên đăng nhập không hợp lệ' })
      }
      state.valid = 'new'
      return json(200, { access_token: 'new' })
    }
    const auth = init.headers.Authorization
    if (auth !== `Bearer ${state.valid}`) return json(401, { detail: 'hết hạn' })
    return json(200, { path })
  })
  return { state, fetchImpl }
}

describe('làm mới token', () => {
  it('401 -> refresh -> thử lại đúng một lần', async () => {
    const { state, fetchImpl } = fakeBackend()
    const c = createClient({ fetchImpl })
    c.setToken('expired')
    expect(await c.get('/classrooms')).toEqual({ path: '/classrooms' })
    expect(state.refreshCalls).toBe(1)
  })

  it('nhiều yêu cầu cùng gặp 401 chỉ gọi refresh một lần (không làm backend thu hồi phiên)', async () => {
    const { state, fetchImpl } = fakeBackend()
    const c = createClient({ fetchImpl })
    c.setToken('expired')
    const results = await Promise.all(['/a', '/b', '/c'].map((p) => c.get(p)))
    expect(results.map((r) => r.path)).toEqual(['/a', '/b', '/c'])
    expect(state.refreshCalls).toBe(1)
    expect(state.revokedAll).toBe(false)
  })

  it('refresh thất bại: báo hết phiên, không lặp vô hạn', async () => {
    const { state, fetchImpl } = fakeBackend({ refreshOk: false })
    const expired = vi.fn()
    const c = createClient({ fetchImpl, onSessionExpired: expired })
    c.setToken('expired')
    await expect(c.get('/classrooms')).rejects.toMatchObject({ status: 401 })
    expect(state.refreshCalls).toBe(1)
    expect(expired).toHaveBeenCalledOnce()
    expect(c.hasToken()).toBe(false)
  })

  it('lỗi 401 của chính /auth/login không kích hoạt refresh', async () => {
    const fetchImpl = vi.fn(async () => json(401, { detail: 'Email hoặc mật khẩu không đúng' }))
    const c = createClient({ fetchImpl })
    await expect(c.post('/auth/login', {})).rejects.toThrow('Email hoặc mật khẩu không đúng')
    expect(fetchImpl).toHaveBeenCalledOnce()
  })

  it('429 mang theo Retry-After', async () => {
    const fetchImpl = vi.fn(async () => json(429, { detail: 'x' }, { 'Retry-After': '24' }))
    const c = createClient({ fetchImpl })
    await expect(c.post('/submissions', {})).rejects.toMatchObject({ status: 429, retryAfter: 24 })
  })

  it('mất mạng -> thông báo dễ hiểu', async () => {
    const c = createClient({ fetchImpl: async () => { throw new TypeError('Failed to fetch') } })
    await expect(c.get('/x')).rejects.toMatchObject({ status: 0, message: expect.stringContaining('Không kết nối') })
  })
})

describe('dịch lỗi backend', () => {
  it('422 của Pydantic -> lỗi tiếng Việt theo từng ô', () => {
    const e = translateError(422, [
      { type: 'string_pattern_mismatch', loc: ['body', 'mssv'], msg: 'x', ctx: {} },
      { type: 'value_error', loc: ['body', 'email'], msg: 'value is not a valid email address' },
      { type: 'string_too_short', loc: ['body', 'password'], msg: 'x', ctx: { min_length: 8 } },
    ])
    expect(e.fields).toEqual({
      mssv: 'MSSV gồm 8 đến 10 chữ số',
      email: 'Email không hợp lệ',
      password: 'Cần ít nhất 8 ký tự',
    })
  })

  it('lỗi của cả biểu mẫu (model_validator) thành thông báo chung', () => {
    const e = translateError(422, [{ type: 'value_error', loc: ['body'], msg: 'Value error, due_at phải trước close_at' }])
    expect(e.message).toBe('due_at phải trước close_at')
  })

  it('409 giữ nguyên câu tiếng Việt của backend', () => {
    expect(translateError(409, 'Email hoặc MSSV đã được đăng ký').message).toBe('Email hoặc MSSV đã được đăng ký')
  })
})
