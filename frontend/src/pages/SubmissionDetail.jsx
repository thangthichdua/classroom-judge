import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import CodeEditor from '../components/CodeEditor.jsx'
import JudgeResult from '../components/JudgeResult.jsx'
import { PageSkeleton } from '../components/Layout.jsx'
import { Card, ErrorState, useAsync, VerdictBadge } from '../components/ui.jsx'
import { formatExact, LANG_LABEL } from '../lib/format.js'
import { isTerminal } from '../lib/judge.js'
import { ClassHeader } from './Classroom.jsx'

export default function SubmissionDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const q = useAsync(async () => {
    const sub = await api.get(`/submissions/${id}`)
    const a = await api.get(`/assignments/${sub.assignment_id}`)
    const room = await api.get(`/classrooms/${a.classroom_id}`)
    let student = null
    if (user.role === 'LECTURER') {
      const roster = await api.get(`/classrooms/${room.id}/students`)
      student = roster.find((s) => s.student_id === sub.student_id)
    }
    return { sub, a, room, student }
  }, [id])

  // Đang chấm dở: hỏi lại mỗi 2 giây (trang xem lại, không cần WebSocket)
  const { setData } = q
  const pending = q.data && !isTerminal(q.data.sub.judge_status)
  useEffect(() => {
    if (!pending) return
    const t = setInterval(() => api.get(`/submissions/${id}`).then((sub) => setData((d) => ({ ...d, sub })), () => {}), 2000)
    return () => clearInterval(t)
  }, [pending, id, setData])

  if (q.loading) return <PageSkeleton />
  if (q.error) {
    return (
      <div className="page">
        <ErrorState error={q.error} onRetry={q.reload} />
      </div>
    )
  }
  const { sub, a, room, student } = q.data
  const state = { sub, status: sub.judge_status, done: sub.tests.length, total: sub.tests.length }
  return (
    <div className="page stack-lg">
      <ClassHeader room={room} current={`${a.title} · lần nộp ${sub.attempt_no}`} />
      <div className="row">
        <Link to={`/bai/${a.id}`}>← Về bài tập</Link>
        {student && (
          <span className="small">
            <strong>{student.full_name}</strong> <span className="mono muted">{student.mssv}</span>
          </span>
        )}
        <span className="small muted">Nộp lúc {formatExact(sub.submitted_at)}</span>
      </div>
      {a.type === 'CODING' ? (
        <>
          <Card style={{ overflow: 'hidden' }}>
            <JudgeResult state={state} maxScore={a.max_score} animate={false} />
          </Card>
          <section aria-label="Mã nguồn">
            <h2 className="section-title">Mã nguồn ({LANG_LABEL[sub.language]})</h2>
            <Card style={{ overflow: 'hidden', height: 420 }}>
              <CodeEditor value={sub.source_code || ''} language={sub.language} readOnly label="Mã nguồn đã nộp (chỉ đọc)" />
            </Card>
          </section>
        </>
      ) : (
        <Card>
          <div className="card__body row">
            <span>Đáp án:</span>
            <code style={{ fontSize: 'var(--fs-20)' }}>{sub.answer_text}</code>
            <VerdictBadge verdict={sub.verdict} long />
            <span className="mono num">
              {sub.auto_score} / {Number(a.max_score)} điểm
            </span>
          </div>
        </Card>
      )}
    </div>
  )
}
