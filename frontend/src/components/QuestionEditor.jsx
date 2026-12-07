// Soạn một câu hỏi (bài lập trình hoặc Toán): dùng chung cho trang giao bài (nhiều câu một lần) và ngân hàng đề.
import { Check, Dices, FileUp, Plus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { api } from '../api.js'
import { formatBytes, LANG_LABEL, pairFiles } from '../lib/format.js'
import { randomSeed } from '../lib/useTemplatePreview.js'
import SyntaxDictionary from './SyntaxDictionary.jsx'
import TemplatePreview from './TemplatePreview.jsx'
import { MathText } from './TeX.jsx'
import {
  Button, Card, DateTimeInput, Field, Input, Select, StarRating, Textarea, useForm,
} from './ui.jsx'

const pad = (n) => String(n).padStart(2, '0')
const toLocal = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
export function defaultDue(days) {
  const d = new Date()
  d.setDate(d.getDate() + days)
  d.setHours(23, 59, 0, 0)
  return toLocal(d)
}
const NAME = /^[A-Za-z][A-Za-z0-9_]{0,19}$/
const num = (v) => v !== '' && Number.isFinite(Number(v))
const LETTERS = 'ABCDEFGHIJ'
// Biến hàm của đồ án 1: tập giá trị gồm tên hàm cơ bản, ví dụ f thuộc {sin, cos}
const FUNCTION_NAMES = ['sqrt', 'exp', 'log', 'ln', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'sinh', 'cosh', 'tanh', 'abs']
const setValue = (s) => (num(s) ? +s : s)
const MAX_TEST_CHARS = 1_000_000 // như backend; test lớn hơn thì tải tệp ở trang quản lý bài
export const QTYPES = [
  { v: 'NUMERIC', label: 'Điền đáp án số' },
  { v: 'SINGLE', label: 'Trắc nghiệm một đáp án' },
  { v: 'MULTIPLE', label: 'Trắc nghiệm nhiều đáp án' },
  { v: 'LOGIC', label: 'Trắc nghiệm logic (quy tắc chọn)' },
]
export const VAR_KIND = { RANGE: 'Khoảng', SET: 'Tập giá trị/hàm cơ bản', FUNCTION: 'Biểu thức' }

const STARTER_OPTIONS = [
  { text: '@a**(n+1)/(n+1)@', correct: true },
  { text: '@a**n/n@', correct: false },
  { text: '@a**(n+1)@', correct: false },
  { text: '@n*a**(n-1)@', correct: false },
]
const STARTER_VARS = [
  { name: 'a', kind: 'RANGE', min: '1', max: '5', step: '1', values: '', expr: '' },
  { name: 'n', kind: 'SET', min: '', max: '', step: '', values: '1, 2, 3', expr: '' },
]
const BASE_VALUES = {
  title: '', description: '', max_score: '10', due_at: '', close_at: '', score_policy: 'BEST',
  time_limit_ms: '1000', memory_mb: '64', latex_template: '\\int_0^{a} x^{n}\\,dx', solution_expr: 'a**(n+1)/(n+1)',
  tolerance: '0.000001', max_attempts: '3', question_type: 'NUMERIC', columns: '2',
  logic_rule: "if n > 1:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'",
}
const SCHEDULE = ['max_score', 'due_at', 'close_at', 'score_policy']

let seq = 0
const uid = () => `q${Date.now()}-${seq++}`

/** Câu hỏi mới; schedule = điểm, hạn nộp, hạn đóng, cách tính điểm (lấy theo câu trước cho đỡ gõ lại). */
export function newDraft(type, schedule = {}) {
  return {
    key: uid(), type,
    values: { ...BASE_VALUES, due_at: defaultDue(7), close_at: defaultDue(8), ...schedule },
    langs: ['C', 'CPP', 'PYTHON'], vars: STARTER_VARS, options: STARTER_OPTIONS, tests: [],
    bank: { save: false, id: null, topic_id: '', difficulty: 3 },
  }
}

export const scheduleOf = (d) => Object.fromEntries(SCHEDULE.map((k) => [k, d.values[k]]))

const variablesBody = (list) => list.map((x) => ({
  name: x.name,
  kind: x.kind,
  domain_spec:
    x.kind === 'RANGE' ? { min: +x.min, max: +x.max, step: +x.step }
      : x.kind === 'SET' ? { values: x.values.split(',').map((s) => s.trim()).filter(Boolean).map(setValue) }
        : { expr: x.expr },
}))

function algebraSpec(d) {
  const v = d.values
  const q = v.question_type
  return {
    latex_template: v.latex_template, question_type: q, solution_expr: q === 'NUMERIC' ? v.solution_expr : '',
    tolerance: +v.tolerance, max_attempts: +v.max_attempts, columns: +v.columns,
    options: q === 'NUMERIC' ? [] : d.options.map((o) => o.text.trim()),
    correct: q === 'NUMERIC' || q === 'LOGIC' ? [] : d.options.flatMap((o, i) => (o.correct ? [i] : [])),
    logic_rule: q === 'LOGIC' ? v.logic_rule : '',
    variables: variablesBody(d.vars),
  }
}

/** Phần nội dung câu hỏi (giống nhau giữa bài giao và câu trong ngân hàng). */
function content(d) {
  const v = d.values
  const out = { type: d.type, title: v.title.trim(), description: v.description }
  if (d.type === 'CODING') {
    out.coding = { time_limit_ms: +v.time_limit_ms, memory_limit_kb: +v.memory_mb * 1024, languages: d.langs }
    out.tests = d.tests.map((t) => ({ input: t.input, output: t.output, weight: t.weight || '1', is_sample: t.is_sample }))
  } else if (d.type === 'ALGEBRA') {
    out.algebra = algebraSpec(d)
  }
  return out
}

/** Một bài trong assignment: không có hạn riêng, hạn lấy theo assignment. */
export const draftToItem = (d) => ({ ...content(d), max_score: d.values.max_score, score_policy: d.values.score_policy })

export function draftToAssignment(d) {
  const v = d.values
  return { ...draftToItem(d), due_at: new Date(v.due_at).toISOString(), close_at: new Date(v.close_at).toISOString() }
}

export function draftToBank(d, courseCode) {
  return { ...content(d), course_code: courseCode, topic_id: d.bank.topic_id ? +d.bank.topic_id : null, difficulty: d.bank.difficulty }
}

const str = (x) => (x == null ? '' : String(x))

/** Câu trong ngân hàng -> câu hỏi soạn được; giữ id để lưu ngược lại vào đúng câu đó. */
export function bankToDraft(q, schedule = {}) {
  const d = newDraft(q.type, schedule)
  d.values = { ...d.values, title: q.title, description: q.description }
  d.bank = { save: false, id: q.id, topic_id: str(q.topic_id), difficulty: q.difficulty }
  if (q.coding) {
    d.values.time_limit_ms = str(q.coding.time_limit_ms)
    d.values.memory_mb = str(Math.round(q.coding.memory_limit_kb / 1024))
    d.langs = q.coding.languages
    d.tests = (q.tests || []).map((t) => ({ ...t, weight: str(Number(t.weight)) }))
  }
  if (q.algebra) {
    const a = q.algebra
    Object.assign(d.values, {
      latex_template: a.latex_template, question_type: a.question_type, solution_expr: a.solution_expr || '',
      tolerance: str(a.tolerance), max_attempts: str(a.max_attempts), columns: str(a.columns), logic_rule: a.logic_rule || '',
    })
    d.vars = a.variables.map((x) => ({
      name: x.name, kind: x.kind, min: str(x.domain_spec.min), max: str(x.domain_spec.max), step: str(x.domain_spec.step),
      values: (x.domain_spec.values || []).join(', '), expr: x.domain_spec.expr || '',
    }))
    d.options = a.question_type === 'NUMERIC' ? STARTER_OPTIONS : a.options.map((text, i) => ({ text, correct: a.correct.includes(i) }))
  }
  return d
}

/** Lỗi của một biến (giống kiểm tra AlgebraSpec ở backend) để báo ngay khi gõ. */
export function variableError(v, before) {
  if (!NAME.test(v.name)) return 'Tên bắt đầu bằng chữ cái, chỉ gồm chữ, số, _'
  if (before.includes(v.name)) return `Trùng tên biến ${v.name}`
  if (v.kind === 'RANGE') {
    if (![v.min, v.max, v.step].every(num)) return 'Cần đủ ba số min, max, bước'
    if (+v.min > +v.max) return 'min phải nhỏ hơn hoặc bằng max'
    if (+v.step <= 0) return 'Bước phải lớn hơn 0'
  }
  if (v.kind === 'SET') {
    const vals = v.values.split(',').map((x) => x.trim()).filter(Boolean)
    if (!vals.length || !vals.every((x) => num(x) || FUNCTION_NAMES.includes(x))) {
      return 'Nhập các số hoặc tên hàm cơ bản (sin, cos, exp...) cách nhau bằng dấu phẩy'
    }
  }
  if (v.kind === 'FUNCTION' && !v.expr.trim()) return 'Nhập biểu thức, ví dụ a + b'
  return ''
}

/** Lỗi của danh sách phương án (giống kiểm tra AlgebraSpec ở backend) để báo ngay khi soạn. */
export function optionsProblem(qtype, options) {
  if (qtype === 'NUMERIC') return ''
  if (options.length < 2 || options.some((o) => !o.text.trim())) return 'Cần ít nhất 2 phương án, không để trống'
  if (new Set(options.map((o) => o.text.trim())).size < options.length) return 'Hai phương án đang giống hệt nhau'
  if (qtype === 'LOGIC') return ''
  const right = options.filter((o) => o.correct).length
  if (!right) return 'Đánh dấu phương án đúng'
  if (qtype === 'SINGLE' && right > 1) return 'Trắc nghiệm một đáp án: chỉ đánh dấu một phương án'
  return ''
}

export function testsProblem(tests) {
  if (tests.some((t) => !t.output.trim())) return 'Test nào cũng cần output'
  if (tests.some((t) => t.input.length > MAX_TEST_CHARS || t.output.length > MAX_TEST_CHARS)) {
    return 'Test quá 1 MB: hãy tải tệp ở trang quản lý bài sau khi giao'
  }
  if (tests.some((t) => !(num(t.weight) && +t.weight > 0))) return 'Trọng số phải lớn hơn 0'
  return ''
}

/**
 * mode "assign": có điểm, hạn nộp, hạn đóng và ô "lưu vào ngân hàng đề".
 * mode "bank": câu hỏi trong ngân hàng đề, bắt buộc chọn chủ đề/độ khó, không có lịch.
 */
export default function QuestionEditor({ draft, mode = 'assign', dated = true, topics = [], onSave, onCancel, saveLabel = 'Lưu câu hỏi' }) {
  const type = draft.type
  const assign = mode === 'assign'
  const withDates = assign && dated // bài trong một assignment dùng hạn của assignment
  const [langs, setLangs] = useState(draft.langs)
  const [vars, setVars] = useState(draft.vars)
  const [options, setOptions] = useState(draft.options)
  const [tests, setTests] = useState(draft.tests)
  const [bank, setBank] = useState(draft.bank)
  const [seed, setSeed] = useState(randomSeed) // bộ tham số của ô xem trước
  const [trial, setTrial] = useState(null) // kết quả bốc thử trên máy chủ
  const [trialBusy, setTrialBusy] = useState(false)
  const [error, setError] = useState('')
  const form = useForm(draft.values, {
    title: (v) => (v.trim() ? '' : 'Vui lòng đặt tên bài'),
    max_score: (v) => (!assign || (num(v) && +v > 0 && +v < 1000) ? '' : 'Điểm tối đa là số lớn hơn 0'),
    due_at: (v) => (!withDates || v ? '' : 'Nhập hạn nộp dạng dd/mm/yyyy hh:mm'),
    close_at: (v, all) => (!withDates ? '' : !v ? 'Nhập hạn đóng dạng dd/mm/yyyy hh:mm' : v < all.due_at ? 'Hạn đóng phải sau hoặc bằng hạn nộp' : ''),
    time_limit_ms: (v) => (type !== 'CODING' || (+v >= 100 && +v <= 10000) ? '' : 'Từ 100 đến 10 000 ms'),
    memory_mb: (v) => (type !== 'CODING' || (+v >= 16 && +v <= 1024) ? '' : 'Từ 16 đến 1024 MB'),
    latex_template: (v) => (type !== 'ALGEBRA' || v.trim() ? '' : 'Nhập mẫu đề LaTeX'),
    solution_expr: (v, all) => (type !== 'ALGEBRA' || all.question_type !== 'NUMERIC' || v.trim() ? '' : 'Nhập biểu thức đáp án'),
    tolerance: (v, all) => (type !== 'ALGEBRA' || all.question_type !== 'NUMERIC' || (num(v) && +v > 0) ? '' : 'Sai số phải lớn hơn 0'),
    logic_rule: (v, all) => (type !== 'ALGEBRA' || all.question_type !== 'LOGIC' || v.includes('correct_ans') ? '' : 'Quy tắc phải gán correct_ans'),
    max_attempts: (v) => (type !== 'ALGEBRA' || (+v >= 1 && +v <= 100) ? '' : 'Từ 1 đến 100 lượt'),
  })
  const varErrors = vars.map((v, i) => variableError(v, vars.slice(0, i).map((x) => x.name)))
  const qtype = form.values.question_type
  const optionsError = optionsProblem(qtype, options)
  const testsError = type === 'CODING' ? testsProblem(tests) : ''
  const current = () => ({ ...draft, values: form.values, langs, vars, options, tests, bank })

  // Ô xem trước chỉ gửi các biến đã hợp lệ, để lúc đang gõ dở một biến vẫn xem được đề
  const previewDraft = {
    latex_template: form.values.latex_template,
    variables: variablesBody(vars.filter((_, i) => !varErrors[i])),
    options: qtype === 'NUMERIC' ? [] : options.map((o) => o.text.trim()),
  }

  /** Bốc thử trên máy chủ (Preview của đồ án 1): tính các khối @...@, xáo phương án, quét bad seed. */
  const tryOnServer = async () => {
    setTrialBusy(true)
    try {
      setTrial(await api.post(`/algebra/preview?seed=${Math.floor(Math.random() * 1e6)}`, algebraSpec(current())))
    } catch (err) {
      setTrial({ error: err.fields ? Object.values(err.fields).join('; ') : err.message, failedAll: true })
    } finally {
      setTrialBusy(false)
    }
  }

  const save = (e) => {
    e.preventDefault()
    const ok = form.validate()
    const bad = !ok || (type === 'CODING' && (!langs.length || testsError)) || (type === 'ALGEBRA' && (varErrors.some(Boolean) || optionsError))
    if (bad) {
      setError('Một vài ô chưa hợp lệ, xem chỗ được đánh dấu đỏ')
      return
    }
    setError('')
    onSave(current())
  }

  const setVar = (i, patch) => setVars((list) => list.map((x, j) => (j === i ? { ...x, ...patch } : x)))
  const bankBox = (
    <Card>
      <div className="card__body stack">
        <h2 className="section-title">Ngân hàng đề</h2>
        {assign && (
          <label className="check">
            <input type="checkbox" checked={bank.save} onChange={(e) => setBank((b) => ({ ...b, save: e.target.checked }))} />
            {bank.id ? 'Cập nhật câu hỏi này trong ngân hàng đề' : 'Lưu câu hỏi này vào ngân hàng đề'}
          </label>
        )}
        {(!assign || bank.save) && (
          <div className="form-grid form-grid--2">
            <Field label="Chủ đề" hint={topics.length ? undefined : 'Chưa có chủ đề; thêm ở trang Ngân hàng đề'}>
              <Select value={bank.topic_id} onChange={(e) => setBank((b) => ({ ...b, topic_id: e.target.value }))}>
                <option value="">Chưa phân chủ đề</option>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </Select>
            </Field>
            <div className="field">
              <span className="field__label">Độ khó</span>
              <StarRating value={bank.difficulty} onChange={(n) => setBank((b) => ({ ...b, difficulty: n }))} />
            </div>
          </div>
        )}
      </div>
    </Card>
  )

  return (
    <form className="stack-lg" onSubmit={save} noValidate style={{ maxWidth: 820 }}>
      {error && (
        <div className="notice notice--error" role="alert">
          <span>{error}</span>
        </div>
      )}
      <Card>
        <div className="card__body stack">
          <Field label="Tên bài" error={form.errors.title}>
            <Input {...form.bind('title')} placeholder={type === 'CODING' ? 'Tổng hai số' : 'Tích phân xác định'} />
          </Field>
          <Field label="Mô tả đề" hint={type === 'CODING' ? 'Ghi rõ định dạng vào/ra và ví dụ' : 'Lời dẫn thêm cho sinh viên (không bắt buộc)'}>
            <Textarea rows={type === 'CODING' ? 6 : 3} {...form.bind('description')} />
          </Field>
          {assign && (
            <>
              <div className="form-grid form-grid--2">
                <Field label="Điểm tối đa" error={form.errors.max_score}>
                  <Input type="number" min="0.01" step="0.5" {...form.bind('max_score')} />
                </Field>
                <Field label="Tính điểm theo">
                  <Select {...form.bind('score_policy')}>
                    <option value="BEST">Lần nộp cao nhất</option>
                    <option value="LAST">Lần nộp cuối</option>
                  </Select>
                </Field>
              </div>
              {withDates && (
                <div className="form-grid form-grid--2">
                  <Field label="Hạn nộp" hint="Nộp sau hạn này bị ghi là nộp trễ" error={form.errors.due_at}>
                    <DateTimeInput {...form.bind('due_at')} />
                  </Field>
                  <Field label="Hạn đóng" hint="Sau hạn này không nhận bài" error={form.errors.close_at}>
                    <DateTimeInput {...form.bind('close_at')} />
                  </Field>
                </div>
              )}
            </>
          )}
        </div>
      </Card>

      {type === 'CODING' ? (
        <>
          <Card>
            <div className="card__body stack">
              <h2 className="section-title">Cấu hình chấm</h2>
              <div className="form-grid form-grid--2">
                <Field label="Giới hạn thời gian (ms / test)" error={form.errors.time_limit_ms}>
                  <Input type="number" min={100} max={10000} step={100} {...form.bind('time_limit_ms')} />
                </Field>
                <Field label="Giới hạn bộ nhớ (MB)" error={form.errors.memory_mb}>
                  <Input type="number" min={16} max={1024} {...form.bind('memory_mb')} />
                </Field>
              </div>
              <fieldset className="fieldset">
                <legend className="field__label">Ngôn ngữ cho phép</legend>
                <div className="row">
                  {['C', 'CPP', 'PYTHON'].map((l) => (
                    <label key={l} className="check">
                      <input type="checkbox" checked={langs.includes(l)} onChange={(e) => setLangs((s) => (e.target.checked ? [...s, l] : s.filter((x) => x !== l)))} />
                      {LANG_LABEL[l]}
                    </label>
                  ))}
                </div>
                {!langs.length && <span className="field__error" role="alert">Chọn ít nhất một ngôn ngữ</span>}
              </fieldset>
            </div>
          </Card>
          <TestsEditor tests={tests} setTests={setTests} error={testsError} />
        </>
      ) : (
        <Card>
          <div className="card__body stack">
            <h2 className="section-title">Đề cá nhân hóa</h2>
            <Field label="Loại câu hỏi">
              <Select {...form.bind('question_type')}>
                {QTYPES.map((q) => (
                  <option key={q.v} value={q.v}>{q.label}</option>
                ))}
              </Select>
            </Field>
            <Field
              label="Mẫu đề (LaTeX)"
              hint="Tên biến trong ngoặc nhọn {a}; phép tính SymPy giữa hai dấu @, ví dụ @integrate(x**n, (x, 0, a))@; chữ xen công thức thì bọc công thức bằng $...$"
              error={form.errors.latex_template}
            >
              <Textarea className="textarea--mono" rows={3} {...form.bind('latex_template')} />
            </Field>
            <SyntaxDictionary />
            <div className="stack-sm">
              <div className="row row--between">
                <span className="field__label">Xem trước như sinh viên thấy</span>
                <Button variant="ghost" size="sm" icon={Dices} onClick={() => setSeed(randomSeed())}>
                  Bộ tham số khác
                </Button>
              </div>
              <TemplatePreview draft={previewDraft} seed={seed} columns={+form.values.columns} />
            </div>

            <fieldset className="fieldset">
              <legend className="field__label">Biến ngẫu nhiên</legend>
              {vars.map((v, i) => (
                <div key={i} className="stack-sm" style={{ padding: 'var(--s-3)', border: '1px solid var(--c-border)', borderRadius: 'var(--r-control)' }}>
                  <div className="form-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))', alignItems: 'end' }}>
                    <Field label="Tên">
                      <Input className="mono" value={v.name} onChange={(e) => setVar(i, { name: e.target.value })} />
                    </Field>
                    <Field label="Loại">
                      <Select value={v.kind} onChange={(e) => setVar(i, { kind: e.target.value })}>
                        {Object.entries(VAR_KIND).map(([k, label]) => (
                          <option key={k} value={k}>{label}</option>
                        ))}
                      </Select>
                    </Field>
                    {v.kind === 'RANGE' &&
                      ['min', 'max', 'step'].map((k) => (
                        <Field key={k} label={{ min: 'Nhỏ nhất', max: 'Lớn nhất', step: 'Bước' }[k]}>
                          <Input type="number" value={v[k]} onChange={(e) => setVar(i, { [k]: e.target.value })} />
                        </Field>
                      ))}
                    {v.kind === 'SET' && (
                      <Field label="Các giá trị hoặc hàm">
                        <Input value={v.values} placeholder="1, 2, 3 hoặc sin, cos" onChange={(e) => setVar(i, { values: e.target.value })} />
                      </Field>
                    )}
                    {v.kind === 'FUNCTION' && (
                      <Field label="Biểu thức của biến trước">
                        <Input className="mono" value={v.expr} placeholder="a + b" onChange={(e) => setVar(i, { expr: e.target.value })} />
                      </Field>
                    )}
                    <Button variant="ghost" icon={Trash2} aria-label={`Xóa biến ${v.name || i + 1}`} disabled={vars.length === 1} onClick={() => setVars((l) => l.filter((_, j) => j !== i))} />
                  </div>
                  {varErrors[i] && <span className="field__error" role="alert">{varErrors[i]}</span>}
                </div>
              ))}
              <div>
                <Button variant="secondary" size="sm" icon={Plus} onClick={() => setVars((l) => [...l, { name: '', kind: 'RANGE', min: '1', max: '10', step: '1', values: '', expr: '' }])}>
                  Thêm biến
                </Button>
              </div>
            </fieldset>
            {qtype !== 'NUMERIC' && (
              <OptionsEditor
                qtype={qtype}
                options={options}
                setOptions={(f) => {
                  setTrial(null)
                  setOptions(f)
                }}
                error={optionsError}
              />
            )}
            {qtype === 'LOGIC' && (
              <Field
                label="Quy tắc chọn đáp án"
                hint="if/elif/else theo tham số, gán correct_ans bằng một phương án trong tập trên; hệ thống thêm tối đa 3 phương án sai"
                error={form.errors.logic_rule}
              >
                <Textarea className="textarea--mono" rows={4} spellCheck={false} {...form.bind('logic_rule')} />
              </Field>
            )}
            <div className="form-grid">
              {qtype === 'NUMERIC' ? (
                <>
                  <Field label="Biểu thức đáp án" hint="Cú pháp Python/SymPy, ví dụ a**(n+1)/(n+1) hoặc integrate(x**n, (x, 0, a))" error={form.errors.solution_expr}>
                    <Input className="mono" {...form.bind('solution_expr')} />
                  </Field>
                  <Field label="Sai số chấp nhận" error={form.errors.tolerance}>
                    <Input {...form.bind('tolerance')} />
                  </Field>
                </>
              ) : (
                <Field label="Trình bày phương án">
                  <Select {...form.bind('columns')}>
                    <option value="1">1 cột (câu dài)</option>
                    <option value="2">2 cột</option>
                    <option value="4">4 cột</option>
                  </Select>
                </Field>
              )}
              <Field label="Số lượt nộp" error={form.errors.max_attempts}>
                <Input type="number" min={1} max={100} {...form.bind('max_attempts')} />
              </Field>
            </div>
            <div className="stack-sm">
              <div>
                <Button variant="secondary" size="sm" icon={Dices} loading={trialBusy} onClick={tryOnServer}>
                  Bốc thử đề như sinh viên nhận
                </Button>
              </div>
              {trial && <TrialResult trial={trial} columns={+form.values.columns} />}
            </div>
          </div>
        </Card>
      )}

      {bankBox}

      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <Button variant="secondary" onClick={onCancel}>
          Hủy
        </Button>
        <Button type="submit" icon={Check}>
          {saveLabel}
        </Button>
      </div>
    </form>
  )
}

/** Soạn test ngay khi giao bài: gõ input/output, hoặc nhập từ các tệp .in/.out ghép theo tên. */
function TestsEditor({ tests, setTests, error }) {
  const fileInput = useRef()
  const [note, setNote] = useState('')
  const set = (i, patch) => setTests((l) => l.map((t, j) => (j === i ? { ...t, ...patch } : t)))
  const importFiles = async (list) => {
    const pairs = pairFiles([...list]).filter((p) => p.in && p.out)
    const big = pairs.filter((p) => p.in.size > MAX_TEST_CHARS || p.out.size > MAX_TEST_CHARS)
    const ok = pairs.filter((p) => !big.includes(p))
    const read = await Promise.all(ok.map(async (p) => ({ input: await p.in.text(), output: await p.out.text(), weight: '1', is_sample: false })))
    setTests((l) => [...l, ...read])
    setNote(
      [
        `Đã thêm ${read.length} test từ tệp.`,
        big.length ? `Bỏ qua ${big.map((p) => `${p.key} (${formatBytes(Math.max(p.in.size, p.out.size))})`).join(', ')}: tệp lớn hơn 1 MB hãy tải ở trang quản lý bài sau khi giao.` : '',
        list.length > ok.length * 2 + big.length * 2 ? 'Tệp không có cặp .in/.out cùng tên bị bỏ qua.' : '',
      ].filter(Boolean).join(' '),
    )
  }
  return (
    <Card>
      <div className="card__body stack">
        <div className="row row--between">
          <h2 className="section-title" style={{ margin: 0 }}>Test case ({tests.length})</h2>
          <div className="row">
            <Button variant="secondary" size="sm" icon={FileUp} onClick={() => fileInput.current.click()}>
              Nhập từ tệp .in/.out
            </Button>
            <Button variant="secondary" size="sm" icon={Plus} onClick={() => setTests((l) => [...l, { input: '', output: '', weight: '1', is_sample: l.length === 0 }])}>
              Thêm test
            </Button>
          </div>
          <input
            ref={fileInput}
            type="file"
            multiple
            accept=".in,.out"
            className="sr-only"
            onChange={(e) => {
              importFiles(e.target.files)
              e.target.value = ''
            }}
          />
        </div>
        {note && <div className="notice" role="status"><span>{note}</span></div>}
        {tests.length === 0 && (
          <span className="small muted">Chưa có test. Sinh viên chỉ nộp được khi bài có ít nhất một test; có thể thêm sau ở trang quản lý bài.</span>
        )}
        {tests.map((t, i) => (
          <div key={i} className="stack-sm" style={{ padding: 'var(--s-3)', border: '1px solid var(--c-border)', borderRadius: 'var(--r-control)' }}>
            <div className="row row--between">
              <strong>Test {i + 1}</strong>
              <div className="row" style={{ flexWrap: 'nowrap' }}>
                <label className="tiny" htmlFor={`tw-${i}`}>Trọng số</label>
                <Input id={`tw-${i}`} type="number" min="0.01" step="0.5" value={t.weight} style={{ width: 80 }} onChange={(e) => set(i, { weight: e.target.value })} />
                <label className="check tiny">
                  <input type="checkbox" checked={t.is_sample} onChange={(e) => set(i, { is_sample: e.target.checked })} />
                  Ví dụ (sinh viên thấy)
                </label>
                <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Xóa test ${i + 1}`} onClick={() => setTests((l) => l.filter((_, j) => j !== i))} />
              </div>
            </div>
            <div className="form-grid form-grid--2">
              <Field label="Input (.in)">
                <Textarea className="textarea--mono" rows={3} spellCheck={false} value={t.input} onChange={(e) => set(i, { input: e.target.value })} />
              </Field>
              <Field label="Output (.out)">
                <Textarea className="textarea--mono" rows={3} spellCheck={false} value={t.output} onChange={(e) => set(i, { output: e.target.value })} />
              </Field>
            </div>
          </div>
        ))}
        {error && tests.length > 0 && <span className="field__error" role="alert">{error}</span>}
      </div>
    </Card>
  )
}

function OptionsEditor({ qtype, options, setOptions, error }) {
  const logic = qtype === 'LOGIC'
  const set = (i, patch) =>
    setOptions((list) =>
      list.map((o, j) => (j === i ? { ...o, ...patch } : qtype === 'SINGLE' && patch.correct ? { ...o, correct: false } : o)),
    )
  return (
    <fieldset className="fieldset" style={{ gap: 'var(--s-2)' }}>
      <legend className="field__label">{logic ? 'Tập đáp án khả thi' : 'Phương án (xáo thứ tự riêng cho từng sinh viên)'}</legend>
      <span className="small muted">
        Dùng được {'{a}'} và @...@ như mẫu đề. Hai phương án trùng nhau sau khi thế số thì hệ thống tự bốc bộ tham số khác.
      </span>
      {options.map((o, i) => (
        <div key={i} className="row" style={{ flexWrap: 'nowrap' }}>
          <strong style={{ width: 20 }}>{LETTERS[i]}.</strong>
          <Input className="mono" aria-label={`Phương án ${LETTERS[i]}`} value={o.text} onChange={(e) => set(i, { text: e.target.value })} />
          {!logic && (
            <label className="check" style={{ whiteSpace: 'nowrap' }}>
              <input type={qtype === 'SINGLE' ? 'radio' : 'checkbox'} name="correct" checked={o.correct} onChange={(e) => set(i, { correct: e.target.checked })} />
              Đúng
            </label>
          )}
          <Button variant="ghost" icon={Trash2} aria-label={`Xóa phương án ${LETTERS[i]}`} disabled={options.length <= 2} onClick={() => setOptions((l) => l.filter((_, j) => j !== i))} />
        </div>
      ))}
      {error && (
        <span className="field__error" role="alert">
          {error}
        </span>
      )}
      <div>
        <Button variant="secondary" size="sm" icon={Plus} disabled={options.length >= LETTERS.length} onClick={() => setOptions((l) => [...l, { text: '', correct: false }])}>
          Thêm phương án
        </Button>
      </div>
    </fieldset>
  )
}

function TrialResult({ trial, columns }) {
  if (trial.failedAll) {
    return (
      <div className="notice notice--error" role="alert">
        <span>{trial.error}</span>
      </div>
    )
  }
  const right = trial.choices ? trial.answer.split(',') : []
  const bad = trial.rerolled + trial.failed
  return (
    <div className="stack-sm" aria-live="polite">
      <div className="katex-preview" style={{ fontSize: 'var(--fs-20)', textAlign: 'center' }}>
        <MathText text={trial.statement} block />
      </div>
      {trial.choices && (
        <div className="choices" style={{ '--cols': columns }}>
          {trial.choices.map((c, i) => (
            <div key={i} className="choice" style={right.includes(LETTERS[i]) ? { borderColor: 'var(--c-ac)' } : undefined}>
              <span className="choice__letter">{LETTERS[i]}.</span>
              <MathText text={c} plain />
            </div>
          ))}
        </div>
      )}
      <span className="small">
        Tham số <code>{JSON.stringify(trial.params)}</code> · Đáp án{' '}
        <strong className="mono">{trial.choices ? trial.answer : Number(trial.answer)}</strong>
      </span>
      <div className={`notice ${trial.failed ? 'notice--error' : bad ? 'notice--warn' : ''}`} role="status">
        <span>
          Đã quét {trial.sampled} seed: {trial.rerolled} seed phải bốc lại (đáp án không xác định hoặc phương án trùng),{' '}
          {trial.failed} seed không sinh được đề.
          {trial.failed ? ` Lỗi: ${trial.error}` : bad ? '' : ' Mọi seed đều an toàn.'}
        </span>
      </div>
    </div>
  )
}
