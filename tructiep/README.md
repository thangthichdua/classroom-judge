# Chuẩn bị báo cáo trực tiếp – công việc vừa làm

> **Lưu ý trước tiên.** Trong kho mã hiện chỉ có công việc của báo cáo **"Tuần 7"** (nộp 08/11/2026):
> *Cài đặt Backend nền tảng*. Phần **Judge Engine** (bộ máy chấm bài lập trình) được ghi là
> **kế hoạch của Tuần 8** ở cuối báo cáo đó và **chưa có dòng mã nào**. Nếu "tuần 8 vừa rồi" là tuần
> vừa qua theo lịch, thì nội dung cần trình bày chính là phần backend dưới đây.
> Tài liệu này giảng giải phần đó và chỉ cách chạy thử từng thứ.

Trong thư mục này:

| Tệp | Dùng để |
|---|---|
| `README.md` | Tài liệu này: giảng giải + thao tác |
| `demo_api.py` | Kịch bản demo tự động 17 bước gọi API thật (đã chạy thử, kết quả đúng hết) |

---

## 1. Bức tranh tổng thể (nói trong 1 phút)

Các tuần 1–6 là **phân tích và thiết kế** (yêu cầu, use case, CSDL ở tuần 5, Sandbox ở tuần 6).
Tuần vừa rồi là tuần **đầu tiên viết mã sản phẩm**: dựng "xương sống" phía máy chủ mà mọi
chức năng sau này (chấm bài, sổ điểm, điểm danh, giao diện) đều dựa vào.

```
Trình duyệt / Swagger ──HTTP──► FastAPI (backend/app) ──SQLAlchemy──► PostgreSQL 16 (31 bảng)
                                   │
                                   ├─ auth.py        đăng ký, đăng nhập, JWT, refresh token
                                   ├─ classrooms.py  lớp học, mã tham gia, danh sách SV
                                   └─ assignments.py giao bài 3 loại: thường / lập trình / đại số
Redis + kho S3 (SeaweedFS): đã chạy trong Docker, CHƯA dùng — để dành cho Judge (tuần 8)
```

Kết quả đo được (đã chạy lại hôm nay 10/11 trên máy này):

- **54/54 ca kiểm thử đạt** (mất ~80 giây; báo cáo ghi ~17 giây, chênh do máy đang bận/khởi động nguội, không phải lỗi).
- **17/17 bước demo API** cho kết quả đúng như thiết kế.
- **9/9 truy vấn tần suất cao** dùng đúng chỉ mục đã thiết kế ở tuần 5.

---

## 2. Giảng giải từng phần

### 2.1. Công nghệ và cấu trúc thư mục

- **FastAPI**: khung web Python. Viết hàm Python + khai báo kiểu dữ liệu → tự sinh API và trang tài liệu `/docs` (Swagger).
- **SQLAlchemy 2**: ánh xạ bảng CSDL thành lớp Python (ORM). Mỗi bảng = một lớp trong `app/models.py`.
- **Alembic**: công cụ *migration* – "kịch bản tạo/sửa bảng" có đánh số phiên bản, chạy lên (`upgrade`) hoặc lùi (`downgrade`).
- **Pydantic**: kiểm tra dữ liệu vào (`app/schemas.py`). Sai định dạng → API tự trả **422**.
- **PostgreSQL 16**: CSDL thật, cả khi chạy kiểm thử (không dùng SQLite giả lập).

| Tệp | Vai trò – nói ngắn |
|---|---|
| `app/main.py` | Tạo ứng dụng, gắn 3 router, có `/health` |
| `app/config.py` | Đọc cấu hình từ `.env` (địa chỉ CSDL, khóa ký JWT) |
| `app/db.py` | Kết nối CSDL; quy ước đặt tên ràng buộc để migration ổn định |
| `app/models.py` | 31 bảng theo từ điển dữ liệu tuần 5 |
| `app/schemas.py` | Hình dạng dữ liệu vào/ra của API + kiểm tra hợp lệ |
| `app/security.py` | Băm mật khẩu, tạo/kiểm JWT, sinh refresh token và mã tham gia lớp |
| `app/deps.py` | "Người gác cổng": ai đang đăng nhập, có đúng vai trò, có thuộc lớp không |
| `app/algebra.py` | Bộ phân tích biểu thức toán an toàn (không dùng `eval`) |
| `app/routers/*.py` | Các API |
| `alembic/versions/0001_...py` | Migration tạo toàn bộ lược đồ |
| `tests/` | 54 ca kiểm thử `pytest` |
| `scripts/` | Tạo tài khoản GV, sinh dữ liệu giả, đo `EXPLAIN` |

### 2.2. Cơ sở dữ liệu: từ thiết kế tuần 5 thành bảng thật

- Viết mô hình trong `models.py` → `alembic revision --autogenerate` sinh migration → **sửa tay 3 chỗ** công cụ sinh sai:
  1. 3 chỉ mục có `DESC` hoặc điều kiện `WHERE` (chỉ mục một phần) bị bỏ qua → viết `CREATE INDEX` thủ công.
  2. Khóa ngoại vòng `student_assignments.official_sub_id → submissions` (hai bảng trỏ nhau) → phải thêm *sau* khi cả hai bảng đã có.
  3. Giá trị mặc định `now()`, `false` viết lại theo cú pháp PostgreSQL.
- **Chứng minh migration đúng:** `alembic check` báo *"No new upgrade operations detected"* = CSDL khớp 100% với mô hình; `downgrade` rồi `upgrade` chạy được hai chiều; và bộ test dựng CSDL bằng chính migration này.
- **3 điều chỉnh so với tuần 5:** `password_hash` 100 → 255 ký tự (Argon2 dài ~97); `admin_class` cho phép rỗng; mã tham gia lớp 8 ký tự từ bảng 31 chữ (bỏ `0/O`, `1/I/L` dễ nhầm) → 31⁸ ≈ 8,5×10¹¹ khả năng.

### 2.3. Xác thực (đăng nhập) – phần cô hay hỏi nhất

**Hai loại "vé":**

| | Access token (JWT) | Refresh token |
|---|---|---|
| Là gì | Chuỗi có chữ ký HS256, chứa mã người dùng + vai trò | Chuỗi ngẫu nhiên 256 bit |
| Sống | 15 phút | 7 ngày |
| Gửi ở đâu | Tiêu đề `Authorization: Bearer ...` | Cookie `HttpOnly` (JavaScript không đọc được), `SameSite=Strict`, chỉ gửi tới `/auth` |
| CSDL lưu | Không lưu (tự kiểm chữ ký) | Chỉ lưu **băm SHA-256**, lộ CSDL cũng không dùng được |

**Xoay vòng refresh token:** mỗi lần gọi `/auth/refresh` → token cũ bị thu hồi, cấp token mới.
Nếu ai đó gửi lại một token **đã bị thu hồi** ⇒ chắc chắn có 2 người cầm cùng một token (bị đánh cắp)
⇒ hệ thống **thu hồi mọi phiên** của người đó. *(Demo bước 15–17.)*

**Chống dò tài khoản:** sai mật khẩu và email không tồn tại trả **cùng một câu** và tốn **cùng thời gian**
(vẫn kiểm với một chuỗi băm giả). *(Demo bước 3–4.)*

**Mật khẩu** băm bằng **Argon2id** (thuật toán chậm có chủ đích, chống dò bằng GPU).

**Giảng viên không tự đăng ký được** – tránh sinh viên tự nhận là giảng viên; quản trị tạo bằng `scripts/create_lecturer.py`.

### 2.4. Phân quyền hai lớp (`app/deps.py`)

1. **Theo vai trò:** `require_lecturer`, `require_student` → sai vai trò trả **403**. *(Demo bước 8: SV tạo lớp bị cấm.)*
2. **Theo tư cách thành viên:** chỉ GV phụ trách hoặc SV đang `ACTIVE` trong lớp mới thấy lớp/bài.
   Người ngoài nhận **404 chứ không phải 403** – nếu trả 403 thì kẻ xấu biết "lớp số 51 có tồn tại",
   đổi số trên URL để dò (lỗ hổng **IDOR**). *(Demo bước 14.)*

### 2.5. 14 API

| Nhóm | API | Ghi chú |
|---|---|---|
| Xác thực | `POST /auth/register`, `/login`, `/refresh`, `/logout`; `GET /auth/me` | SV đăng ký với MSSV 8–10 số |
| Lớp học | `POST/GET /classrooms`, `GET/PATCH /classrooms/{id}` | UC_01 tạo lớp |
| | `POST /classrooms/{id}/join-code` | Đổi mã khi bị lộ |
| | `POST /classrooms/join` | UC_04 vào lớp bằng mã (không phân biệt hoa thường) |
| | `GET /classrooms/{id}/students`, `DELETE .../students/{sv}` | UC_02 |
| Bài tập | `POST/GET /classrooms/{id}/assignments` | UC_08, UC_22 – 3 loại: REGULAR, CODING, ALGEBRA |
| | `GET/PATCH/DELETE /assignments/{id}` | |

**Quy tắc nghiệp vụ đã cài (mỗi quy tắc đều có test):**
- Giao bài → mỗi SV nhận một dòng `student_assignments` trạng thái *Not turned in*. SV vào lớp **muộn** vẫn nhận các bài đã giao cho cả lớp.
- Bài giao cho nhóm (`SELECTED`, dùng cho bài bù UC_22) chỉ SV được chọn thấy.
- **Đáp án bài đại số không bao giờ trả cho SV** (demo bước 13: `solution_expr = null`).
- Xóa SV khỏi lớp = đánh dấu `DROPPED` (giữ lịch sử điểm), SV đó không tự vào lại bằng mã.
- Không xóa được bài đã có bài nộp; hạn nộp ≤ hạn đóng; mọi thời điểm phải có múi giờ (`+07:00`).

### 2.6. Bộ phân tích biểu thức an toàn (`app/algebra.py`)

**Vấn đề:** bài đại số động – GV nhập đáp án dạng `a**(n+1)/(n+1)`. Nếu dùng `eval` (hay `sympy.parse_expr`,
bên trong vẫn gọi `eval`) thì GV/SV có thể nhập `__import__('os').system(...)` → chạy lệnh trên máy chủ.

**Cách làm – 3 bước:**
1. `ast.parse`: biến chuỗi thành **cây cú pháp** (chỉ đọc cấu trúc, *không chạy*). Giới hạn 500 ký tự.
2. Duyệt cây, chỉ cho phép **danh sách trắng**: số, biến đã khai báo, `pi`, `E`, `+ - * / ** ^`, 14 hàm toán (sqrt, sin, log…) đúng 1 tham số. Còn lại → từ chối.
3. Tự dựng biểu thức SymPy với `evaluate=False` → không tính toán ngay, nên `9**9**9` không làm treo máy.

Khi GV giao bài, hệ thống kiểm tra luôn miền giá trị biến (RANGE: min ≤ max, step > 0; SET: danh sách số;
FUNCTION: chỉ dùng biến khai báo trước) → lỗi báo **422 ngay cho GV**, không để SV gặp đề hỏng. *(Demo bước 11.)*

### 2.7. Kiểm thử

| Tệp | Số ca | Kiểm cái gì |
|---|---|---|
| `test_auth.py` | 6 | Đăng ký/đăng nhập, thông báo lỗi giống nhau, token giả, xoay vòng + thu hồi |
| `test_classrooms.py` | 8 | Tạo lớp, vào lớp, người ngoài 404, SV bị xóa, đổi mã, lớp lưu trữ |
| `test_assignments.py` | 25 | 3 loại bài, giao nhóm, SV vào muộn, ẩn đáp án, dữ liệu sai, chặn xóa… |
| `test_algebra.py` | 15 | Biểu thức đúng cho kết quả đúng; 9 kiểu tấn công bị chặn |
| **Tổng** | **54** | **54/54 đạt** |

**Điểm đáng nói – "kiểm tra ngược bộ test":** cố ý cài 2 lỗi bảo mật vào mã (không thu hồi phiên khi token cũ
bị dùng lại; lộ đáp án đại số cho SV) → bộ test báo đúng 2 ca đỏ → chứng minh bộ test *bắt được lỗi*, không phải chỉ "xanh cho đẹp".

Cách test hoạt động (`tests/conftest.py`): dùng CSDL riêng `do_an_2_test`, chạy migration một lần,
**xóa sạch dữ liệu sau mỗi ca** để các ca không ảnh hưởng nhau.

### 2.8. Kiểm chứng chỉ mục bằng `EXPLAIN ANALYZE`

- `scripts/seed_fake.py` sinh dữ liệu giả cỡ thật: 3 000 SV, 50 lớp, 500 bài, 30 000 bài nộp, 45 000 bản ghi điểm danh…
- `scripts/explain_indexes.py` chạy 9 truy vấn hay dùng nhất 2 lần: **có** chỉ mục và **cấm** dùng chỉ mục.
- Kết quả: cả 9 dùng đúng chỉ mục; nhanh hơn từ ~2 lần (bảng nhỏ 500 dòng) đến ~140 lần.
  Truy vấn #3 vẫn quét tuần tự bảng `classrooms` – đúng, vì bảng chỉ 50 dòng, đọc 1 trang còn nhanh hơn tra chỉ mục.
- **Chỉ mục một phần** (`ix_submissions_pending`: chỉ chứa bài *đang chờ chấm*) chỉ 16 KB so với 936 KB của chỉ mục đầy đủ.
- Số đo là thời gian **trong CSDL**; thời gian đầu–cuối (yêu cầu < 500 ms) sẽ đo dưới tải ở tuần 11.

### 2.9. Docker trên WSL2

- Cài Docker Engine trong Ubuntu (WSL2) bằng `tools/cai_docker_wsl.sh`. **Không dùng Docker Desktop** vì Sandbox tuần 6 cần Docker chạy chế độ **rootless** trên Linux.
- `docker-compose.yml`: PostgreSQL 16 + Redis 7 + kho S3. **MinIO đã ngừng phát hành ảnh Docker miễn phí** → thay bằng **SeaweedFS** (cũng giao thức S3, mã ứng dụng không đổi).
- Test từ Windows vào PostgreSQL trong WSL chậm (4 phút 44 giây vs 17 giây) vì qua lớp mạng Windows–WSL → tuần 8 chạy Judge và test ngay trong Ubuntu.

---

## 3. Thao tác chạy thử (trên Windows, trong Git Bash hoặc terminal của VS Code)

Mọi lệnh chạy từ thư mục `D:\code\do_an_2\backend` trừ khi ghi khác.

### Bước 1 – Bật PostgreSQL (chọn 1 trong 2 cách, KHÔNG bật cả hai vì cùng cổng 5432)

**Cách A – bản portable (nhanh, đã dùng hôm nay):**
```bash
cd /d/code/do_an_2/.local && ./pgsql/bin/pg_ctl.exe -D pgdata -l pg.log -o "-c listen_addresses=localhost" start
```
Kiểm tra: `./pgsql/bin/pg_isready.exe -h localhost` → `accepting connections`.
Tắt khi xong: `./pgsql/bin/pg_ctl.exe -D pgdata stop`.

**Cách B – Docker:** mở cửa sổ **Ubuntu** (để nguyên, đóng là container tắt theo):
```bash
cd /mnt/d/code/do_an_2/backend && docker compose up -d && docker compose ps
```

### Bước 2 – Chạy bộ kiểm thử
```bash
.venv/Scripts/pytest -q
```
Mong đợi: `54 passed`. Muốn xem tên từng ca: `.venv/Scripts/pytest -v`.
Chỉ một tệp: `.venv/Scripts/pytest tests/test_auth.py -v`.

### Bước 3 – Bật máy chủ
```bash
.venv/Scripts/uvicorn app.main:app --reload
```
Để nguyên cửa sổ này. Mở trình duyệt: <http://127.0.0.1:8000/health> → `{"status":"ok"}`.

### Bước 4a – Demo tự động (mở terminal thứ hai)
```bash
cd /d/code/do_an_2 && PYTHONIOENCODING=utf-8 backend/.venv/Scripts/python tructiep/demo_api.py
```
In ra 17 bước, mỗi bước có tiêu đề nói rõ đang chứng minh điều gì. Chạy lại bao nhiêu lần cũng được
(mỗi lần tạo lớp + SV mới). Nhờ tài khoản `gv0@hust.edu.vn` / `matkhau-123` do `seed_fake` tạo sẵn.

### Bước 4b – Demo bằng tay trên Swagger (<http://127.0.0.1:8000/docs>) – trực quan hơn khi trình bày
1. Mở `POST /auth/login` → **Try it out** → nhập
   `{"email": "gv0@hust.edu.vn", "password": "matkhau-123"}` → **Execute** → chép `access_token`.
2. Bấm nút **Authorize** (ổ khóa, góc phải trên) → dán token → Authorize.
3. `POST /classrooms` → body ví dụ:
   `{"course_code":"MI3999","course_name":"Demo Swagger","credits":3,"name":"Lop demo","semester":"20261"}` → nhận `join_code`.
4. `POST /auth/register` tạo SV: `{"full_name":"SV A","email":"a@sis.hust.edu.vn","password":"matkhau-123","mssv":"20231234"}`,
   rồi đăng nhập SV, **Authorize** lại bằng token SV, gọi `POST /classrooms/join` với `{"join_code":"..."}`.
5. Thử `POST /classrooms` bằng token SV → **403**. Thử `GET /classrooms/1` (lớp không thuộc SV) → **404**.

### Bước 5 – Đo chỉ mục (tùy chọn, ~1 phút)
```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python -m scripts.explain_indexes
```
Bảng "Tóm tắt" ở cuối: cột `ms` (có chỉ mục) luôn nhỏ hơn nhiều cột `không CM`.
(`scripts.seed_fake` **không cần chạy lại**: CSDL đã có dữ liệu, script sẽ tự từ chối.)

### Bước 6 – Kiểm tra migration (tùy chọn)
```bash
.venv/Scripts/alembic current        # -> 0001 (head)
.venv/Scripts/alembic check          # -> No new upgrade operations detected
```

### Tạo tài khoản giảng viên thật (nếu cô muốn xem)
```bash
.venv/Scripts/python -m scripts.create_lecturer --email co@hust.edu.vn --name "TS. Lê Kim Thư" --staff-code GV999 --department "Toán Tin"
```
Mật khẩu nhập ẩn (không hiện trên màn hình) – đó là cố ý.

---

## 4. Kịch bản trình bày ~10 phút

1. **(1')** Bức tranh: tuần 1–6 thiết kế, tuần này bắt đầu viết mã; sơ đồ ở mục 1.
2. **(1')** Mở `backend/` trong VS Code, chỉ cấu trúc thư mục (bảng 2.1).
3. **(1')** Chạy `pytest -q` → 54 passed (có thể bật trước khi vào phòng vì mất ~1 phút).
4. **(4')** Chạy `demo_api.py`, dừng ở các bước: 3–4 (lỗi giống nhau), 8 (403), 11 (chặn mã độc), 13 (giấu đáp án), 14 (404), 15–17 (thu hồi phiên).
5. **(1')** Mở Swagger `/docs` cho cô thấy 14 API.
6. **(1')** Bảng EXPLAIN: 9/9 truy vấn dùng đúng chỉ mục.
7. **(1')** Hạn chế + kế hoạch tuần 8 (mục 6).

---

## 5. Câu hỏi cô có thể hỏi

**Sao người ngoài lớp nhận 404 mà không phải 403?**
403 = "có, nhưng bạn không được xem" → lộ ra là lớp tồn tại. 404 không lộ gì, chống dò ID (IDOR).

**Sao không lưu refresh token thẳng vào CSDL?**
Lưu băm SHA-256: lộ CSDL kẻ gian cũng không có token gốc để dùng. Token là chuỗi ngẫu nhiên 256 bit nên SHA-256 đủ, không cần Argon2 như mật khẩu.

**Sao access token chỉ 15 phút?**
JWT không thu hồi được (máy chủ không lưu). Sống ngắn để nếu bị lộ thì thiệt hại ngắn; refresh token (thu hồi được) lo việc duy trì đăng nhập.

**Sao không dùng `eval` / `sympy.parse_expr` cho đáp án?**
Đều chạy được mã Python tùy ý trên máy chủ. Tự phân tích cây cú pháp với danh sách trắng.

**Sao test trên PostgreSQL thật chứ không SQLite cho nhanh?**
Nhiều ràng buộc (khóa ngoại phức hợp, chỉ mục một phần, `octet_length`) là tính năng riêng PostgreSQL; SQLite sẽ cho test "xanh giả".

**Làm sao biết bộ test có tác dụng?**
Đã cố ý cài 2 lỗi bảo mật → test bắt đúng 2 ca → gỡ lỗi thì xanh lại.

**Sao đổi MinIO sang SeaweedFS?** MinIO ngừng phát hành ảnh Docker miễn phí; SeaweedFS cũng nói giao thức S3 nên không phải sửa mã.

**Sao không dùng Docker Desktop?** Sandbox (tuần 6) cần Docker rootless trên Linux; Docker Desktop không hỗ trợ.

**Xóa SV khỏi lớp có mất điểm không?** Không – chỉ đánh dấu `DROPPED`, giữ toàn bộ lịch sử nộp bài/điểm.

---

## 6. Hạn chế và kế hoạch Tuần 8 (Judge Engine – chưa làm)

**Còn thiếu:** kho S3 chưa bật xác thực; chưa có API tải test case/tệp đính kèm; chưa giới hạn số lần đăng nhập sai (cần Redis);
sổ điểm, điểm danh, thông báo mới có bảng, chưa có API (tuần 9–10).

**Tuần 8 sẽ làm:**
1. Chuyển Docker sang chế độ rootless (theo thiết kế Sandbox tuần 6).
2. `POST /submissions` nộp bài lập trình (giới hạn 1 lần/30 giây) → ghi CSDL → đẩy vào hàng đợi Redis Stream; API tải test case lên S3, bật xác thực S3.
3. Judge Worker + runner: chạy bài trong container cô lập; đo thời gian khởi động container và dao động thời gian CPU.
4. `AlgebraGrader`: sinh đề theo seed, loại "bad seed", so khớp đáp án SV – dùng lại `app/algebra.py`.
