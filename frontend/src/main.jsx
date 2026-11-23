import { lazy, StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import './styles/tokens.css'
import './styles/base.css'
import { AuthProvider } from './auth.jsx'
import Layout, { PageSkeleton } from './components/Layout.jsx'
import { ToastProvider } from './components/ui.jsx'
import { Login, Register } from './pages/Auth.jsx'
import Home from './pages/Home.jsx'
import NotFound from './pages/NotFound.jsx'

// Màn hình nặng (Monaco, KaTeX) tách gói riêng: trang đăng nhập và trang chủ tải nhanh
const Classroom = lazy(() => import('./pages/Classroom.jsx'))
const Assignment = lazy(() => import('./pages/Assignment.jsx'))
const CreateAssignment = lazy(() => import('./pages/CreateAssignment.jsx'))
const AssignmentGroup = lazy(() => import('./pages/AssignmentGroup.jsx'))
const SubmissionDetail = lazy(() => import('./pages/SubmissionDetail.jsx'))
const Stats = lazy(() => import('./pages/Stats.jsx'))
const Bank = lazy(() => import('./pages/Bank.jsx'))
const Styleguide = lazy(() => import('./pages/Styleguide.jsx'))

const router = createBrowserRouter([
  { path: '/dang-nhap', element: <Login /> },
  { path: '/dang-ky', element: <Register /> },
  {
    path: '/styleguide',
    element: (
      <Suspense fallback={<PageSkeleton />}>
        <Styleguide />
      </Suspense>
    ),
  },
  {
    element: <Layout />,
    children: [
      { path: '/', element: <Home /> },
      { path: '/lop/:id', element: <Classroom /> },
      { path: '/lop/:id/bai-moi', element: <CreateAssignment /> },
      { path: '/lop/:id/assignment/:gid', element: <AssignmentGroup /> },
      { path: '/lop/:id/thong-ke', element: <Stats /> },
      { path: '/ngan-hang-de', element: <Bank /> },
      { path: '/bai/:id', element: <Assignment /> },
      { path: '/bai-nop/:id', element: <SubmissionDetail /> },
      { path: '*', element: <NotFound /> },
    ],
  },
])

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ToastProvider>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </ToastProvider>
  </StrictMode>,
)
