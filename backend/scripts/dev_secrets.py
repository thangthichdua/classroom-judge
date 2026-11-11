"""Sinh mật khẩu cho môi trường phát triển (chạy lại bao nhiêu lần cũng được, không ghi đè mật khẩu đã có).

1. Thêm vào .env các dòng REDIS_URL, S3_*, JUDGE_* còn thiếu.
2. Viết docker/redis-users.acl và docker/s3.json từ các mật khẩu đó (hai tệp bị loại khỏi git).
3. Nếu CSDL đã migrate (có vai trò judge_worker): bật đăng nhập và đặt mật khẩu cho judge_worker.

Thứ tự lần đầu:  python -m scripts.dev_secrets ; docker compose up -d ; alembic upgrade head ; python -m scripts.dev_secrets
"""

import json
import re
import secrets
from pathlib import Path

import psycopg

BACKEND = Path(__file__).resolve().parents[1]
ENV = BACKEND / ".env"

env_text = ENV.read_text(encoding="utf-8")
env = dict(re.findall(r"^([A-Z0-9_]+)=(.*?)\r?$", env_text, re.M))  # tên có chữ số: S3_...


def secret(name: str) -> str:
    return env.get(name) or secrets.token_urlsafe(24)


redis_api, redis_judge = secret("REDIS_API_PASSWORD"), secret("REDIS_JUDGE_PASSWORD")
s3_api, s3_judge = secret("S3_SECRET_KEY"), secret("JUDGE_S3_SECRET_KEY")
pg_judge = secret("JUDGE_DB_PASSWORD")
wanted = {
    "REDIS_API_PASSWORD": redis_api,
    "REDIS_JUDGE_PASSWORD": redis_judge,
    "JUDGE_DB_PASSWORD": pg_judge,
    "REDIS_URL": f"redis://api:{redis_api}@localhost:6379/0",
    "S3_ACCESS_KEY": "api",
    "S3_SECRET_KEY": s3_api,
    "JUDGE_DATABASE_URL": f"postgresql+psycopg://judge_worker:{pg_judge}@localhost:5432/do_an_2",
    "JUDGE_REDIS_URL": f"redis://judge:{redis_judge}@localhost:6379/0",
    "JUDGE_S3_ACCESS_KEY": "judge",
    "JUDGE_S3_SECRET_KEY": s3_judge,
}
missing = {k: v for k, v in wanted.items() if k not in env}
if missing:
    ENV.write_text(env_text.rstrip("\n") + "\n" + "".join(f"{k}={v}\n" for k, v in missing.items()), encoding="utf-8")
    print("Đã thêm vào .env:", ", ".join(missing))


def write_if_changed(path: Path, content: str) -> None:
    """Chỉ ghi khi nội dung đổi: ghi lại tệp đang gắn vào container làm SeaweedFS mất cấu hình khóa (đã gặp)."""
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")
        print(f"Đã viết {path.name}; nếu dịch vụ đang chạy: docker compose restart redis s3")


# Redis ACL (tuần 6): judge chỉ đọc/xác nhận việc trên judge.jobs và phát sự kiện judge.done
write_if_changed(
    BACKEND / "docker/redis-users.acl",
    "user default off\n"
    f"user api on >{redis_api} ~* &* +@all -@admin -@dangerous\n"
    f"user judge on >{redis_judge} ~judge.jobs resetchannels &judge.done "
    "+ping +hello +client|setinfo +xreadgroup +xack +xpending +xclaim +xadd +xgroup|create +publish\n",
)
# SeaweedFS S3: api đọc/ghi bucket test case, judge chỉ đọc
write_if_changed(
    BACKEND / "docker/s3.json",
    json.dumps(
        {
            "identities": [
                {
                    "name": "api",
                    "credentials": [{"accessKey": "api", "secretKey": s3_api}],
                    "actions": ["Admin:judge-tests", "Read:judge-tests", "Write:judge-tests", "List:judge-tests"],
                },
                {
                    "name": "judge",
                    "credentials": [{"accessKey": "judge", "secretKey": s3_judge}],
                    "actions": ["Read:judge-tests"],
                },
            ]
        },
        indent=2,
    ),
)

url = env.get("DATABASE_URL", "postgresql://do_an:do_an@localhost:5432/do_an_2").replace("+psycopg", "")
for db_url in (url, env.get("TEST_DATABASE_URL", "").replace("+psycopg", "")):
    if not db_url:
        continue
    try:
        with psycopg.connect(db_url, connect_timeout=3) as conn:
            if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'judge_worker'").fetchone():
                conn.execute(f"ALTER ROLE judge_worker LOGIN PASSWORD '{pg_judge}'")
                print("Đã đặt mật khẩu cho vai trò judge_worker")
                break
    except psycopg.OperationalError:
        pass
else:
    print("Chưa có vai trò judge_worker: chạy alembic upgrade head rồi chạy lại script này")
