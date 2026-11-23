import { Code2, Copy, Database, FileText, Paperclip, Pencil, Send, Sigma, Trash2, Upload, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { PageSkeleton } from '../components/Layout.jsx'
import QuestionEditor, { bankToDraft, defaultDue, draftToBank, draftToItem, newDraft, QTYPES } from '../components/QuestionEditor.jsx'
import {
  Button, Card, DateTimeInput, Dialog, EmptyState, ErrorState, Field, ICON, Input, Select, SkeletonRows, StarRating,
  Textarea, useAsync, useForm, useToast,
} from '../components/ui.jsx'
import { formatBytes } from '../lib/format.js'
import { ClassHeader } from './Classroom.jsx'

export const KINDS = [
  { v: 'ALGEBRA', label: 'Toán', hint: 'Mỗi sinh viên một bộ tham số', icon: Sigma },
  { v: 'CODING', label: 'Lập trình', hint: 'Chấm tự động bằng test case', icon: Code2 },
  { v: 'REGULAR', label: 'Nộp tệp', hint: 'Đính kèm tệp đề, sinh viên nộp tệp bài làm', icon: FileText },
]
export const KIND_LABEL = Object.fromEntries(KINDS.map((k) => [k.v, k.label]))
const KIND_ICON = Object.fromEntries(KINDS.map((k) => [k.v, k.icon]))
const cents = (x) => Math.round(Number(x || 0) * 100) // so điểm thập phân không lệch do số thực
const score = (c) => String(c / 100)

export default function CreateAssignment() {
  const { id } = useParams()
  const q = useAsync(async () => {
    const room = await api.get(`/classrooms/${id}`)
    const topics = await api.get(`/bank/topics?course_code=${encodeURIComponent(room.course_code)}`).catch(() => [])
    return { room, topics }
  }, [id])
  if (q.loading) return <PageSkeleton />
  if (q.error) {
    return (
      <div className="page">
        <ErrorState error={q.error} onRetry={q.reload} />
      </div>
    )
  }
  return <Builder room={q.data.room} topics={q.data.topics} />
}

const newRegular = () => ({
  key: newDraft('REGULAR').key, type: 'REGULAR', files: [],
  values: { title: '', description: '', max_score: '10', score_policy: 'LAST' }, bank: { save: false },
})

/** Assignment kiểu Teams: tên, hướng dẫn, tổng điểm, hạn chung; bên trong thêm bài Toán, lập trình, nộp tệp tùy ý. */
function Builder({ room, topics }) {
  const toast = useToast()
  const navigate = useNavigate()
  const [drafts, setDrafts] = useState([])
  const [editing, setEditing] = useState(null) // chỉ số bài đang sửa; drafts.length = bài mới
  const [pending, setPending] = useState(null) // bài mới chưa lưu
  const [picking, setPicking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const form = useForm(
    { title: '', description: '', total_score: '10', due_at: defaultDue(7), close_at: defaultDue(8) },
    {
      title: (v) => (v.trim() ? '' : 'Vui lòng đặt tên assignment'),
      total_score: (v) => (v !== '' && +v > 0 && +v < 10000 ? '' : 'Tổng điểm là số lớn hơn 0'),
      due_at: (v) => (v ? '' : 'Nhập hạn nộp dạng dd/mm/yyyy hh:mm'),
      close_at: (v, all) => (!v ? 'Nhập hạn đóng dạng dd/mm/yyyy hh:mm' : v < all.due_at ? 'Hạn đóng phải sau hoặc bằng hạn nộp' : ''),
    },
  )
  const used = drafts.reduce((s, d) => s + cents(d.values.max_score), 0)
  const total = cents(form.values.total_score)
  const remaining = total - used

  const add = (type) => {
    const d = type === 'REGULAR' ? newRegular() : newDraft(type)
    if (remaining > 0) d.values.max_score = score(remaining) // gợi ý: phần điểm còn lại
    setPending(d)
    setEditing(drafts.length)
  }

  if (editing !== null) {
    const draft = pending || drafts[editing]
    const isNew = Boolean(pending)
    const close = () => {
      setPending(null)
      setEditing(null)
    }
    const save = (d) => {
      setDrafts((l) => (isNew ? [...l, d] : l.map((x, i) => (i === editing ? d : x))))
      close()
    }
    const label = `${form.values.title.trim() || 'Assignment mới'} · ${isNew ? `Bài ${drafts.length + 1} (${KIND_LABEL[draft.type]})` : `Sửa bài ${editing + 1}`}`
    return (
      <div className="page">
        <ClassHeader room={room} current={label} />
        {draft.type === 'REGULAR' ? (
          <RegularEditor draft={draft} onSave={save} onCancel={close} saveLabel={isNew ? 'Thêm vào assignment' : 'Lưu thay đổi'} />
        ) : (
          <QuestionEditor key={draft.key} draft={draft} dated={false} topics={topics} onCancel={close} onSave={save} saveLabel={isNew ? 'Thêm vào assignment' : 'Lưu thay đổi'} />
        )}
      </div>
    )
  }

  const submit = async () => {
    setError(null)
    if (!form.validate()) return
    if (!drafts.length) return setError({ message: 'Thêm ít nhất một bài vào assignment' })
    if (remaining !== 0) return setError({ message: `Tổng điểm các bài (${score(used)}) phải bằng tổng điểm assignment (${score(total)})` })
    const v = form.values
    setBusy(true)
    let group
    try {
      group = await api.post(`/classrooms/${room.id}/groups`, {
        title: v.title.trim(), description: v.description, total_score: v.total_score,
        due_at: new Date(v.due_at).toISOString(), close_at: new Date(v.close_at).toISOString(),
        items: drafts.map(draftToItem),
      })
    } catch (err) {
      form.setServerErrors(err.fields || {})
      setError(err)
      setBusy(false)
      return
    }
    const failed = []
    // Bài trả về đúng thứ tự đã soạn: tải tệp đề của bài nộp tệp, lưu câu hỏi vào ngân hàng đề nếu được chọn
    for (const [i, d] of drafts.entries()) {
      try {
        if (d.type === 'REGULAR' && d.files.length) {
          const fd = new FormData()
          d.files.forEach((f) => fd.append('files', f))
          await api.upload(`/assignments/${group.items[i].id}/files`, fd)
        }
        if (d.bank.save) {
          const body = draftToBank(d, room.course_code)
          await (d.bank.id ? api.put(`/bank/questions/${d.bank.id}`, body) : api.post('/bank/questions', body))
        }
      } catch (e) {
        failed.push(`${d.values.title}: ${e.message}`)
      }
    }
    toast({ message: `Đã giao assignment "${group.title}" gồm ${group.items.length} bài` })
    if (failed.length) toast({ message: `Chưa xong ở vài bài (tệp đề / ngân hàng đề): ${failed.join('; ')}`, tone: 'error', duration: 8000 })
    navigate(`/lop/${room.id}/assignment/${group.id}`)
  }

  const fieldErrors = error?.fields
    ? Object.entries(error.fields).filter(([k]) => k !== '_').map(([k, m]) => {
        const i = /^items\.(\d+)/.exec(k)
        return i ? `Bài ${+i[1] + 1}: ${m}` : m
      })
    : []

  return (
    <div className="page">
      <ClassHeader room={room} current="Giao assignment mới" />
      <div className="stack-lg" style={{ maxWidth: 820 }}>
        {error && (
          <div className="notice notice--error" role="alert">
            <span>
              {error.message}
              {fieldErrors.length > 0 && (
                <ul style={{ margin: 'var(--s-1) 0 0', paddingLeft: 'var(--s-5)' }}>
                  {fieldErrors.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              )}
            </span>
          </div>
        )}
        <Card>
          <div className="card__body stack">
            <Field label="Tên assignment" error={form.errors.title}>
              <Input {...form.bind('title')} placeholder="Bài tập tuần 12" />
            </Field>
            <Field label="Hướng dẫn" hint="Không bắt buộc">
              <Textarea rows={3} {...form.bind('description')} />
            </Field>
            <div className="form-grid form-grid--3">
              <Field label="Tổng điểm" hint="Chia cho từng bài bên dưới" error={form.errors.total_score}>
                <Input type="number" min="0.01" step="0.25" {...form.bind('total_score')} />
              </Field>
              <Field label="Hạn nộp" hint="Nộp sau hạn này bị ghi là nộp trễ" error={form.errors.due_at}>
                <DateTimeInput {...form.bind('due_at')} />
              </Field>
              <Field label="Hạn đóng" hint="Sau hạn này không nhận bài" error={form.errors.close_at}>
                <DateTimeInput {...form.bind('close_at')} />
              </Field>
            </div>
          </div>
        </Card>

        <section className="stack">
          <div className="row row--between">
            <h2 className="section-title" style={{ margin: 0 }}>Các bài trong assignment ({drafts.length})</h2>
            <span className={`badge ${remaining === 0 && drafts.length ? 'badge--done' : remaining < 0 ? 'badge--overdue' : 'badge--accent'}`} aria-live="polite">
              Đã chia <span className="num">{score(used)}</span> / <span className="num">{score(total)}</span> điểm
            </span>
          </div>
          {drafts.length === 0 ? (
            <EmptyState title="Assignment chưa có bài nào" text="Thêm bài Toán, lập trình hoặc nộp tệp; mỗi bài có điểm riêng, cộng lại bằng tổng điểm." />
          ) : (
            <div className="task-list">
              {drafts.map((d, i) => {
                const Icon = KIND_ICON[d.type]
                return (
                  <Card key={d.key} className="task">
                    <span className="task__icon" aria-hidden="true"><Icon size={ICON} /></span>
                    <span className="stack-sm" style={{ gap: 2, minWidth: 0 }}>
                      <span className="task__title">{i + 1}. {d.values.title}</span>
                      <span className="task__meta">
                        <span>{KIND_LABEL[d.type]}</span>
                        <span className="num">{Number(d.values.max_score)} điểm</span>
                        {d.type === 'CODING' && <span className="num">{d.tests.length} test</span>}
                        {d.type === 'ALGEBRA' && <span>{QTYPES.find((x) => x.v === d.values.question_type).label}</span>}
                        {d.type === 'REGULAR' && <span className="num">{d.files.length} tệp đề</span>}
                        {d.bank.save && (
                          <span className="row" style={{ gap: 4 }}>
                            <Database size={12} aria-hidden="true" /> {d.bank.id ? 'cập nhật ngân hàng' : 'lưu ngân hàng'} <StarRating value={d.bank.difficulty} />
                          </span>
                        )}
                      </span>
                    </span>
                    <span className="row" style={{ flexWrap: 'nowrap', gap: 'var(--s-1)' }}>
                      <Button variant="ghost" size="sm" icon={Pencil} onClick={() => setEditing(i)}>Sửa</Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        icon={Copy}
                        aria-label={`Nhân bản bài ${i + 1}`}
                        onClick={() => setDrafts((l) => [...l.slice(0, i + 1), { ...d, key: newDraft(d.type).key, values: { ...d.values, title: `${d.values.title} (bản sao)` }, bank: { ...d.bank, id: null, save: false } }, ...l.slice(i + 1)])}
                      />
                      <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Bỏ bài ${i + 1}`} onClick={() => setDrafts((l) => l.filter((_, j) => j !== i))} />
                    </span>
                  </Card>
                )
              })}
            </div>
          )}
          <div className="row">
            {KINDS.map(({ v, label, icon }) => (
              <Button key={v} variant="secondary" icon={icon} onClick={() => add(v)}>
                Thêm bài {label}
              </Button>
            ))}
            <Button variant="secondary" icon={Database} onClick={() => setPicking(true)}>
              Thêm từ ngân hàng đề
            </Button>
          </div>
        </section>
        <BankPicker
          open={picking}
          onClose={() => setPicking(false)}
          room={room}
          topics={topics}
          onPick={(qs) => {
            setDrafts((l) => [...l, ...qs.map((q) => bankToDraft(q))])
            setPicking(false)
          }}
        />
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <Button variant="secondary" onClick={() => navigate(`/lop/${room.id}`)}>
            Hủy
          </Button>
          <Button size="lg" icon={Send} loading={busy} onClick={submit}>
            Giao assignment
          </Button>
        </div>
      </div>
    </div>
  )
}

/** Bài nộp tệp trong assignment: tên, hướng dẫn, điểm, tệp đề (tải lên sau khi giao). */
function RegularEditor({ draft, onSave, onCancel, saveLabel }) {
  const [files, setFiles] = useState(draft.files)
  const input = useRef()
  const form = useForm(draft.values, {
    title: (v) => (v.trim() ? '' : 'Vui lòng đặt tên bài'),
    max_score: (v) => (v !== '' && +v > 0 && +v < 1000 ? '' : 'Điểm là số lớn hơn 0'),
  })
  const save = (e) => {
    e.preventDefault()
    if (form.validate()) onSave({ ...draft, values: form.values, files })
  }
  return (
    <form className="stack-lg" onSubmit={save} noValidate style={{ maxWidth: 820 }}>
      <Card>
        <div className="card__body stack">
          <Field label="Tên bài" error={form.errors.title}>
            <Input {...form.bind('title')} placeholder="Báo cáo thí nghiệm" />
          </Field>
          <Field label="Hướng dẫn" hint="Yêu cầu, định dạng tệp cần nộp...">
            <Textarea rows={5} {...form.bind('description')} />
          </Field>
          <div className="form-grid form-grid--2">
            <Field label="Điểm của bài" error={form.errors.max_score}>
              <Input type="number" min="0.01" step="0.25" {...form.bind('max_score')} />
            </Field>
            <span />
          </div>
        </div>
      </Card>
      <Card>
        <div className="card__body stack">
          <div className="row row--between">
            <h2 className="section-title" style={{ margin: 0 }}>
              <Paperclip size={ICON} aria-hidden="true" /> Tệp đề đính kèm
            </h2>
            <Button variant="secondary" size="sm" icon={Upload} onClick={() => input.current.click()}>
              Chọn tệp
            </Button>
            <input
              ref={input}
              type="file"
              multiple
              className="sr-only"
              onChange={(e) => {
                const picked = [...e.target.files]
                setFiles((l) => [...l, ...picked])
                e.target.value = ''
              }}
            />
          </div>
          {files.length === 0 ? (
            <span className="small muted">Không bắt buộc. Mỗi tệp tối đa 50 MB.</span>
          ) : (
            files.map((f, i) => (
              <div key={i} className="row row--between">
                <span className="file-chip">
                  <span>{f.name}</span>
                  <span className="tiny muted num">{formatBytes(f.size)}</span>
                </span>
                <Button variant="ghost" size="sm" icon={X} aria-label={`Bỏ tệp ${f.name}`} onClick={() => setFiles((l) => l.filter((_, j) => j !== i))} />
              </div>
            ))
          )}
        </div>
      </Card>
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <Button variant="secondary" onClick={onCancel}>Hủy</Button>
        <Button type="submit">{saveLabel}</Button>
      </div>
    </form>
  )
}

/** Chọn câu trong ngân hàng đề của học phần lớp này, lọc theo loại, chủ đề và độ khó. */
function BankPicker({ open, onClose, room, topics, onPick }) {
  const [type, setType] = useState('ALGEBRA')
  const [topic, setTopic] = useState('')
  const [level, setLevel] = useState('')
  const [chosen, setChosen] = useState(new Set())
  const q = useAsync(
    () => (open ? api.get(`/bank/questions?course_code=${encodeURIComponent(room.course_code)}&type=${type}`) : Promise.resolve([])),
    [open, type],
  )
  const list = (q.data || []).filter((x) => (!topic || String(x.topic_id ?? 'none') === topic) && (!level || x.difficulty === +level))
  const topicName = Object.fromEntries(topics.map((t) => [t.id, t.name]))
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Ngân hàng đề ${room.course_code}`}
      onSubmit={() => {
        onPick((q.data || []).filter((x) => chosen.has(x.id)))
        setChosen(new Set())
      }}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={!chosen.size}>Thêm {chosen.size} câu</Button>
        </>
      }
    >
      <div className="form-grid form-grid--3">
        <Field label="Loại bài">
          <Select value={type} onChange={(e) => (setType(e.target.value), setChosen(new Set()))}>
            <option value="ALGEBRA">Toán</option>
            <option value="CODING">Lập trình</option>
          </Select>
        </Field>
        <Field label="Chủ đề">
          <Select value={topic} onChange={(e) => setTopic(e.target.value)}>
            <option value="">Tất cả</option>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
            <option value="none">Chưa phân chủ đề</option>
          </Select>
        </Field>
        <Field label="Độ khó">
          <Select value={level} onChange={(e) => setLevel(e.target.value)}>
            <option value="">Tất cả</option>
            {[1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={n}>{n} sao</option>
            ))}
          </Select>
        </Field>
      </div>
      {q.loading ? (
        <SkeletonRows n={2} />
      ) : q.error ? (
        <ErrorState error={q.error} onRetry={q.reload} />
      ) : list.length === 0 ? (
        <p className="small muted">Không có câu {KIND_LABEL[type]} nào khớp bộ lọc. Câu hỏi được lưu vào ngân hàng khi giao bài hoặc ở trang Ngân hàng đề.</p>
      ) : (
        <div className="stack-sm" style={{ maxHeight: '45vh', overflow: 'auto' }}>
          {list.map((x) => (
            <label key={x.id} className="check" style={{ alignItems: 'flex-start' }}>
              <input
                type="checkbox"
                checked={chosen.has(x.id)}
                onChange={(e) => setChosen((s) => {
                  const n = new Set(s)
                  if (e.target.checked) n.add(x.id)
                  else n.delete(x.id)
                  return n
                })}
              />
              <span className="stack-sm" style={{ gap: 2 }}>
                <strong>{x.title}</strong>
                <span className="tiny muted row" style={{ gap: 'var(--s-2)' }}>
                  <StarRating value={x.difficulty} /> {topicName[x.topic_id] || 'Chưa phân chủ đề'}
                </span>
              </span>
            </label>
          ))}
        </div>
      )}
    </Dialog>
  )
}
