# Kịch bản demo cho giảng viên: chạy thật từng tuần

Tệp này liệt kê **toàn bộ câu lệnh** để trình bày trực tiếp công việc của 10 tuần.

- Tuần 1–6 là phân tích, thiết kế: mở báo cáo, rồi chỉ ra **thiết kế đó đang chạy thật** ở đâu.
- Tuần 7–8 là code: chạy hệ thống, gọi API, nộp bài, xem chấm điểm.
- Tuần 9–10 là giao diện web: làm lại các việc của tuần 7–8 bằng trình duyệt, xem tiến trình chấm trực tiếp, thống kê điểm.

Mọi lệnh đều đã chạy thử trên máy này ngày 17/11/2026. Các dòng **"Kết quả mong đợi"** chép từ lần chạy thử đó (số `id`, mã lớp, thời gian sẽ khác mỗi lần chạy).

**Thời lượng:** đầy đủ mất khoảng 35–40 phút. Nếu cô cho ít thời gian, ưu tiên: 0 → Tuần 6 → Tuần 7 (7.3 đến 7.7) → Tuần 8 (8.1 đến 8.8).

---

## 0. Chuẩn bị trước buổi gặp (5 phút)

### 0.1. Mở 3 cửa sổ Ubuntu

Bấm phím Windows, gõ `Ubuntu`, Enter. Làm 3 lần để có 3 cửa sổ:

| Cửa sổ | Dùng để | Có được đóng không |
|---|---|---|
| **A** | Chạy máy chủ API | Không, để nguyên suốt buổi |
| **B** | Chạy Judge Worker (máy chấm) | Không, để nguyên suốt buổi |
| **C** | Gõ các lệnh demo | Đây là cửa sổ làm việc chính |

### 0.2. Cửa sổ A: bật CSDL, Redis, S3 và máy chủ API

```bash
cd /mnt/d/code/do_an_2/backend
```

```bash
source ~/.venvs/do_an_2/bin/activate
```

```bash
docker compose up -d
```

```bash
alembic upgrade head
```

```bash
uvicorn app.main:app
```

Chờ thấy dòng `Uvicorn running on http://127.0.0.1:8000`. Để nguyên cửa sổ A.

### 0.3. Cửa sổ B: bật Judge Worker

```bash
cd /mnt/d/code/do_an_2/backend
```

```bash
source ~/.venvs/do_an_2/bin/activate
```

```bash
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
```

```bash
python -m app.judge.worker
```

Chờ thấy dòng có chữ `sẵn sàng`. Để nguyên cửa sổ B: mỗi lần sinh viên nộp bài, cửa sổ này in ra một dòng.

### 0.3b. Cửa sổ D (PowerShell của Windows): bật giao diện web

Chỉ cần cho Tuần 9–10. Mở PowerShell (không phải Ubuntu):

```powershell
cd D:\code\do_an_2\frontend
```

```powershell
npm run dev
```

Chờ dòng `Local: http://localhost:5173/`. Để nguyên cửa sổ D.

### 0.4. Cửa sổ C: chuẩn bị biến và hai hàm tiện ích

Dán **cả khối** dưới đây vào cửa sổ C một lần:

```bash
cd /mnt/d/code/do_an_2/backend
source ~/.venvs/do_an_2/bin/activate
API=http://127.0.0.1:8000
S=$(date +%H%M%S)   # hậu tố theo giờ, để email/mã lớp không trùng nếu demo nhiều lần
lay() { python3 -c "import sys,json; print(json.load(sys.stdin)['$1'])"; }   # lấy một trường trong JSON
```

- `API`: địa chỉ máy chủ, để các lệnh sau viết ngắn hơn.
- `S`: ví dụ `143205`. Email sẽ là `gv143205@hust.edu.vn`, không trùng với lần demo trước.
- `lay id`: đọc JSON máy chủ trả về và lấy ra trường `id`.

Kiểm tra máy chủ đã sống:

```bash
curl -s $API/health
```

---

## Tuần 1: Đề tài và kế hoạch

Không có code. Mở báo cáo để nhắc lại đề tài và kế hoạch 12 tuần.

```bash
cd /mnt/d/code/do_an_2/bao_cao_do_an_ii
```

```bash
explorer.exe "Báo cáo tuần 1_Phạm Toàn Thắng_20237388.pdf"
```

**Câu nói:** "Đề tài là hệ thống quản lý lớp học, giao và chấm bài tự động, có chấm code và bài đại số cá nhân hóa. Hôm nay em sẽ cho cô xem phần đã chạy được đến tuần 8."

---

## Tuần 2: Yêu cầu và sơ đồ ca sử dụng

```bash
explorer.exe "Báo cáo tuần 2_Phạm Toàn Thắng_20237388.pdf"
```

```bash
explorer.exe UCD
```

Thư mục `UCD` chứa các sơ đồ ca sử dụng (lớp học, bài tập, điểm danh) và sơ đồ hoạt động.

**Chỉ ra chỗ ca sử dụng đã thành API thật:** danh sách đường dẫn API của hệ thống.

```bash
cd /mnt/d/code/do_an_2/backend
```

```bash
grep -rhoE '@router\.(get|post|patch|delete)\("[^"]*"' app/routers | sed 's/@router\.//'
```

Ví dụ: ca "Tạo lớp học" là `post("/classrooms"`, "Tham gia lớp bằng mã" là `post("/classrooms/join"`, "Nộp bài" là `post("/submissions"`.

---

## Tuần 3: Đặc tả ca sử dụng, bổ sung bài lập trình và bài đại số

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 3_Phạm Toàn Thắng_20237388.pdf"
```

Tuần 3 thêm hai loại bài tập mới: **lập trình (UC_23)** và **đại số động (UC_24)**. Cho cô thấy ba loại bài đã có trong code:

```bash
grep -n '"REGULAR", "CODING", "ALGEBRA"' app/schemas.py
```

Phần chạy thật của hai loại bài này nằm ở Tuần 8 bên dưới.

---

## Tuần 4: Phân tích quy trình chấm điểm

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 4_Phạm Toàn Thắng_20237388.pdf"
```

Tuần 4 đặt ra **vòng đời trạng thái chấm** và **quy tắc phân loại phán quyết** (AC, WA, TLE, MLE, RTE, CE). Hai thứ này nay là code thật:

Vòng đời trạng thái (PENDING → QUEUED → COMPILING → RUNNING → DONE):

```bash
grep -n "judge_status" app/models.py
```

Quy tắc phân loại phán quyết, đúng thứ tự trong báo cáo tuần 4:

```bash
grep -n "def classify" -A22 app/judge/sandbox.py
```

**Câu nói:** "Thứ tự kiểm tra là: quá giờ CPU trước, rồi quá giờ thực, rồi quá bộ nhớ, rồi lỗi chạy, cuối cùng mới so đáp án. Thứ tự này giống hệt bảng trong báo cáo tuần 4."

---

## Tuần 5: Thiết kế CSDL và kiến trúc

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 5_20237388_Phạm Toàn Thắng.pdf"
```

### Kiến trúc: ba dịch vụ đang chạy

```bash
docker compose ps --format "{{.Service}}  {{.State}}"
```

PostgreSQL (CSDL), Redis (hàng đợi chấm bài), S3 (kho lưu tệp test). Đúng sơ đồ kiến trúc tuần 5.

### CSDL: 31 bảng đã được tạo đúng thiết kế

Đếm số bảng:

```bash
docker compose exec -T postgres psql -U do_an -d do_an_2 -c "SELECT count(*) AS so_bang FROM information_schema.tables WHERE table_schema='public' AND table_name <> 'alembic_version';"
```

Kết quả mong đợi: `so_bang` bằng `31`.

Xem cấu trúc một bảng (cột, khóa ngoại, ràng buộc CHECK):

```bash
docker compose exec -T postgres psql -U do_an -d do_an_2 -c "\d submissions"
```

Chỉ cho cô phần `Check constraints`: CSDL tự từ chối phán quyết lạ (chỉ nhận AC, WA, TLE, MLE, RTE, CE) và mã nguồn quá 64 KB, kể cả khi code backend có lỗi.

Các chỉ mục đã thiết kế trong bảng chỉ mục tuần 5:

```bash
docker compose exec -T postgres psql -U do_an -d do_an_2 -c "SELECT tablename, indexname FROM pg_indexes WHERE schemaname='public' AND indexname LIKE 'ix_%' ORDER BY 1;"
```

**Câu nói:** "Toàn bộ 31 bảng được tạo bằng migration Alembic từ mô hình ở tuần 5, không tạo tay."

---

## Tuần 6: Thiết kế Sandbox (hộp cát an toàn)

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 6_20237388_Phạm Toàn Thắng.pdf"
```

Tuần 6 thiết kế cách chạy code sinh viên mà không làm hại máy chủ. Chứng minh từng lớp bảo vệ đang hoạt động thật. Trước tiên chuyển sang Docker rootless (Docker không có quyền quản trị, chỉ dùng cho việc chấm):

```bash
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
```

**Lớp 1, Docker không có quyền root:** dòng in ra có chữ `rootless` và `seccomp`.

```bash
docker info --format '{{.SecurityOptions}}'
```

**Ảnh nền để chấm** (C/C++ và Python):

```bash
docker images --format "{{.Repository}}  {{.Size}}" | grep judge
```

**Lớp 2, không có mạng:** chương trình cố truy cập Internet bị chặn.

```bash
docker run --rm --network none judge-python python3 -c "import urllib.request; urllib.request.urlopen('http://example.com', timeout=3)" 2>&1 | tail -1
```

Kết quả mong đợi: `urllib.error.URLError: <urlopen error [Errno -3] Temporary failure in name resolution>` (không tìm được đường ra Internet).

**Lớp 3, ổ đĩa chỉ đọc:** chương trình cố ghi tệp bị từ chối.

```bash
docker run --rm --read-only judge-c touch /thu.txt
```

Kết quả mong đợi: `touch: cannot touch '/thu.txt': Read-only file system`.

**Lớp 4, giới hạn tài nguyên:** tối đa 64 tiến trình, 64 MB bộ nhớ (chống fork bomb, chống ăn hết RAM).

```bash
docker run --rm --pids-limit 64 --memory 64m judge-c sh -c 'cat /sys/fs/cgroup/pids.max /sys/fs/cgroup/memory.max'
```

Kết quả mong đợi: `64` và `67108864` (= 64 × 1024 × 1024 byte).

**Lớp 5, seccomp chặn lời gọi hệ thống nguy hiểm:** đọc/ghi được phép, các lệnh dùng để tấn công bị chặn.

```bash
python3 -c "import json; p=json.load(open('../judge/seccomp/judge.json')); ok={n for s in p['syscalls'] if s['action']=='SCMP_ACT_ALLOW' for n in s['names']}; [print(f'{s:18}', 'CHO PHEP' if s in ok else 'BI CHAN') for s in ['read','write','ptrace','process_vm_readv','io_uring_setup','unshare','setns']]"
```

Tất cả tham số trên được Worker dùng thật khi chấm, xem tại:

```bash
grep -n '"--network"\|"--read-only"\|"--cap-drop"\|"--pids-limit"\|"--memory"\|seccomp' app/judge/sandbox.py
```

Trả lại Docker thường cho các lệnh sau:

```bash
unset DOCKER_HOST
```

---

## Tuần 7: Backend nền tảng (đăng nhập, lớp học, bài tập)

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 7_20237388.pdf"
```

### 7.1. Tài liệu API tự động (Swagger)

Mở trình duyệt Windows tại: **http://localhost:8000/docs**

Mọi API đều có trên trang này, bấm thử được ngay. Các bước dưới đây làm cùng việc đó nhưng bằng dòng lệnh để nhanh hơn.

### 7.2. Migration: CSDL đang ở phiên bản mới nhất

```bash
alembic current
```

### 7.3. Tạo giảng viên

Giảng viên không tự đăng ký qua web (để sinh viên không tự nhận là giảng viên), nên tạo bằng kịch bản. Máy hỏi mật khẩu, gõ `matkhau-123` rồi Enter (màn hình không hiện chữ khi gõ):

```bash
python -m scripts.create_lecturer --email gv$S@hust.edu.vn --name "GV Demo" --staff-code GV$S --department "Toan Tin"
```

### 7.4. Giảng viên đăng nhập, nhận vé JWT

```bash
GV=$(curl -s -X POST $API/auth/login -H "Content-Type: application/json" -d "{\"email\":\"gv$S@hust.edu.vn\",\"password\":\"matkhau-123\"}" | lay access_token)
```

```bash
echo "${GV:0:40}..."
```

Hỏi máy chủ "tôi là ai" bằng vé vừa nhận:

```bash
curl -s $API/auth/me -H "Authorization: Bearer $GV"; echo
```

Sai mật khẩu thì bị từ chối (mã 401):

```bash
curl -s -X POST $API/auth/login -H "Content-Type: application/json" -d "{\"email\":\"gv$S@hust.edu.vn\",\"password\":\"sai-mat-khau\"}"; echo
```

Mật khẩu trong CSDL được băm bằng Argon2id, không lưu nguyên văn:

```bash
docker compose exec -T postgres psql -U do_an -d do_an_2 -c "SELECT email, left(password_hash, 40) AS mat_khau_da_bam FROM users WHERE email = 'gv$S@hust.edu.vn';"
```

### 7.5. Giảng viên tạo lớp

```bash
curl -s -X POST $API/classrooms -H "Authorization: Bearer $GV" -H "Content-Type: application/json" -d "{\"course_code\":\"D$S\",\"class_code\":\"$S\",\"course_name\":\"Lap trinh demo\",\"credits\":3,\"name\":\"Lop demo\",\"semester\":\"20261\"}" > lop.json
```

```bash
cat lop.json; echo
```

```bash
LOP=$(lay id < lop.json); MA=$(lay join_code < lop.json); echo "Lop $LOP, ma tham gia $MA"
```

Hai mã khác nhau: `class_code` là **mã lớp** do phòng đào tạo cấp (6 chữ số; mỗi học phần có nhiều lớp, mỗi lớp một lịch học riêng), ở đây dùng luôn `$S` cho khỏi trùng; `join_code` là **mã tham gia** 8 ký tự hệ thống tự sinh để sinh viên vào lớp. Tạo lại lớp với cùng mã lớp trong cùng học kỳ bị từ chối (409):

```bash
curl -s -X POST $API/classrooms -H "Authorization: Bearer $GV" -H "Content-Type: application/json" -d "{\"course_code\":\"D$S\",\"class_code\":\"$S\",\"course_name\":\"Lap trinh demo\",\"credits\":3,\"name\":\"Lop trung\",\"semester\":\"20261\"}"; echo
```

Kết quả mong đợi: `{"detail":"Mã lớp ... đã có ở học kỳ 20261"}`.

### 7.6. Sinh viên đăng ký, đăng nhập

```bash
curl -s -X POST $API/auth/register -H "Content-Type: application/json" -d "{\"full_name\":\"SV Demo\",\"email\":\"sv$S@sis.hust.edu.vn\",\"password\":\"matkhau-123\",\"mssv\":\"2023$S\"}"; echo
```

```bash
SV=$(curl -s -X POST $API/auth/login -H "Content-Type: application/json" -d "{\"email\":\"sv$S@sis.hust.edu.vn\",\"password\":\"matkhau-123\"}" | lay access_token)
```

### 7.7. Phân quyền: chứng minh hệ thống chặn đúng

Sinh viên cố tạo lớp: bị cấm (403).

```bash
curl -s -X POST $API/classrooms -H "Authorization: Bearer $SV" -H "Content-Type: application/json" -d "{\"course_code\":\"X$S\",\"class_code\":\"$S\",\"course_name\":\"Gia mao\",\"credits\":3,\"name\":\"Lop gia\",\"semester\":\"20261\"}"; echo
```

Không có vé: 401. Sinh viên chưa vào lớp xem lớp: 404 (giả như lớp không tồn tại, để người ngoài không dò được).

```bash
curl -s -o /dev/null -w "Khong co ve: %{http_code}\n" $API/classrooms/$LOP
```

```bash
curl -s -o /dev/null -w "SV ngoai lop: %{http_code}\n" $API/classrooms/$LOP -H "Authorization: Bearer $SV"
```

Sinh viên vào lớp bằng mã, rồi xem lại: 200.

```bash
curl -s -X POST $API/classrooms/join -H "Authorization: Bearer $SV" -H "Content-Type: application/json" -d "{\"join_code\":\"$MA\"}"; echo
```

```bash
curl -s -o /dev/null -w "SV trong lop: %{http_code}\n" $API/classrooms/$LOP -H "Authorization: Bearer $SV"
```

Giảng viên xem danh sách lớp:

```bash
curl -s $API/classrooms/$LOP/students -H "Authorization: Bearer $GV"; echo
```

### 7.8. Kiểm thử tự động của tuần 7

```bash
pytest -q tests/test_auth.py tests/test_classrooms.py tests/test_assignments.py tests/test_algebra.py
```

Kết quả mong đợi: `54 passed` (khoảng 1 phút).

### 7.9. Kiểm chứng chỉ mục bằng EXPLAIN ANALYZE

Kết quả đã lưu khi làm báo cáo tuần 7:

```bash
cat ../bao_cao_do_an_ii/explain_tuan7.txt
```

Chạy thật chỉ mất khoảng 15 giây (sinh 3 000 sinh viên, 30 000 bài nộp giả rồi đo), nên có thể chạy trước mặt cô. Dùng một CSDL riêng, vì kịch bản từ chối chạy trên CSDL đã có dữ liệu:

```bash
docker compose exec -T postgres createdb -U do_an do_an_2_explain
```

```bash
export DATABASE_URL=postgresql+psycopg://do_an:do_an@localhost:5432/do_an_2_explain
```

```bash
alembic upgrade head && python -m scripts.seed_fake && python -m scripts.explain_indexes
```

```bash
unset DATABASE_URL
```

Kết quả mong đợi (bảng tóm tắt cuối): cột `ms` (có chỉ mục) nhỏ hơn cột `không CM` (cấm dùng chỉ mục) ở mọi truy vấn, ví dụ `Bài đang chờ chấm bị treo  0.160  4.508  ix_submissions_pending`.

Xóa CSDL đo đạc để lần sau chạy lại được:

```bash
docker compose exec -T postgres dropdb -U do_an do_an_2_explain
```

---

## Tuần 8: Bộ máy chấm bài (Judge Engine)

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 8_20237388.pdf"
```

### 8.1. Giảng viên giao bài lập trình "Tổng hai số"

Giới hạn 1 giây, 64 MB, cho phép C, C++, Python:

```bash
curl -s -X POST $API/classrooms/$LOP/assignments -H "Authorization: Bearer $GV" -H "Content-Type: application/json" -d '{"title":"Tong hai so","type":"CODING","max_score":"10","due_at":"2030-01-01T23:59:00+07:00","close_at":"2030-01-02T23:59:00+07:00","coding":{"time_limit_ms":1000,"memory_limit_kb":65536,"languages":["C","CPP","PYTHON"]}}' > bai.json
```

```bash
BAI=$(lay id < bai.json); echo "Bai tap $BAI"
```

### 8.2. Tải test case lên kho S3

Tạo hai test. Test 2 có số lớn (tổng vượt `int`), trọng số 2:

```bash
mkdir -p /tmp/demo && cd /tmp/demo
```

```bash
printf '3 4\n' > 1.in; printf '7\n' > 1.out
```

```bash
printf '1000000000 2000000000\n' > 2.in; printf '3000000000\n' > 2.out
```

```bash
curl -s -X POST $API/assignments/$BAI/test-cases -H "Authorization: Bearer $GV" -F input=@1.in -F output=@1.out -F is_sample=true; echo
```

```bash
curl -s -X POST $API/assignments/$BAI/test-cases -H "Authorization: Bearer $GV" -F input=@2.in -F output=@2.out -F weight=2; echo
```

Sinh viên cố xem test (để biết đáp án): bị chặn.

```bash
curl -s $API/assignments/$BAI/test-cases -H "Authorization: Bearer $SV"; echo
```

### 8.3. Chuẩn bị 7 bài nộp mẫu, mỗi bài cho ra một phán quyết

Dán cả khối này một lần, nó tạo 7 tệp mã trong `/tmp/demo`:

```bash
cat > ac.cpp <<'EOF'
#include <iostream>
int main() {
    long long a, b;
    std::cin >> a >> b;
    std::cout << a + b << "\n";
}
EOF
cat > wa.cpp <<'EOF'
#include <iostream>
int main() {
    int a, b;
    std::cin >> a >> b;
    std::cout << a + b << "\n";
}
EOF
cat > tle.cpp <<'EOF'
int main() {
    while (true) {}
}
EOF
cat > mle.cpp <<'EOF'
#include <iostream>
#include <vector>
int main() {
    std::vector<char> v(200 << 20, 1);
    std::cout << (int)v[12345] << "\n";
}
EOF
cat > rte.cpp <<'EOF'
#include <vector>
int main() {
    std::vector<int> v;
    return v.at(5);
}
EOF
cat > ce.cpp <<'EOF'
#include <iostream>
int main() {
    std::cout << "thieu dau cham phay"
}
EOF
cat > ac.py <<'EOF'
a, b = map(int, input().split())
print(a + b)
EOF
ls
```

| Tệp | Lỗi cố ý | Phán quyết mong đợi |
|---|---|---|
| `ac.cpp` | Không lỗi | **AC**, 10 điểm |
| `wa.cpp` | Dùng `int` nên test 2 bị tràn số | **WA**, 3.33 điểm (qua test 1, trọng số 1/3) |
| `tle.cpp` | Vòng lặp vô hạn | **TLE** |
| `mle.cpp` | Xin 200 MB, giới hạn 64 MB | **MLE** |
| `rte.cpp` | Truy cập phần tử không tồn tại | **RTE** |
| `ce.cpp` | Thiếu dấu chấm phẩy | **CE** (kèm thông báo của trình biên dịch) |
| `ac.py` | Không lỗi, viết bằng Python | **AC** |

### 8.4. Hai hàm nộp bài và xem kết quả

Dán một lần:

```bash
nop() {   # cách dùng: nop <tệp mã> <ngôn ngữ C|CPP|PYTHON>
  python3 -c 'import json,sys; print(json.dumps({"assignment_id": int(sys.argv[1]), "language": sys.argv[3], "source_code": open(sys.argv[2]).read()}))' "$BAI" "$1" "$2" \
  | curl -s -X POST $API/submissions -H "Authorization: Bearer $SV" -H "Content-Type: application/json" -d @-
  echo
}
bang() {  # in bảng mọi bài nộp của bài tập
  curl -s "$API/assignments/$BAI/submissions" -H "Authorization: Bearer $GV" \
  | python3 -c "import sys,json; [print(s['id'], s['language'], s['verdict'], s['auto_score'], (s.get('judge_message') or '')[:50].replace(chr(10),' ')) for s in json.load(sys.stdin)]"
}
```

- `nop` đóng gói mã nguồn thành JSON rồi gửi `POST /submissions`.
- `bang` in mỗi bài nộp một dòng: số thứ tự, ngôn ngữ, phán quyết, điểm, thông báo lỗi.

### 8.5. Nộp bài đúng và xem chấm

```bash
nop ac.cpp CPP
```

Máy trả về ngay `judge_status: "QUEUED"` (mã 202): bài đã vào hàng đợi, chưa chấm xong. **Nhìn sang cửa sổ B**: Worker in dòng `Bài ...: AC 10.00 điểm (4.09 s)`. Chờ khoảng 5 giây rồi xem:

```bash
bang
```

### 8.6. Chống nộp dồn dập: 1 bài mỗi 30 giây

Nộp ngay lần nữa:

```bash
nop wa.cpp CPP
```

Bị từ chối (mã 429): phải chờ 30 giây.

### 8.7. Nộp các bài lỗi, mỗi bài cách nhau 40 giây

Lệnh này tự chờ 40 giây trước mỗi lần nộp, mất khoảng 4 phút. Trong lúc chờ, giải thích cho cô cửa sổ B và bảng phán quyết ở 8.3:

```bash
for f in "wa.cpp CPP" "tle.cpp CPP" "mle.cpp CPP" "rte.cpp CPP" "ce.cpp CPP" "ac.py PYTHON"; do sleep 40; nop $f; done
```

Chờ 40 giây chứ không phải 30: đồng hồ của Ubuntu trong WSL đôi khi chạy lệch vài giây, chờ đúng 31 giây vẫn có lúc bị báo `thử lại sau 5 giây`. Nếu một bài vẫn bị 429, nộp lại riêng bài đó, ví dụ `nop tle.cpp CPP`.

Xem bảng kết quả cuối cùng:

```bash
bang
```

Kết quả mong đợi (mới nhất ở trên; cột: số bài, ngôn ngữ, phán quyết, điểm, thông báo):

```text
14 PYTHON AC 10.00
13 CPP CE 0.00 /src/main.cpp: In function 'int main()': /src/main.cpp:3:39:
12 CPP RTE 0.00 Test 1: SIGABRT
11 CPP MLE 0.00 Test 1: Vượt giới hạn bộ nhớ
10 CPP TLE 0.00 Test 1: Vượt thời gian CPU
9 CPP WA 3.33
8 CPP AC 10.00
```

Xem chi tiết một bài (từng test: phán quyết, thời gian, bộ nhớ), ví dụ bài WA. Thay `<id>` bằng số ở cột đầu của dòng WA trong bảng:

```bash
curl -s $API/submissions/<id> -H "Authorization: Bearer $SV" | python3 -m json.tool
```

### 8.8. Bài đại số cá nhân hóa (AlgebraGrader)

Giảng viên giao bài tích phân. Mỗi sinh viên nhận cận `a` và số mũ `n` khác nhau:

```bash
curl -s -X POST $API/classrooms/$LOP/assignments -H "Authorization: Bearer $GV" -H "Content-Type: application/json" -d '{"title":"Tich phan","type":"ALGEBRA","max_score":"10","due_at":"2030-01-01T23:59:00+07:00","close_at":"2030-01-02T23:59:00+07:00","algebra":{"latex_template":"\\int_0^{a} x^{n}\\,dx","solution_expr":"a**(n+1)/(n+1)","max_attempts":3,"variables":[{"name":"a","kind":"RANGE","domain_spec":{"min":1,"max":5,"step":1}},{"name":"n","kind":"SET","domain_spec":{"values":[1,2,3]}}]}}' > ds.json
```

```bash
DS=$(lay id < ds.json); echo "Bai dai so $DS"
```

Sinh viên xem đề của riêng mình:

```bash
curl -s $API/assignments/$DS/problem -H "Authorization: Bearer $SV"; echo
```

Kết quả mong đợi, ví dụ: `{"statement":"\\int_0^{4} x^{1}\\,dx","attempts_left":3,"solved":false}`, tức là tính ∫₀⁴ x dx = 4²/2 = **8**. Đề của mỗi sinh viên khác nhau, tự tính theo đề hiện ra.

Nộp **sai** trước (chờ đủ 40 giây sau lần nộp trước):

```bash
curl -s -X POST $API/submissions -H "Authorization: Bearer $SV" -H "Content-Type: application/json" -d "{\"assignment_id\":$DS,\"answer_text\":\"1\"}"; echo
```

Kết quả mong đợi: `"verdict":"WA"`, `"attempts_left":2`.

Chờ 40 giây, nộp **đúng** (thay `8` bằng đáp án của đề mình; viết dạng biểu thức cũng được, ví dụ `16/2`):

```bash
curl -s -X POST $API/submissions -H "Authorization: Bearer $SV" -H "Content-Type: application/json" -d "{\"assignment_id\":$DS,\"answer_text\":\"8\"}"; echo
```

Kết quả mong đợi: `"verdict":"AC"`, `"auto_score":"10.00"`.

Bài đại số chấm ngay (mã 201), không qua hàng đợi. Để ý `attempts_left` giảm sau mỗi lần nộp.

### 8.9. Kiểm thử tự động của tuần 8 (có tấn công sandbox)

```bash
cd /mnt/d/code/do_an_2/backend
```

```bash
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
```

```bash
pytest -q tests/test_judge.py tests/test_submissions.py tests/test_grader.py
```

Kết quả mong đợi: `42 passed` (khoảng 75 giây).

`test_judge.py` chạy thật trong Docker các chương trình phá hoại: fork bomb, đọc tệp đáp án, ghi tràn đĩa…, và kiểm tra hệ thống chấm vẫn đúng.

### 8.10. Đo đạc (số liệu trong báo cáo tuần 8)

Thời gian khởi động container, độ dao động thời gian CPU, bộ nhớ tối thiểu. **Mất khoảng 5 phút**, nên chạy trước buổi gặp rồi chỉ cho cô kết quả, hoặc chạy trong lúc trình bày phần khác:

```bash
python -m scripts.bench_judge
```

Số liệu phụ thuộc máy đang bận hay rảnh: tắt trình duyệt, game, các chương trình nặng trước khi đo. Lần chạy thử khi máy đang bận cho hệ số biến thiên 16–26%, cao hơn nhiều so với 1.6–2.2% trong báo cáo tuần 8 (đo lúc máy rảnh). Dòng **"Sàn bộ nhớ"** thì ổn định: C khoảng 8 500 KB, Python khoảng 12 400 KB.

```bash
unset DOCKER_HOST
```

---

## Tuần 9: Giao diện web (Frontend 1)

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 9_20237388.pdf"
```

Dùng tài khoản giảng viên `gv$S@hust.edu.vn` và sinh viên `sv$S@sis.hust.edu.vn` vừa tạo ở 7.3 và 7.6 (mật khẩu `matkhau-123`). Gõ `echo $S` ở cửa sổ C để biết hậu tố.

### 9.1. Trang kiểu mẫu

Mở **http://localhost:5173/styleguide**. Chỉ cho cô: bảng màu (mọi mã màu nằm ở một tệp `frontend/src/styles/tokens.css`), nút ở mọi trạng thái (bấm "Nộp bài" để thấy spinner, nút không đổi độ rộng), huy hiệu phán quyết luôn có chữ và biểu tượng, toast có Hoàn tác, trạng thái đang tải/rỗng/lỗi. Bấm **Chạy mô phỏng chấm** để xem thanh tiến trình.

**Câu nói:** "Mọi màn hình chỉ ghép từ các khối này. Độ tương phản chữ/nền được kiểm tra tự động theo chuẩn WCAG AA."

### 9.2. Giảng viên: lớp, mã tham gia, test case

1. Mở **http://localhost:5173**, đăng nhập bằng tài khoản giảng viên. Thử để trống email rồi bấm sang ô khác: lỗi hiện ngay dưới ô.
2. Trên thẻ lớp, mã lớp hiện ngay sau mã học phần (`D... · Mã lớp ...`). Bấm **Chép mã** (mã tham gia): nút đổi thành "Đã chép" trong 2 giây. Bấm **Tạo lớp**, gõ một mã lớp đã có: lỗi "Mã lớp ... đã có ở học kỳ 20261" hiện ngay dưới ô Mã lớp.
3. Vào lớp, bấm **Giao bài mới**, chọn **Đại số**: sửa mẫu đề, phần xem trước KaTeX đổi ngay khi gõ; bấm **Bộ tham số khác** để xem đề của một sinh viên khác.
4. Mở bài "Tong hai so" (tạo ở 8.1), tab **Test case**: kéo thả các tệp `.in/.out` trong `\\wsl$\Ubuntu-24.04\tmp\demo` vào ô; tệp thiếu cặp bị báo đỏ. Bấm **Xóa** một test: toast có **Hoàn tác** trong 5 giây (bài đã có bài nộp thì backend từ chối xóa và giao diện báo lại).
5. Tab **Bài nộp**: bảng bài nộp của 8.7, bấm tên sinh viên ở dòng CE để xem thông báo trình biên dịch với dòng lỗi được tô nổi.

### 9.3. Sinh viên: làm bài lập trình và bài đại số

Mở cửa sổ ẩn danh (Ctrl+Shift+N), vào **http://localhost:5173**, bấm **Đăng ký**. Dùng sinh viên mới (sinh viên ở 8.8 đã giải xong bài đại số nên ô đáp án đã khóa): MSSV `2024` + 4 chữ số bất kỳ, email `sv2$S@sis.hust.edu.vn`, mật khẩu `matkhau-123`. Thử gõ MSSV `123` rồi sang ô khác để thấy lỗi tiếng Việt ngay dưới ô.

0. Trang chủ trống: "Bạn chưa vào lớp nào". Bấm **Nhập mã lớp**, gõ mã `$MA` (gõ `echo $MA` ở cửa sổ C để xem).
1. Trang chủ: thẻ lớp có dải màu riêng, "Việc cần làm" xếp theo hạn ("còn 3 giờ" màu cam, "Quá hạn" màu đỏ; di chuột để xem giờ chính xác).
2. Mở "Tong hai so": đề bên trái, Monaco bên phải, kết quả bên dưới. Gõ vài chữ: góc trên hiện "Đã lưu nháp". Tải lại trang: mã vẫn còn.
3. Bấm **Nộp bài**, rồi bấm lại ngay: nút đổi thành "Nộp lại sau 29 giây", tự bật lại khi hết giờ.
4. Mở "Tich phan": nhập `1` rồi nộp: thẻ rung nhẹ, viền đỏ, chấm tròn số lượt giảm. Nhập `3/` : báo sai cú pháp, **không** trừ lượt. Nhập đáp án đúng: viền xanh, dấu tích, hiệu ứng mừng nhỏ.
5. Thu nhỏ cửa sổ trình duyệt (hoặc F12 → biểu tượng điện thoại): màn hình làm bài lập trình chuyển thành ba tab Đề / Mã / Kết quả.

---

## Tuần 10: Tiến trình chấm trực tiếp và thống kê (Frontend 2)

```bash
explorer.exe "../bao_cao_do_an_ii/Báo cáo tuần 10_20237388.pdf"
```

### 10.1. WebSocket: xem từng bước chấm

Ở cửa sổ sinh viên, mở "Tong hai so", dán mã của `ac.cpp`, bấm **Nộp bài** và nhìn khung kết quả: **Đang xếp hàng → Đang biên dịch → Đang chạy test 1/2 → 2/2 → AC**, đồng thời cửa sổ B (Worker) in dòng chấm. Kết quả từng test hiện lần lượt.

Chỉ cho cô cách giao diện nhận sự kiện: F12 → **Network** → lọc **WS** → bấm vào `ws?ticket=...` → tab **Messages**: các dòng `{"submission_id":..,"judge_status":"RUNNING","done":1,"total":2}`.

Vé dùng một lần: thử mở lại cùng một vé bị từ chối (ca kiểm thử `test_live.py`).

### 10.2. Mất kết nối không mất kết quả

F12 → Network → chọn **Offline**, nộp lại bài (sau 30 giây): dải "Đang kết nối lại…" hiện ở đầu trang. Chọn lại **No throttling**: giao diện tự hỏi lại `GET /submissions/{id}` và hiện kết quả.

### 10.3. Thống kê điểm

Ở cửa sổ giảng viên, vào lớp → **Thống kê điểm**: phân bố phán quyết, phân bố điểm (thang 10), tỷ lệ nộp đúng hạn theo bài, bảng sinh viên × bài (mỗi ô có biểu tượng và chữ, không chỉ dựa vào màu).

### 10.4. Kiểm thử giao diện

Cửa sổ D (dừng `npm run dev` bằng Ctrl+C trước, hoặc mở PowerShell mới):

```powershell
cd D:\code\do_an_2\frontend; npm test
```

Kết quả mong đợi: `52 passed` (làm mới token dùng chung một lần, đếm ngược 429, máy trạng thái chấm, thống kê, tương phản màu).

Kiểm thử đầu-cuối trên Edge thật, tự tạo dữ liệu và chụp 41 ảnh (mất khoảng 3 phút, cần `npm run dev` đang chạy):

```powershell
$env:DEMO_LECTURER_EMAIL="gv$S@hust.edu.vn"; npm run screenshots
```

Thay `$S` bằng hậu tố ở cửa sổ C. Dòng cuối `XONG: mọi bước kiểm tra đều đạt`.

---

## Kết thúc: toàn bộ kiểm thử

```bash
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
```

```bash
pytest -q
```

Chờ dòng cuối `104 passed`.

**Câu nói:** "Toàn bộ 104 ca kiểm thử backend và 52 ca kiểm thử giao diện đều đạt, chạy trên PostgreSQL, Redis, S3 và Docker thật, không giả lập."

---

## Tắt hệ thống sau buổi demo

- Cửa sổ A và B: bấm `Ctrl+C`.
- Tắt CSDL, Redis, S3 (dữ liệu vẫn giữ lại cho lần sau):

```bash
cd /mnt/d/code/do_an_2/backend && docker compose stop
```

---

## Khi có sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| `curl: (7) Failed to connect` | Cửa sổ A chưa chạy hoặc đã tắt. Làm lại bước 0.2 |
| Nộp bài xong, `bang` vẫn `QUEUED` mãi | Cửa sổ B (Worker) chưa chạy. Làm lại bước 0.3 |
| `401` ở mọi lệnh | Vé JWT hết hạn sau 15 phút. Chạy lại lệnh đăng nhập ở 7.4 và 7.6 |
| `429` khi nộp | Chưa đủ 30 giây từ lần nộp trước. Chờ rồi nộp lại |
| `Email hoặc mã cán bộ đã tồn tại` | Biến `S` bị trùng. Chạy `S=$(date +%H%M%S)` rồi làm lại từ 7.3 |
| `GV`, `SV`, `LOP`, `BAI` rỗng | Đã mở cửa sổ C mới nên mất biến. Chạy lại khối 0.4 và các bước từ 7.3 |
| `Cannot connect to the Docker daemon` | Chạy `docker compose up -d` trong thư mục `backend` |
| Trang web trắng hoặc báo "Không kết nối được máy chủ" | Cửa sổ A (API) hoặc D (`npm run dev`) chưa chạy |
| Giao diện không cập nhật sau khi sửa CSS | Dừng `npm run dev` (Ctrl+C) rồi chạy lại: bộ theo dõi tệp của Vite trên Windows đôi khi bỏ lỡ một lần sửa |
| Nộp bài xong khung kết quả đứng ở "Đang xếp hàng" | Worker (cửa sổ B) chưa chạy; giao diện vẫn tự hỏi lại, bật Worker là có kết quả |
