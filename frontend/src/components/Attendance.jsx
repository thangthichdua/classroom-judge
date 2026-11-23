// Điểm danh của lớp: chọn ngày (mặc định hôm nay), đánh dấu từng sinh viên, lưu; xem lại các ngày đã điểm danh.
import { CheckCheck, Save, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api.js'
import { formatDate, isoDate } from '../lib/schedule.js'
import { Button, DateTimeInput, EmptyState, ErrorState, Field, SkeletonRows, useAsync, useToast } from './ui.jsx'

const STATUSES = [
  ['PRESENT', 'Có mặt'],
  ['LATE', 'Muộn'],
  ['EXCUSED', 'Có phép'],
  ['ABSENT', 'Vắng'],
]

export default function Attendance({ room }) {
  const base = `/classrooms/${room.id}/attendance`
  const [day, setDay] = useState(() => isoDate(new Date()))
  const days = useAsync(() => api.get(base), [base])
  return (
    <div className="stack">
      <div className="row" style={{ alignItems: 'flex-end' }}>
        <Field label="Ngày điểm danh">
          <DateTimeInput dateOnly value={day} onChange={(e) => e.target.value && setDay(e.target.value)} />
        </Field>
        {days.data?.length > 0 && (
          <div className="att-days" aria-label="Các ngày đã điểm danh">
            {days.data.slice(0, 12).map((d) => (
              <button key={d.date} type="button" className="att-day" aria-pressed={d.date === day} onClick={() => setDay(d.date)}>
                <span className="num">{formatDate(d.date).slice(0, 5)}</span>
                <span className="tiny muted num">{d.present + d.late}/{d.present + d.late + d.excused + d.absent}</span>
              </button>
            ))}
          </div>
        )}
      </div>
      <Day key={day} url={`${base}/${day}`} day={day} onChanged={days.reload} />
    </div>
  )
}

function Day({ url, day, onChanged }) {
  const toast = useToast()
  const q = useAsync(() => api.get(url), [url])
  const [busy, setBusy] = useState(false)
  if (q.loading) return <SkeletonRows n={3} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  const { records, saved } = q.data
  if (records.length === 0) return <EmptyState title="Lớp chưa có sinh viên nào" text="Danh sách điểm danh có khi sinh viên vào lớp." />
  const mark = (sid, status) => q.setData((d) => ({ ...d, records: d.records.map((r) => (r.student_id === sid ? { ...r, status } : r)) }))
  const count = (s) => records.filter((r) => r.status === s).length
  const save = async () => {
    setBusy(true)
    try {
      q.setData(await api.put(url, { records: records.map(({ student_id, status }) => ({ student_id, status })) }))
      toast({ message: `Đã lưu điểm danh ngày ${formatDate(day)}` })
      onChanged()
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    } finally {
      setBusy(false)
    }
  }
  const remove = async () => {
    if (!window.confirm(`Xóa điểm danh ngày ${formatDate(day)}?`)) return
    try {
      await api.del(url)
      toast({ message: `Đã xóa điểm danh ngày ${formatDate(day)}` })
      q.reload()
      onChanged()
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  return (
    <div className="stack">
      <div className="row row--between">
        <span className="small">
          {saved ? 'Đã điểm danh ngày này' : 'Chưa điểm danh ngày này: mặc định mọi người có mặt'} ·{' '}
          <span className="num">
            có mặt {count('PRESENT')}, muộn {count('LATE')}, có phép {count('EXCUSED')}, vắng {count('ABSENT')}
          </span>
        </span>
        <span className="row">
          <Button variant="ghost" size="sm" icon={CheckCheck} onClick={() => q.setData((d) => ({ ...d, records: d.records.map((r) => ({ ...r, status: 'PRESENT' })) }))}>
            Tất cả có mặt
          </Button>
          {saved && <Button variant="ghost" size="sm" icon={Trash2} onClick={remove}>Xóa ngày này</Button>}
          <Button icon={Save} loading={busy} onClick={save}>Lưu điểm danh</Button>
        </span>
      </div>
      <div className="table-wrap">
        <table className="table">
          <caption className="sr-only">Điểm danh ngày {formatDate(day)}</caption>
          <thead>
            <tr>
              <th scope="col">MSSV</th>
              <th scope="col">Họ và tên</th>
              <th scope="col">Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.student_id}>
                <td className="mono num">{r.mssv}</td>
                <td>{r.full_name}</td>
                <td>
                  <div className="segmented segmented--sm" role="radiogroup" aria-label={`Điểm danh ${r.full_name}`}>
                    {STATUSES.map(([v, label]) => (
                      <button
                        key={v}
                        type="button"
                        role="radio"
                        aria-checked={r.status === v}
                        aria-pressed={r.status === v}
                        className={`segmented__btn att-${v.toLowerCase()}`}
                        onClick={() => mark(r.student_id, v)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
