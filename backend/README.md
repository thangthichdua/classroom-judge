# Backend – Hệ thống chấm điểm và quản lý bài tập/lớp học

FastAPI + SQLAlchemy 2 + PostgreSQL 16. Lược đồ CSDL theo báo cáo tuần 5, quản lý bằng Alembic.

## Cài đặt

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Linux/macOS: .venv/bin/pip
cp .env.example .env                               # rồi sửa JWT_SECRET
```

## PostgreSQL

Có Docker (Docker Engine trong WSL2, cài bằng `../tools/cai_docker_wsl.sh`): trong Ubuntu chạy

```bash
cd /mnt/d/code/do_an_2/backend && docker compose up -d   # PostgreSQL (kèm CSDL do_an_2_test), Redis, kho S3
```

Để mở một cửa sổ Ubuntu trong lúc làm việc: WSL tự tắt (kéo theo container) khi không còn chương trình Linux nào chạy.
Không chạy cùng lúc với bản portable bên dưới (cả hai dùng cổng 5432).

Không có Docker (Windows): dùng bản PostgreSQL portable đã giải nén ở `../.local/pgsql`:

```bash
cd ../.local
./pgsql/bin/initdb.exe -D pgdata -U do_an -A scram-sha-256 -W -E UTF8 --locale=C   # nhập mật khẩu: do_an
./pgsql/bin/pg_ctl.exe -D pgdata -l pg.log -o "-c listen_addresses=localhost" start
./pgsql/bin/createdb.exe -h localhost -U do_an do_an_2
./pgsql/bin/createdb.exe -h localhost -U do_an do_an_2_test
```

## Chạy

```bash
.venv/Scripts/alembic upgrade head                 # tạo 31 bảng
.venv/Scripts/python -m scripts.create_lecturer --email gv@hust.edu.vn --name "TS. A" --staff-code GV001 --department "Toán Tin"
.venv/Scripts/uvicorn app.main:app --reload        # Swagger: http://localhost:8000/docs
```

## Kiểm thử

```bash
.venv/Scripts/pytest            # dùng TEST_DATABASE_URL, tự chạy migration, xóa dữ liệu sau mỗi test
```

## Kiểm chứng chỉ mục (dùng CSDL riêng, script từ chối chạy nếu đã có dữ liệu)

```bash
.venv/Scripts/python -m scripts.seed_fake
.venv/Scripts/python -m scripts.explain_indexes
```

## Judge Engine (tuần 8)

Chạy trong Ubuntu (WSL2) hoặc máy ảo Judge; cần Docker **rootless** (`dockerd-rootless-setuptool.sh install`,
gói `uidmap`, ủy quyền cgroup `Delegate=cpu cpuset io memory pids` cho `user@.service`).

```bash
python3 -m venv ~/.venvs/do_an_2 && ~/.venvs/do_an_2/bin/pip install -r requirements.txt
python -m scripts.dev_secrets      # sinh mật khẩu Redis/S3/judge_worker vào .env, docker/redis-users.acl, docker/s3.json
docker compose up -d               # Docker thường: PostgreSQL, Redis (ACL), S3 (có xác thực)
alembic upgrade head               # 0002: cột judge_message, vai trò judge_worker quyền tối thiểu
python -m scripts.dev_secrets      # lần 2: đặt mật khẩu cho judge_worker
sh ../judge/build.sh               # ảnh judge-c, judge-python và hồ sơ seccomp trên Docker rootless
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
python -m app.judge.worker         # Worker; thêm JUDGE_CPUSET=2 để ghim một lõi
python -m scripts.bench_judge      # đo khởi động container, dao động thời gian CPU, sàn bộ nhớ
```

Kiểm thử nên chạy trong Ubuntu (`pytest`): `tests/test_judge.py` cần Docker rootless và hai ảnh, thiếu thì tự bỏ qua.

## Thời gian thực và giao diện (tuần 9–10)

- `POST /ws-ticket` (kèm JWT) trả vé dùng một lần, sống 30 giây; `GET /ws?ticket=...` mở WebSocket nhận tiến trình chấm
  của chính sinh viên (Worker phát `COMPILING`, `RUNNING` kèm `done/total` sau từng test, rồi `JUDGED` lên kênh `judge.done`).
  Uvicorn cần gói `websockets` (đã có trong `requirements.txt`).
- `GET /classrooms/{id}/gradebook`: sổ điểm sinh viên × bài tập và phân bố phán quyết cho màn hình thống kê.
- Giao diện web ở `../frontend` (xem `../frontend/README.md`).
- `scripts.create_lecturer` đọc mật khẩu từ stdin khi chạy tự động: `echo matkhau-123 | python -m scripts.create_lecturer ...`
