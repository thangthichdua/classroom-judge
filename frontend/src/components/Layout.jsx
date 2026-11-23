import { CheckCheck, Database, LogOut, WifiOff } from 'lucide-react'
import { Suspense } from 'react'
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import { useReconnecting } from '../lib/live.js'
import { Button, ICON, Skeleton } from './ui.jsx'

export function Brand() {
  return (
    <Link to="/" className="brand">
      <span className="brand__mark" aria-hidden="true">
        <CheckCheck size={ICON} />
      </span>
      <span className="brand__text">Chấm bài tự động</span>
    </Link>
  )
}

export function PageSkeleton() {
  return (
    <div className="page stack" aria-busy="true" aria-label="Đang tải trang">
      <Skeleton w="40%" h={32} />
      <Skeleton w="25%" />
      <Skeleton h={160} />
    </div>
  )
}

function ConnectionBanner() {
  const reconnecting = useReconnecting()
  if (!reconnecting) return null
  return (
    <div className="conn-banner" role="status">
      <WifiOff size={14} aria-hidden="true" />
      Đang kết nối lại… Kết quả chấm vẫn được cập nhật theo chu kỳ, không bị mất.
    </div>
  )
}

/** Khung trang cho người đã đăng nhập; chưa đăng nhập thì chuyển tới trang đăng nhập rồi quay lại. */
export default function Layout() {
  const { user, logout } = useAuth()
  const location = useLocation()
  if (user === undefined) return <PageSkeleton />
  if (user === null) return <Navigate to="/dang-nhap" replace state={{ from: location.pathname }} />
  return (
    <>
      <a className="skip-link" href="#main">
        Bỏ qua thanh điều hướng
      </a>
      <header className="app-header">
        <div className="app-header__inner">
          <Brand />
          <span className="app-header__spacer" />
          {user.role === 'LECTURER' && (
            <Link to="/ngan-hang-de" className="btn btn--ghost btn--sm">
              <Database size={ICON} aria-hidden="true" /> <span className="hide-sm">Ngân hàng đề</span>
            </Link>
          )}
          <span className="user-chip">
            <span>
              {user.full_name}
              <span className="tiny"> · {user.role === 'LECTURER' ? 'Giảng viên' : 'Sinh viên'}</span>
            </span>
          </span>
          <Button variant="ghost" size="sm" icon={LogOut} onClick={logout}>
            Đăng xuất
          </Button>
        </div>
      </header>
      <ConnectionBanner />
      <main id="main" tabIndex={-1}>
        <Suspense fallback={<PageSkeleton />}>
          <Outlet />
        </Suspense>
      </main>
    </>
  )
}
