// Gọi API backend: access token chỉ nằm trong bộ nhớ; refresh token là cookie HttpOnly (path /auth).
// Gặp 401 thì gọi POST /auth/refresh MỘT lần dùng chung cho mọi yêu cầu đang chờ, rồi thử lại đúng một lần.
// Dùng chung là bắt buộc: refresh token xoay vòng, gửi lại token cũ thì backend thu hồi mọi phiên.

export class ApiError extends Error {
  constructor(status, message, { fields = {}, retryAfter = null } = {}) {
    super(message)
    this.status = status
    this.fields = fields
    this.retryAfter = retryAfter
  }
}

const FIELD_PATTERN = {
  mssv: 'MSSV gồm 8 đến 10 chữ số',
  class_code: 'Mã lớp gồm 6 chữ số, ví dụ 147235',
  semester: 'Học kỳ gồm 5 chữ số, ví dụ 20261',
  name: 'Tên biến bắt đầu bằng chữ cái, chỉ gồm chữ, số, dấu gạch dưới',
}

function fieldMessage(e) {
  const field = e.loc?.at(-1)
  const ctx = e.ctx || {}
  switch (e.type) {
    case 'missing':
      return 'Vui lòng nhập ô này'
    case 'string_too_short':
      return ctx.min_length > 1 ? `Cần ít nhất ${ctx.min_length} ký tự` : 'Không được để trống'
    case 'string_too_long':
      return `Tối đa ${ctx.max_length} ký tự`
    case 'string_pattern_mismatch':
      return FIELD_PATTERN[field] || 'Sai định dạng'
    case 'greater_than':
      return `Phải lớn hơn ${ctx.gt}`
    case 'greater_than_equal':
      return `Phải từ ${ctx.ge} trở lên`
    case 'less_than_equal':
      return `Tối đa là ${ctx.le}`
    case 'int_parsing':
    case 'decimal_parsing':
    case 'float_parsing':
      return 'Phải là một số'
    case 'literal_error':
    case 'enum':
      return 'Giá trị không hợp lệ'
    case 'timezone_aware':
    case 'datetime_from_date_parsing':
    case 'datetime_parsing':
      return 'Thời gian không hợp lệ'
    case 'value_error':
      if (/email/i.test(e.msg)) return 'Email không hợp lệ'
      return e.msg.replace(/^Value error, /, '')
    default:
      return e.msg
  }
}

/** Đổi phản hồi lỗi của FastAPI thành câu tiếng Việt dễ hiểu (+ lỗi theo từng ô cho biểu mẫu). */
export function translateError(status, detail, retryAfter = null) {
  if (status === 429) {
    return new ApiError(429, `Bạn nộp hơi nhanh, chờ ${retryAfter ?? 30} giây rồi thử lại`, { retryAfter })
  }
  if (Array.isArray(detail)) {
    const fields = {}
    for (const e of detail) {
      const key = e.loc?.length > 1 ? e.loc.slice(1).join('.') : '_'
      fields[key] ??= fieldMessage(e)
    }
    const general = fields._ || fields[''] // lỗi của cả biểu mẫu (model_validator)
    return new ApiError(422, general || 'Một vài ô chưa hợp lệ, xem chỗ được đánh dấu đỏ', { fields })
  }
  if (typeof detail === 'string' && detail) return new ApiError(status, detail)
  if (status >= 500) return new ApiError(status, 'Máy chủ đang gặp sự cố. Thử lại sau ít phút.')
  if (status === 404) return new ApiError(status, 'Không tìm thấy nội dung này hoặc bạn không có quyền xem')
  if (status === 403) return new ApiError(status, 'Bạn không có quyền thực hiện thao tác này')
  return new ApiError(status, 'Có lỗi xảy ra, thử lại sau')
}

export const NETWORK_ERROR = 'Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.'

export function createClient({ fetchImpl = (...a) => fetch(...a), onSessionExpired = () => {} } = {}) {
  let accessToken = null
  let refreshing = null

  function refresh() {
    refreshing ??= fetchImpl('/auth/refresh', { method: 'POST', credentials: 'same-origin' })
      .then(async (r) => {
        accessToken = r.ok ? (await r.json()).access_token : null
        return Boolean(accessToken)
      })
      .catch(() => false)
      .finally(() => {
        refreshing = null
      })
    return refreshing
  }

  async function send(path, { method = 'GET', body, form, signal, raw = false } = {}, retried = false) {
    const headers = {}
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    let r
    try {
      r = await fetchImpl(path, {
        method, signal, headers, credentials: 'same-origin',
        body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
      })
    } catch (e) {
      if (e.name === 'AbortError') throw e
      throw new ApiError(0, NETWORK_ERROR)
    }
    if (r.status === 401 && !path.startsWith('/auth/')) {
      if (!retried && (await refresh())) return send(path, { method, body, form, signal, raw }, true)
      accessToken = null
      onSessionExpired()
      throw new ApiError(401, 'Phiên đăng nhập đã hết, hãy đăng nhập lại')
    }
    if (r.status === 204) return null
    if (raw && r.ok) return r
    const data = await r.json().catch(() => null)
    if (!r.ok) {
      const ra = Number(r.headers.get('Retry-After')) || null
      throw translateError(r.status, data?.detail, ra)
    }
    return data
  }

  /** Tải tệp có thanh tiến độ (fetch không báo tiến độ upload nên dùng XHR). */
  function upload(path, form, onProgress, retried = false) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', path)
      if (accessToken) xhr.setRequestHeader('Authorization', `Bearer ${accessToken}`)
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(e.loaded / e.total)
      xhr.onerror = () => reject(new ApiError(0, NETWORK_ERROR))
      xhr.onload = async () => {
        if (xhr.status === 401 && !retried && (await refresh())) {
          upload(path, form, onProgress, true).then(resolve, reject)
          return
        }
        let data = null
        try {
          data = JSON.parse(xhr.responseText)
        } catch {
          /* phản hồi rỗng */
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(data)
        else reject(translateError(xhr.status, data?.detail))
      }
      xhr.send(form)
    })
  }

  return {
    get: (path, opts) => send(path, opts),
    post: (path, body, opts) => send(path, { ...opts, method: 'POST', body }),
    patch: (path, body, opts) => send(path, { ...opts, method: 'PATCH', body }),
    put: (path, body, opts) => send(path, { ...opts, method: 'PUT', body }),
    /** Tải tệp cần đăng nhập (thẻ <a href> không gửi được access token): lấy blob rồi bấm liên kết tạm. */
    download: async (path, filename) => {
      const blob = await (await send(path, { raw: true })).blob()
      const url = URL.createObjectURL(blob)
      const a = Object.assign(document.createElement('a'), { href: url, download: filename })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
    del: (path, opts) => send(path, { ...opts, method: 'DELETE' }),
    upload,
    refresh,
    setToken: (t) => {
      accessToken = t
    },
    hasToken: () => Boolean(accessToken),
  }
}

let expiredHandler = () => {}
export const api = createClient({ onSessionExpired: () => expiredHandler() })
export const onSessionExpired = (fn) => {
  expiredHandler = fn
}
