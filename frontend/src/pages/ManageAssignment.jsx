import { Check, Dices, FileUp, ListChecks, ShieldAlert, Trash2, Upload, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import CodeEditor from '../components/CodeEditor.jsx'
import FileList from '../components/Files.jsx'
import { VAR_KIND } from '../components/QuestionEditor.jsx'
import TemplatePreview from '../components/TemplatePreview.jsx'
import { randomSeed } from '../lib/useTemplatePreview.js'
import {
  Button, Card, Deadline, EmptyState, ErrorState, Field, ICON, Input, JudgeBadge, SkeletonRows, Tabs, Textarea, useAsync, useToast,
} from '../components/ui.jsx'
import { formatBytes, formatShort, LANG_LABEL, pairFiles, TYPE_LABEL } from '../lib/format.js'
import { isTerminal } from '../lib/judge.js'
import { ClassHeader } from './Classroom.jsx'

export default function ManageAssignment({ a, room }) {
  const first = {
    CODING: { value: 'tests', label: 'Test case' },
    ALGEBRA: { value: 'problem', label: 'Đề và đáp án' },
    REGULAR: { value: 'files', label: 'Đề và tệp đính kèm' },
  }[a.type]
  const [tab, setTab] = useState(first.value)
  const tabs = [first, { value: 'subs', label: 'Bài nộp' }]
  if (a.type === 'CODING') tabs.push({ value: 'copy', label: 'Cảnh báo sao chép' })
  return (
    <div className="page">
      <ClassHeader room={room} current={a.title} />
      <div className="row" style={{ marginTop: 'calc(-1 * var(--s-3))', marginBottom: 'var(--s-6)' }}>
        <span className="badge badge--info">{TYPE_LABEL[a.type]}</span>
        <span className="badge badge--accent">{Number(a.max_score)} điểm</span>
        {a.coding && (
          <span className="small muted">
            {a.coding.time_limit_ms} ms · {Math.round(a.coding.memory_limit_kb / 1024)} MB ·{' '}
            {a.coding.languages.map((l) => LANG_LABEL[l]).join(', ')}
          </span>
        )}
        <span className="small">
          <Deadline due={a.due_at} />
        </span>
      </div>
      <Tabs label="Quản lý bài" value={tab} onChange={setTab} tabs={tabs} />
      <div role="tabpanel" style={{ marginTop: 'var(--s-4)' }}>
        {tab === 'tests' && <TestCases a={a} />}
        {tab === 'problem' && <AlgebraSpecView a={a} />}
        {tab === 'files' && <AttachedFiles a={a} />}
        {tab === 'subs' && <Submissions a={a} room={room} />}
        {tab === 'copy' && <SimilarityAlerts a={a} />}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- Test case
const UNDO_MS = 5000

function TestCases({ a }) {
  const toast = useToast()
  const q = useAsync(() => api.get(`/assignments/${a.id}/test-cases`), [a.id])
  const [pairs, setPairs] = useState([])
  const [rejected, setRejected] = useState([])
  const [over, setOver] = useState(false)
  const [progress, setProgress] = useState({})
  const [uploading, setUploading] = useState(false)
  const [hidden, setHidden] = useState(new Set())
  const pendingDeletes = useRef(new Map())
  const input = useRef()

  // Rời trang khi còn lệnh xóa đang chờ hoàn tác: thực hiện luôn
  useEffect(() => {
    const pending = pendingDeletes.current
    return () => {
      for (const [id, t] of pending) {
        clearTimeout(t)
        api.del(`/test-cases/${id}`).catch(() => {})
      }
    }
  }, [])

  const addFiles = (list) => {
    const files = [...list]
    setRejected(files.filter((f) => !/\.(in|out)$/i.test(f.name)).map((f) => f.name))
    setPairs((old) => pairFiles([...old.flatMap((p) => [p.in, p.out].filter(Boolean)), ...files]))
  }
  const incomplete = pairs.filter((p) => !p.in || !p.out)

  const uploadAll = async () => {
    setUploading(true)
    let ok = 0
    for (const p of pairs.filter((x) => x.in && x.out)) {
      const form = new FormData()
      form.append('input', p.in)
      form.append('output', p.out)
      form.append('weight', p.weight || '1')
      form.append('is_sample', p.sample ? 'true' : 'false')
      try {
        const tc = await api.upload(`/assignments/${a.id}/test-cases`, form, (f) => setProgress((pr) => ({ ...pr, [p.key]: f })))
        q.setData((list) => [...(list || []), tc])
        setPairs((list) => list.filter((x) => x.key !== p.key))
        ok += 1
      } catch (e) {
        toast({ message: `Test ${p.key}: ${e.message}`, tone: 'error', duration: 6000 })
        break
      }
    }
    setUploading(false)
    setProgress({})
    if (ok) toast({ message: `Đã tải lên ${ok} test` })
  }

  const remove = (tc) => {
    setHidden((h) => new Set(h).add(tc.id))
    const restore = () => {
      clearTimeout(pendingDeletes.current.get(tc.id))
      pendingDeletes.current.delete(tc.id)
      setHidden((h) => {
        const n = new Set(h)
        n.delete(tc.id)
        return n
      })
    }
    const timer = setTimeout(async () => {
      pendingDeletes.current.delete(tc.id)
      try {
        await api.del(`/test-cases/${tc.id}`)
        q.setData((list) => list.filter((x) => x.id !== tc.id))
      } catch (e) {
        restore()
        toast({ message: e.message, tone: 'error', duration: 6000 })
      }
    }, UNDO_MS)
    pendingDeletes.current.set(tc.id, timer)
    toast({ message: `Đã xóa test #${tc.ordinal}`, duration: UNDO_MS, action: { label: 'Hoàn tác', onClick: restore } })
  }

  const visible = (q.data || []).filter((tc) => !hidden.has(tc.id))
  return (
    <div className="stack-lg">
      <section className="stack" aria-labelledby="up-h">
        <h2 className="section-title" id="up-h">
          <FileUp size={ICON} aria-hidden="true" /> Thêm test
        </h2>
        <label
          className="dropzone"
          data-over={over}
          onDragOver={(e) => {
            e.preventDefault()
            setOver(true)
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setOver(false)
            addFiles(e.dataTransfer.files)
          }}
        >
          <Upload size={28} aria-hidden="true" />
          <strong>Kéo thả các tệp .in và .out vào đây</strong>
          <span className="small muted">hoặc bấm để chọn tệp. Tệp cùng tên được ghép thành một test, ví dụ 1.in + 1.out</span>
          <input
            ref={input}
            type="file"
            multiple
            accept=".in,.out"
            className="sr-only"
            onChange={(e) => {
              addFiles(e.target.files)
              e.target.value = ''
            }}
          />
        </label>
        {rejected.length > 0 && (
          <div className="notice notice--warn" role="alert">
            Bỏ qua {rejected.join(', ')}: chỉ nhận tệp .in và .out.
          </div>
        )}
        {pairs.length > 0 && (
          <Card>
            {pairs.map((p) => (
              <div key={p.key} className="stack-sm" style={{ borderBottom: '1px solid var(--c-border)' }}>
                <div className="file-pair" style={{ borderBottom: 0 }}>
                  {[p.in, p.out].map((f, i) => (
                    <span key={i} className="file-chip">
                      {f ? (
                        <>
                          <span className="mono">{f.name}</span>
                          <span className="tiny muted num">{formatBytes(f.size)}</span>
                        </>
                      ) : (
                        <span className="field__error">Thiếu tệp {p.key}.{i ? 'out' : 'in'}</span>
                      )}
                    </span>
                  ))}
                  <div className="row" style={{ flexWrap: 'nowrap' }}>
                    <label className="tiny" htmlFor={`w-${p.key}`}>
                      Trọng số
                    </label>
                    <Input
                      id={`w-${p.key}`}
                      type="number"
                      min="0.01"
                      step="0.5"
                      value={p.weight}
                      style={{ width: 80 }}
                      onChange={(e) => setPairs((l) => l.map((x) => (x.key === p.key ? { ...x, weight: e.target.value } : x)))}
                    />
                    <label className="check tiny">
                      <input
                        type="checkbox"
                        checked={p.sample}
                        onChange={(e) => setPairs((l) => l.map((x) => (x.key === p.key ? { ...x, sample: e.target.checked } : x)))}
                      />
                      Ví dụ
                    </label>
                    <Button variant="ghost" size="sm" icon={X} aria-label={`Bỏ test ${p.key}`} onClick={() => setPairs((l) => l.filter((x) => x.key !== p.key))} />
                  </div>
                </div>
                {progress[p.key] != null && (
                  <div className="progress" style={{ margin: '0 var(--s-4) var(--s-3)' }} role="progressbar" aria-valuenow={Math.round(progress[p.key] * 100)} aria-label={`Tiến độ tải test ${p.key}`}>
                    <div className="progress__fill" style={{ '--progress': `${progress[p.key] * 100}%` }} />
                  </div>
                )}
              </div>
            ))}
            <div className="row row--between" style={{ padding: 'var(--s-3) var(--s-4)' }}>
              <span className="small muted">
                {incomplete.length ? `${incomplete.length} test còn thiếu cặp, sẽ không được tải lên` : 'Mọi tệp đã đủ cặp'}
              </span>
              <Button icon={Upload} loading={uploading} disabled={pairs.length === incomplete.length} onClick={uploadAll}>
                Tải lên {pairs.length - incomplete.length} test
              </Button>
            </div>
          </Card>
        )}
      </section>

      <section aria-labelledby="tc-h">
        <h2 className="section-title" id="tc-h">
          <ListChecks size={ICON} aria-hidden="true" /> Bộ test hiện có ({visible.length})
        </h2>
        {q.loading ? (
          <SkeletonRows n={3} />
        ) : q.error ? (
          <ErrorState error={q.error} onRetry={q.reload} />
        ) : visible.length === 0 ? (
          <EmptyState title="Chưa có test nào" text="Sinh viên chỉ nộp được bài khi bài có ít nhất một test. Kéo thả tệp .in/.out vào ô ở trên." action={<Button icon={Upload} onClick={() => input.current.click()}>Chọn tệp</Button>} />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Test</th>
                  <th scope="col" className="right">Input</th>
                  <th scope="col" className="right">Output</th>
                  <th scope="col" className="right">Trọng số</th>
                  <th scope="col">Loại</th>
                  <th scope="col"><span className="sr-only">Thao tác</span></th>
                </tr>
              </thead>
              <tbody>
                {visible.map((tc) => (
                  <tr key={tc.id}>
                    <td className="num">#{tc.ordinal}</td>
                    <td className="right mono num">{formatBytes(tc.input_bytes)}</td>
                    <td className="right mono num">{formatBytes(tc.output_bytes)}</td>
                    <td className="right mono num">{tc.weight}</td>
                    <td>{tc.is_sample ? <span className="badge badge--accent">Ví dụ</span> : <span className="badge badge--none">Ẩn</span>}</td>
                    <td className="right">
                      <Button variant="ghost" size="sm" icon={Trash2} onClick={() => remove(tc)} aria-label={`Xóa test ${tc.ordinal}`}>
                        Xóa
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

// ---------------------------------------------------------------- Đề Toán
function AlgebraSpecView({ a }) {
  const alg = a.algebra
  const [seed, setSeed] = useState(randomSeed)
  const draft = { latex_template: alg.latex_template, variables: alg.variables, options: alg.options || [] }
  return (
    <div className="stack">
      <Card>
        <div className="card__body stack">
          <div className="row row--between">
            <span className="small muted">Xem trước một đề như sinh viên nhận (phương án theo thứ tự soạn)</span>
            <Button variant="ghost" size="sm" icon={Dices} onClick={() => setSeed(randomSeed())}>
              Bộ tham số khác
            </Button>
          </div>
          <TemplatePreview draft={draft} seed={seed} columns={alg.columns} />
          {alg.question_type === 'NUMERIC' ? (
            <span className="small">
              Đáp án: <code>{alg.solution_expr}</code> · sai số {alg.tolerance} · tối đa {alg.max_attempts} lượt
            </span>
          ) : (
            <div className="stack-sm small">
              <span>
                {{ SINGLE: 'Trắc nghiệm một đáp án', MULTIPLE: 'Trắc nghiệm nhiều đáp án', LOGIC: 'Trắc nghiệm logic' }[alg.question_type]}
                {' '}· {alg.columns} cột · tối đa {alg.max_attempts} lượt
              </span>
              <ol type="A" style={{ margin: 0 }}>
                {alg.options.map((o, i) => (
                  <li key={i}>
                    <code>{o}</code> {alg.correct.includes(i) && <strong>(đúng)</strong>}
                  </li>
                ))}
              </ol>
              {alg.question_type === 'LOGIC' && <pre className="mono" style={{ margin: 0 }}>{alg.logic_rule}</pre>}
            </div>
          )}
        </div>
      </Card>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Biến</th>
              <th scope="col">Loại</th>
              <th scope="col">Miền giá trị</th>
            </tr>
          </thead>
          <tbody>
            {alg.variables.map((v) => (
              <tr key={v.name}>
                <td className="mono">{v.name}</td>
                <td>{VAR_KIND[v.kind]}</td>
                <td className="mono">
                  {v.kind === 'RANGE' && `${v.domain_spec.min} … ${v.domain_spec.max}, bước ${v.domain_spec.step}`}
                  {v.kind === 'SET' && `{ ${v.domain_spec.values.join(', ')} }`}
                  {v.kind === 'FUNCTION' && v.domain_spec.expr}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- Bài nộp tệp: tệp đề
function AttachedFiles({ a }) {
  const toast = useToast()
  const [files, setFiles] = useState(a.files)
  const [busy, setBusy] = useState(false)
  const input = useRef()
  const upload = async (list) => {
    const fd = new FormData()
    ;[...list].forEach((f) => fd.append('files', f))
    setBusy(true)
    try {
      const added = await api.upload(`/assignments/${a.id}/files`, fd)
      setFiles((l) => [...l, ...added])
    } catch (e) {
      toast({ message: e.message, tone: 'error', duration: 6000 })
    } finally {
      setBusy(false)
    }
  }
  const remove = async (f) => {
    if (!window.confirm(`Xóa tệp ${f.original_name}?`)) return
    try {
      await api.del(`/assignments/${a.id}/files/${f.id}`)
      setFiles((l) => l.filter((x) => x.id !== f.id))
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  return (
    <div className="stack">
      {a.description && (
        <Card>
          <div className="card__body" style={{ whiteSpace: 'pre-wrap' }}>{a.description}</div>
        </Card>
      )}
      <Card>
        <div className="card__body stack">
          <div className="row row--between">
            <h2 className="section-title" style={{ margin: 0 }}>Tệp đề ({files.length})</h2>
            <Button variant="secondary" size="sm" icon={Upload} loading={busy} onClick={() => input.current.click()}>
              Thêm tệp
            </Button>
            <input ref={input} type="file" multiple className="sr-only" onChange={(e) => { upload(e.target.files); e.target.value = '' }} />
          </div>
          {files.length ? <FileList files={files} onRemove={remove} /> : <span className="small muted">Chưa có tệp đính kèm.</span>}
        </div>
      </Card>
    </div>
  )
}

// ---------------------------------------------------------------- Bài nộp
function Submissions({ a, room }) {
  const q = useAsync(async () => {
    const [subs, roster] = await Promise.all([
      api.get(`/assignments/${a.id}/submissions`),
      api.get(`/classrooms/${room.id}/students`),
    ])
    return { subs, people: Object.fromEntries(roster.map((s) => [s.student_id, s])) }
  }, [a.id])
  const { reload } = q
  const judging = q.data?.subs.some((s) => s.judge_status && !isTerminal(s.judge_status))
  useEffect(() => {
    if (!judging) return
    const t = setTimeout(reload, 4000) // còn bài đang chấm: làm mới nhẹ nhàng
    return () => clearTimeout(t)
  }, [judging, q.data, reload])

  if (q.loading) return <SkeletonRows n={4} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  if (q.data.subs.length === 0) return <EmptyState title="Chưa có bài nộp nào" text="Bài nộp của sinh viên sẽ hiện ở đây, mới nhất ở trên." />
  return (
    <div className="table-wrap">
      <table className="table">
        <caption className="sr-only">Bài nộp của sinh viên</caption>
        <thead>
          <tr>
            <th scope="col">Sinh viên</th>
            <th scope="col">Lần</th>
            <th scope="col">Lúc nộp</th>
            <th scope="col">{{ CODING: 'Ngôn ngữ', ALGEBRA: 'Đáp án', REGULAR: 'Tệp' }[a.type]}</th>
            <th scope="col">Kết quả</th>
            <th scope="col" className="right">Điểm</th>
          </tr>
        </thead>
        <tbody>
          {q.data.subs.map((s) => {
            const p = q.data.people[s.student_id]
            return (
              <tr key={s.id}>
                <td>
                  {a.type === 'REGULAR' ? (
                    <span>{p ? p.full_name : `Sinh viên #${s.student_id}`}</span>
                  ) : (
                    <Link className="row-link" to={`/bai-nop/${s.id}`}>
                      {p ? `${p.full_name}` : `Sinh viên #${s.student_id}`}
                    </Link>
                  )}
                  <div className="tiny muted mono">{p?.mssv}</div>
                </td>
                <td className="num">#{s.attempt_no}</td>
                <td className="num">{formatShort(s.submitted_at)}</td>
                <td className={a.type === 'ALGEBRA' ? 'mono' : ''}>
                  {a.type === 'CODING' ? LANG_LABEL[s.language] : a.type === 'ALGEBRA' ? s.answer_text : <FileList files={s.files} compact />}
                </td>
                <td>{s.judge_status ? <JudgeBadge sub={s} /> : <span className="badge badge--done">Đã nộp</span>}</td>
                <td className="right mono num">{s.auto_score ?? '–'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

// ---------------------------------------------------------------- Cảnh báo sao chép
const ALERT_STATUS = {
  PENDING: { label: 'Chưa xử lý', tone: 'late' },
  CONFIRMED: { label: 'Đã xác nhận gian lận', tone: 'overdue' },
  DISMISSED: { label: 'Đã bỏ qua', tone: 'done' },
}

function SimilarityAlerts({ a }) {
  const q = useAsync(() => api.get(`/assignments/${a.id}/similarity-alerts`), [a.id])
  const [open, setOpen] = useState(null)
  if (q.loading) return <SkeletonRows n={3} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  if (q.data.length === 0) {
    return <EmptyState title="Không có cảnh báo" text="Khi hai bài nộp giống nhau từ 80% trở lên (đã bỏ qua tên biến, chú thích, khoảng trắng), cặp bài sẽ hiện ở đây." />
  }
  const update = (alert) => q.setData((list) => list.map((x) => (x.id === alert.id ? alert : x)))
  return (
    <div className="stack">
      <div className="notice notice--warn">
        Hệ thống chỉ <strong>cảnh báo</strong> các cặp bài giống nhau bất thường. Thầy cô xem mã của hai bài rồi quyết định.
      </div>
      {q.data.map((al) => (
        <Card key={al.id}>
          <div className="card__body stack">
            <div className="row row--between">
              <div className="row">
                <ShieldAlert size={ICON} aria-hidden="true" />
                <strong className="num">Giống {Math.round(Number(al.similarity) * 100)}%</strong>
                <span>{al.students.map((s) => `${s.full_name} (${s.mssv})`).join(' và ')}</span>
                <span className={`badge badge--${ALERT_STATUS[al.status].tone}`}>{ALERT_STATUS[al.status].label}</span>
              </div>
              <Button variant="secondary" size="sm" onClick={() => setOpen(open === al.id ? null : al.id)} aria-expanded={open === al.id}>
                {open === al.id ? 'Thu gọn' : 'So sánh mã'}
              </Button>
            </div>
            {al.note && <span className="small muted">Ghi chú: {al.note}</span>}
            {open === al.id && <AlertReview alert={al} a={a} onSaved={update} />}
          </div>
        </Card>
      ))}
    </div>
  )
}

function AlertReview({ alert, a, onSaved }) {
  const toast = useToast()
  const subs = useAsync(() => Promise.all(alert.students.map((s) => api.get(`/submissions/${s.submission_id}`))), [alert.id])
  const [note, setNote] = useState(alert.note || '')
  const [scores, setScores] = useState({})
  const [busy, setBusy] = useState(null)
  const decide = async (status) => {
    const filled = Object.fromEntries(Object.entries(scores).filter(([, v]) => v !== ''))
    setBusy(status)
    try {
      onSaved(await api.patch(`/similarity-alerts/${alert.id}`, { status, note: note || null, scores: filled }))
      toast({ message: status === 'CONFIRMED' ? 'Đã xác nhận gian lận' : 'Đã bỏ qua cảnh báo' })
    } catch (e) {
      toast({ message: e.message, tone: 'error', duration: 6000 })
    } finally {
      setBusy(null)
    }
  }
  if (subs.loading) return <SkeletonRows n={2} />
  if (subs.error) return <ErrorState error={subs.error} onRetry={subs.reload} />
  return (
    <div className="stack">
      <div style={{ display: 'grid', gap: 'var(--s-4)', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))' }}>
        {subs.data.map((sub, i) => (
          <section key={sub.id} className="stack-sm" aria-label={`Mã của ${alert.students[i].full_name}`}>
            <div className="row row--between">
              <Link to={`/bai-nop/${sub.id}`}>
                <strong>{alert.students[i].full_name}</strong>
              </Link>
              <span className="tiny muted">
                Lần {sub.attempt_no} · {formatShort(sub.submitted_at)} · {LANG_LABEL[sub.language]}
              </span>
            </div>
            <Card style={{ overflow: 'hidden', height: 360 }}>
              <CodeEditor value={sub.source_code || ''} language={sub.language} readOnly label={`Mã của ${alert.students[i].full_name} (chỉ đọc)`} />
            </Card>
            <Field label={`Điểm cuối cho ${alert.students[i].full_name} (để trống: giữ điểm chấm tự động)`}>
              <Input
                type="number" min="0" max={Number(a.max_score)} step="0.25" style={{ width: 120 }}
                value={scores[sub.student_id] ?? ''}
                onChange={(e) => setScores((x) => ({ ...x, [sub.student_id]: e.target.value }))}
              />
            </Field>
          </section>
        ))}
      </div>
      <Field label="Ghi chú">
        <Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
      </Field>
      <div className="row">
        <Button icon={ShieldAlert} loading={busy === 'CONFIRMED'} onClick={() => decide('CONFIRMED')}>Xác nhận gian lận</Button>
        <Button variant="secondary" icon={Check} loading={busy === 'DISMISSED'} onClick={() => decide('DISMISSED')}>Bỏ qua</Button>
      </div>
    </div>
  )
}
