"""Kịch bản demo trực tiếp: gọi lần lượt các API của backend đang chạy và in kết quả.

Cần: PostgreSQL đang chạy, CSDL do_an_2 đã có dữ liệu giả lập (scripts.seed_fake),
và máy chủ đang chạy:  cd backend && .venv/Scripts/uvicorn app.main:app
Chạy:                  backend/.venv/Scripts/python tructiep/demo_api.py
Mỗi lần chạy tạo một lớp và một sinh viên mới (MSSV ngẫu nhiên) nên chạy lại bao nhiêu lần cũng được.
"""

import json
import random
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
c = httpx.Client(base_url=BASE, timeout=30)
step = 0


def show(title, r, keys=None):
    """In một bước: mã HTTP và (một phần) nội dung trả về."""
    global step
    step += 1
    body = r.json() if r.content else None
    if keys and isinstance(body, dict):
        body = {k: body[k] for k in keys if k in body}
    print(f"\n[{step}] {title}\n    -> HTTP {r.status_code}")
    if body is not None:
        print("    " + json.dumps(body, ensure_ascii=False, indent=2).replace("\n", "\n    "))
    return r


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---- 1. Hệ thống sống
show("GET /health", c.get("/health"))

# ---- 2. Giảng viên đăng nhập (tài khoản do seed_fake tạo)
r = show("GV đăng nhập gv0@hust.edu.vn", c.post("/auth/login", json={"email": "gv0@hust.edu.vn", "password": "matkhau-123"}))
if r.status_code != 200:
    sys.exit("Chưa có tài khoản gv0: chạy  python -m scripts.seed_fake  trên CSDL trống trước.")
GV = bearer(r.json()["access_token"])
gv_refresh = c.cookies.get("refresh_token")
c.cookies.clear()  # mỗi người một "trình duyệt" riêng

# ---- 3. Sai mật khẩu và email không tồn tại: thông báo giống hệt nhau
show("Đăng nhập sai mật khẩu", c.post("/auth/login", json={"email": "gv0@hust.edu.vn", "password": "sai-mat-khau"}))
show("Đăng nhập email không tồn tại", c.post("/auth/login", json={"email": "khongco@hust.edu.vn", "password": "sai-mat-khau"}))

# ---- 4. Giảng viên tạo lớp, nhận mã tham gia
room = show(
    "GV tạo lớp (UC_01)",
    c.post(
        "/classrooms",
        headers=GV,
        json={"course_code": "MI3090", "course_name": "Demo đồ án", "credits": 3, "name": "Lớp demo", "semester": "20261"},
    ),
    ["id", "name", "join_code"],
).json()

# ---- 5. Sinh viên tự đăng ký, đăng nhập, vào lớp bằng mã
mssv = f"2023{random.randint(1000, 9999)}"
email = f"demo{mssv}@sis.hust.edu.vn"
show("SV đăng ký", c.post("/auth/register", json={"full_name": "SV Demo", "email": email, "password": "matkhau-123", "mssv": mssv}), ["id", "email", "role"])
r = show("SV đăng nhập", c.post("/auth/login", json={"email": email, "password": "matkhau-123"}), ["token_type"])
SV = bearer(r.json()["access_token"])
sv_refresh = c.cookies.get("refresh_token")
c.cookies.clear()
show("SV thử tạo lớp -> bị cấm (phân quyền theo vai trò)", c.post("/classrooms", headers=SV, json={}))
show("SV vào lớp bằng mã (UC_04)", c.post("/classrooms/join", headers=SV, json={"join_code": room["join_code"].lower()}))
show("GV xem danh sách SV của lớp (UC_02)", c.get(f"/classrooms/{room['id']}/students", headers=GV))

# ---- 6. Giao bài đại số động: biểu thức sai bị chặn ngay
bad = {
    "title": "Bài lỗi",
    "type": "ALGEBRA",
    "max_score": "1",
    "due_at": "2026-12-20T23:59:00+07:00",
    "close_at": "2026-12-20T23:59:00+07:00",
    "algebra": {
        "latex_template": "x",
        "solution_expr": "__import__('os').system('dir')",
        "variables": [{"name": "a", "kind": "RANGE", "domain_spec": {"min": 1, "max": 5, "step": 1}}],
    },
}
r = c.post(f"/classrooms/{room['id']}/assignments", headers=GV, json=bad)
step += 1
print(f"\n[{step}] GV giao bài với đáp án là mã độc -> bị chặn\n    -> HTTP {r.status_code}\n    {r.json()['detail'][0]['msg']}")

good = {
    "title": "Tích phân xác định",
    "type": "ALGEBRA",
    "max_score": "1",
    "due_at": "2026-12-20T23:59:00+07:00",
    "close_at": "2026-12-20T23:59:00+07:00",
    "algebra": {
        "latex_template": r"\int_0^{a} x^{n}\,dx",
        "solution_expr": "a**(n+1)/(n+1)",
        "variables": [
            {"name": "a", "kind": "RANGE", "domain_spec": {"min": 1, "max": 5, "step": 1}},
            {"name": "n", "kind": "SET", "domain_spec": {"values": [1, 2, 3]}},
        ],
    },
}
a = show("GV giao bài đại số hợp lệ (UC_08)", c.post(f"/classrooms/{room['id']}/assignments", headers=GV, json=good), ["id", "title", "algebra"]).json()
show("SV xem bài -> solution_expr = null (đáp án bị giấu)", c.get(f"/assignments/{a['id']}", headers=SV), ["id", "title", "algebra", "business_status"])

# ---- 7. Người ngoài lớp nhận 404 (chống IDOR)
mssv2 = f"2023{random.randint(1000, 9999)}"
c.post("/auth/register", json={"full_name": "SV Ngoai", "email": f"ngoai{mssv2}@sis.hust.edu.vn", "password": "matkhau-123", "mssv": mssv2})
NGOAI = bearer(c.post("/auth/login", json={"email": f"ngoai{mssv2}@sis.hust.edu.vn", "password": "matkhau-123"}).json()["access_token"])
c.cookies.clear()
show("SV ngoài lớp xem lớp -> 404 (không phải 403)", c.get(f"/classrooms/{room['id']}", headers=NGOAI))

# ---- 8. Refresh token xoay vòng; dùng lại token cũ -> thu hồi mọi phiên
r = show("SV refresh lần 1 -> nhận token mới", c.post("/auth/refresh", headers={"Cookie": f"refresh_token={sv_refresh}"}), ["token_type"])
new_refresh = r.cookies.get("refresh_token")
c.cookies.clear()
show("Kẻ gian dùng lại refresh token CŨ -> 401", c.post("/auth/refresh", headers={"Cookie": f"refresh_token={sv_refresh}"}))
show("Token MỚI của SV cũng bị thu hồi -> 401", c.post("/auth/refresh", headers={"Cookie": f"refresh_token={new_refresh}"}))

print("\nXong. Mở http://127.0.0.1:8000/docs để xem Swagger.")
