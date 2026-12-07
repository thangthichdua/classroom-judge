import { CheckCircle2, Lock, Send, Timer, XCircle } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import ItemNav from '../components/ItemNav.jsx'
import { MathText } from '../components/TeX.jsx'
import {
  Button, Celebrate, Deadline, ErrorState, Field, ICON, Input, Skeleton, StatusBadge, useAsync, useToast,
  VerdictBadge,
} from '../components/ui.jsx'
import { useCountdown } from '../lib/countdown.js'
import { formatShort, liveBusinessStatus, store, submissionStatus } from '../lib/format.js'

export default function AlgebraProblem({ a, room }) {
  const toast = useToast()
  const p = useAsync(() => api.get(`/assignments/${a.id}/problem`), [a.id])
  const history = useAsync(() => api.get(`/assignments/${a.id}/submissions`), [a.id])
  const [answer, setAnswer] = useState('')
  const [picked, setPicked] = useState([]) // trắc nghiệm: các chữ cái đang chọn
  const [fieldError, setFieldError] = useState('')
  const [result, setResult] = useState(null) // {kind: 'right' | 'wrong', n}: n đổi để rung lại mỗi lần sai
  const [busy, setBusy] = useState(false)
  const [left, startCountdown] = useCountdown()
  const [party, setParty] = useState(false)
  const stopParty = useCallback(() => setParty(false), [])
  const closed = new Date(a.close_at) < Date.now()

  if (p.loading) {
    return (
      <div className="algebra" aria-busy="true">
        <div className="algebra-card stack" style={{ justifyItems: 'center' }}>
          <Skeleton w="50%" h={28} />
          <Skeleton w="70%" h={56} />
          <Skeleton w="40%" h={40} />
        </div>
      </div>
    )
  }
  if (p.error) {
    return (
      <div className="page">
        <ErrorState error={p.error} onRetry={p.reload} title="Không lấy được đề bài" />
      </div>
    )
  }

  const { statement, attempts_left: attemptsLeft, solved, choices, columns, question_type: qtype } = p.data
  const LETTERS = 'ABCDEFGHIJ'
  const multiple = qtype === 'MULTIPLE'
  const total = a.algebra.max_attempts
  const locked = solved || attemptsLeft <= 0 || closed

  const submit = async (e) => {
    e.preventDefault()
    const text = choices ? [...picked].sort().join(',') : answer.trim()
    if (!text) {
      setFieldError(choices ? 'Hãy chọn phương án trước khi nộp' : 'Hãy nhập đáp án trước khi nộp')
      return
    }
    setBusy(true)
    setFieldError('')
    try {
      const s = await api.post('/submissions', { assignment_id: a.id, answer_text: text })
      const right = s.verdict === 'AC'
      p.setData((d) => ({ ...d, attempts_left: s.attempts_left, solved: right }))
      history.setData((h) => [s, ...(h || [])])
      setResult({ kind: right ? 'right' : 'wrong', n: (result?.n || 0) + 1 })
      if (right && store.get('pref:celebrate', true)) setParty(true)
    } catch (err) {
      if (err.status === 422) setFieldError(err.message) // sai cú pháp: không bị trừ lượt
      else if (err.status === 429) startCountdown(err.retryAfter || 30)
      else {
        toast({ message: err.message, tone: 'error' })
        p.reload()
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="algebra">
      {party && <Celebrate onDone={stopParty} />}
      <div style={{ width: 'min(680px, 100%)' }} className="stack-sm">
        <nav className="crumbs" aria-label="Đường dẫn">
          <Link to="/">Trang chủ</Link>
          <span aria-hidden="true">/</span>
          <Link to={`/lop/${room.id}`}>{room.name}</Link>
        </nav>
        <div className="row row--between">
          <h1 style={{ fontSize: 'var(--fs-24)' }}>{a.title}</h1>
          <StatusBadge status={submissionStatus(liveBusinessStatus(a, history.data), a.due_at)} />
        </div>
        <span className="small">
          <Deadline due={a.due_at} /> · {Number(a.max_score)} điểm
        </span>
        <ItemNav room={room} id={a.id} />
      </div>

      <div
        key={result?.n}
        className="algebra-card"
        data-result={solved ? 'right' : result?.kind === 'wrong' ? 'wrong' : undefined}
      >
        <p className="muted small">Đề của riêng bạn (mỗi sinh viên nhận tham số khác nhau)</p>
        <div className="algebra-card__formula">
          <MathText text={statement} block />
        </div>
        {a.description && <p className="muted small" style={{ marginBottom: 'var(--s-4)', whiteSpace: 'pre-wrap' }}>{a.description}</p>}

        <div role="status" aria-live="polite" style={{ minHeight: 28, marginBottom: 'var(--s-4)' }}>
          {solved ? (
            <span className="badge badge--AC" style={{ fontSize: 'var(--fs-14)' }}>
              <CheckCircle2 size={ICON} aria-hidden="true" /> Chính xác! Bạn được {Number(a.max_score)} điểm.
            </span>
          ) : result?.kind === 'wrong' ? (
            <span className="badge badge--WA" style={{ fontSize: 'var(--fs-14)' }}>
              <XCircle size={ICON} aria-hidden="true" /> Chưa đúng. {attemptsLeft > 0 ? 'Kiểm tra lại cách tính rồi thử tiếp.' : ''}
            </span>
          ) : null}
        </div>

        <form className={choices ? '' : 'algebra-form'} onSubmit={submit} noValidate>
          {choices ? (
            <fieldset className="fieldset" style={{ gap: 'var(--s-2)' }}>
              <legend className="field__label">{multiple ? 'Chọn tất cả phương án đúng' : 'Chọn một phương án'}</legend>
              <div className="choices" style={{ '--cols': columns }}>
                {choices.map((c, i) => {
                  const letter = LETTERS[i]
                  return (
                    <label key={letter} className="choice">
                      <input
                        type={multiple ? 'checkbox' : 'radio'}
                        name="choice"
                        value={letter}
                        checked={picked.includes(letter)}
                        disabled={locked}
                        onChange={(e) => {
                          setFieldError('')
                          setPicked((cur) => (!multiple ? [letter] : e.target.checked ? [...cur, letter] : cur.filter((x) => x !== letter)))
                        }}
                      />
                      <span className="choice__letter">{letter}.</span>
                      <MathText text={c} plain />
                    </label>
                  )
                })}
              </div>
              {fieldError && <span className="field__error" role="alert">{fieldError}</span>}
            </fieldset>
          ) : (
          <Field label="Đáp án" hint="Số hoặc biểu thức, ví dụ 16/2, sqrt(2), pi/4" error={fieldError}>
            <Input
              className="mono"
              value={answer}
              onChange={(e) => {
                setAnswer(e.target.value)
                setFieldError('')
              }}
              disabled={locked}
              autoComplete="off"
              spellCheck={false}
            />
          </Field>
          )}
          <div style={choices ? { textAlign: 'center' } : { paddingTop: 26 }}>
            <Button type="submit" icon={left ? Timer : locked ? Lock : Send} loading={busy} disabled={locked || left > 0}>
              <span className="num">{left ? `Nộp lại sau ${left} giây` : 'Nộp đáp án'}</span>
            </Button>
          </div>
        </form>

        <div className="row" style={{ justifyContent: 'center', marginTop: 'var(--s-6)' }}>
          <span className="attempts" aria-hidden="true">
            {Array.from({ length: total }, (_, i) => (
              <span key={i} className="attempts__dot" data-used={i >= attemptsLeft} />
            ))}
          </span>
          <span key={attemptsLeft} className="small num" style={{ animation: 'rise var(--dur-slow) var(--ease)' }}>
            Còn {attemptsLeft}/{total} lượt nộp
          </span>
        </div>

        {!solved && attemptsLeft <= 0 && (
          <div className="notice notice--warn" style={{ marginTop: 'var(--s-4)', textAlign: 'left' }}>
            <Lock size={ICON} aria-hidden="true" />
            <span>Bạn đã dùng hết {total} lượt nộp nên ô đáp án đã khóa. Điểm bài này là 0; hãy liên hệ giảng viên nếu cần.</span>
          </div>
        )}
        {closed && !solved && attemptsLeft > 0 && (
          <div className="notice notice--warn" style={{ marginTop: 'var(--s-4)', textAlign: 'left' }}>
            <Lock size={ICON} aria-hidden="true" />
            <span>Bài đã qua hạn đóng ({formatShort(a.close_at)}), không nhận thêm đáp án.</span>
          </div>
        )}
      </div>

      {history.data?.length > 0 && (
        <section style={{ width: 'min(680px, 100%)' }} aria-labelledby="att-h">
          <h2 className="section-title" id="att-h">
            Các lần đã nộp
          </h2>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Lần</th>
                  <th scope="col">Đáp án</th>
                  <th scope="col">Kết quả</th>
                  <th scope="col">Lúc</th>
                </tr>
              </thead>
              <tbody>
                {history.data.map((s) => (
                  <tr key={s.id}>
                    <td className="num">#{s.attempt_no}</td>
                    <td className="mono">{s.answer_text}</td>
                    <td>
                      <VerdictBadge verdict={s.verdict} long />
                    </td>
                    <td className="num">{formatShort(s.submitted_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
