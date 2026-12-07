# Kịch bản trình diễn cho buổi báo cáo

## Chuẩn bị

1. Bật hệ thống bằng `start.bat` (API, Judge Worker, giao diện web).
2. Tạo lại lớp trình diễn. Lệnh chỉ xóa lớp của giảng viên `gv.baocao@hust.edu.vn`, không đụng dữ liệu khác:

```bash
cd /mnt/d/code/do_an_2/backend && source ~/.venvs/do_an_2/bin/activate && python -m scripts.seed_bao_cao
```

Lệnh ghi đề Toán và đáp án riêng của từng sinh viên vào [dap_an_bai_toan.md](dap_an_bai_toan.md). Mỗi lần chạy, đề đổi và tệp được ghi lại.

## Tài khoản (mật khẩu chung `matkhau-123`)

| Vai trò | Email | Họ tên | Dùng để |
|---|---|---|---|
| Giảng viên | `gv.baocao@hust.edu.vn` | TS. Nguyễn Văn Bình | Cảnh báo sao chép, điểm danh, bảng điểm, thống kê |
| SV A | `sv.a@sis.hust.edu.vn` | Nguyễn Văn An | Assignment Toán; nộp mã ra AC, WA, TLE, MLE, RTE, CE |
| SV B | `sv.b@sis.hust.edu.vn` | Trần Thị Bình | Assignment Toán; nộp bài gốc |
| SV C | `sv.c@sis.hust.edu.vn` | Lê Văn Cường | Assignment Toán; nộp bài chép từ SV B |

Lớp: **Kỹ thuật lập trình - lớp báo cáo** (MI3310-199001-20261).

## Nội dung có sẵn trong lớp

- **Đã qua hạn, đã có điểm:** Lab 1 (lập trình), Bài tập Toán tuần 8, Báo cáo lab 2 (nộp tệp, đã chấm tay).
- **Đang mở (hạn 7 ngày):**
  - **Bài tập Toán tổng hợp tuần 12**, giao cho cả 3 sinh viên, mỗi người một đề riêng. Gồm 16 câu Toán và 1 bài nộp tệp:
    - Tích phân: xác định, từng phần, lượng giác; tích phân suy rộng hội tụ không (trắc nghiệm logic).
    - Đạo hàm: tại một điểm, đạo hàm của tích (trắc nghiệm một đáp án), đạo hàm cấp hai.
    - Giới hạn; tổng chuỗi hình học; chuỗi số hội tụ không (trắc nghiệm logic).
    - Ma trận: định thức 2x2, định thức 3x3, vết của $A^2$, ma trận khả nghịch không (trắc nghiệm logic).
    - Phương trình: chọn mọi nghiệm của phương trình bậc hai (nhiều đáp án), hệ phương trình tuyến tính.
    - Chứng minh $e^x \ge 1 + x$ (nộp tệp PDF hoặc ảnh, giảng viên chấm tay).
  - **Lab 3:** Đếm số nguyên tố, Dãy con có tổng lớn nhất.
- **Điểm danh** 5 buổi gần nhất: SV B đi muộn 1 buổi, SV C vắng 1 buổi.
- **Bảng điểm:** đã có TC, GK; BT tự tính từ các bài đã chấm; CK để trống để nhập trực tiếp khi trình diễn.

## Thứ tự trình diễn

1. **Bài Toán, mỗi sinh viên một đề:** đăng nhập lần lượt SV A, B, C, mở *Bài tập Toán tổng hợp tuần 12*: cùng một câu nhưng mỗi người một số liệu khác nhau. Nhập đáp án đúng trong [dap_an_bai_toan.md](dap_an_bai_toan.md) để thấy chấm đúng; nhập sai để thấy còn lượt. Câu trắc nghiệm có thứ tự phương án khác nhau giữa các sinh viên. Bài chứng minh: tải một tệp PDF bất kỳ lên rồi bấm Nộp.
2. **Chấm lập trình:** SV A mở *Đếm số nguyên tố*, dán lần lượt các đoạn trong [demo_code_sv_a.md](demo_code_sv_a.md).
3. **Sao chép:** SV B rồi SV C nộp mã trong [demo_code_gian_lan.md](demo_code_gian_lan.md). Giảng viên mở *Dãy con có tổng lớn nhất* → tab **Cảnh báo sao chép** → **So sánh mã** → nhập điểm cuối, **Xác nhận gian lận** hoặc **Bỏ qua**.
4. **Điểm:** giảng viên mở lớp → tab Điểm danh và Bảng điểm, nhập điểm CK cho cả ba bạn để thấy QT, HP tự tính; đăng nhập một sinh viên để xem cột bảng điểm của riêng mình.
5. **Thống kê:** giảng viên mở trang thống kê của lớp.

Đã chạy thử ngày 01/12/2026 với máy chấm thật. Các đoạn mã trong demo_code_sv_a.md cho đúng CE, WA, TLE, MLE, RTE, AC (C++ và Python). SV B và SV C đều đạt AC và được cảnh báo giống 100%.
