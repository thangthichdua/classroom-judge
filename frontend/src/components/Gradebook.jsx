// Bảng điểm của lớp cho giảng viên: điểm tối đa, công thức kiểu Excel, nhập điểm từng ô (dán được cả cột từ Excel).
import { Calculator, Settings2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { GRADE_ITEMS, parseScore, showScore } from '../lib/grades.js'
import { Button, Card, EmptyState, ErrorState, Field, ICON, Input, SkeletonRows, useAsync, useToast } from './ui.jsx'

export default function Gradebook({ room }) {
  const url = `/classrooms/${room.id}/grades`
  const q = useAsync(() => api.get(url), [url])
  const [settings, setSettings] = useState(false)
  if (q.loading) return <SkeletonRows n={4} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  const { scheme, rows, sessions } = q.data
  const setRow = (r) => q.setData((d) => ({ ...d, rows: d.rows.map((x) => (x.student_id === r.student_id ? r : x)) }))
  return (
    <div className="stack">
      <div className="row row--between">
        <p className="small muted">
          Ô có nền trắng nhập được (gõ rồi rời ô để lưu; dán một cột điểm từ Excel vào ô đầu sẽ điền xuống các dòng dưới).
          Đã điểm danh <span className="num">{sessions}</span> buổi.
        </p>
        <Button variant="secondary" icon={Settings2} onClick={() => setSettings((s) => !s)} aria-expanded={settings}>
          Điểm tối đa và công thức
        </Button>
      </div>
      {settings && <SchemeForm url={url} scheme={scheme} onSaved={(d) => (q.setData(d), setSettings(false))} />}
      {rows.length === 0 ? (
        <EmptyState title="Lớp chưa có sinh viên nào" text="Bảng điểm có khi sinh viên vào lớp." />
      ) : (
        <div className="table-wrap">
          <table className="table gradebook">
            <caption className="sr-only">Bảng điểm lớp {room.name}</caption>
            <thead>
              <tr>
                <th scope="col">MSSV</th>
                <th scope="col">Họ và tên</th>
                {GRADE_ITEMS.map((i) => (
                  <th key={i.k} scope="col" className="num" title={i.hint}>
                    {i.label}
                    <span className="gradebook__max">/{showScore(scheme[`max_${i.k}`])} · {i.code}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, ri) => (
                <tr key={r.student_id}>
                  <td className="mono num">{r.mssv}</td>
                  <td>{r.full_name}</td>
                  {GRADE_ITEMS.map((i) =>
                    i.manual ? (
                      <td key={i.k}>
                        <ScoreCell url={url} rows={rows} ri={ri} item={i} max={scheme[`max_${i.k}`]} onSaved={setRow} />
                        {i.k === 'dd' && r.attendance.absent > 0 && <span className="tiny muted num">vắng {r.attendance.absent}</span>}
                      </td>
                    ) : (
                      <td key={i.k} className={`num gradebook__auto${i.k === 'hp' ? ' gradebook__final' : ''}`}>{showScore(r[i.k])}</td>
                    ),
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

/** Một ô điểm nhập tay: lưu khi rời ô; dán nhiều dòng thì điền xuống các sinh viên bên dưới. */
function ScoreCell({ url, rows, ri, item, max, onSaved }) {
  const toast = useToast()
  const r = rows[ri]
  const shown = (v) => (v == null ? '' : showScore(v))
  const [text, setText] = useState(shown(r[item.k]))
  const [busy, setBusy] = useState(false)
  useEffect(() => setText(shown(r[item.k])), [r[item.k]]) // eslint-disable-line react-hooks/exhaustive-deps -- ô dưới được điền khi dán ở ô trên
  const save = async (row, raw) => {
    const value = parseScore(raw)
    if (value === undefined) throw new Error(`"${raw}" không phải điểm hợp lệ (tối đa 2 chữ số thập phân)`)
    if (value !== null && +value > +max) throw new Error(`${row.full_name}: ${raw} vượt điểm tối đa ${showScore(max)}`)
    const updated = await api.patch(`${url}/${row.student_id}`, { [item.k]: value })
    onSaved(updated)
    return updated
  }
  const commit = async () => {
    if (text === shown(r[item.k])) return
    setBusy(true)
    try {
      const u = await save(r, text)
      setText(shown(u[item.k]))
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
      setText(shown(r[item.k]))
    } finally {
      setBusy(false)
    }
  }
  const paste = async (e) => {
    const lines = e.clipboardData.getData('text').split(/\r?\n/).map((s) => s.split('\t')[0].trim())
    while (lines.length && lines.at(-1) === '') lines.pop()
    if (lines.length < 2) return // một giá trị: dán bình thường
    e.preventDefault()
    setBusy(true)
    let done = 0
    for (const [i, raw] of lines.entries()) {
      const row = rows[ri + i]
      if (!row) break
      try {
        const u = await save(row, raw)
        if (i === 0) setText(shown(u[item.k]))
        done++
      } catch (err) {
        toast({ message: err.message, tone: 'error' })
      }
    }
    setBusy(false)
    toast({ message: `Đã dán ${done} điểm ${item.label.toLowerCase()}` })
  }
  return (
    <input
      className="input input--cell num"
      inputMode="decimal"
      aria-label={`${item.label} của ${r.full_name}`}
      placeholder={item.k === 'dd' ? showScore(max) : ''}
      value={text}
      disabled={busy}
      onChange={(e) => setText(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
      onPaste={paste}
    />
  )
}

/** Điểm tối đa từng mục và hai công thức tính điểm. */
function SchemeForm({ url, scheme, onSaved }) {
  const toast = useToast()
  const [v, setV] = useState(() => Object.fromEntries(Object.entries(scheme).map(([k, x]) => [k, k.startsWith('max_') ? showScore(x) : x])))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setV((s) => ({ ...s, [k]: e.target.value }))
  const submit = async (e) => {
    e.preventDefault()
    setError('')
    const body = { formula_qt: v.formula_qt, formula_hp: v.formula_hp }
    for (const i of GRADE_ITEMS) {
      const m = parseScore(v[`max_${i.k}`])
      if (!m || +m <= 0) return setError(`Điểm tối đa của ${i.label.toLowerCase()} phải là số lớn hơn 0`)
      body[`max_${i.k}`] = m
    }
    setBusy(true)
    try {
      onSaved(await api.put(`${url}/scheme`, body))
      toast({ message: 'Đã lưu điểm tối đa và công thức' })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Card>
      <form className="card__body stack" onSubmit={submit} noValidate>
        {error && <div className="notice notice--error" role="alert">{error}</div>}
        <fieldset className="fieldset">
          <legend>Điểm tối đa từng mục</legend>
          <div className="form-grid form-grid--max">
            {GRADE_ITEMS.map((i) => (
              <Field key={i.k} label={`${i.label} (${i.code})`}>
                <Input inputMode="decimal" className="num" value={v[`max_${i.k}`]} onChange={set(`max_${i.k}`)} />
              </Field>
            ))}
          </div>
        </fieldset>
        <fieldset className="fieldset">
          <legend>
            <Calculator size={ICON} aria-hidden="true" style={{ verticalAlign: '-3px' }} /> Công thức (nhập như Excel)
          </legend>
          <Field label="Điểm quá trình (QT) =" hint="Dùng TC, BT, DD, GK, CK. Ví dụ =ROUND(0,1*TC + 0,3*BT + 0,1*DD + 0,5*GK; 1)">
            <Input className="input--mono" value={v.formula_qt} onChange={set('formula_qt')} spellCheck={false} />
          </Field>
          <Field label="Điểm học phần (HP) =" hint="Dùng thêm QT. Ví dụ =ROUND(0,3*QT + 0,7*CK; 1) hoặc =IF(CK < 3; 0; ROUND(0,4*QT + 0,6*CK; 1))">
            <Input className="input--mono" value={v.formula_hp} onChange={set('formula_hp')} spellCheck={false} />
          </Field>
          <p className="tiny muted">
            Hàm: ROUND, ROUNDUP, ROUNDDOWN, MIN, MAX, SUM, AVERAGE, ABS, IF, AND, OR. Toán tử + - * / ^ và so sánh = &lt;&gt; &lt; &lt;= &gt; &gt;=.
            Ngăn đối số bằng dấu ; (khi đó dấu phẩy là dấu thập phân). Mục chưa có điểm được tính là 0.
          </p>
        </fieldset>
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <Button type="submit" loading={busy}>Lưu</Button>
        </div>
      </form>
    </Card>
  )
}
