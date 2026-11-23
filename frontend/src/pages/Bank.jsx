import { Code2, Database, Pencil, Plus, Sigma, Tag, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import QuestionEditor, { bankToDraft, draftToBank, newDraft } from '../components/QuestionEditor.jsx'
import {
  Button, Card, EmptyState, ErrorState, Field, ICON, Input, Select, SkeletonRows, StarRating, useAsync, useToast,
} from '../components/ui.jsx'
import { TYPE_LABEL } from '../lib/format.js'

/** Ngân hàng đề riêng của giảng viên: chọn môn (học phần), quản lý chủ đề, lọc theo chủ đề/độ khó/loại. */
export default function Bank() {
  const courses = useAsync(() => api.get('/bank/courses'), [])
  const [course, setCourse] = useState('')
  if (courses.loading) return <div className="page"><SkeletonRows n={3} /></div>
  if (courses.error) return <div className="page"><ErrorState error={courses.error} onRetry={courses.reload} /></div>
  const code = course || courses.data[0]?.code
  return (
    <div className="page">
      <div className="page-head">
        <div className="page-head__title">
          <nav className="crumbs" aria-label="Đường dẫn">
            <Link to="/">Trang chủ</Link>
            <span aria-hidden="true">/</span>
            <span aria-current="page">Ngân hàng đề</span>
          </nav>
          <h1>Ngân hàng đề</h1>
          <p className="muted small">Câu hỏi riêng của bạn, chia theo học phần, chủ đề và độ khó. Lấy ra khi giao bài cho bất kỳ lớp nào cùng học phần.</p>
        </div>
        {courses.data.length > 0 && (
          <Field label="Học phần">
            <Select value={code} onChange={(e) => setCourse(e.target.value)}>
              {courses.data.map((c) => (
                <option key={c.code} value={c.code}>{c.name} - {c.code}</option>
              ))}
            </Select>
          </Field>
        )}
      </div>
      {courses.data.length === 0 ? (
        <EmptyState title="Chưa có học phần nào" text="Ngân hàng đề chia theo học phần bạn đang dạy. Hãy tạo lớp trước." />
      ) : (
        <CourseBank key={code} code={code} />
      )}
    </div>
  )
}

function CourseBank({ code }) {
  const toast = useToast()
  const topics = useAsync(() => api.get(`/bank/topics?course_code=${encodeURIComponent(code)}`), [code])
  const questions = useAsync(() => api.get(`/bank/questions?course_code=${encodeURIComponent(code)}`), [code])
  const [filter, setFilter] = useState({ topic: '', level: '', type: '' })
  const [editing, setEditing] = useState(null) // bản nháp đang soạn (câu mới hoặc câu có sẵn)

  if (editing) {
    return (
      <div className="stack">
        <h2 className="section-title">{editing.bank.id ? 'Sửa câu hỏi' : `Câu hỏi ${TYPE_LABEL[editing.type]} mới`}</h2>
        <QuestionEditor
          key={editing.key}
          draft={editing}
          mode="bank"
          topics={topics.data || []}
          saveLabel="Lưu vào ngân hàng"
          onCancel={() => setEditing(null)}
          onSave={async (d) => {
            try {
              const body = draftToBank(d, code)
              const saved = await (d.bank.id ? api.put(`/bank/questions/${d.bank.id}`, body) : api.post('/bank/questions', body))
              questions.setData((l) => (d.bank.id ? l.map((x) => (x.id === saved.id ? saved : x)) : [saved, ...l]))
              toast({ message: 'Đã lưu câu hỏi' })
              setEditing(null)
            } catch (e) {
              toast({ message: e.message, tone: 'error', duration: 8000 })
            }
          }}
        />
      </div>
    )
  }

  const topicName = Object.fromEntries((topics.data || []).map((t) => [t.id, t.name]))
  const list = (questions.data || []).filter(
    (x) => (!filter.topic || String(x.topic_id ?? 'none') === filter.topic)
      && (!filter.level || x.difficulty === +filter.level) && (!filter.type || x.type === filter.type),
  )
  const remove = async (x) => {
    if (!window.confirm(`Xóa câu "${x.title}" khỏi ngân hàng đề? Bài đã giao từ câu này không bị ảnh hưởng.`)) return
    try {
      await api.del(`/bank/questions/${x.id}`)
      questions.setData((l) => l.filter((y) => y.id !== x.id))
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }

  return (
    <div className="two-col">
      <section className="stack" aria-labelledby="q-h">
        <div className="row row--between">
          <h2 className="section-title" id="q-h" style={{ margin: 0 }}>
            <Database size={ICON} aria-hidden="true" /> Câu hỏi ({list.length})
          </h2>
          <div className="row">
            <Button variant="secondary" size="sm" icon={Code2} onClick={() => setEditing(newDraft('CODING'))}>Thêm câu Lập trình</Button>
            <Button variant="secondary" size="sm" icon={Sigma} onClick={() => setEditing(newDraft('ALGEBRA'))}>Thêm câu Toán</Button>
          </div>
        </div>
        <div className="form-grid">
          <Field label="Chủ đề">
            <Select value={filter.topic} onChange={(e) => setFilter((f) => ({ ...f, topic: e.target.value }))}>
              <option value="">Tất cả</option>
              {(topics.data || []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              <option value="none">Chưa phân chủ đề</option>
            </Select>
          </Field>
          <Field label="Độ khó">
            <Select value={filter.level} onChange={(e) => setFilter((f) => ({ ...f, level: e.target.value }))}>
              <option value="">Tất cả</option>
              {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n} sao</option>)}
            </Select>
          </Field>
          <Field label="Loại">
            <Select value={filter.type} onChange={(e) => setFilter((f) => ({ ...f, type: e.target.value }))}>
              <option value="">Tất cả</option>
              <option value="CODING">Lập trình</option>
              <option value="ALGEBRA">Toán</option>
            </Select>
          </Field>
        </div>
        {questions.loading ? (
          <SkeletonRows n={3} />
        ) : questions.error ? (
          <ErrorState error={questions.error} onRetry={questions.reload} />
        ) : list.length === 0 ? (
          <EmptyState title="Chưa có câu hỏi nào" text="Thêm câu hỏi ở đây, hoặc đánh dấu “Lưu vào ngân hàng đề” khi giao bài." />
        ) : (
          <div className="task-list">
            {list.map((x) => (
              <Card key={x.id} className="task">
                <span className="task__icon" aria-hidden="true">{x.type === 'CODING' ? <Code2 size={ICON} /> : <Sigma size={ICON} />}</span>
                <span className="stack-sm" style={{ gap: 2, minWidth: 0 }}>
                  <span className="task__title">{x.title}</span>
                  <span className="task__meta">
                    <span>{TYPE_LABEL[x.type]}</span>
                    <span>{topicName[x.topic_id] || 'Chưa phân chủ đề'}</span>
                    {x.type === 'CODING' && <span className="num">{x.tests.length} test</span>}
                  </span>
                </span>
                <span className="row" style={{ flexWrap: 'nowrap', gap: 'var(--s-1)' }}>
                  <StarRating value={x.difficulty} />
                  <Button variant="ghost" size="sm" icon={Pencil} aria-label={`Sửa ${x.title}`} onClick={() => setEditing(bankToDraft(x))} />
                  <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Xóa ${x.title}`} onClick={() => remove(x)} />
                </span>
              </Card>
            ))}
          </div>
        )}
      </section>
      <Topics code={code} topics={topics} onDeleted={(id) => questions.setData((l) => l?.map((x) => (x.topic_id === id ? { ...x, topic_id: null } : x)))} />
    </div>
  )
}

/** Giảng viên tự thêm, đổi tên, xóa chủ đề của học phần. */
function Topics({ code, topics, onDeleted }) {
  const toast = useToast()
  const [name, setName] = useState('')
  const [renaming, setRenaming] = useState(null) // { id, name }
  const [error, setError] = useState('')
  const add = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    try {
      const t = await api.post('/bank/topics', { course_code: code, name: name.trim() })
      topics.setData((l) => [...l, t].sort((a, b) => a.name.localeCompare(b.name, 'vi')))
      setName('')
      setError('')
    } catch (err) {
      setError(err.message)
    }
  }
  const rename = async (e) => {
    e.preventDefault()
    try {
      const t = await api.patch(`/bank/topics/${renaming.id}`, { name: renaming.name.trim() })
      topics.setData((l) => l.map((x) => (x.id === t.id ? t : x)))
      setRenaming(null)
    } catch (err) {
      toast({ message: err.message, tone: 'error' })
    }
  }
  const remove = async (t) => {
    if (!window.confirm(`Xóa chủ đề "${t.name}"? Câu hỏi thuộc chủ đề này vẫn giữ, chuyển sang "Chưa phân chủ đề".`)) return
    try {
      await api.del(`/bank/topics/${t.id}`)
      topics.setData((l) => l.filter((x) => x.id !== t.id))
      onDeleted(t.id)
    } catch (err) {
      toast({ message: err.message, tone: 'error' })
    }
  }
  return (
    <section className="stack" aria-labelledby="t-h">
      <h2 className="section-title" id="t-h" style={{ margin: 0 }}>
        <Tag size={ICON} aria-hidden="true" /> Chủ đề
      </h2>
      <Card>
        <div className="card__body stack-sm">
          {topics.loading ? (
            <SkeletonRows n={2} />
          ) : topics.error ? (
            <ErrorState error={topics.error} onRetry={topics.reload} />
          ) : topics.data.length === 0 ? (
            <span className="small muted">Chưa có chủ đề nào.</span>
          ) : (
            topics.data.map((t) =>
              renaming?.id === t.id ? (
                <form key={t.id} className="row" style={{ flexWrap: 'nowrap' }} onSubmit={rename}>
                  <Input aria-label="Tên chủ đề" value={renaming.name} autoFocus onChange={(e) => setRenaming({ ...renaming, name: e.target.value })} />
                  <Button type="submit" size="sm">Lưu</Button>
                  <Button variant="ghost" size="sm" onClick={() => setRenaming(null)}>Hủy</Button>
                </form>
              ) : (
                <div key={t.id} className="row row--between">
                  <span>{t.name}</span>
                  <span className="row" style={{ gap: 'var(--s-1)' }}>
                    <Button variant="ghost" size="sm" icon={Pencil} aria-label={`Đổi tên ${t.name}`} onClick={() => setRenaming({ id: t.id, name: t.name })} />
                    <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Xóa chủ đề ${t.name}`} onClick={() => remove(t)} />
                  </span>
                </div>
              ),
            )
          )}
          <form className="row" style={{ flexWrap: 'nowrap', marginTop: 'var(--s-2)' }} onSubmit={add}>
            <Input aria-label="Chủ đề mới" placeholder="Chủ đề mới, ví dụ Tích phân" value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
            <Button type="submit" size="sm" icon={Plus} disabled={!name.trim()}>Thêm</Button>
          </form>
          {error && <span className="field__error" role="alert">{error}</span>}
        </div>
      </Card>
    </section>
  )
}
