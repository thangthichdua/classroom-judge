import { AlertTriangle, FlaskConical } from 'lucide-react'
import { isTerminal, judgeSteps, VERDICT_TEXT } from '../lib/judge.js'
import { formatShort, LANG_LABEL } from '../lib/format.js'
import { ICON, VerdictBadge } from './ui.jsx'

/** Tiến trình QUEUED -> COMPILING -> RUNNING i/n; vùng aria-live đọc to từng bước cho trình đọc màn hình. */
export function JudgeProgress({ state }) {
  const steps = judgeSteps(state)
  const active = steps.find((s) => s.state === 'active')
  return (
    <div>
      <div className="judge-steps">
        {steps.map((s) => (
          <div key={s.key} className="judge-step" data-state={s.state}>
            <div className="judge-step__bar">
              <div className="judge-step__fill" style={{ '--progress': `${s.progress}%` }} />
            </div>
            <span>{s.label}</span>
          </div>
        ))}
      </div>
      <p className="sr-only" role="status" aria-live="polite">
        {active?.label}
      </p>
    </div>
  )
}

/** Thông báo trình biên dịch, làm nổi các dòng có lỗi. */
export function CompileLog({ message }) {
  return (
    <pre className="compile-log" aria-label="Thông báo của trình biên dịch">
      {message.trimEnd().split('\n').map((line, i) => (
        <span key={i} className={`compile-log__line ${/error|lỗi/i.test(line) ? 'compile-log__line--error' : ''}`}>
          {line || ' '}
        </span>
      ))}
    </pre>
  )
}

export function TestTable({ tests, animate = false }) {
  return (
    <table className="table">
      <caption className="sr-only">Kết quả từng test</caption>
      <thead>
        <tr>
          <th scope="col">Test</th>
          <th scope="col">Phán quyết</th>
          <th scope="col" className="right">
            Thời gian
          </th>
          <th scope="col" className="right">
            Bộ nhớ
          </th>
        </tr>
      </thead>
      <tbody>
        {tests.map((t, i) => (
          <tr key={t.ordinal} className={animate ? 'test-row' : undefined} style={animate ? { animationDelay: `${i * 70}ms` } : undefined}>
            <td className="num">#{t.ordinal}</td>
            <td>
              <VerdictBadge verdict={t.verdict} long />
            </td>
            <td className="right mono num">{t.time_ms} ms</td>
            <td className="right mono num">{t.memory_kb.toLocaleString('vi-VN')} KB</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** Toàn bộ khung kết quả của một lần nộp: tiến trình khi đang chấm, phán quyết và từng test khi xong. */
export default function JudgeResult({ state, maxScore, animate = true }) {
  const { sub, status } = state
  if (!sub) {
    return (
      <div className="empty" style={{ padding: 'var(--s-8) var(--s-4)' }}>
        <FlaskConical size={32} className="empty__art" aria-hidden="true" />
        <p className="empty__text">Kết quả chấm sẽ hiện ở đây ngay sau khi bạn nộp bài.</p>
      </div>
    )
  }
  const head = (
    <span className="small muted">
      Lần {sub.attempt_no} · {LANG_LABEL[sub.language]} · {formatShort(sub.submitted_at)}
    </span>
  )
  if (!isTerminal(status)) {
    return (
      <div>
        <div className="result-head">{head}</div>
        <JudgeProgress state={state} />
      </div>
    )
  }
  if (status === 'SYSTEM_ERROR') {
    return (
      <div className="stack" style={{ padding: 'var(--s-4)' }}>
        {head}
        <div className="notice notice--error" role="alert">
          <AlertTriangle size={ICON} aria-hidden="true" />
          <span>Máy chấm gặp lỗi khi chấm bài này (không phải lỗi của bạn). {sub.judge_message}</span>
        </div>
      </div>
    )
  }
  return (
    <div>
      <div className="result-head" role="status" aria-live="polite">
        <VerdictBadge verdict={sub.verdict} long />
        <span className="score">
          {sub.auto_score ?? '–'}
          <span className="small muted" style={{ fontFamily: 'var(--font-ui)', fontWeight: 'var(--fw-regular)' }}>
            {' '}/ {Number(maxScore)} điểm
          </span>
        </span>
        <span className="sr-only">
          Kết quả: {VERDICT_TEXT[sub.verdict]}, {sub.auto_score} trên {Number(maxScore)} điểm.
        </span>
        <span style={{ marginLeft: 'auto' }}>{head}</span>
      </div>
      {sub.verdict === 'CE' ? (
        <CompileLog message={sub.judge_message || 'Lỗi biên dịch'} />
      ) : (
        <>
          {sub.judge_message && <p className="small muted" style={{ padding: 'var(--s-3) var(--s-4) 0' }}>{sub.judge_message}</p>}
          {sub.tests?.length > 0 && <TestTable tests={sub.tests} animate={animate} />}
        </>
      )}
    </div>
  )
}
