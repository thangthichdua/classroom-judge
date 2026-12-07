import { Paperclip, Send, Upload, X } from 'lucide-react'
import ItemNav from '../components/ItemNav.jsx'
import { useRef, useState } from 'react'
import { api } from '../api.js'
import FileList from '../components/Files.jsx'
import {
  Button, Card, Deadline, EmptyState, ErrorState, ICON, SkeletonRows, StatusBadge, useAsync, useToast,
} from '../components/ui.jsx'
import { formatBytes, formatDateTime, liveBusinessStatus, submissionStatus } from '../lib/format.js'
import { ClassHeader } from './Classroom.jsx'

/** Sinh viên làm bài nộp tệp: đọc đề, tải tệp đề, chọn tệp bài làm rồi nộp (nộp lại được tới hạn đóng). */
export default function FileAssignment({ a, room }) {
  const toast = useToast()
  const history = useAsync(() => api.get(`/assignments/${a.id}/submissions`), [a.id])
  const [files, setFiles] = useState([])
  const [busy, setBusy] = useState(false)
  const input = useRef()
  const closed = new Date(a.close_at) < Date.now()
  const status = submissionStatus(liveBusinessStatus(a, history.data), a.due_at)

  const turnIn = async () => {
    const fd = new FormData()
    files.forEach((f) => fd.append('files', f))
    setBusy(true)
    try {
      const sub = await api.upload(`/assignments/${a.id}/turn-in`, fd)
      history.setData((l) => [sub, ...(l || [])])
      setFiles([])
      toast({ message: 'Đã nộp bài' })
    } catch (e) {
      toast({ message: e.message, tone: 'error', duration: 6000 })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <ClassHeader room={room} current={a.title} />
      <div style={{ marginBottom: 'var(--s-4)' }}>
        <ItemNav room={room} id={a.id} />
      </div>
      <div className="row" style={{ marginTop: 'calc(-1 * var(--s-3))', marginBottom: 'var(--s-6)' }}>
        <StatusBadge status={status} />
        <span className="badge badge--accent">{Number(a.max_score)} điểm</span>
        <span className="small"><Deadline due={a.due_at} /></span>
        <span className="small muted">Hạn đóng {formatDateTime(a.close_at)}</span>
      </div>
      <div className="two-col">
        <section className="stack">
          <Card>
            <div className="card__body stack">
              <h2 className="section-title" style={{ margin: 0 }}>Hướng dẫn</h2>
              <div style={{ whiteSpace: 'pre-wrap' }}>{a.description || <span className="muted">Giảng viên không ghi hướng dẫn.</span>}</div>
              {a.files.length > 0 && (
                <>
                  <h3 className="small muted" style={{ margin: 0 }}>Tệp đề</h3>
                  <FileList files={a.files} />
                </>
              )}
            </div>
          </Card>
        </section>
        <section className="stack">
          <Card>
            <div className="card__body stack">
              <h2 className="section-title" style={{ margin: 0 }}>
                <Paperclip size={ICON} aria-hidden="true" /> Bài làm của bạn
              </h2>
              {closed ? (
                <div className="notice notice--warn"><span>Bài đã qua hạn đóng, không nhận thêm bài nộp.</span></div>
              ) : (
                <>
                  {files.map((f, i) => (
                    <div key={i} className="row row--between">
                      <span className="file-chip">
                        <span>{f.name}</span>
                        <span className="tiny muted num">{formatBytes(f.size)}</span>
                      </span>
                      <Button variant="ghost" size="sm" icon={X} aria-label={`Bỏ ${f.name}`} onClick={() => setFiles((l) => l.filter((_, j) => j !== i))} />
                    </div>
                  ))}
                  <Button variant="secondary" icon={Upload} onClick={() => input.current.click()}>
                    {files.length ? 'Thêm tệp' : 'Chọn tệp'}
                  </Button>
                  <input
                    ref={input}
                    type="file"
                    multiple
                    className="sr-only"
                    onChange={(e) => {
                      const picked = [...e.target.files]
                      setFiles((l) => [...l, ...picked].slice(0, 10))
                      e.target.value = ''
                    }}
                  />
                  <Button icon={Send} loading={busy} disabled={!files.length} onClick={turnIn}>
                    {history.data?.length ? 'Nộp lại' : 'Nộp bài'}
                  </Button>
                  <span className="tiny muted">Tối đa 10 tệp, mỗi tệp 50 MB. Lần nộp cuối cùng được tính.</span>
                </>
              )}
            </div>
          </Card>
          <h2 className="section-title">Các lần nộp</h2>
          {history.loading ? (
            <SkeletonRows n={1} />
          ) : history.error ? (
            <ErrorState error={history.error} onRetry={history.reload} />
          ) : history.data.length === 0 ? (
            <EmptyState title="Chưa nộp lần nào" text="Chọn tệp bài làm rồi bấm Nộp bài." />
          ) : (
            history.data.map((s) => (
              <Card key={s.id}>
                <div className="card__body stack-sm">
                  <span className="small">
                    Lần {s.attempt_no} · {formatDateTime(s.submitted_at)}
                    {new Date(s.submitted_at) > new Date(a.due_at) && <span className="badge badge--late" style={{ marginLeft: 'var(--s-2)' }}>Trễ</span>}
                  </span>
                  <FileList files={s.files} compact />
                </div>
              </Card>
            ))
          )}
        </section>
      </div>
    </div>
  )
}
