// Component dùng chung. Mọi màn hình chỉ ghép từ các khối này (xem /styleguide).
import {
  AlertCircle, AlertTriangle, Bug, CalendarDays, Check, CheckCircle2, Circle, Clock, Copy, FileWarning, Loader2,
  MemoryStick, RotateCcw, Star, Timer, Undo2, X, XCircle,
} from 'lucide-react'
import { cloneElement, createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import { formatDateTime, formatExact, parseDateTime, relativeDeadline } from '../lib/format.js'
import { VERDICT_TEXT } from '../lib/judge.js'

export const ICON = 18 // một cỡ biểu tượng cho toàn bộ giao diện

// ---------------------------------------------------------------- Nút
export function Button({ variant = 'primary', size, loading = false, icon: Icon, children, className = '', ...props }) {
  const cls = ['btn', `btn--${variant}`, size && `btn--${size}`, !children && 'btn--icon', className].filter(Boolean)
  return (
    <button
      type="button"
      {...props}
      className={cls.join(' ')}
      disabled={props.disabled || loading}
      aria-busy={loading || undefined}
    >
      <span className={loading ? 'btn__label--hidden row' : 'row'} style={{ gap: 'var(--s-2)', flexWrap: 'nowrap' }}>
        {Icon && <Icon size={ICON} aria-hidden="true" />}
        {children}
      </span>
      {loading && (
        <span className="btn__spinner" aria-hidden="true">
          <span className="spinner" />
        </span>
      )}
    </button>
  )
}

// ---------------------------------------------------------------- Ô nhập
export function Field({ label, hint, error, children, id: forcedId }) {
  const auto = useId()
  const id = forcedId || auto
  const described = [hint && `${id}-hint`, error && `${id}-err`].filter(Boolean).join(' ') || undefined
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      {cloneElement(children, { id, 'aria-invalid': error ? true : undefined, 'aria-describedby': described })}
      {hint && !error && (
        <span className="field__hint" id={`${id}-hint`}>
          {hint}
        </span>
      )}
      {error && (
        <span className="field__error" id={`${id}-err`} role="alert">
          <AlertCircle size={14} aria-hidden="true" style={{ marginTop: 3, flex: 'none' }} />
          {error}
        </span>
      )}
    </div>
  )
}
export const Input = ({ className = '', ...p }) => <input className={`input ${className}`} {...p} />
export const Textarea = ({ className = '', ...p }) => <textarea className={`textarea ${className}`} {...p} />
export const Select = ({ className = '', ...p }) => <select className={`select ${className}`} {...p} />

/**
 * Ô ngày giờ gõ theo dd/mm/yyyy hh:mm (ô datetime-local gốc hiện theo ngôn ngữ máy, có máy ra mm/dd/yyyy).
 * value/onChange dùng chuỗi "yyyy-mm-ddThh:mm" như datetime-local; gõ sai thì value = ''. Nút lịch mở bộ chọn gốc.
 * dateOnly: chỉ ngày (dd/mm/yyyy), value dạng "yyyy-mm-dd".
 */
export function DateTimeInput({ value, onChange, onBlur, name, className = '', dateOnly = false, ...p }) {
  const picker = useRef()
  const show = (v) => (v ? formatDateTime(dateOnly ? `${v}T00:00` : v).slice(0, dateOnly ? 10 : undefined) : '')
  const parse = (t) => parseDateTime(t)?.slice(0, dateOnly ? 10 : undefined) || ''
  const [text, setText] = useState(show(value))
  useEffect(() => setText(show(value)), [value])
  const emit = (v) => onChange({ target: { name, value: v, type: 'text' } })
  return (
    <span className="row" style={{ flexWrap: 'nowrap', gap: 'var(--s-1)', position: 'relative' }}>
      <input
        {...p}
        className={`input num ${className}`}
        inputMode="numeric"
        placeholder={dateOnly ? 'dd/mm/yyyy' : 'dd/mm/yyyy hh:mm'}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={(e) => {
          const v = parse(text)
          if (v !== value) emit(v)
          else setText(v ? show(v) : text)
          onBlur?.(e)
        }}
      />
      <input
        ref={picker}
        type={dateOnly ? 'date' : 'datetime-local'}
        tabIndex={-1}
        aria-hidden="true"
        value={value || ''}
        onChange={(e) => emit(e.target.value)}
        style={{ position: 'absolute', opacity: 0, width: 1, height: 1, pointerEvents: 'none' }}
      />
      <Button variant="ghost" icon={CalendarDays} aria-label="Chọn trên lịch" onClick={() => picker.current.showPicker?.()} />
    </span>
  )
}

/**
 * Biểu mẫu kiểm tra khi rời ô: validators = {tên: (giá trị, mọi giá trị) => thông báo lỗi | ''}.
 * Lỗi từ backend (ApiError.fields) ghép vào cùng chỗ; dữ liệu đã nhập luôn được giữ khi lỗi.
 */
export function useForm(initial, validators = {}) {
  const [values, setValues] = useState(initial)
  const [touched, setTouched] = useState({})
  const [serverErrors, setServerErrors] = useState({})
  const errorOf = (name, vals = values) => validators[name]?.(vals[name], vals) || ''
  const errors = {}
  for (const name of Object.keys(values)) {
    errors[name] = (touched[name] && errorOf(name)) || serverErrors[name] || ''
  }
  return {
    values,
    errors,
    setValues,
    set: (name, value) => {
      setValues((v) => ({ ...v, [name]: value }))
      setServerErrors((e) => ({ ...e, [name]: '' }))
    },
    bind: (name) => ({
      name,
      value: values[name],
      onChange: (e) => {
        const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value
        setValues((v) => ({ ...v, [name]: value }))
        setServerErrors((er) => ({ ...er, [name]: '' }))
      },
      onBlur: () => setTouched((t) => ({ ...t, [name]: true })),
    }),
    /** Đánh dấu mọi ô đã chạm; trả true nếu hợp lệ. */
    validate: () => {
      setTouched(Object.fromEntries(Object.keys(values).map((k) => [k, true])))
      return Object.keys(values).every((k) => !errorOf(k))
    },
    setServerErrors,
  }
}

/** Độ khó 1-5 sao: có onChange thì chọn được (radio), không thì chỉ hiển thị. */
export function StarRating({ value, onChange, label = 'Độ khó' }) {
  const star = (i, size) => <Star size={size} fill={i <= value ? 'currentColor' : 'none'} data-off={i > value || undefined} aria-hidden="true" />
  if (!onChange) {
    return (
      <span className="stars" role="img" aria-label={`${label} ${value}/5 sao`}>
        {[1, 2, 3, 4, 5].map((i) => <span key={i}>{star(i, 14)}</span>)}
      </span>
    )
  }
  return (
    <span className="stars" role="radiogroup" aria-label={label}>
      {[1, 2, 3, 4, 5].map((i) => (
        <button key={i} type="button" role="radio" aria-checked={i === value} aria-label={`${i} sao`} onClick={() => onChange(i)}>
          {star(i, 22)}
        </button>
      ))}
    </span>
  )
}

// ---------------------------------------------------------------- Thẻ, huy hiệu
export const Card = ({ className = '', as: As = 'div', ...p }) => <As className={`card ${className}`} {...p} />

const VERDICT_ICON = { AC: CheckCircle2, WA: XCircle, TLE: Timer, MLE: MemoryStick, RTE: Bug, CE: FileWarning }

export function VerdictBadge({ verdict, long = false }) {
  if (!verdict) return null
  const Icon = VERDICT_ICON[verdict] || Circle
  return (
    <span className={`badge badge--${verdict}`} title={VERDICT_TEXT[verdict]}>
      <Icon size={14} aria-hidden="true" />
      <span>{verdict}</span>
      {long ? <span>· {VERDICT_TEXT[verdict]}</span> : <span className="sr-only">{VERDICT_TEXT[verdict]}</span>}
    </span>
  )
}

export const STATUS_ICON = { none: Circle, done: CheckCircle2, late: Clock, returned: Undo2, overdue: AlertTriangle }
export function StatusBadge({ status }) {
  const Icon = STATUS_ICON[status.key]
  return (
    <span className={`badge badge--${status.key}`}>
      <Icon size={14} aria-hidden="true" />
      {status.text}
    </span>
  )
}

const JUDGE_TEXT = { PENDING: 'Đang ghi nhận', QUEUED: 'Đang xếp hàng', COMPILING: 'Đang biên dịch', RUNNING: 'Đang chạy' }
export function JudgeBadge({ sub }) {
  if (sub.judge_status === 'JUDGED') return <VerdictBadge verdict={sub.verdict} />
  if (sub.judge_status === 'SYSTEM_ERROR') {
    return (
      <span className="badge badge--WA">
        <AlertCircle size={14} aria-hidden="true" />
        Lỗi hệ thống
      </span>
    )
  }
  return (
    <span className="badge badge--info">
      <Loader2 size={14} aria-hidden="true" className="spin-icon" />
      {JUDGE_TEXT[sub.judge_status] || sub.judge_status}
    </span>
  )
}

// ---------------------------------------------------------------- Hạn nộp
export function useNow(intervalMs = 60_000) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), intervalMs)
    return () => clearInterval(t)
  }, [intervalMs])
  return now
}

export function Deadline({ due, prefix = 'Hạn' }) {
  const now = useNow()
  const r = relativeDeadline(due, now)
  return (
    <time dateTime={due} title={formatExact(due)} className={`deadline deadline--${r.tone}`}>
      <Clock size={12} aria-hidden="true" style={{ verticalAlign: '-1px', marginRight: 4 }} />
      {r.tone === 'over' ? r.text[0].toUpperCase() + r.text.slice(1) : `${prefix} ${r.text}`}
      <span className="sr-only">, lúc {formatExact(due)}</span>
    </time>
  )
}

// ---------------------------------------------------------------- Tải / rỗng / lỗi
export const Skeleton = ({ w = '100%', h = 16, style }) => (
  <span className="skeleton" style={{ width: w, height: h, ...style }} aria-hidden="true" />
)

export function SkeletonCards({ n = 3, h = 128 }) {
  return (
    <div className="grid-cards" aria-busy="true" aria-label="Đang tải">
      {Array.from({ length: n }, (_, i) => (
        <Card key={i}>
          <div className="card__body stack-sm">
            <Skeleton w="60%" h={20} />
            <Skeleton w="40%" />
            <Skeleton h={h - 72} />
          </div>
        </Card>
      ))}
    </div>
  )
}

export function SkeletonRows({ n = 4 }) {
  return (
    <div className="task-list" aria-busy="true" aria-label="Đang tải">
      {Array.from({ length: n }, (_, i) => (
        <Card key={i} className="task">
          <Skeleton w={36} h={36} />
          <div className="stack-sm">
            <Skeleton w="50%" />
            <Skeleton w="30%" h={12} />
          </div>
          <Skeleton w={80} h={22} />
        </Card>
      ))}
    </div>
  )
}

export function EmptyState({ title, text, action }) {
  return (
    <Card className="empty">
      <svg className="empty__art" width="120" height="84" viewBox="0 0 120 84" aria-hidden="true">
        <rect x="18" y="14" width="84" height="62" rx="10" fill="var(--c-surface-2)" stroke="currentColor" strokeWidth="2" />
        <rect x="30" y="6" width="60" height="16" rx="6" fill="var(--c-accent-soft)" stroke="currentColor" strokeWidth="2" />
        <path d="M34 44h52M34 56h32" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
      </svg>
      <p className="empty__title">{title}</p>
      {text && <p className="empty__text">{text}</p>}
      {action}
    </Card>
  )
}

export function ErrorState({ error, onRetry, title = 'Không tải được dữ liệu' }) {
  return (
    <Card className="error-state" role="alert">
      <AlertTriangle className="error-state__icon" size={32} aria-hidden="true" />
      <p className="error-state__title">{title}</p>
      <p className="error-state__text">{error?.message || String(error)}</p>
      {onRetry && (
        <Button variant="secondary" icon={RotateCcw} onClick={onRetry}>
          Thử lại
        </Button>
      )}
    </Card>
  )
}

/** Tải dữ liệu bất đồng bộ: {data, error, loading, reload, setData}. */
export function useAsync(fn, deps) {
  const [state, setState] = useState({ data: undefined, error: null, loading: true })
  const [nonce, setNonce] = useState(0)
  useEffect(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true, error: null }))
    fn().then(
      (data) => alive && setState({ data, error: null, loading: false }),
      (error) => alive && setState({ data: undefined, error, loading: false }),
    )
    return () => {
      alive = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])
  const reload = useCallback(() => setNonce((n) => n + 1), [])
  const setData = useCallback((d) => setState((s) => ({ ...s, data: typeof d === 'function' ? d(s.data) : d })), [])
  return { ...state, reload, setData }
}

// ---------------------------------------------------------------- Toast
const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const close = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), [])
  const toast = useCallback(
    ({ message, tone, action, duration = 4000 }) => {
      const id = Math.random().toString(36).slice(2)
      setToasts((t) => [...t.slice(-2), { id, message, tone, action }])
      setTimeout(() => close(id), duration)
      return id
    },
    [close],
  )
  return (
    <ToastCtx.Provider value={toast}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.tone === 'error' ? 'toast--error' : ''}`}>
            {t.tone === 'error' ? <AlertCircle size={ICON} aria-hidden="true" /> : <Check size={ICON} aria-hidden="true" />}
            <span className="toast__msg">{t.message}</span>
            {t.action && (
              <button
                type="button"
                className="toast__action"
                onClick={() => {
                  t.action.onClick()
                  close(t.id)
                }}
              >
                {t.action.label}
              </button>
            )}
            <button type="button" className="toast__close" aria-label="Đóng thông báo" onClick={() => close(t.id)}>
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

// ---------------------------------------------------------------- Sao chép, tab, hộp thoại
export function CopyButton({ text, label = 'Chép mã', ...props }) {
  const [copied, setCopied] = useState(false)
  const timer = useRef()
  useEffect(() => () => clearTimeout(timer.current), [])
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
    } catch {
      return // trình duyệt chặn clipboard: không báo "Đã chép" sai sự thật
    }
    setCopied(true)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setCopied(false), 2000)
  }
  return (
    <Button variant={copied ? 'success' : 'secondary'} icon={copied ? Check : Copy} onClick={copy} {...props}>
      <span aria-live="polite">{copied ? 'Đã chép' : label}</span>
    </Button>
  )
}

/** Tab có điều hướng bằng phím mũi tên (ARIA tabs). */
export function Tabs({ tabs, value, onChange, label, className = '' }) {
  const refs = useRef({})
  const onKey = (e) => {
    const i = tabs.findIndex((t) => t.value === value)
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
    if (!step) return
    const next = tabs[(i + step + tabs.length) % tabs.length]
    onChange(next.value)
    refs.current[next.value]?.focus()
  }
  return (
    <div className={`tabs ${className}`} role="tablist" aria-label={label} onKeyDown={onKey}>
      {tabs.map((t) => (
        <button
          key={t.value}
          ref={(el) => (refs.current[t.value] = el)}
          type="button"
          role="tab"
          className="tab"
          aria-selected={t.value === value}
          tabIndex={t.value === value ? 0 : -1}
          onClick={() => onChange(t.value)}
        >
          {t.label}
        </button>
      ))}
    </div>
  )
}

/** Hộp thoại dùng <dialog> gốc: tự giữ tiêu điểm bên trong, Esc để đóng. */
export function Dialog({ open, onClose, title, children, footer, onSubmit }) {
  const ref = useRef()
  useEffect(() => {
    const d = ref.current
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby={`${title}-h`}>
      <form
        method="dialog"
        onSubmit={(e) => {
          e.preventDefault()
          onSubmit?.()
        }}
        noValidate
      >
        <div className="dialog__head">
          <h3 id={`${title}-h`}>{title}</h3>
          <Button variant="ghost" icon={X} onClick={onClose} aria-label="Đóng" />
        </div>
        <div className="dialog__body stack">{children}</div>
        {footer && <div className="dialog__foot">{footer}</div>}
      </form>
    </dialog>
  )
}

/** Hiệu ứng mừng nhỏ, một lần; tôn trọng prefers-reduced-motion (CSS ẩn hẳn). */
export function Celebrate({ onDone }) {
  const [pieces] = useState(() =>
    Array.from({ length: 36 }, (_, i) => ({
      left: `${Math.random() * 100}%`,
      dx: `${(Math.random() - 0.5) * 240}px`,
      rot: `${Math.random() * 720}deg`,
      delay: `${Math.random() * 300}ms`,
      color: ['var(--c-class-0)', 'var(--c-accent)', 'var(--c-class-1)', 'var(--c-class-2)', 'var(--c-class-3)'][i % 5],
    })),
  )
  useEffect(() => {
    const t = setTimeout(onDone, 2000)
    return () => clearTimeout(t)
  }, [onDone])
  return (
    <div className="celebrate" aria-hidden="true">
      {pieces.map((p, i) => (
        <span
          key={i}
          className="celebrate__piece"
          style={{ left: p.left, background: p.color, animationDelay: p.delay, '--dx': p.dx, '--rot': p.rot }}
        />
      ))}
    </div>
  )
}
