import { LogIn, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { Brand, PageSkeleton } from '../components/Layout.jsx'
import { Button, Card, Field, Input, useForm } from '../components/ui.jsx'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const required = (label) => (v) => (String(v ?? '').trim() ? '' : `Vui lòng nhập ${label}`)
const email = (v) => (!v.trim() ? 'Vui lòng nhập email' : EMAIL.test(v.trim()) ? '' : 'Email chưa đúng dạng, ví dụ ten@sis.hust.edu.vn')

function AuthShell({ title, subtitle, children, footer }) {
  return (
    <main className="auth-page" id="main">
      <div className="auth-card">
        <div className="auth-card__head">
          <Brand />
          <h1 style={{ fontSize: 'var(--fs-24)' }}>{title}</h1>
          <p className="muted">{subtitle}</p>
        </div>
        <Card>
          <div className="card__body">{children}</div>
        </Card>
        <p className="small muted" style={{ textAlign: 'center', marginTop: 'var(--s-4)' }}>
          {footer}
        </p>
      </div>
    </main>
  )
}

export function Login() {
  const { user, login, expired } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const form = useForm({ email: '', password: '' }, { email, password: required('mật khẩu') })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (user === undefined) return <PageSkeleton />
  if (user) return <Navigate to={location.state?.from || '/'} replace />

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (!form.validate()) return
    setBusy(true)
    try {
      await login(form.values.email.trim(), form.values.password)
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <AuthShell
      title="Đăng nhập"
      subtitle="Dùng email trường để vào lớp và nộp bài"
      footer={
        <>
          Sinh viên chưa có tài khoản? <Link to="/dang-ky">Đăng ký</Link>
        </>
      }
    >
      <form className="stack" onSubmit={submit} noValidate>
        {expired && <div className="notice notice--warn">Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.</div>}
        {error && (
          <div className="notice notice--error" role="alert">
            {error}
          </div>
        )}
        <Field label="Email" error={form.errors.email}>
          <Input type="email" autoComplete="username" autoFocus {...form.bind('email')} />
        </Field>
        <Field label="Mật khẩu" error={form.errors.password}>
          <Input type="password" autoComplete="current-password" {...form.bind('password')} />
        </Field>
        <Button type="submit" size="lg" icon={LogIn} loading={busy}>
          Đăng nhập
        </Button>
      </form>
    </AuthShell>
  )
}

export function Register() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const form = useForm(
    { full_name: '', email: '', mssv: '', admin_class: '', password: '', confirm: '' },
    {
      full_name: required('họ và tên'),
      email,
      mssv: (v) => (/^\d{8,10}$/.test(v.trim()) ? '' : 'MSSV gồm 8 đến 10 chữ số, ví dụ 20237388'),
      password: (v) => (v.length >= 8 ? '' : 'Mật khẩu cần ít nhất 8 ký tự'),
      confirm: (v, all) => (v === all.password ? '' : 'Hai mật khẩu chưa khớp'),
    },
  )
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (user === undefined) return <PageSkeleton />
  if (user) return <Navigate to="/" replace />

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (!form.validate()) return
    setBusy(true)
    const { confirm, admin_class, ...body } = form.values
    try {
      await api.post('/auth/register', {
        ...body,
        full_name: body.full_name.trim(),
        email: body.email.trim(),
        mssv: body.mssv.trim(),
        admin_class: admin_class.trim() || null,
      })
      await login(body.email.trim(), body.password)
      navigate('/', { replace: true })
    } catch (err) {
      form.setServerErrors(err.fields || {})
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <AuthShell
      title="Tạo tài khoản sinh viên"
      subtitle="Tài khoản giảng viên do nhà trường cấp"
      footer={
        <>
          Đã có tài khoản? <Link to="/dang-nhap">Đăng nhập</Link>
        </>
      }
    >
      <form className="stack" onSubmit={submit} noValidate>
        {error && (
          <div className="notice notice--error" role="alert">
            {error}
          </div>
        )}
        <Field label="Họ và tên" error={form.errors.full_name}>
          <Input autoComplete="name" autoFocus {...form.bind('full_name')} />
        </Field>
        <Field label="Email" error={form.errors.email}>
          <Input type="email" autoComplete="email" {...form.bind('email')} />
        </Field>
        <div className="form-grid">
          <Field label="MSSV" error={form.errors.mssv}>
            <Input inputMode="numeric" {...form.bind('mssv')} />
          </Field>
          <Field label="Lớp hành chính (không bắt buộc)" error={form.errors.admin_class}>
            <Input {...form.bind('admin_class')} placeholder="Toán Tin 01" />
          </Field>
        </div>
        <Field label="Mật khẩu" hint="Ít nhất 8 ký tự" error={form.errors.password}>
          <Input type="password" autoComplete="new-password" {...form.bind('password')} />
        </Field>
        <Field label="Nhập lại mật khẩu" error={form.errors.confirm}>
          <Input type="password" autoComplete="new-password" {...form.bind('confirm')} />
        </Field>
        <Button type="submit" size="lg" icon={UserPlus} loading={busy}>
          Tạo tài khoản
        </Button>
      </form>
    </AuthShell>
  )
}
