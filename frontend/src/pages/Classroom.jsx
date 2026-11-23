import { BarChart3, PartyPopper, Plus, RefreshCw, Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import {
  Button, Card, Celebrate, CopyButton, EmptyState, ErrorState, ICON, Skeleton, SkeletonRows, Tabs, useAsync,
  useToast,
} from '../components/ui.jsx'
import { classColor, formatShort, store } from '../lib/format.js'
import Attendance from '../components/Attendance.jsx'
import ClassFeed from '../components/ClassFeed.jsx'
import GradePanel from '../components/GradePanel.jsx'
import { ScheduleCard } from '../components/Schedule.jsx'
import { ClassCodes, GroupRow } from './Home.jsx'

/** group: assignment chứa trang hiện tại ({id, title}), hiện thêm một bậc trong đường dẫn. */
export function ClassHeader({ room, children, current, group = room.group }) {
  return (
    <div className="page-head">
      <div className="page-head__title class-banner" style={{ '--class-color': classColor(room.id) }}>
        <nav className="crumbs" aria-label="Đường dẫn">
          <Link to="/">Trang chủ</Link>
          <span aria-hidden="true">/</span>
          {current ? <Link to={`/lop/${room.id}`}>{room.name}</Link> : <span aria-current="page">{room.name}</span>}
          {current && group && (
            <>
              <span aria-hidden="true">/</span>
              <Link to={`/lop/${room.id}/assignment/${group.id}`}>{group.title}</Link>
            </>
          )}
          {current && (
            <>
              <span aria-hidden="true">/</span>
              <span aria-current="page">{current}</span>
            </>
          )}
        </nav>
        <h1>{current || room.name}</h1>
        <p className="muted small">
          <ClassCodes room={room} /> · Học kỳ {room.semester}
          {room.status === 'ARCHIVED' && ' · Đã lưu trữ'}
        </p>
      </div>
      {children && <div className="row">{children}</div>}
    </div>
  )
}

export function HeaderSkeleton() {
  return (
    <div className="page-head" aria-hidden="true">
      <div className="stack-sm" style={{ width: '50%' }}>
        <Skeleton w="30%" h={14} />
        <Skeleton w="70%" h={32} />
        <Skeleton w="40%" h={14} />
      </div>
    </div>
  )
}

export default function Classroom() {
  const { id } = useParams()
  const { user } = useAuth()
  const q = useAsync(async () => {
    const [room, groups] = await Promise.all([api.get(`/classrooms/${id}`), api.get(`/classrooms/${id}/groups`)])
    return { room, groups }
  }, [id])

  if (q.loading) {
    return (
      <div className="page">
        <HeaderSkeleton />
        <SkeletonRows n={4} />
      </div>
    )
  }
  if (q.error) {
    return (
      <div className="page">
        <ErrorState error={q.error} onRetry={q.reload} />
      </div>
    )
  }
  return user.role === 'LECTURER' ? <LecturerClass {...q.data} setRoom={(room) => q.setData((d) => ({ ...d, room }))} /> : <StudentClass {...q.data} />
}

function StudentClass({ room, groups }) {
  const [tab, setTab] = useState('feed')
  const assignments = groups.flatMap((g) => g.items) // từng bài, để mừng khi nộp đủ
  const done = assignments.filter((a) => a.business_status !== 'NOT_TURNED_IN').length
  const allDone = assignments.length > 0 && done === assignments.length
  const key = `celebrated:class:${room.id}:${assignments.length}`
  const [party, setParty] = useState(() => allDone && !store.get(key) && store.get('pref:celebrate', true))
  return (
    <div className="page">
      <ClassHeader room={room} />
      <div className="two-col">
        <div>
          <ScheduleCard room={room} />
          {party && (
            <Celebrate
              onDone={() => {
                store.set(key, true)
                setParty(false)
              }}
            />
          )}
          {allDone && (
            <div className="notice notice--success" style={{ marginBottom: 'var(--s-4)' }}>
              <PartyPopper size={ICON} aria-hidden="true" />
              <span>
                Bạn đã nộp đủ <strong className="num">{done}/{assignments.length}</strong> bài của lớp này. Làm tốt lắm!
              </span>
            </div>
          )}
          <Tabs
            label="Nội dung lớp"
            value={tab}
            onChange={setTab}
            tabs={[
              { value: 'feed', label: 'Bảng tin' },
              { value: 'assignments', label: `Bài tập (${groups.length})` },
            ]}
          />
          <div style={{ marginTop: 'var(--s-4)' }} role="tabpanel">
            {tab === 'feed' ? (
              <ClassFeed room={room} />
            ) : groups.length === 0 ? (
              <EmptyState title="Lớp chưa có bài tập nào" text="Khi giảng viên giao assignment, assignment sẽ hiện ở đây kèm hạn nộp." />
            ) : (
              <div className="task-list">
                {groups.map((g) => (
                  <GroupRow key={g.id} g={g} />
                ))}
              </div>
            )}
          </div>
        </div>
        <aside aria-label="Bảng điểm của bạn">
          <GradePanel room={room} />
        </aside>
      </div>
    </div>
  )
}

function LecturerClass({ room, groups, setRoom }) {
  const [tab, setTab] = useState('feed')
  const [regenerating, setRegenerating] = useState(false)
  const toast = useToast()
  const regenerate = async () => {
    setRegenerating(true)
    try {
      const r = await api.post(`/classrooms/${room.id}/join-code`)
      setRoom(r)
      toast({ message: `Đã đổi mã tham gia thành ${r.join_code}. Mã cũ không dùng được nữa.` })
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    } finally {
      setRegenerating(false)
    }
  }
  return (
    <div className="page">
      <ClassHeader room={room}>
        <Link className="btn btn--secondary" to={`/lop/${room.id}/thong-ke`}>
          <BarChart3 size={ICON} aria-hidden="true" /> Thống kê điểm
        </Link>
        <Link className="btn btn--primary" to={`/lop/${room.id}/bai-moi`}>
          <Plus size={ICON} aria-hidden="true" /> Giao assignment mới
        </Link>
      </ClassHeader>
      <Card style={{ marginBottom: 'var(--s-6)' }}>
        <div className="card__body row row--between">
          <div className="stack-sm" style={{ gap: 2 }}>
            <span className="small muted">Mã tham gia lớp</span>
            <span className="mono num" style={{ fontSize: 'var(--fs-24)', fontWeight: 'var(--fw-semibold)', letterSpacing: '0.12em' }}>
              {room.join_code}
            </span>
          </div>
          <div className="row">
            <CopyButton text={room.join_code} />
            <Button variant="ghost" icon={RefreshCw} loading={regenerating} onClick={regenerate}>
              Đổi mã
            </Button>
          </div>
        </div>
      </Card>
      <ScheduleCard room={room} setRoom={setRoom} lecturer />
      <Tabs
        label="Nội dung lớp"
        value={tab}
        onChange={setTab}
        tabs={[
          { value: 'feed', label: 'Bảng tin' },
          { value: 'assignments', label: `Bài tập (${groups.length})` },
          { value: 'attendance', label: 'Điểm danh' },
          { value: 'students', label: 'Sinh viên' },
        ]}
      />
      <div style={{ marginTop: 'var(--s-4)' }} role="tabpanel">
        {tab === 'feed' ? (
          <ClassFeed room={room} />
        ) : tab === 'attendance' ? (
          <Attendance room={room} />
        ) : tab === 'assignments' ? (
          groups.length === 0 ? (
            <EmptyState
              title="Lớp chưa có bài tập nào"
              text="Giao bài lập trình (chấm tự động bằng test case), bài Toán (mỗi sinh viên một đề) hoặc bài nộp tệp."
              action={
                <Link className="btn btn--primary" to={`/lop/${room.id}/bai-moi`}>
                  <Plus size={ICON} aria-hidden="true" /> Giao assignment mới
                </Link>
              }
            />
          ) : (
            <div className="task-list">
              {groups.map((g) => (
                <GroupRow key={g.id} g={g} lecturer />
              ))}
            </div>
          )
        ) : (
          <Roster roomId={room.id} />
        )}
      </div>
    </div>
  )
}

function Roster({ roomId }) {
  const q = useAsync(() => api.get(`/classrooms/${roomId}/students`), [roomId])
  if (q.loading) return <SkeletonRows n={3} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  if (q.data.length === 0) {
    return <EmptyState title="Chưa có sinh viên nào vào lớp" text="Gửi mã tham gia ở trên cho sinh viên để họ tự vào lớp." />
  }
  return (
    <div className="table-wrap">
      <table className="table">
        <caption className="sr-only">Danh sách sinh viên</caption>
        <thead>
          <tr>
            <th scope="col">MSSV</th>
            <th scope="col">Họ và tên</th>
            <th scope="col">Email</th>
            <th scope="col">Vào lớp</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          {q.data.map((s) => (
            <tr key={s.student_id}>
              <td className="mono num">{s.mssv}</td>
              <td>{s.full_name}</td>
              <td className="muted">{s.email}</td>
              <td className="num">{formatShort(s.joined_at)}</td>
              <td>
                {s.status === 'ACTIVE' ? (
                  <span className="badge badge--done">
                    <Users size={14} aria-hidden="true" /> Đang học
                  </span>
                ) : (
                  <span className="badge badge--none">Đã rời lớp</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
