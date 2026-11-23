// Một assignment (kiểu Teams): thông tin chung, hạn nộp, tổng điểm và các bài bên trong.
import { Trash2 } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { PageSkeleton } from '../components/Layout.jsx'
import { Button, Card, Deadline, ErrorState, StatusBadge, useAsync, useToast } from '../components/ui.jsx'
import { formatExact } from '../lib/format.js'
import { ClassHeader } from './Classroom.jsx'
import { groupStatus, TaskRow } from './Home.jsx'

export default function AssignmentGroup() {
  const { id, gid } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const q = useAsync(async () => {
    const [room, g] = await Promise.all([api.get(`/classrooms/${id}`), api.get(`/classrooms/${id}/groups/${gid}`)])
    return { room, g }
  }, [id, gid])
  if (q.loading) return <PageSkeleton />
  if (q.error) {
    return (
      <div className="page">
        <ErrorState error={q.error} onRetry={q.reload} />
      </div>
    )
  }
  const { room, g } = q.data
  const lecturer = user.role === 'LECTURER'
  const done = g.items.filter((a) => a.business_status !== 'NOT_TURNED_IN').length
  const remove = async () => {
    if (!window.confirm(`Xóa assignment "${g.title}" cùng ${g.items.length} bài bên trong?`)) return
    try {
      await api.del(`/classrooms/${room.id}/groups/${g.id}`)
      toast({ message: `Đã xóa assignment "${g.title}"` })
      navigate(`/lop/${room.id}`)
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  return (
    <div className="page">
      <ClassHeader room={room} current={g.title}>
        {lecturer && (
          <Button variant="ghost" icon={Trash2} onClick={remove}>
            Xóa assignment
          </Button>
        )}
      </ClassHeader>
      <Card style={{ marginBottom: 'var(--s-6)' }}>
        <div className="card__body stack">
          {g.description && <p className="post__content">{g.description}</p>}
          <dl className="group-facts">
            <div>
              <dt>Hạn nộp</dt>
              <dd className="num">{formatExact(g.due_at)} · <Deadline due={g.due_at} prefix="" /></dd>
            </div>
            <div>
              <dt>Hạn đóng</dt>
              <dd className="num">{formatExact(g.close_at)}</dd>
            </div>
            <div>
              <dt>Tổng điểm</dt>
              <dd className="num">{Number(g.total_score)}</dd>
            </div>
            {!lecturer && (
              <div>
                <dt>Đã nộp</dt>
                <dd className="row" style={{ gap: 'var(--s-2)' }}>
                  <span className="num">{done}/{g.items.length} bài</span>
                  <StatusBadge status={groupStatus(g)} />
                </dd>
              </div>
            )}
          </dl>
        </div>
      </Card>
      <h2 className="section-title">Các bài trong assignment ({g.items.length})</h2>
      <div className="task-list">
        {g.items.map((a) => (
          <TaskRow key={a.id} a={a} lecturer={lecturer} />
        ))}
      </div>
    </div>
  )
}
