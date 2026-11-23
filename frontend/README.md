# Frontend – Hệ thống chấm điểm và quản lý bài tập/lớp học

React 19 + Vite. Giao diện tiếng Việt cho sinh viên và giảng viên: lớp học, bài lập trình (Monaco), bài đại số (KaTeX),
tiến trình chấm trực tiếp qua WebSocket, thống kê điểm.

## Chạy

Cần backend đang chạy (xem `../backend/README.md` và `../demo.md`): API ở `http://localhost:8000`, Judge Worker.

```powershell
cd D:\code\do_an_2\frontend
npm install
npm run dev          # http://localhost:5173
```

Vite chuyển tiếp (proxy) các đường dẫn API sang backend, giữ nguyên đường dẫn: cookie refresh của backend gắn
`path=/auth` nên không được thêm tiền tố `/api`. Backend ở địa chỉ khác thì đặt `API_URL`, ví dụ
`$env:API_URL='http://127.0.0.1:8001'; npm run dev`. Khi triển khai, reverse proxy (nginx) làm đúng việc này.

| Lệnh | Việc |
|---|---|
| `npm run dev` | Máy chủ phát triển, tự nạp lại khi sửa mã |
| `npm test` | Kiểm thử đơn vị (Vitest): làm mới token, đếm ngược 429, máy trạng thái chấm, thống kê, tương phản màu |
| `npm run build` | Bản build tĩnh trong `dist/` |
| `npm run screenshots` | Kiểm thử đầu-cuối trên Edge thật + chụp 41 ảnh vào `../bao_cao_do_an_ii/anh_giao_dien/` |

`npm run screenshots` tự tạo dữ liệu demo qua API thật (lớp, bài, 7 sinh viên, bài nộp được Worker chấm), rồi đi qua từng
màn hình và kiểm tra từng vi tương tác; bước nào sai thì dừng với mã lỗi khác 0. Cần một tài khoản giảng viên:

```powershell
$env:DEMO_LECTURER_EMAIL='gv@hust.edu.vn'; $env:DEMO_PASSWORD='matkhau-123'; npm run screenshots
```

## Cấu trúc

```
src/
  styles/tokens.css    design tokens: nơi DUY NHẤT có mã màu, cỡ chữ, khoảng cách, bo góc, bóng, chuyển động
  styles/base.css      kiểu của component, chỉ dùng token
  api.js               gọi API: token trong bộ nhớ, tự refresh khi 401 (một lần dùng chung), dịch lỗi 422/409
  auth.jsx             phiên đăng nhập (khôi phục bằng cookie refresh khi tải lại trang)
  lib/judge.js         máy trạng thái chấm: QUEUED -> COMPILING -> RUNNING i/n -> JUDGED, không bao giờ lùi
  lib/live.js          WebSocket theo vé dùng một lần, tự quay về hỏi lại GET /submissions/{id} khi rớt
  lib/countdown.js     đếm ngược theo Retry-After
  lib/stats.js         số liệu màn hình thống kê
  components/ui.jsx    nút, ô nhập, huy hiệu, toast, skeleton, trạng thái rỗng/lỗi, tab, hộp thoại...
  pages/               mỗi màn hình một tệp; /styleguide là trang kiểu mẫu của mọi component
scripts/screenshots.mjs  kiểm thử đầu-cuối + chụp ảnh
```

## Thư viện đã thêm và lý do

| Thư viện | Vì sao không tự viết |
|---|---|
| `react`, `react-dom` | Đã chốt ở báo cáo tuần 5 |
| `react-router-dom` | Định tuyến có tham số, bố cục lồng nhau và `useBlocker` (cảnh báo rời trang khi còn mã chưa nộp) |
| `monaco-editor` | Trình soạn mã (tuần 5). Gói vào bản build, chỉ nạp C/C++ và Python; phần bọc React tự viết (≈60 dòng) thay cho `@monaco-editor/react` vốn tải Monaco từ CDN |
| `katex` | Hiển thị công thức đề đại số (tuần 5) |
| `lucide-react` | Một bộ biểu tượng duy nhất, cùng nét |
| `vite`, `@vitejs/plugin-react`, `vitest` | Công cụ build và kiểm thử |
| `playwright-core` | Điều khiển Edge/Chrome có sẵn trên máy để kiểm thử đầu-cuối và chụp ảnh báo cáo (không tải trình duyệt riêng) |

Tự viết thay vì thêm thư viện: toast, hộp thoại (thẻ `<dialog>` gốc), biểu đồ thống kê (CSS), hiệu ứng mừng, đếm ngược,
kéo thả tệp, kiểm tra biểu mẫu.

Phông chữ Be Vietnam Pro và JetBrains Mono nạp từ Google Fonts; không có mạng thì dùng phông hệ thống.
