import { BookOpen, X } from 'lucide-react'
import { useState } from 'react'
import TeX from './TeX.jsx'
import { Button } from './ui.jsx'

// Danh sách cú pháp lấy theo những gì backend cho phép (app/algebra.py: FUNCTIONS, CALLS, METHODS).
const LATEX = [
  ['Cơ bản', [
    ['\\dfrac{a}{b}', 'Phân số'], ['x^{2}', 'Lũy thừa'], ['u_{n}', 'Chỉ số dưới'], ['\\sqrt{x}', 'Căn bậc hai'],
    ['\\sqrt[3]{x}', 'Căn bậc n'], ['|x|', 'Trị tuyệt đối'], ['\\left( \\dfrac{a}{b} \\right)', 'Ngoặc tự giãn'],
  ]],
  ['Giải tích', [
    ['\\lim_{x \\to 0}', 'Giới hạn'], ['\\lim_{n \\to \\infty}', 'Giới hạn dãy'], ['\\int_{0}^{1} f(x)\\,dx', 'Tích phân xác định'],
    ['\\int f(x)\\,dx', 'Tích phân bất định'], ['\\iint_{D} f\\,dA', 'Tích phân kép'], ['\\sum_{n=1}^{\\infty} a_n', 'Tổng chuỗi'],
    ['\\prod_{k=1}^{n} k', 'Tích'], ["f'(x)", 'Đạo hàm'], ['\\dfrac{dy}{dx}', 'Đạo hàm Leibniz'],
    ['\\dfrac{\\partial f}{\\partial x}', 'Đạo hàm riêng'],
  ]],
  ['Hàm', [
    ['\\sin x', 'sin'], ['\\cos x', 'cos'], ['\\tan x', 'tan'], ['\\arcsin x', 'arcsin'], ['\\ln x', 'ln'],
    ['\\log_{2} x', 'log cơ số 2'], ['e^{x}', 'Mũ e'], ['\\sinh x', 'sinh'],
  ]],
  ['Ký hiệu', [
    ['\\infty', 'Vô cực'], ['\\pi', 'Pi'], ['\\pm', 'Cộng trừ'], ['\\times', 'Nhân'], ['\\cdot', 'Chấm nhân'],
    ['\\le \\; \\ge \\; \\ne', 'So sánh'], ['\\approx', 'Xấp xỉ'], ['\\to', 'Tiến tới'], ['\\in \\; \\notin', 'Thuộc'],
    ['\\mathbb{R} \\; \\mathbb{N}', 'Tập số'], ['\\forall \\; \\exists', 'Lượng từ'], ['\\Rightarrow \\; \\Leftrightarrow', 'Suy ra'],
  ]],
  ['Chữ Hy Lạp', [
    ['\\alpha \\; \\beta \\; \\gamma \\; \\delta', ''], ['\\varepsilon \\; \\theta \\; \\lambda \\; \\mu', ''],
    ['\\sigma \\; \\varphi \\; \\omega \\; \\Delta', ''],
  ]],
  ['Cấu trúc', [
    ['\\begin{cases} x & x \\ge 0 \\\\ -x & x < 0 \\end{cases}', 'Hàm từng khúc'],
    ['\\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}', 'Ma trận'], ['\\begin{vmatrix} a & b \\\\ c & d \\end{vmatrix}', 'Định thức'],
    ['\\text{khi } x > 0', 'Chữ trong công thức'], ['\\displaystyle \\int_0^1', 'In to (đặt ở đầu)'],
  ]],
]
const LATEX_NOTES = [
  ['{a}', 'Tên biến ngẫu nhiên trong ngoặc nhọn được thay bằng số của từng sinh viên'],
  ['@a**2+1@', 'Khối tính giữa hai dấu @ (cú pháp Python), kết quả in thành LaTeX'],
  ['Tính $\\int_0^1 x\\,dx$', 'Chữ xen công thức: bọc công thức bằng $...$'],
]

const PYTHON = [
  ['Phép toán', [
    ['a + b, a - b', 'Cộng, trừ'], ['2*x', 'Nhân (bắt buộc có dấu *)'], ['a / b', 'Chia (ra phân số đúng)'],
    ['a**2', 'Lũy thừa (không dùng ^)'], ['a % b', 'Chia lấy dư'], ['(a + b)*c', 'Ngoặc'],
  ]],
  ['Hằng số', [['pi', 'Số π'], ['E hoặc e', 'Số e'], ['oo', 'Vô cực'], ['x y z t n k u v', 'Ẩn (khi chưa khai báo làm biến)']]],
  ['Hàm cơ bản', [
    ['sqrt(x)', 'Căn bậc hai'], ['root(x, 3)', 'Căn bậc 3'], ['exp(x)', 'e mũ x'], ['log(x) hoặc ln(x)', 'Logarit tự nhiên'],
    ['log(x, 2)', 'Logarit cơ số 2'], ['sin cos tan', 'Lượng giác'], ['asin acos atan', 'Lượng giác ngược'],
    ['sinh cosh tanh', 'Hyperbolic'], ['abs(x)', 'Trị tuyệt đối'], ['factorial(n)', 'n!'], ['binomial(n, k)', 'Tổ hợp'],
    ['Rational(1, 3)', 'Phân số đúng 1/3'],
  ]],
  ['Giải tích (SymPy)', [
    ['lim(sin(x)/x, x, 0)', 'Giới hạn (hoặc limit)'], ['lim(f, x, oo)', 'Giới hạn ở vô cực'],
    ['integrate(x**2, (x, 0, a))', 'Tích phân xác định'], ['integrate(sin(a*x), x)', 'Nguyên hàm'],
    ['diff(sin(a*x), x)', 'Đạo hàm'], ['diff(f, x, 2)', 'Đạo hàm cấp 2'],
    ['Sum(1/n**2, (n, 1, oo)).doit()', 'Tổng chuỗi'], ['Product(k, (k, 1, n)).doit()', 'Tích'],
    ['series(exp(x), x, 0, 5).removeO()', 'Khai triển Taylor'],
  ]],
  ['Biến đổi', [['simplify(f)', 'Rút gọn'], ['expand(f)', 'Khai triển'], ['factor(f)', 'Phân tích nhân tử'], ['f.doit()', 'Tính biểu thức hoãn']]],
  ['Quy tắc chọn (trắc nghiệm logic)', [
    ["if n > 1:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'", 'if / else'],
    ['elif a == b:', 'Nhánh thêm'], ['a > 0 and b != 0', 'and, or, not'], ['== != < <= > >=', 'So sánh'],
  ]],
  ['Biến hàm (tập giá trị/hàm cơ bản)', [['sin, cos, exp', 'Tập giá trị của biến f'], ['@f(a*x)@ hoặc {f}(x)', 'Dùng biến f trong đề']]],
]

function Panel({ title, onClose, children }) {
  return (
    <section className="dict" aria-label={title}>
      <div className="dict__head">
        <span className="row" style={{ gap: 'var(--s-2)' }}>
          <BookOpen size={16} aria-hidden="true" /> {title}
        </span>
        <Button variant="ghost" size="sm" icon={X} aria-label={`Đóng ${title}`} onClick={onClose} />
      </div>
      {/* tabIndex: cuộn được bằng bàn phím; overscroll-behavior trong CSS giữ trang đứng yên khi cuộn hết */}
      <div className="dict__body" tabIndex={0}>
        {children}
      </div>
    </section>
  )
}

function Table({ sections, render }) {
  return sections.map(([name, rows]) => (
    <div key={name} className="dict__section">
      <h4>{name}</h4>
      <table>
        <tbody>
          {rows.map(([code, note]) => (
            <tr key={code}>
              <td>
                <code>{code}</code>
              </td>
              <td>{render ? render(code, note) : note}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ))
}

/** Hai nút bật từ điển; trên màn hình rộng từ điển ghim ở khoảng trống bên phải biểu mẫu, mỗi ô cao nửa màn hình. */
export default function SyntaxDictionary() {
  const [open, setOpen] = useState({ latex: false, python: false })
  const toggle = (k) => setOpen((o) => ({ ...o, [k]: !o[k] }))
  return (
    <>
      <div className="row">
        <Button variant={open.latex ? 'primary' : 'secondary'} size="sm" icon={BookOpen} aria-pressed={open.latex} onClick={() => toggle('latex')}>
          Từ điển cú pháp LaTeX
        </Button>
        <Button variant={open.python ? 'primary' : 'secondary'} size="sm" icon={BookOpen} aria-pressed={open.python} onClick={() => toggle('python')}>
          Từ điển cú pháp Python
        </Button>
      </div>
      {(open.latex || open.python) && (
        <div className="dict-dock">
          {open.latex && (
            <Panel title="Từ điển cú pháp LaTeX" onClose={() => toggle('latex')}>
              <Table sections={[['Trong mẫu đề', LATEX_NOTES]]} />
              <Table
                sections={LATEX}
                render={(code, note) => (
                  <span className="stack-sm" style={{ gap: 2 }}>
                    <TeX tex={code} />
                    {note && <span className="tiny muted">{note}</span>}
                  </span>
                )}
              />
            </Panel>
          )}
          {open.python && (
            <Panel title="Từ điển cú pháp Python" onClose={() => toggle('python')}>
              <p className="tiny muted" style={{ marginTop: 0 }}>
                Dùng trong khối @...@, biểu thức đáp án, biến kiểu Biểu thức và quy tắc chọn đáp án.
              </p>
              <Table sections={PYTHON} />
            </Panel>
          )}
        </div>
      )}
    </>
  )
}
