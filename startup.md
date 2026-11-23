# Khởi động project mỗi lần làm việc

## Cách nhanh: một nút bấm

- **Bật:** bấm đúp **"startup"** trên Desktop (hoặc `start.bat` ở thư mục gốc project). Nút này bật CSDL, Redis, S3, cập nhật CSDL, mở 3 cửa sổ (API, Judge Worker, giao diện web), chờ mọi thứ sẵn sàng rồi tự mở trình duyệt ở http://localhost:5173. Mất khoảng 20–40 giây.
- **Tắt:** bấm đúp **"terminate"** trên Desktop (hoặc `stop.bat`). Nút này tắt API, Worker, giao diện và CSDL, đóng luôn các cửa sổ terminal của project (kể cả cửa sổ đang hiện lỗi); dữ liệu vẫn được giữ.
- Đừng đóng 3 cửa sổ API, Judge Worker, giao diện web khi đang làm việc. Nếu một dịch vụ lỗi, cửa sổ của nó dừng lại và hiện lỗi thay vì tự đóng.

Phần dưới là các bước làm bằng tay mà hai nút trên tự động hóa.

## Cách làm bằng tay

Cần mở **4 thứ** theo đúng thứ tự: 2 cửa sổ Ubuntu (máy chủ API, máy chấm bài), 1 cửa sổ PowerShell (giao diện web), rồi trình duyệt.

## 1. Cửa sổ Ubuntu A: CSDL, Redis, S3 và máy chủ API

Bấm phím Windows, gõ `Ubuntu`, Enter.

```bash
cd /mnt/d/code/do_an_2/backend && source ~/.venvs/do_an_2/bin/activate
```

```bash
docker compose up -d && alembic upgrade head
```

```bash
uvicorn app.main:app
```

Chờ dòng `Uvicorn running on http://127.0.0.1:8000`. **Để nguyên cửa sổ này.**

## 2. Cửa sổ Ubuntu B: Judge Worker (máy chấm bài)

Mở thêm một cửa sổ Ubuntu.

```bash
cd /mnt/d/code/do_an_2/backend && source ~/.venvs/do_an_2/bin/activate
```

```bash
export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock && python -m app.judge.worker
```

Chờ dòng có chữ `sẵn sàng`. **Để nguyên cửa sổ này.** Thiếu Worker thì bài lập trình nộp lên đứng mãi ở "Đang xếp hàng".

## 3. PowerShell của Windows: giao diện web

```powershell
cd D:\code\do_an_2\frontend; npm run dev
```

Chờ dòng `Local: http://localhost:5173/`. **Để nguyên cửa sổ này.**

## 4. Mở trình duyệt

| Trang | Địa chỉ |
|---|---|
| Giao diện | http://localhost:5173 |
| Tài liệu API (Swagger) | http://localhost:8000/docs |
| Trang kiểu mẫu giao diện | http://localhost:5173/styleguide |

Tài khoản và mật khẩu: xem `tai_khoan_mat_khau.md`. Ví dụ giảng viên `gv.giaodien@hust.edu.vn`, mật khẩu `matkhau-123`.

## Tắt khi xong việc

1. Bấm `Ctrl+C` ở cả ba cửa sổ (A, B và PowerShell).
2. Tắt CSDL, Redis, S3 (dữ liệu vẫn được giữ cho lần sau):

```bash
cd /mnt/d/code/do_an_2/backend && docker compose stop
```

## Lưu ý

- Luôn giữ ít nhất một cửa sổ Ubuntu mở: khi không còn chương trình Linux nào chạy, WSL tự tắt và kéo theo CSDL.
- `npm install` (trong thư mục `frontend`) chỉ cần chạy lần đầu, hoặc khi `package.json` thay đổi.
- `alembic upgrade head` chỉ làm việc khi có migration mới; chạy mỗi lần cũng không sao.

## Khi có sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Trang web trắng hoặc báo "Không kết nối được máy chủ" | Cửa sổ A (API) hoặc PowerShell (`npm run dev`) chưa chạy |
| Nộp bài lập trình xong đứng mãi ở "Đang xếp hàng" | Cửa sổ B (Worker) chưa chạy; bật lên là bài được chấm tiếp |
| `Cannot connect to the Docker daemon` | Chạy lại `docker compose up -d` trong thư mục `backend` |
| Sửa CSS mà giao diện không đổi | Dừng `npm run dev` (Ctrl+C) rồi chạy lại: bộ theo dõi tệp của Vite trên Windows đôi khi bỏ lỡ một lần sửa |
| Bị đăng xuất liên tục | Phiên hết hạn sau 7 ngày không dùng; đăng nhập lại |
