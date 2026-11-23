// Kiểm thử đầu-cuối giao diện + chụp ảnh cho báo cáo tuần 9-10.
// Cần: API (uvicorn), Judge Worker, Vite dev (npm run dev) đang chạy; một tài khoản giảng viên.
//   DEMO_LECTURER_EMAIL=gv@hust.edu.vn DEMO_PASSWORD=matkhau-123 npm run screenshots
// Dùng Edge/Chrome có sẵn trên máy (playwright-core, không tải trình duyệt riêng).
// Mỗi bước kiểm tra trạng thái mong đợi trên trang; sai thì dừng với mã lỗi khác 0.
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const GV_EMAIL = process.env.DEMO_LECTURER_EMAIL || 'gv.giaodien@hust.edu.vn'
const PASSWORD = process.env.DEMO_PASSWORD || 'matkhau-123'
const OUT = fileURLToPath(new URL('../../bao_cao_do_an_ii/anh_giao_dien/', import.meta.url))
mkdirSync(OUT, { recursive: true })
const file = (name) => join(OUT, `${name}.png`)
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const log = (...a) => console.log('•', ...a)

// ---------------------------------------------------------------- dữ liệu demo qua API thật
async function call(token, method, path, body, form) {
  const headers = token ? { Authorization: `Bearer ${token}` } : {}
  if (body) headers['Content-Type'] = 'application/json'
  const r = await fetch(BASE + path, { method, headers, body: form || (body && JSON.stringify(body)) })
  const data = r.status === 204 ? null : await r.json().catch(() => null)
  if (!r.ok) throw new Error(`${method} ${path} -> ${r.status} ${JSON.stringify(data)}`)
  return data
}
const login = async (email) => (await call(null, 'POST', '/auth/login', { email, password: PASSWORD })).access_token
// Mã lớp (phòng đào tạo cấp) 6 chữ số, khác nhau giữa các lần chạy: lấy từ hậu tố thời gian của lần chạy
const classCode = (tag, i) => String((Number(tag) + i) % 1_000_000).padStart(6, '0')
const iso = (hours) => new Date(Date.now() + hours * 3600_000).toISOString()

const SRC = {
  ac: '#include <iostream>\nint main() {\n    long long a, b;\n    std::cin >> a >> b;\n    std::cout << a + b << "\\n";\n}\n',
  wa: '#include <iostream>\nint main() {\n    int a, b;\n    std::cin >> a >> b;\n    std::cout << a + b << "\\n";\n}\n',
  ce: '#include <iostream>\nint main() {\n    long long a, b;\n    std::cin >> a >> b\n    std::cout << a + b << "\\n";\n}\n',
  tle: 'a, b = map(int, input().split())\nwhile True:\n    pass\n',
  acPy: 'a, b = map(int, input().split())\nprint(a + b)\n',
  primes: 'n = int(input())\nok = [True] * (n + 1)\ncount = 0\nfor i in range(2, n + 1):\n    if ok[i]:\n        count += 1\n        for j in range(i * i, n + 1, i):\n            ok[j] = False\nprint(count)\n',
}

async function addTest(gv, aid, input, output, extra = {}) {
  const f = new FormData()
  f.append('input', new Blob([input]), '1.in')
  f.append('output', new Blob([output]), '1.out')
  for (const [k, v] of Object.entries(extra)) f.append(k, v)
  return call(gv, 'POST', `/assignments/${aid}/test-cases`, null, f)
}

function integralAnswer(statement) {
  const [, a, n] = statement.match(/\^\{(\d+(?:\.\d+)?)\} x\^\{(\d+)\}/)
  return (Number(a) ** (Number(n) + 1)) / (Number(n) + 1)
}

async function seed() {
  const tag = Date.now().toString().slice(-6)
  const gv = await login(GV_EMAIL)
  const room = await call(gv, 'POST', '/classrooms', {
    course_code: 'MI3310', class_code: classCode(tag, 0), course_name: 'Kỹ thuật lập trình', credits: 3,
    name: `Kỹ thuật lập trình - nhóm ${tag.slice(-2)}`, semester: '20261',
    schedules: [{ weekday: 3, period_from: 1, period_to: 4, room: 'D9-103' }],
  })
  const room2 = await call(gv, 'POST', '/classrooms', {
    course_code: 'MI1121', class_code: classCode(tag, 1), course_name: 'Giải tích II', credits: 4,
    name: `Giải tích II - nhóm ${tag.slice(-2)}`, semester: '20261',
    schedules: [{ weekday: 5, period_from: 10, period_to: 12, room: 'D5-505' }],
  })
  const coding = (title, description, due, extra = {}) => call(gv, 'POST', `/classrooms/${room.id}/assignments`, {
    title, description, type: 'CODING', max_score: '10', due_at: iso(due), close_at: iso(Math.max(due, 0) + 48),
    coding: { time_limit_ms: 1000, memory_limit_kb: 65536, languages: ['C', 'CPP', 'PYTHON'] }, ...extra,
  })
  const sum = await coding('Tổng hai số',
    'Đọc hai số nguyên a, b (|a|, |b| ≤ 10^18). In ra a + b.\n\nVí dụ\nInput:  3 4\nOutput: 7\n\nLưu ý: tổng có thể vượt kiểu int 32 bit.', 72)
  await addTest(gv, sum.id, '3 4\n', '7\n', { is_sample: 'true' })
  await addTest(gv, sum.id, '1000000000 2000000000\n', '3000000000\n', { weight: '2' })
  await addTest(gv, sum.id, '-5 5\n', '0\n')
  const primes = await coding('Đếm số nguyên tố', 'Đọc số n (1 ≤ n ≤ 10^6). In ra số lượng số nguyên tố không vượt quá n.\n\nVí dụ\nInput:  10\nOutput: 4', -20)
  for (const [i, o] of [['10', '4'], ['1', '0'], ['100', '25']]) await addTest(gv, primes.id, `${i}\n`, `${o}\n`)
  const reverse = await coding('Đảo ngược chuỗi', 'Đọc một dòng, in dòng đó theo thứ tự ngược lại.', 120)
  const algebra = await call(gv, 'POST', `/classrooms/${room.id}/assignments`, {
    title: 'Tích phân xác định', description: 'Tính giá trị đúng của tích phân, có thể nhập dạng phân số.', type: 'ALGEBRA', max_score: '10',
    due_at: iso(5), close_at: iso(48),
    algebra: {
      latex_template: '\\int_0^{a} x^{n}\\,dx', solution_expr: 'a**(n+1)/(n+1)', max_attempts: 3,
      variables: [
        { name: 'a', kind: 'RANGE', domain_spec: { min: 1, max: 5, step: 1 } },
        { name: 'n', kind: 'SET', domain_spec: { values: [1, 2, 3] } },
      ],
    },
  })
  await call(gv, 'POST', `/classrooms/${room2.id}/assignments`, {
    title: 'Đạo hàm riêng', type: 'ALGEBRA', max_score: '5', due_at: iso(30), close_at: iso(60),
    algebra: {
      latex_template: '\\frac{\\partial}{\\partial x}\\left(x^{n} y\\right)\\Big|_{x={a},\\,y={b}}', solution_expr: 'n*a**(n-1)*b', max_attempts: 3,
      variables: [
        { name: 'a', kind: 'RANGE', domain_spec: { min: 1, max: 3, step: 1 } },
        { name: 'b', kind: 'RANGE', domain_spec: { min: 2, max: 6, step: 1 } },
        { name: 'n', kind: 'SET', domain_spec: { values: [2, 3] } },
      ],
    },
  })

  const NAMES = ['Lê Hoàng Nam', 'Phạm Thu Trang', 'Đỗ Quang Huy', 'Vũ Ngọc Mai', 'Bùi Đức Thành', 'Trần Thu Hà', 'Ngô Minh Khoa']
  const students = []
  for (const [i, full_name] of NAMES.entries()) {
    const mssv = `20${String(Number(tag) + i * 7).padStart(6, '0').slice(-6)}`
    const email = `sv${mssv}@sis.hust.edu.vn`
    await call(null, 'POST', '/auth/register', { full_name, email, password: PASSWORD, mssv })
    const token = await login(email)
    if (i < 6) await call(token, 'POST', '/classrooms/join', { join_code: room.join_code })
    if (i === 5) await call(token, 'POST', '/classrooms/join', { join_code: room2.join_code })
    students.push({ full_name, email, token })
  }
  const [s1, s2, s3, s4, s5] = students
  const submit = (s, a, body) => call(s.token, 'POST', '/submissions', { assignment_id: a.id, ...body })
  await submit(s1, sum, { language: 'CPP', source_code: SRC.ac })
  await submit(s2, sum, { language: 'CPP', source_code: SRC.wa })
  await submit(s3, sum, { language: 'CPP', source_code: SRC.ce })
  await submit(s4, sum, { language: 'PYTHON', source_code: SRC.tle })
  await submit(s5, primes, { language: 'PYTHON', source_code: SRC.primes })
  for (const [s, tries] of [[s1, ['right']], [s2, ['wrong', 'right']], [s3, ['wrong', 'wrong', 'wrong']], [s5, ['right']]]) {
    const { statement } = await call(s.token, 'GET', `/assignments/${algebra.id}/problem`)
    for (const t of tries) await submit(s, algebra, { answer_text: t === 'right' ? String(integralAnswer(statement)) : '1' })
  }
  // chờ Worker chấm xong các bài đã nộp
  for (let i = 0; i < 90; i++) {
    const subs = [...(await call(gv, 'GET', `/assignments/${sum.id}/submissions`)), ...(await call(gv, 'GET', `/assignments/${primes.id}/submissions`))]
    if (subs.every((s) => s.judge_status === 'JUDGED')) break
    if (i === 89) throw new Error('Worker chưa chấm xong sau 90 giây: Judge Worker có đang chạy không?')
    await sleep(1000)
  }
  const ce = (await call(gv, 'GET', `/assignments/${sum.id}/submissions`)).find((s) => s.verdict === 'CE')
  log('đã tạo dữ liệu demo: lớp', room.name, 'mã', room.join_code)
  return { tag, gv, room, room2, sum, primes, reverse, algebra, students, ceId: ce.id }
}

// ---------------------------------------------------------------- trình duyệt
let browser
async function newPage({ viewport = DESKTOP, mobile = false } = {}) {
  const ctx = await browser.newContext({
    viewport, deviceScaleFactor: mobile ? 2 : 1, isMobile: mobile, hasTouch: mobile, locale: 'vi-VN',
    permissions: ['clipboard-read', 'clipboard-write'],
  })
  const page = await ctx.newPage()
  page.on('dialog', (dlg) => dlg.accept())
  page.on('pageerror', (e) => {
    throw new Error(`Lỗi JavaScript trên trang: ${e.message}`)
  })
  return page
}
async function uiLogin(page, email) {
  await page.goto(`${BASE}/dang-nhap`)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Mật khẩu').fill(PASSWORD)
  await page.getByRole('button', { name: 'Đăng nhập' }).click()
  await page.waitForURL(`${BASE}/`)
}
async function shot(page, name, { full = false } = {}) {
  await sleep(250) // để chuyển động 120-250 ms kết thúc
  await page.screenshot({ path: file(name), fullPage: full })
  log('ảnh', name)
}
async function noOverflow(page, where) {
  const px = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  if (px > 0) throw new Error(`${where}: trang tràn ngang ${px}px ở bề rộng ${page.viewportSize().width}px`)
}
const expectText = (page, text, timeout = 15000) => page.getByText(text, { exact: false }).first().waitFor({ timeout })

async function main() {
  const d = await seed()
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' })

  // ---------------- công khai: đăng nhập, đăng ký, kiểu mẫu
  let p = await newPage()
  await p.goto(`${BASE}/dang-nhap`)
  await p.getByRole('button', { name: 'Đăng nhập' }).click()
  await expectText(p, 'Vui lòng nhập email')
  await p.getByLabel('Email').fill('gv@sai')
  await p.getByLabel('Mật khẩu').focus()
  await expectText(p, 'Email chưa đúng dạng')
  await shot(p, '01_dang_nhap_loi_o_nhap')
  await p.getByLabel('Email').fill(GV_EMAIL)
  await p.getByLabel('Mật khẩu').fill('sai-mat-khau')
  await p.getByRole('button', { name: 'Đăng nhập' }).click()
  await expectText(p, 'Email hoặc mật khẩu không đúng')
  await shot(p, '02_dang_nhap_sai_mat_khau')
  await p.goto(`${BASE}/dang-ky`)
  await p.getByLabel('Họ và tên').fill('Nguyễn Văn Bình')
  await p.getByLabel('MSSV').fill('2023')
  await p.getByLabel('Mật khẩu', { exact: true }).fill('abc')
  await p.getByLabel('Nhập lại mật khẩu').fill('abcd')
  await p.getByRole('button', { name: 'Tạo tài khoản' }).click()
  await expectText(p, 'MSSV gồm 8 đến 10 chữ số')
  await expectText(p, 'Hai mật khẩu chưa khớp')
  await shot(p, '03_dang_ky_kiem_tra')
  await p.goto(`${BASE}/styleguide`)
  await expectText(p, 'Kiểu mẫu giao diện')
  await shot(p, '04_kieu_mau', { full: true })
  await p.getByRole('button', { name: 'Chạy mô phỏng chấm' }).click()
  await expectText(p, 'Đang chạy test 2/3', 5000)
  await p.getByRole('button', { name: 'Chạy mô phỏng chấm' }).scrollIntoViewIfNeeded()
  await shot(p, '05_kieu_mau_tien_trinh_cham')
  await p.context().close()

  // ---------------- giảng viên (đăng nhập chỉ bằng bàn phím: ô Email tự có tiêu điểm, Tab, Enter)
  p = await newPage()
  await p.goto(`${BASE}/dang-nhap`)
  await p.waitForFunction(() => document.activeElement?.type === 'email') // ô Email tự nhận tiêu điểm
  await p.keyboard.type(GV_EMAIL)
  await p.keyboard.press('Tab')
  await p.keyboard.type(PASSWORD)
  await p.keyboard.press('Enter')
  await p.waitForURL(`${BASE}/`)
  await expectText(p, d.room.name)
  const card = p.locator('.card', { hasText: d.room.name })
  await card.getByRole('button', { name: 'Chép mã' }).click()
  await expectText(p, 'Đã chép')
  if ((await p.evaluate(() => navigator.clipboard.readText())) !== d.room.join_code) throw new Error('Không chép đúng mã lớp')
  await shot(p, '06_gv_trang_chu_da_chep_ma')
  await p.getByRole('button', { name: 'Tạo lớp' }).first().click()
  const dlg = p.getByRole('dialog')
  await dlg.getByLabel('Tên lớp').fill('Cấu trúc dữ liệu - nhóm 3')
  await dlg.getByLabel('Mã học phần').fill('MI3090')
  await dlg.getByLabel('Mã lớp').fill(d.room.class_code) // mã lớp đã có trong học kỳ: báo ngay dưới ô
  await dlg.getByLabel('Tên học phần').fill('Cấu trúc dữ liệu và giải thuật')
  await dlg.getByRole('button', { name: 'Tạo lớp' }).click()
  await expectText(p, `Mã lớp ${d.room.class_code} đã có ở học kỳ 20261`)
  await shot(p, '07_gv_tao_lop_trung_ma_lop')
  await dlg.getByLabel('Mã lớp').fill(classCode(d.tag, 2))
  await dlg.getByRole('button', { name: 'Tạo lớp' }).click()
  await expectText(p, 'Đã tạo lớp Cấu trúc dữ liệu')
  await expectText(p, `Mã lớp ${classCode(d.tag, 2)}`) // mã lớp hiện cạnh mã học phần trên thẻ lớp
  await shot(p, '08_gv_toast_da_tao_lop')

  await p.goto(`${BASE}/lop/${d.room.id}`)
  await expectText(p, 'Mã tham gia lớp')
  await expectText(p, `MI3310 · Mã lớp ${d.room.class_code}`)
  await shot(p, '09_gv_trang_lop')
  await p.getByRole('tab', { name: /Bài tập/ }).focus()
  await p.keyboard.press('ArrowRight') // tab theo chuẩn ARIA: mũi tên chuyển tab, viền tiêu điểm hiện rõ
  await expectText(p, 'Phạm Thu Trang')
  if (!(await p.getByRole('tab', { name: 'Sinh viên' }).evaluate((el) => el === document.activeElement))) {
    throw new Error('Phím mũi tên không chuyển tiêu điểm sang tab Sinh viên')
  }
  await shot(p, '10_gv_danh_sach_sinh_vien')

  await p.goto(`${BASE}/lop/${d.room.id}/bai-moi`)
  await p.getByText('Đại số', { exact: true }).click()
  await p.getByLabel('Tên bài').fill('Tích phân có tham số')
  await p.getByLabel('Mẫu đề (LaTeX)').fill('\\int_0^{a} \\left(x^{n} + {b}\\right)\\,dx')
  await p.getByRole('button', { name: 'Thêm biến' }).click()
  const last = p.locator('fieldset .stack-sm').last()
  await last.getByLabel('Tên').fill('b')
  // xem trước KaTeX thế b = 1 ngay khi gõ (đọc mã TeX KaTeX gắn kèm trong MathML)
  await p.waitForFunction(() => document.querySelector('.katex-preview annotation')?.textContent.includes('+ {1}'))
  await p.locator('.katex-preview').scrollIntoViewIfNeeded()
  await shot(p, '11_gv_giao_bai_dai_so_xem_truoc')
  await last.getByLabel('Tên').fill('a')
  await expectText(p, 'Trùng tên biến a')
  await shot(p, '12_gv_giao_bai_loi_bien')

  // Test case: kéo thả (setInputFiles), thiếu cặp, tải lên có tiến độ, xóa có Hoàn tác
  await p.goto(`${BASE}/bai/${d.reverse.id}`)
  await expectText(p, 'Chưa có test nào')
  await p.locator('input[type=file]').setInputFiles([
    { name: '1.in', mimeType: 'text/plain', buffer: Buffer.from('abc\n') },
    { name: '1.out', mimeType: 'text/plain', buffer: Buffer.from('cba\n') },
    { name: '2.in', mimeType: 'text/plain', buffer: Buffer.from('xin chao\n') },
    { name: '2.out', mimeType: 'text/plain', buffer: Buffer.from('oahc nix\n') },
    { name: '3.in', mimeType: 'text/plain', buffer: Buffer.from('a'.repeat(200000)) },
  ])
  await expectText(p, 'Thiếu tệp 3.out')
  await shot(p, '13_gv_test_case_ghep_cap')
  await p.getByRole('button', { name: /Tải lên 2 test/ }).click()
  await expectText(p, 'Đã tải lên 2 test')
  await shot(p, '14_gv_test_case_da_tai')
  await p.getByRole('button', { name: 'Xóa test 2' }).click()
  await expectText(p, 'Đã xóa test #2')
  await shot(p, '15_gv_xoa_test_hoan_tac')
  await p.getByRole('button', { name: 'Hoàn tác' }).click()
  await p.getByRole('button', { name: 'Xóa test 2' }).waitFor()

  await p.goto(`${BASE}/bai/${d.sum.id}`)
  await p.getByRole('tab', { name: 'Bài nộp' }).click()
  await expectText(p, 'Đỗ Quang Huy')
  await shot(p, '16_gv_danh_sach_bai_nop')
  await p.goto(`${BASE}/bai-nop/${d.ceId}`)
  await expectText(p, 'Lỗi biên dịch')
  await shot(p, '17_gv_chi_tiet_bai_nop_ce', { full: true })

  // ---------------- sinh viên (máy tính)
  const ha = d.students[5]
  const sv = await newPage()
  await uiLogin(sv, ha.email)
  await expectText(sv, 'Việc cần làm')
  await shot(sv, '18_sv_trang_chu')
  await sv.goto(`${BASE}/lop/${d.room.id}`)
  await expectText(sv, 'Quá hạn chưa nộp')
  await shot(sv, '19_sv_trang_lop')

  // Làm bài lập trình: nháp sẵn (giống người dùng đã gõ), nộp, xem tiến trình qua WebSocket
  await sv.evaluate(([id, code]) => {
    localStorage.setItem(`lang:${id}`, JSON.stringify('CPP'))
    localStorage.setItem(`draft:${id}:CPP`, JSON.stringify({ code, at: Date.now() }))
  }, [d.sum.id, SRC.wa])
  await sv.goto(`${BASE}/bai/${d.sum.id}`)
  await sv.locator('.monaco-editor').waitFor()
  await expectText(sv, 'Kết quả chấm sẽ hiện ở đây')
  await shot(sv, '20_sv_lam_bai_lap_trinh')
  await sv.getByRole('button', { name: 'Nộp bài' }).click()
  await sv.locator('.judge-step[data-state=active]').waitFor({ timeout: 10000 })
  await shot(sv, '21_sv_tien_trinh_cham')
  await sv.locator('.result-head .score').waitFor({ timeout: 60000 })
  await expectText(sv, 'Sai kết quả')
  await sv.locator('.test-row').nth(2).waitFor({ timeout: 10000 }) // bản đầy đủ (3 test) đã thay sự kiện tóm tắt
  await shot(sv, '22_sv_ket_qua_wa')
  // Nộp lại ngay: backend trả 429, nút thành đồng hồ đếm ngược
  await sv.getByRole('button', { name: 'Nộp bài' }).click()
  await expectText(sv, /Nộp lại sau \d+ giây/)
  await shot(sv, '23_sv_dem_nguoc_429')
  const wait = Number((await sv.getByText(/Nộp lại sau \d+ giây/).first().innerText()).match(/\d+/)[0])
  // Mất mạng giữa chừng: dải "Đang kết nối lại…"
  await sv.context().setOffline(true)
  await expectText(sv, 'Đang kết nối lại')
  await shot(sv, '24_sv_mat_ket_noi')
  await sv.context().setOffline(false)
  await sleep((wait + 1) * 1000)
  await sv.getByRole('button', { name: 'Nộp bài' }).waitFor() // tự bật lại khi hết giờ
  await sv.evaluate(([id, code]) => localStorage.setItem(`draft:${id}:CPP`, JSON.stringify({ code, at: Date.now() })), [d.sum.id, SRC.ac])
  await sv.reload()
  await sv.locator('.monaco-editor').waitFor()
  await sv.getByRole('button', { name: 'Nộp bài' }).click()
  await expectText(sv, 'Chính xác! Bài của bạn qua mọi test', 60000)
  await sv.locator('.test-row').nth(2).waitFor({ timeout: 10000 })
  await sleep(400)
  await sv.screenshot({ path: file('25_sv_ac_lan_dau') })
  log('ảnh 25_sv_ac_lan_dau')
  await sv.getByRole('tab', { name: /Lịch sử nộp/ }).click()
  await shot(sv, '26_sv_lich_su_nop')

  // Bài đại số: sai (rung, viền đỏ, mất một lượt), rồi đúng
  await sv.goto(`${BASE}/bai/${d.algebra.id}`)
  await expectText(sv, 'Đề của riêng bạn')
  const statement = await sv.evaluate(() => document.querySelector('[role=math]').getAttribute('aria-label'))
  await sv.getByLabel('Đáp án').fill('1/0+')
  await sv.getByRole('button', { name: 'Nộp đáp án' }).click()
  await sv.locator('.field__error').waitFor()
  await shot(sv, '27_sv_dai_so_sai_cu_phap')
  await sv.getByLabel('Đáp án').fill('1')
  await sv.getByRole('button', { name: 'Nộp đáp án' }).click()
  await expectText(sv, 'Chưa đúng')
  await expectText(sv, 'Còn 2/3 lượt nộp')
  await shot(sv, '28_sv_dai_so_sai')
  await sv.getByLabel('Đáp án').fill(String(integralAnswer(statement)))
  await sv.getByRole('button', { name: 'Nộp đáp án' }).click()
  await expectText(sv, 'Chính xác! Bạn được 10 điểm')
  await sleep(1800)
  await shot(sv, '29_sv_dai_so_dung', { full: true })

  // Trạng thái rỗng và lỗi
  const khoa = await newPage()
  await uiLogin(khoa, d.students[6].email)
  await expectText(khoa, 'Bạn chưa vào lớp nào')
  await shot(khoa, '30_sv_trang_thai_rong')
  await khoa.getByRole('button', { name: 'Nhập mã lớp' }).click()
  await khoa.getByLabel('Mã tham gia').fill('SAIMA123')
  await khoa.getByRole('dialog').getByRole('button', { name: 'Vào lớp', exact: true }).click()
  await expectText(khoa, 'Mã tham gia không đúng')
  await shot(khoa, '31_sv_nhap_ma_sai')
  await khoa.route('**/classrooms', (r) => r.abort())
  await khoa.goto(`${BASE}/`)
  await expectText(khoa, 'Không tải được dữ liệu')
  await shot(khoa, '32_trang_thai_loi')
  await khoa.context().close()

  // ---------------- điện thoại
  const m = await newPage({ viewport: PHONE, mobile: true })
  await uiLogin(m, ha.email)
  await expectText(m, 'Việc cần làm')
  await noOverflow(m, 'Trang chủ')
  await shot(m, '33_dt_trang_chu', { full: true })
  await m.goto(`${BASE}/lop/${d.room.id}`)
  await expectText(m, 'Bài tập')
  await noOverflow(m, 'Trang lớp')
  await shot(m, '34_dt_trang_lop', { full: true })
  await m.goto(`${BASE}/bai/${d.algebra.id}`)
  await expectText(m, 'Chính xác!')
  await noOverflow(m, 'Bài đại số')
  await shot(m, '35_dt_dai_so', { full: true })
  await m.goto(`${BASE}/bai/${d.sum.id}`)
  const mtabs = m.locator('.workspace__tabs')
  await mtabs.getByRole('tab', { name: 'Đề' }).waitFor()
  await shot(m, '36_dt_lap_trinh_tab_de')
  await mtabs.getByRole('tab', { name: 'Mã' }).click()
  await m.locator('.monaco-editor').waitFor()
  await shot(m, '37_dt_lap_trinh_tab_ma')
  await mtabs.getByRole('tab', { name: 'Kết quả' }).click()
  await m.locator('.test-row').first().waitFor()
  await noOverflow(m, 'Làm bài lập trình')
  await shot(m, '38_dt_lap_trinh_tab_ket_qua')
  await m.setViewportSize({ width: 360, height: 740 })
  for (const path of ['/', `/lop/${d.room.id}`, `/bai/${d.algebra.id}`]) {
    await m.goto(BASE + path)
    await m.locator('main h1, main .algebra-card').first().waitFor()
    await noOverflow(m, path)
  }
  await m.goto(`${BASE}/`)
  await expectText(m, 'Việc cần làm')
  await shot(m, '39_dt_360px')

  // ---------------- thống kê (tuần 10), sau khi mọi bài đã chấm
  await p.goto(`${BASE}/lop/${d.room.id}/thong-ke`)
  await expectText(p, 'Phân bố phán quyết')
  await shot(p, '40_gv_thong_ke', { full: true })
  const gm = await newPage({ viewport: PHONE, mobile: true })
  await uiLogin(gm, GV_EMAIL)
  await gm.goto(`${BASE}/lop/${d.room.id}/thong-ke`)
  await expectText(gm, 'Phân bố phán quyết')
  await noOverflow(gm, 'Thống kê') // bảng sinh viên × bài cuộn ngang bên trong khung của nó, không làm tràn trang
  await shot(gm, '41_dt_gv_thong_ke', { full: true })

  await browser.close()
  log('XONG: mọi bước kiểm tra đều đạt; ảnh ở', OUT)
}

main().catch(async (e) => {
  console.error('THẤT BẠI:', e.message)
  await browser?.close()
  process.exit(1)
})
