// Cột bảng điểm của sinh viên trong trang lớp: mọi mục ẩn sẵn, bấm từng mục để hiện, hoặc hiện toàn bộ.
import { Eye, EyeOff, Table2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api.js'
import { GRADE_ITEMS, showScore } from '../lib/grades.js'
import { Button, Card, ErrorState, ICON, Skeleton, useAsync } from './ui.jsx'

export default function GradePanel({ room }) {
  const q = useAsync(() => api.get(`/classrooms/${room.id}/grades`), [room.id])
  const [shown, setShown] = useState(() => new Set())
  const all = shown.size === GRADE_ITEMS.length
  const toggle = (k) => setShown((s) => {
    const n = new Set(s)
    if (n.has(k)) n.delete(k)
    else n.add(k)
    return n
  })
  return (
    <Card className="grade-panel">
      <div className="card__body stack">
        <div className="row row--between">
          <h2 className="section-title" style={{ margin: 0 }}>
            <Table2 size={ICON} aria-hidden="true" /> Bảng điểm
          </h2>
          <Button variant="ghost" size="sm" icon={all ? EyeOff : Eye} onClick={() => setShown(all ? new Set() : new Set(GRADE_ITEMS.map((i) => i.k)))}>
            {all ? 'Ẩn toàn bộ' : 'Hiện toàn bộ'}
          </Button>
        </div>
        {q.loading ? (
          <Skeleton h={220} />
        ) : q.error ? (
          <ErrorState error={q.error} onRetry={q.reload} />
        ) : (
          <Rows data={q.data} shown={shown} toggle={toggle} />
        )}
      </div>
    </Card>
  )
}

function Rows({ data, shown, toggle }) {
  const { scheme, rows, sessions } = data
  const me = rows[0]
  if (!me) return <p className="small muted">Chưa có bảng điểm.</p>
  const att = me.attendance
  return (
    <ul className="grade-list">
      {GRADE_ITEMS.map((i) => {
        const open = shown.has(i.k)
        return (
          <li key={i.k} className={`grade-list__row${i.k === 'hp' ? ' grade-list__row--final' : ''}`}>
            <span className="grade-list__label">
              {i.label}
              {open && i.k === 'dd' && sessions > 0 && (
                <span className="tiny muted num">có mặt {att.present + att.late}/{sessions} buổi{att.absent ? `, vắng ${att.absent}` : ''}</span>
              )}
            </span>
            <span className="grade-list__value num" aria-live="polite">
              {open ? (
                <>
                  <strong>{showScore(me[i.k])}</strong>
                  <span className="muted">/{showScore(scheme[`max_${i.k}`])}</span>
                </>
              ) : (
                <span className="muted" aria-label="Đang ẩn">•••</span>
              )}
            </span>
            <Button
              variant="ghost"
              size="sm"
              icon={open ? EyeOff : Eye}
              aria-label={`${open ? 'Ẩn' : 'Hiện'} mục ${i.label.toLowerCase()}`}
              aria-pressed={open}
              onClick={() => toggle(i.k)}
            />
          </li>
        )
      })}
    </ul>
  )
}
