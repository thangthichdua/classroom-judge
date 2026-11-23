"""Judge Worker: lấy việc từ judge.jobs, chấm trong Sandbox, ghi kết quả (tuần 5 Mục 4, tuần 6 Mục 6).

Chạy trên máy ảo Judge (ở môi trường phát triển: Ubuntu trong WSL2) với Docker rootless và các tài khoản
quyền tối thiểu JUDGE_* trong .env:
    DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock JUDGE_CPUSET=2 python -m app.judge.worker
"""

import json
import logging
import os
import socket
import time
from decimal import ROUND_HALF_UP, Decimal

import redis
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app import storage
from app.config import settings
from app.grading import refresh_official
from app.jobs import DONE_CHANNEL, GROUP, STREAM
from app.judge import sandbox
from app.models import Assignment, CodingAssignment, File, Submission, TestCase, TestResult

log = logging.getLogger("judge")
CLAIM_IDLE_MS = 120_000  # việc treo quá 120 s thì giao lại (tuần 5)
MAX_DELIVERIES = 3  # giao quá 3 lần thì SYSTEM_ERROR
REQUEUE_EVERY_S = 60


def judge(make_session: sessionmaker, s3, submission_id: int, notify=lambda event: None) -> dict | None:
    """Chấm một bài nộp, trả sự kiện cho kênh judge.done; None nếu không còn gì để chấm.

    notify(event): sự kiện tiến trình (COMPILING, RUNNING kèm done/total) để API đẩy qua WebSocket (tuần 10).
    Lỗi hệ thống (Docker, kho S3, runner chết) được ném ra ngoài, không ghi phán quyết: việc sẽ được giao lại.
    """
    with make_session() as db:
        s = db.get(Submission, submission_id)
        if s is None or s.judge_status in ("JUDGED", "SYSTEM_ERROR"):
            return None
        a = db.get(Assignment, s.assignment_id)
        coding = db.get(CodingAssignment, a.id)
        cases = db.scalars(select(TestCase).where(TestCase.assignment_id == a.id).order_by(TestCase.ordinal)).all()
        ids = [i for tc in cases for i in (tc.input_file_id, tc.output_file_id)]
        keys = dict(db.execute(select(File.id, File.storage_key).where(File.id.in_(ids))).all())
        s.judge_status = "COMPILING"
        db.commit()
        who = {"submission_id": s.id, "student_id": s.student_id}
        notify({**who, "judge_status": "COMPILING"})

        tests = [(storage.get(keys[tc.input_file_id], s3), storage.get(keys[tc.output_file_id], s3)) for tc in cases]

        def running():
            s.judge_status = "RUNNING"
            db.commit()
            notify({**who, "judge_status": "RUNNING", "done": 0, "total": len(cases)})

        outcome = sandbox.run(
            f"sub{s.id}", s.language, s.source_code, coding.time_limit_ms, coding.memory_limit_kb, tests,
            on_run=running,
            on_test=lambda i: notify({**who, "judge_status": "RUNNING", "done": i, "total": len(cases)}),
        )

        db.refresh(s, with_for_update=True)
        if s.judge_status == "JUDGED":  # Worker khác đã chấm xong trước (việc bị giao lại)
            return None
        if outcome.compile_error is not None:
            s.verdict, s.auto_score, s.judge_message = "CE", Decimal(0), outcome.compile_error
        else:
            db.add_all(
                TestResult(submission_id=s.id, test_case_id=tc.id, verdict=t.verdict, time_ms=t.time_ms,
                           memory_kb=t.memory_kb)
                for tc, t in zip(cases, outcome.tests)
            )
            total = sum(tc.weight for tc in cases)
            passed = sum(tc.weight for tc, t in zip(cases, outcome.tests) if t.verdict == "AC")
            s.auto_score = (a.max_score * passed / total).quantize(Decimal("0.01"), ROUND_HALF_UP)
            failed = [(tc.ordinal, t) for tc, t in zip(cases, outcome.tests) if t.verdict != "AC"]
            s.verdict = failed[0][1].verdict if failed else "AC"  # phán quyết tổng = test sai đầu tiên
            s.judge_message = f"Test {failed[0][0]}: {failed[0][1].note}" if failed and failed[0][1].note else None
        s.judge_status = "JUDGED"
        db.flush()
        refresh_official(db, a, s.student_id)
        db.commit()
        return {**who, "judge_status": "JUDGED", "verdict": s.verdict, "auto_score": str(s.auto_score)}


def mark_system_error(make_session: sessionmaker, submission_id: int) -> None:
    with make_session() as db:
        s = db.get(Submission, submission_id)
        if s is not None and s.judge_status != "JUDGED":
            s.judge_status = "SYSTEM_ERROR"
            s.judge_message = "Lỗi hệ thống khi chấm; bài sẽ được chấm lại"
            db.commit()


def requeue_stale(db: Session, r: redis.Redis) -> None:
    """Bài PENDING quá 2 phút: API đã ghi CSDL nhưng chưa đẩy được vào hàng đợi (dùng chỉ mục một phần #8)."""
    stale = db.scalars(
        select(Submission).where(
            Submission.judge_status == "PENDING", Submission.submitted_at < func.now() - text("interval '2 minutes'")
        )
    ).all()
    for s in stale:
        r.xadd(STREAM, {"submission_id": s.id})
        s.judge_status = "QUEUED"
    db.commit()


class Worker:
    def __init__(self):
        engine = create_engine(settings.judge_database_url, pool_pre_ping=True)
        self.make_session = sessionmaker(engine, expire_on_commit=False)
        # socket_timeout phải dài hơn block=5 s của XREADGROUP, nếu không redis-py ném TimeoutError khi hàng đợi rỗng
        self.r = redis.Redis.from_url(settings.judge_redis_url, socket_timeout=30)
        self.s3 = storage.client(settings.judge_s3_access_key, settings.judge_s3_secret_key)
        self.name = f"{socket.gethostname()}-{os.getpid()}"

    def process(self, msg_id, fields) -> None:
        sid = int(fields[b"submission_id"])
        started = time.monotonic()
        try:
            event = judge(self.make_session, self.s3, sid, notify=self.publish)
        except Exception:
            log.exception("Bài %s: lỗi hệ thống, không xác nhận để giao lại", sid)
            return
        self.r.xack(STREAM, GROUP, msg_id)
        if event:
            self.publish(event)
            log.info("Bài %s: %s %s điểm (%.2f s)", sid, event["verdict"], event["auto_score"],
                     time.monotonic() - started)

    def publish(self, event: dict) -> None:
        """Tiến trình chỉ để giảm độ trễ hiển thị: Redis lỗi lúc này không được làm hỏng việc chấm."""
        try:
            self.r.publish(DONE_CHANNEL, json.dumps(event))
        except redis.RedisError:
            log.warning("Không phát được sự kiện %s", event)

    def reclaim(self) -> None:
        for p in self.r.xpending_range(STREAM, GROUP, "-", "+", 10, idle=CLAIM_IDLE_MS):
            if p["times_delivered"] >= MAX_DELIVERIES:
                sid = int(self.r.xrange(STREAM, p["message_id"], p["message_id"])[0][1][b"submission_id"])
                mark_system_error(self.make_session, sid)
                self.r.xack(STREAM, GROUP, p["message_id"])
                log.error("Bài %s: giao %s lần vẫn lỗi -> SYSTEM_ERROR", sid, p["times_delivered"])
                continue
            for msg_id, fields in self.r.xclaim(STREAM, GROUP, self.name, CLAIM_IDLE_MS, [p["message_id"]]):
                self.process(msg_id, fields)

    def run_forever(self) -> None:
        try:
            self.r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise
        log.info("Worker %s sẵn sàng (lõi CPU: %s)", self.name, sandbox.CPUSET or "không ghim")
        last_requeue = 0.0
        while True:
            if time.monotonic() - last_requeue > REQUEUE_EVERY_S:
                with self.make_session() as db:
                    requeue_stale(db, self.r)
                self.reclaim()
                last_requeue = time.monotonic()
            for _, messages in self.r.xreadgroup(GROUP, self.name, {STREAM: ">"}, count=1, block=5000) or []:
                for msg_id, fields in messages:
                    self.process(msg_id, fields)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Worker().run_forever()
