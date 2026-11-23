import { BarChart3, CheckCircle2, Grid3x3, Timer, Users } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api.js'
import Gradebook from '../components/Gradebook.jsx'
import { Card, EmptyState, ErrorState, ICON, Skeleton, STATUS_ICON, Tabs, useAsync, VerdictBadge } from '../components/ui.jsx'
import { submissionStatus, TYPE_LABEL } from '../lib/format.js'
import { VERDICT_TEXT } from '../lib/judge.js'
import { pct, summarize } from '../lib/stats.js'
import { ClassHeader, HeaderSkeleton } from './Classroom.jsx'

const VERDICTS = ['AC', 'WA', 'TLE', 'MLE', 'RTE', 'CE']

export default function Stats() {
  const { id } = useParams()
  const [tab, setTab] = useState('grades')
  const q = useAsync(async () => {
    const [room, g] = await Promise.all([api.get(`/classrooms/${id}`), api.get(`/classrooms/${id}/gradebook`)])
    return { room, g }
  }, [id])

  if (q.loading) {
    return (
      <div className="page stack-lg" aria-busy="true">
        <HeaderSkeleton />
        <div className="stat-tiles">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} h={96} />
          ))}
        </div>
        <Skeleton h={240} />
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
  const { room, g } = q.data
  return (
    <div className="page stack-lg">
      <ClassHeader room={room} current="Thống kê điểm" />
      <div>
        <Tabs
          label="Thống kê điểm"
          value={tab}
          onChange={setTab}
          tabs={[
            { value: 'grades', label: 'Bảng điểm' },
            { value: 'assignments', label: 'Thống kê bài tập' },
          ]}
        />
        <div style={{ marginTop: 'var(--s-4)' }} role="tabpanel">
          {tab === 'grades' ? <Gradebook room={room} /> : <AssignmentStats room={room} g={g} />}
        </div>
      </div>
    </div>
  )
}

/** Thống kê theo bài tập: tỷ lệ nộp, phán quyết, phân bố điểm, ma trận sinh viên × bài. */
function AssignmentStats({ room, g }) {
  if (!g.assignments.length || !g.students.length) {
    return (
      <EmptyState
        title={g.students.length ? 'Lớp chưa có bài tập nào' : 'Lớp chưa có sinh viên nào'}
        text="Thống kê sẽ có khi lớp có sinh viên và bài tập đã giao."
        action={<Link className="btn btn--primary" to={`/lop/${room.id}`}>Về trang lớp</Link>}
      />
    )
  }
  const s = summarize(g)
  const totalCells = g.cells.length
  const totalVerdicts = VERDICTS.reduce((n, v) => n + (g.verdicts[v] || 0), 0)
  const maxBin = Math.max(1, ...s.bins)

  return (
    <div className="stack-lg">
      <div className="stat-tiles">
        <Tile icon={Users} value={g.students.length} label="sinh viên đang học" />
        <Tile icon={CheckCircle2} value={`${pct(s.submitted, totalCells)}%`} label={`lượt bài đã nộp (${s.submitted}/${totalCells})`} />
        <Tile icon={Timer} value={`${pct(s.onTime, s.submitted)}%`} label="bài nộp đúng hạn" />
        <Tile icon={BarChart3} value={s.average == null ? '–' : s.average.toFixed(2)} label="điểm trung bình (thang 10)" />
      </div>

      <div className="two-col two-col--even">
        <Card>
          <div className="card__body stack">
            <h2 className="section-title">Phân bố phán quyết ({totalVerdicts} lần nộp)</h2>
            <div className="bars">
              {VERDICTS.map((v) => (
                <div key={v} className="bar-row">
                  <VerdictBadge verdict={v} />
                  <div className="bar-track" title={VERDICT_TEXT[v]}>
                    <div className="bar-fill" style={{ '--w': `${pct(g.verdicts[v] || 0, totalVerdicts)}%`, '--bar': `var(--c-${v.toLowerCase()})` }} />
                  </div>
                  <span className="mono num right">{g.verdicts[v] || 0}</span>
                </div>
              ))}
            </div>
          </div>
        </Card>
        <Card>
          <div className="card__body stack">
            <h2 className="section-title">Phân bố điểm ({s.graded} bài có điểm, thang 10)</h2>
            <div className="histogram" role="img" aria-label={`Số bài theo khoảng điểm: ${s.bins.map((n, i) => `${i} đến ${i + 1}: ${n}`).join('; ')}`}>
              {s.bins.map((n, i) => (
                <div key={i} className="histogram__col">
                  <span className="tiny num">{n || ''}</span>
                  <div className="histogram__track">
                    <div className="histogram__bar" style={{ '--h': `${(100 * n) / maxBin}%` }} />
                  </div>
                  <span className="histogram__label num">{i}–{i + 1}</span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <div className="card__body stack">
          <h2 className="section-title">Tỷ lệ nộp đúng hạn theo bài</h2>
          <div className="legend">
            <span><span className="legend__swatch" style={{ background: 'var(--c-st-done)' }} />Đúng hạn</span>
            <span><span className="legend__swatch" style={{ background: 'var(--c-accent)' }} />Nộp trễ</span>
            <span><span className="legend__swatch" style={{ background: 'var(--c-border-strong)' }} />Chưa nộp</span>
          </div>
          <div className="bars">
            {s.perAssignment.map(({ a, total, onTime, late, missing }) => (
              <div key={a.id} className="bar-row bar-row--wide">
                <Link to={`/bai/${a.id}`} className="small" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {a.title}
                </Link>
                <div className="stacked" role="img" aria-label={`${a.title}: ${onTime} đúng hạn, ${late} trễ, ${missing} chưa nộp`}>
                  <span style={{ width: `${pct(onTime, total)}%`, background: 'var(--c-st-done)' }} />
                  <span style={{ width: `${pct(late, total)}%`, background: 'var(--c-accent)' }} />
                  <span style={{ width: `${pct(missing, total)}%`, background: 'var(--c-border-strong)' }} />
                </div>
                <span className="small num muted">
                  {onTime} đúng · {late} trễ · {missing} chưa
                </span>
              </div>
            ))}
          </div>
        </div>
      </Card>

      <section aria-labelledby="mx-h" className="stack">
        <h2 className="section-title" id="mx-h">
          <Grid3x3 size={ICON} aria-hidden="true" /> Bảng sinh viên × bài tập
        </h2>
        <div className="legend">
          {[['done', 'Đã nộp'], ['late', 'Nộp trễ'], ['returned', 'Đã trả bài'], ['none', 'Chưa nộp'], ['overdue', 'Quá hạn chưa nộp']].map(([k, t]) => (
            <span key={k}><span className="legend__swatch" style={{ background: `var(--c-st-${k})` }} />{t}</span>
          ))}
        </div>
        <div className="table-wrap">
          <table className="table matrix">
            <caption className="sr-only">Điểm và trạng thái nộp của từng sinh viên ở từng bài</caption>
            <thead>
              <tr>
                <th scope="col" className="sticky">Sinh viên</th>
                {g.assignments.map((a) => (
                  <th key={a.id} scope="col" title={a.title}>
                    {a.title.length > 18 ? `${a.title.slice(0, 17)}…` : a.title}
                    <div className="tiny" style={{ textTransform: 'none', letterSpacing: 0 }}>
                      {TYPE_LABEL[a.type]} · {Number(a.max_score)}đ
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {g.students.map((st) => (
                <tr key={st.student_id}>
                  <th scope="row" className="sticky" style={{ textTransform: 'none', letterSpacing: 0, fontSize: 'var(--fs-14)', color: 'var(--c-text)', background: 'var(--c-surface)' }}>
                    {st.full_name}
                    <div className="tiny mono muted">{st.mssv}</div>
                  </th>
                  {g.assignments.map((a) => {
                    const c = s.byKey.get(`${a.id}:${st.student_id}`)
                    if (!c) {
                      return (
                        <td key={a.id} className="cell">
                          <span className="muted small">không giao</span>
                        </td>
                      )
                    }
                    const status = submissionStatus(c.business_status, a.due_at)
                    const Icon = STATUS_ICON[status.key]
                    return (
                      <td key={a.id} className="cell">
                        <span
                          className="cell__inner"
                          style={{ '--badge-bg': `var(--c-st-${status.key}-soft)`, '--badge-fg': `var(--c-st-${status.key})` }}
                          title={`${status.text}${c.verdict ? ` · ${VERDICT_TEXT[c.verdict]}` : ''}`}
                        >
                          <span className="row" style={{ gap: 4, flexWrap: 'nowrap' }}>
                            <Icon size={12} aria-hidden="true" />
                            {c.score != null ? (
                              <Fragment>
                                {Number(c.score)}
                                <span className="sr-only"> điểm, {status.text}</span>
                              </Fragment>
                            ) : (
                              <span style={{ fontFamily: 'var(--font-ui)' }}>{status.text}</span>
                            )}
                          </span>
                        </span>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

function Tile({ icon: Icon, value, label }) {
  return (
    <Card className="stat-tile">
      <div className="row" style={{ gap: 'var(--s-2)', color: 'var(--c-text-2)' }}>
        <Icon size={ICON} aria-hidden="true" />
      </div>
      <div className="stat-tile__value">{value}</div>
      <div className="stat-tile__label">{label}</div>
    </Card>
  )
}
