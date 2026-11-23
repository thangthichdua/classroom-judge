import { lazy } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { ErrorState, useAsync } from '../components/ui.jsx'
import { PageSkeleton } from '../components/Layout.jsx'
import AlgebraProblem from './AlgebraProblem.jsx'
import FileAssignment from './FileAssignment.jsx'

// Monaco chỉ tải khi mở bài lập trình
const CodingWorkspace = lazy(() => import('./CodingWorkspace.jsx'))
const ManageAssignment = lazy(() => import('./ManageAssignment.jsx'))

export default function Assignment() {
  const { id } = useParams()
  const { user } = useAuth()
  const q = useAsync(async () => {
    const a = await api.get(`/assignments/${id}`)
    const [room, group] = await Promise.all([
      api.get(`/classrooms/${a.classroom_id}`),
      api.get(`/classrooms/${a.classroom_id}/groups/${a.group_id}`).catch(() => null), // chỉ để hiện đường dẫn
    ])
    return { a, room: group ? { ...room, group: { id: group.id, title: group.title } } : room }
  }, [id])

  if (q.loading) return <PageSkeleton />
  if (q.error) {
    return (
      <div className="page">
        <ErrorState error={q.error} onRetry={q.reload} />
      </div>
    )
  }
  const { a, room } = q.data
  if (user.role === 'LECTURER') return <ManageAssignment a={a} room={room} />
  if (a.type === 'CODING') return <CodingWorkspace a={a} room={room} />
  if (a.type === 'ALGEBRA') return <AlgebraProblem a={a} room={room} />
  return <FileAssignment a={a} room={room} />
}
