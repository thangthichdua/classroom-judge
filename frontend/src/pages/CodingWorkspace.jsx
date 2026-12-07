import { Code2, FileText, Send, Sparkles, Timer } from 'lucide-react'
import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { Link, useBlocker } from 'react-router-dom'
import ItemNav from '../components/ItemNav.jsx'
import { api } from '../api.js'
import CodeEditor from '../components/CodeEditor.jsx'
import JudgeResult from '../components/JudgeResult.jsx'
import {
  Button, Celebrate, Deadline, Dialog, ICON, JudgeBadge, Select, StatusBadge, Tabs, useAsync, useToast,
} from '../components/ui.jsx'
import { useCountdown } from '../lib/countdown.js'
import { formatShort, LANG_LABEL, liveBusinessStatus, store, submissionStatus } from '../lib/format.js'
import { initialJudge, isTerminal, judgeReducer } from '../lib/judge.js'
import { watchSubmission } from '../lib/live.js'

const TEMPLATE = {
  C: '#include <stdio.h>\n\nint main(void) {\n    \n    return 0;\n}\n',
  CPP: '#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    \n    return 0;\n}\n',
  PYTHON: '# Đọc dữ liệu bằng input(), in kết quả bằng print()\n',
}
const draftKey = (aid, lang) => `draft:${aid}:${lang}`

export default function CodingWorkspace({ a, room }) {
  const toast = useToast()
  const langs = a.coding.languages
  const [lang, setLang] = useState(() => (langs.includes(store.get(`lang:${a.id}`)) ? store.get(`lang:${a.id}`) : langs[0]))
  const [code, setCode] = useState(() => store.get(draftKey(a.id, lang))?.code ?? TEMPLATE[lang])
  const [savedAt, setSavedAt] = useState(null)
  const [submittedCode, setSubmittedCode] = useState(null)
  const [state, dispatch] = useReducer(judgeReducer, initialJudge)
  const [left, startCountdown] = useCountdown()
  const [mobileTab, setMobileTab] = useState('problem')
  const [panel, setPanel] = useState('result')
  const [party, setParty] = useState(false)
  const [celebrateOn, setCelebrateOn] = useState(() => store.get('pref:celebrate', true))
  const justSubmitted = useRef(null)
  const history = useAsync(() => api.get(`/assignments/${a.id}/submissions`), [a.id])
  const closed = new Date(a.close_at) < Date.now()

  // Mở trang: hiện lần nộp gần nhất (và theo dõi tiếp nếu đang chấm dở)
  const shown = useRef(false)
  useEffect(() => {
    if (shown.current || !history.data?.length) return
    shown.current = true
    const latest = history.data[0]
    setSubmittedCode(latest.source_code)
    // Mở trên máy khác (chưa có nháp): hiện lại mã và ngôn ngữ của lần nộp gần nhất thay vì mẫu trống
    if (!store.get(draftKey(a.id, lang)) && !store.get(`lang:${a.id}`)) {
      setLang(latest.language)
      setCode(latest.source_code)
    }
    api.get(`/submissions/${latest.id}`).then((s) => dispatch({ type: 'show', submission: s }), () => {})
  }, [history.data])

  // Tự lưu nháp theo bài và ngôn ngữ
  useEffect(() => {
    const t = setTimeout(() => {
      if (code !== TEMPLATE[lang] && store.set(draftKey(a.id, lang), { code, at: Date.now() })) setSavedAt(Date.now())
    }, 800)
    return () => clearTimeout(t)
  }, [code, lang, a.id])

  const switchLang = (next) => {
    store.set(`lang:${a.id}`, next)
    setLang(next)
    setCode(store.get(draftKey(a.id, next))?.code ?? TEMPLATE[next])
    setSavedAt(null)
  }

  // Theo dõi tiến trình chấm qua WebSocket (tự quay về hỏi lại theo chu kỳ khi rớt kết nối).
  // Chỉ phụ thuộc vào id: watchSubmission tự dừng sau khi lấy bản đầy đủ của kết quả; nếu effect dừng
  // ngay lúc nhận sự kiện JUDGED thì bản đầy đủ (từng test) bị bỏ lỡ.
  const subId = state.sub?.id
  const terminal = isTerminal(state.status)
  const statusRef = useRef(state.status)
  statusRef.current = state.status
  useEffect(() => {
    if (!subId || isTerminal(statusRef.current)) return
    return watchSubmission(subId, {
      api,
      onEvent: (event) => dispatch({ type: 'progress', event }),
      onSnapshot: (submission) => dispatch({ type: 'snapshot', submission }),
    })
  }, [subId])

  // Chấm xong: cập nhật lịch sử; AC lần đầu thì mừng một chút
  const { setData: setHistory } = history
  useEffect(() => {
    if (!terminal || !state.sub) return
    setHistory((h) => h?.map((s) => (s.id === state.sub.id ? { ...s, ...state.sub } : s)))
    if (justSubmitted.current === state.sub.id && state.sub.verdict === 'AC') {
      justSubmitted.current = null
      const hadAC = history.data?.some((s) => s.id !== state.sub.id && s.verdict === 'AC')
      if (!hadAC) {
        toast({ message: 'Chính xác! Bài của bạn qua mọi test.' })
        if (celebrateOn) setParty(true)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [terminal, state.sub?.verdict, state.sub?.tests])

  const dirty = code !== TEMPLATE[lang] && code.trim() !== (submittedCode ?? '').trim()
  const blocker = useBlocker(({ currentLocation, nextLocation }) => dirty && currentLocation.pathname !== nextLocation.pathname)
  useEffect(() => {
    if (!dirty) return
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const submit = async () => {
    if (!code.trim()) {
      toast({ message: 'Chưa có mã nguồn để nộp', tone: 'error' })
      return
    }
    dispatch({ type: 'submit' })
    try {
      const sub = await api.post('/submissions', { assignment_id: a.id, language: lang, source_code: code })
      justSubmitted.current = sub.id
      dispatch({ type: 'accepted', submission: sub })
      setSubmittedCode(code)
      setHistory((h) => [sub, ...(h || [])])
      setPanel('result')
      setMobileTab('result')
    } catch (e) {
      dispatch({ type: 'rejected' })
      if (e.status === 429) startCountdown(e.retryAfter || 30)
      else toast({ message: e.message, tone: 'error' })
    }
  }

  const showOld = async (s) => {
    try {
      dispatch({ type: 'show', submission: await api.get(`/submissions/${s.id}`) })
      setPanel('result')
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  const reuse = (s) => {
    if (s.language !== lang) switchLang(s.language)
    setCode(s.source_code)
    setMobileTab('code')
    toast({ message: `Đã mở lại mã của lần nộp ${s.attempt_no}` })
  }

  const stopParty = useCallback(() => setParty(false), [])
  const status = submissionStatus(liveBusinessStatus(a, history.data), a.due_at)

  return (
    <>
      {party && <Celebrate onDone={stopParty} />}
      <div className="workspace__tabs">
        <Tabs
          label="Vùng làm bài"
          value={mobileTab}
          onChange={setMobileTab}
          tabs={[
            { value: 'problem', label: 'Đề' },
            { value: 'code', label: 'Mã' },
            { value: 'result', label: 'Kết quả' },
          ]}
        />
      </div>
      <div className="workspace" data-tab={mobileTab}>
        <section className="workspace__problem stack" aria-label="Đề bài">
          <nav className="crumbs" aria-label="Đường dẫn">
            <Link to="/">Trang chủ</Link>
            <span aria-hidden="true">/</span>
            <Link to={`/lop/${room.id}`}>{room.name}</Link>
          </nav>
          <ItemNav room={room} id={a.id} />
          <h1 style={{ fontSize: 'var(--fs-24)' }}>{a.title}</h1>
          <div className="row">
            <StatusBadge status={status} />
            <span className="small">
              <Deadline due={a.due_at} />
            </span>
          </div>
          <div className="limits">
            <span className="badge badge--info">
              <Timer size={14} aria-hidden="true" /> {a.coding.time_limit_ms / 1000} giây / test
            </span>
            <span className="badge badge--info">{Math.round(a.coding.memory_limit_kb / 1024)} MB bộ nhớ</span>
            <span className="badge badge--accent">{Number(a.max_score)} điểm</span>
          </div>
          <p className="small muted">
            Ngôn ngữ: {langs.map((l) => LANG_LABEL[l]).join(', ')}. Điểm tính theo{' '}
            {a.score_policy === 'BEST' ? 'lần nộp cao nhất' : 'lần nộp cuối'}. Hạn đóng: {formatShort(a.close_at)}.
          </p>
          <div className="prose" style={{ whiteSpace: 'pre-wrap' }}>
            {a.description || <span className="muted">Giảng viên chưa viết mô tả cho bài này.</span>}
          </div>
        </section>

        <section className="workspace__main" aria-label="Soạn mã và kết quả">
          <div className="workspace__toolbar">
            <label className="sr-only" htmlFor="lang">
              Ngôn ngữ
            </label>
            <Select id="lang" value={lang} onChange={(e) => switchLang(e.target.value)} style={{ width: 'auto' }}>
              {langs.map((l) => (
                <option key={l} value={l}>
                  {LANG_LABEL[l]}
                </option>
              ))}
            </Select>
            <span className="draft-note" aria-live="polite" style={{ opacity: savedAt ? 1 : 0 }}>
              {savedAt ? `Đã lưu nháp lúc ${new Date(savedAt).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}` : ''}
            </span>
            <span style={{ flex: 1 }} />
            <Button
              icon={left ? Timer : Send}
              loading={state.submitting}
              disabled={left > 0 || closed}
              onClick={submit}
              title={closed ? 'Bài đã qua hạn đóng' : undefined}
            >
              <span className="num">{left ? `Nộp lại sau ${left} giây` : closed ? 'Đã đóng' : 'Nộp bài'}</span>
            </Button>
          </div>
          <div className="workspace__editor">
            <CodeEditor value={code} onChange={setCode} language={lang} label={`Mã nguồn ${LANG_LABEL[lang]}`} />
          </div>
          <div className="workspace__results">
            <div className="row row--between" style={{ paddingRight: 'var(--s-4)' }}>
              <Tabs
                label="Kết quả và lịch sử"
                value={panel}
                onChange={setPanel}
                tabs={[
                  { value: 'result', label: 'Kết quả' },
                  { value: 'history', label: `Lịch sử nộp (${history.data?.length ?? 0})` },
                ]}
              />
              <label className="check tiny">
                <input
                  type="checkbox"
                  checked={celebrateOn}
                  onChange={(e) => {
                    setCelebrateOn(e.target.checked)
                    store.set('pref:celebrate', e.target.checked)
                  }}
                />
                <Sparkles size={14} aria-hidden="true" /> Hiệu ứng mừng
              </label>
            </div>
            <div role="tabpanel">
              {panel === 'result' ? (
                <JudgeResult state={state} maxScore={a.max_score} />
              ) : (
                <HistoryTable items={history.data || []} current={state.sub?.id} onShow={showOld} onReuse={reuse} />
              )}
            </div>
          </div>
        </section>
      </div>

      <Dialog
        open={blocker.state === 'blocked'}
        onClose={() => blocker.reset?.()}
        title="Mã chưa nộp"
        footer={
          <>
            <Button variant="secondary" onClick={() => blocker.proceed?.()}>
              Rời trang
            </Button>
            <Button onClick={() => blocker.reset?.()}>Ở lại làm tiếp</Button>
          </>
        }
      >
        <p>Bạn đã sửa mã nhưng chưa nộp. Bản nháp vẫn được lưu trên máy này, nhưng giảng viên chỉ chấm bài đã nộp.</p>
      </Dialog>
    </>
  )
}

function HistoryTable({ items, current, onShow, onReuse }) {
  if (items.length === 0) {
    return <p className="muted small" style={{ padding: 'var(--s-6) var(--s-4)' }}>Bạn chưa nộp lần nào.</p>
  }
  return (
    <table className="table">
      <caption className="sr-only">Lịch sử nộp bài</caption>
      <thead>
        <tr>
          <th scope="col">Lần</th>
          <th scope="col">Lúc</th>
          <th scope="col">Ngôn ngữ</th>
          <th scope="col">Kết quả</th>
          <th scope="col" className="right">
            Điểm
          </th>
          <th scope="col">
            <span className="sr-only">Thao tác</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {items.map((s) => (
          <tr key={s.id} aria-current={s.id === current || undefined}>
            <td className="num">#{s.attempt_no}</td>
            <td className="num">{formatShort(s.submitted_at)}</td>
            <td>{LANG_LABEL[s.language]}</td>
            <td>
              <JudgeBadge sub={s} />
            </td>
            <td className="right mono num">{s.auto_score ?? '–'}</td>
            <td>
              <div className="row" style={{ flexWrap: 'nowrap', gap: 'var(--s-1)' }}>
                <Button variant="ghost" size="sm" icon={FileText} onClick={() => onShow(s)}>
                  Xem
                </Button>
                <Button variant="ghost" size="sm" icon={Code2} onClick={() => onReuse(s)}>
                  Dùng lại mã
                </Button>
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
