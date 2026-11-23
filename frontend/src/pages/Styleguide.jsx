import { Play, Plus, Save, Send, Trash2, WifiOff } from 'lucide-react'
import { useEffect, useReducer, useState } from 'react'
import JudgeResult, { CompileLog } from '../components/JudgeResult.jsx'
import { Brand } from '../components/Layout.jsx'
import TeX from '../components/TeX.jsx'
import {
  Button, Card, Celebrate, CopyButton, Deadline, Dialog, EmptyState, ErrorState, Field, Input, JudgeBadge, Select,
  SkeletonCards, SkeletonRows, StatusBadge, Tabs, Textarea, useToast, VerdictBadge,
} from '../components/ui.jsx'
import { initialJudge, judgeReducer } from '../lib/judge.js'
import { submissionStatus } from '../lib/format.js'

const COLORS = {
  'Nền và chữ': ['bg', 'surface', 'surface-2', 'border', 'border-strong', 'text', 'text-2'],
  'Chủ đạo và thứ cấp': ['primary', 'primary-hover', 'primary-soft', 'accent', 'accent-soft', 'accent-text'],
  'Màu lớp học': [0, 1, 2, 3, 4, 5].map((i) => `class-${i}`),
  'Phán quyết': ['ac', 'wa', 'tle', 'mle', 'rte', 'ce'].flatMap((v) => [v, `${v}-soft`]),
  'Trạng thái nộp': ['none', 'done', 'late', 'returned', 'overdue'].map((s) => `st-${s}`),
  'Vùng soạn code': ['code-bg', 'code-text', 'code-line', 'code-error-bg'],
}
const H = 3600_000
const SAMPLE_TESTS = [
  { ordinal: 1, verdict: 'AC', time_ms: 4, memory_kb: 8612 },
  { ordinal: 2, verdict: 'AC', time_ms: 5, memory_kb: 8608 },
  { ordinal: 3, verdict: 'WA', time_ms: 3, memory_kb: 8590 },
]
const BASE_SUB = { id: 1, attempt_no: 2, language: 'CPP', submitted_at: new Date().toISOString(), judge_status: 'QUEUED', tests: [] }

function Section({ title, children }) {
  return (
    <section className="stack" aria-labelledby={title}>
      <h2 id={title} style={{ borderBottom: '1px solid var(--c-border)', paddingBottom: 'var(--s-2)' }}>
        {title}
      </h2>
      {children}
    </section>
  )
}

function Swatch({ name }) {
  const [value, setValue] = useState('')
  useEffect(() => setValue(getComputedStyle(document.documentElement).getPropertyValue(`--c-${name}`).trim()), [name])
  return (
    <div className="swatch">
      <div className="swatch__color" style={{ background: `var(--c-${name})` }} />
      <code>--c-{name}</code>
      <span className="muted mono">{value}</span>
    </div>
  )
}

/** Mô phỏng một lần chấm để xem thanh tiến trình chạy đủ các bước. */
function JudgeDemo() {
  const [state, dispatch] = useReducer(judgeReducer, initialJudge)
  const run = () => {
    dispatch({ type: 'accepted', submission: BASE_SUB })
    const ev = (judge_status, extra, ms) =>
      setTimeout(() => dispatch({ type: 'progress', event: { submission_id: 1, judge_status, ...extra } }), ms)
    ev('COMPILING', {}, 700)
    ev('RUNNING', { done: 0, total: 3 }, 1600)
    ev('RUNNING', { done: 1, total: 3 }, 2100)
    ev('RUNNING', { done: 2, total: 3 }, 2600)
    ev('RUNNING', { done: 3, total: 3 }, 3100)
    setTimeout(() => dispatch({ type: 'snapshot', submission: { ...BASE_SUB, judge_status: 'JUDGED', verdict: 'WA', auto_score: '6.67', tests: SAMPLE_TESTS } }), 3400)
  }
  return (
    <Card style={{ overflow: 'hidden' }}>
      <div className="workspace__toolbar">
        <Button icon={Play} onClick={run}>
          Chạy mô phỏng chấm
        </Button>
      </div>
      <JudgeResult state={state} maxScore="10" />
    </Card>
  )
}

export default function Styleguide() {
  const toast = useToast()
  const [loading, setLoading] = useState(false)
  const [tab, setTab] = useState('a')
  const [dialog, setDialog] = useState(false)
  const [party, setParty] = useState(false)
  const now = Date.now()
  const press = () => {
    setLoading(true)
    setTimeout(() => setLoading(false), 1500)
  }

  return (
    <main className="page stack-lg" id="main">
      {party && <Celebrate onDone={() => setParty(false)} />}
      <div className="stack-sm">
        <Brand />
        <h1>Kiểu mẫu giao diện</h1>
        <p className="muted">
          Mọi màn hình chỉ ghép từ các khối dưới đây. Giá trị lấy từ <code>src/styles/tokens.css</code>; tương phản chữ/nền được kiểm tra tự động
          (<code>src/lib/contrast.test.js</code>).
        </p>
      </div>

      <Section title="Màu">
        {Object.entries(COLORS).map(([group, names]) => (
          <div key={group} className="stack-sm">
            <h3 className="small muted">{group}</h3>
            <div className="swatches">
              {names.map((n) => (
                <Swatch key={n} name={n} />
              ))}
            </div>
          </div>
        ))}
      </Section>

      <Section title="Chữ">
        <p className="small muted">
          Be Vietnam Pro cho giao diện, JetBrains Mono cho mã và số đo. Chữ thân 16px, dòng 1.5. Số liệu dùng chữ số đều độ rộng.
        </p>
        {[32, 24, 20, 16, 14, 12].map((s) => (
          <div key={s} className="row" style={{ alignItems: 'baseline' }}>
            <code className="tiny muted" style={{ width: 72 }}>--fs-{s}</code>
            <span style={{ fontSize: `var(--fs-${s})`, fontWeight: s >= 20 ? 700 : 400 }}>Học, nộp bài và xem kết quả ngay</span>
          </div>
        ))}
        <p className="mono num">Thời gian 0123456789 ms · Bộ nhớ 8 612 KB</p>
      </Section>

      <Section title="Khoảng cách, bo góc, bóng">
        <div className="row" style={{ alignItems: 'flex-end' }}>
          {[1, 2, 3, 4, 6, 8, 12, 16].map((n) => (
            <div key={n} className="stack-sm" style={{ justifyItems: 'center' }}>
              <span style={{ width: `var(--s-${n})`, height: `var(--s-${n})`, background: 'var(--c-primary-soft)', border: '1px solid var(--c-primary)' }} />
              <code className="tiny">--s-{n}</code>
            </div>
          ))}
        </div>
        <div className="row">
          {[1, 2, 3].map((n) => (
            <Card key={n} style={{ boxShadow: `var(--shadow-${n})`, padding: 'var(--s-5)' }}>
              <code className="tiny">--shadow-{n}</code>
            </Card>
          ))}
          <span style={{ padding: 'var(--s-3)', border: '1px solid var(--c-border-strong)', borderRadius: 'var(--r-control)' }}>
            <code className="tiny">--r-control 8px</code>
          </span>
          <span style={{ padding: 'var(--s-3)', border: '1px solid var(--c-border-strong)', borderRadius: 'var(--r-card)' }}>
            <code className="tiny">--r-card 12px</code>
          </span>
        </div>
      </Section>

      <Section title="Nút">
        <p className="small muted">Di chuột, nhấn giữ (lún nhẹ), dùng phím Tab (viền tiêu điểm). Bấm nút đầu để xem trạng thái đang xử lý: spinner thay chữ, độ rộng giữ nguyên.</p>
        <div className="row">
          <Button icon={Send} loading={loading} onClick={press}>
            Nộp bài
          </Button>
          <Button variant="secondary" icon={Save}>
            Lưu nháp
          </Button>
          <Button variant="ghost" icon={Plus}>
            Thêm biến
          </Button>
          <Button variant="danger" icon={Trash2}>
            Xóa
          </Button>
          <Button variant="success">Đã xong</Button>
          <Button disabled>Không bấm được</Button>
          <Button loading>Đang xử lý</Button>
          <Button size="sm">Nhỏ</Button>
          <Button size="lg">Lớn</Button>
          <Button variant="secondary" icon={Trash2} aria-label="Chỉ biểu tượng" />
          <CopyButton text="K7PX2QMA" />
          <Button disabled icon={Play}>
            <span className="num">Nộp lại sau 24 giây</span>
          </Button>
        </div>
      </Section>

      <Section title="Ô nhập">
        <div className="form-grid">
          <Field label="Email" hint="Email trường cấp">
            <Input placeholder="ten@sis.hust.edu.vn" />
          </Field>
          <Field label="MSSV" error="MSSV gồm 8 đến 10 chữ số">
            <Input defaultValue="2023" />
          </Field>
          <Field label="Bị khóa">
            <Input disabled defaultValue="Hết lượt nộp" />
          </Field>
          <Field label="Ngôn ngữ">
            <Select defaultValue="CPP">
              <option value="C">C</option>
              <option value="CPP">C++</option>
              <option value="PYTHON">Python 3</option>
            </Select>
          </Field>
        </div>
        <Field label="Mô tả">
          <Textarea defaultValue="Đọc hai số nguyên a, b. In ra a + b." />
        </Field>
        <label className="check">
          <input type="checkbox" defaultChecked /> Test ví dụ
        </label>
      </Section>

      <Section title="Huy hiệu">
        <div className="row">
          {['AC', 'WA', 'TLE', 'MLE', 'RTE', 'CE'].map((v) => (
            <VerdictBadge key={v} verdict={v} long />
          ))}
        </div>
        <div className="row">
          {['NOT_TURNED_IN', 'TURNED_IN', 'TURNED_IN_LATE', 'RETURNED'].map((b) => (
            <StatusBadge key={b} status={submissionStatus(b, now + 48 * H)} />
          ))}
          <StatusBadge status={submissionStatus('NOT_TURNED_IN', now - H)} />
        </div>
        <div className="row">
          {['QUEUED', 'COMPILING', 'RUNNING', 'SYSTEM_ERROR'].map((s) => (
            <JudgeBadge key={s} sub={{ judge_status: s }} />
          ))}
        </div>
        <div className="row small">
          <Deadline due={new Date(now + 50 * H).toISOString()} />
          <Deadline due={new Date(now + 3.5 * H).toISOString()} />
          <Deadline due={new Date(now - 26 * H).toISOString()} />
          <span className="muted">(di chuột để xem giờ chính xác)</span>
        </div>
      </Section>

      <Section title="Thẻ">
        <div className="grid-cards">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <Card key={i} className="card--interactive" style={{ '--class-color': `var(--c-class-${i})` }}>
              <div className="card__stripe" />
              <div className="card__body stack-sm">
                <h3>Lớp màu {i + 1}</h3>
                <p className="small muted">MI3310 · Học kỳ 20261</p>
              </div>
            </Card>
          ))}
        </div>
      </Section>

      <Section title="Tab, hộp thoại, toast, hiệu ứng">
        <Tabs label="Ví dụ" value={tab} onChange={setTab} tabs={[{ value: 'a', label: 'Kết quả' }, { value: 'b', label: 'Lịch sử nộp (3)' }]} />
        <div className="row">
          <Button variant="secondary" onClick={() => setDialog(true)}>
            Mở hộp thoại
          </Button>
          <Button variant="secondary" onClick={() => toast({ message: 'Đã tạo lớp Lập trình C - nhóm 1' })}>
            Toast thành công
          </Button>
          <Button variant="secondary" onClick={() => toast({ message: 'Không kết nối được máy chủ', tone: 'error' })}>
            Toast lỗi
          </Button>
          <Button variant="secondary" onClick={() => toast({ message: 'Đã xóa test #2', action: { label: 'Hoàn tác', onClick: () => toast({ message: 'Đã khôi phục test #2' }) } })}>
            Toast có Hoàn tác
          </Button>
          <Button variant="secondary" onClick={() => setParty(true)}>
            Hiệu ứng mừng
          </Button>
        </div>
        <div className="conn-banner" style={{ position: 'static' }}>
          <WifiOff size={14} aria-hidden="true" /> Đang kết nối lại… Kết quả chấm vẫn được cập nhật theo chu kỳ, không bị mất.
        </div>
        <Dialog
          open={dialog}
          onClose={() => setDialog(false)}
          title="Vào lớp bằng mã"
          footer={
            <>
              <Button variant="secondary" onClick={() => setDialog(false)}>
                Hủy
              </Button>
              <Button onClick={() => setDialog(false)}>Vào lớp</Button>
            </>
          }
        >
          <Field label="Mã tham gia">
            <Input className="input--mono" maxLength={8} />
          </Field>
        </Dialog>
      </Section>

      <Section title="Tiến trình và kết quả chấm">
        <JudgeDemo />
        <Card style={{ overflow: 'hidden' }}>
          <CompileLog message={"/src/main.cpp: In function 'int main()':\n/src/main.cpp:3:39: error: expected ';' before '}' token\n    3 |     std::cout << \"thieu dau cham phay\"\n      |                                       ^\n      |                                       ;"} />
        </Card>
      </Section>

      <Section title="Công thức">
        <Card>
          <div className="card__body" style={{ fontSize: 'var(--fs-24)', textAlign: 'center' }}>
            <TeX tex={'\\int_0^{4} x^{1}\\,dx'} block />
          </div>
        </Card>
      </Section>

      <Section title="Đang tải, rỗng, lỗi">
        <SkeletonCards n={3} />
        <SkeletonRows n={2} />
        <EmptyState
          title="Bạn chưa vào lớp nào"
          text="Giảng viên sẽ cho bạn một mã gồm 8 ký tự. Nhập mã đó để vào lớp và nhận bài tập."
          action={<Button>Nhập mã lớp</Button>}
        />
        <ErrorState error={{ message: 'Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.' }} onRetry={() => toast({ message: 'Đang thử lại…' })} />
      </Section>
    </main>
  )
}
