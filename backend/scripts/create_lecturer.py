"""Tạo tài khoản giảng viên (không có API đăng ký giảng viên).

    python -m scripts.create_lecturer --email gv@hust.edu.vn --name "TS. Lê Kim Thư" --staff-code GV001 --department "Toán Tin"
"""

import argparse
import getpass
import sys

from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.models import Lecturer, User
from app.security import hash_password


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--staff-code", required=True)
    p.add_argument("--department", required=True)
    args = p.parse_args()

    # Gõ tay thì ẩn mật khẩu; chạy tự động (echo ... | python -m ...) thì đọc dòng đầu của stdin
    password = getpass.getpass("Mật khẩu (tối thiểu 8 ký tự): ") if sys.stdin.isatty() else sys.stdin.readline().strip()
    if len(password) < 8:
        raise SystemExit("Mật khẩu quá ngắn")

    user = User(full_name=args.name, email=args.email.lower(), password_hash=hash_password(password), role="LECTURER")
    user.lecturer = Lecturer(staff_code=args.staff_code, department=args.department)
    with SessionLocal() as db:
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            raise SystemExit("Email hoặc mã cán bộ đã tồn tại") from None
        print(f"Đã tạo giảng viên id={user.id}")


if __name__ == "__main__":
    main()
