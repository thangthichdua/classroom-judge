"""Chạy một bài nộp trong Sandbox Docker rootless (thiết kế tuần 6) và phân loại phán quyết từng test.

Không biết gì về CSDL, Redis hay S3: nhận mã nguồn và các cặp (input, expected), trả kết quả.
Worker (app/judge/worker.py) và kịch bản đo (scripts/bench_judge.py) đều dùng module này.
"""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SECCOMP = os.environ.get("JUDGE_SECCOMP", str(REPO / "judge/seccomp/judge.json"))
# Ghim theo Id ảnh (sha256:...) khi triển khai thật để trình biên dịch không tự đổi giữa học kỳ
IMAGES = {
    "C": os.environ.get("JUDGE_IMAGE_C", "judge-c"),
    "CPP": os.environ.get("JUDGE_IMAGE_C", "judge-c"),
    "PYTHON": os.environ.get("JUDGE_IMAGE_PYTHON", "judge-python"),
}
COMPILE = {
    "C": ["gcc", "-O2", "-std=c17", "-o", "/box/main", "/src/main.c", "-lm"],
    "CPP": ["g++", "-O2", "-std=c++17", "-o", "/box/main", "/src/main.cpp"],
}
SOURCE_NAME = {"C": "main.c", "CPP": "main.cpp", "PYTHON": "main.py"}
WORK_DIR = os.environ.get("JUDGE_WORK_DIR", "/tmp/judge-jobs")
CPUSET = os.environ.get("JUDGE_CPUSET")  # lõi riêng của Worker này, ví dụ "2"
COMPILE_WALL_S = 10
MESSAGE_LIMIT = 4096


class SandboxError(Exception):
    """Lỗi không do sinh viên (Docker, runner chết, quá thời gian chặn trên): Worker không ghi phán quyết."""


@dataclass
class TestOutcome:
    verdict: str
    time_ms: int
    memory_kb: int
    note: str = ""


@dataclass
class Outcome:
    compile_error: str | None = None
    tests: list[TestOutcome] = field(default_factory=list)


def _docker(job_id: str) -> list[str]:
    args = [
        "docker", "run", "--rm", "--label", f"judge.job={job_id}",
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--security-opt", f"seccomp={SECCOMP}",
        "--pids-limit", "64", "--ulimit", "nofile=64:64", "--cpus", "1",
    ]
    return args + (["--cpuset-cpus", CPUSET] if CPUSET else [])


def kill_job(job_id: str) -> None:
    ids = subprocess.run(
        ["docker", "ps", "-aq", "--filter", f"label=judge.job={job_id}"], capture_output=True, text=True
    ).stdout.split()
    if ids:
        subprocess.run(["docker", "rm", "-f", *ids], capture_output=True)


def same_output(actual: bytes, expected: bytes) -> bool:
    """Bỏ qua khoảng trắng cuối dòng và dòng trống cuối tệp (quy tắc tuần 4)."""

    def norm(b: bytes) -> list[bytes]:
        lines = [line.rstrip() for line in b.split(b"\n")]
        while lines and not lines[-1]:
            lines.pop()
        return lines

    return norm(actual) == norm(expected)


def classify(r: dict, tl_ms: int, ml_kb: int) -> tuple[str, str]:
    """Thứ tự phân loại của tuần 6 (Bảng 6), dừng ở điều kiện đầu tiên đúng. Chưa xét so khớp (AC/WA)."""
    sig = r["signal"]
    if r["cpu_ms"] > tl_ms or sig == signal.SIGXCPU:
        return "TLE", "Vượt thời gian CPU"
    if r["wall_exceeded"]:
        return "TLE", "Quá thời gian thực, chương trình có thể đang chờ dữ liệu vào"
    if r["mem_kb"] > ml_kb or sig == signal.SIGKILL:  # trong container chỉ bộ diệt OOM gửi SIGKILL ngoài runner
        return "MLE", "Vượt giới hạn bộ nhớ"
    if sig == signal.SIGXFSZ:
        return "RTE", "Vượt giới hạn đầu ra 64 MB"
    if sig is not None:
        return "RTE", f"{signal.Signals(sig).name}"
    if r["exit_code"] != 0:
        return "RTE", f"Mã thoát {r['exit_code']}"
    return "", ""


def run(job_id: str, lang: str, source: str, tl_ms: int, ml_kb: int, tests: list[tuple[bytes, bytes]],
        on_run=None, on_test=None) -> Outcome:
    """on_run(): gọi khi biên dịch xong, trước khi chạy test (Worker chuyển trạng thái sang RUNNING).
    on_test(i): gọi ngay khi runner báo xong test thứ i (tuần 10: tiến trình "Đang chạy test i/n")."""
    os.makedirs(WORK_DIR, exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix=f"{job_id}-", dir=WORK_DIR))
    try:
        return _run(job, job_id, lang, source, tl_ms, ml_kb, tests, on_run, on_test)
    finally:
        kill_job(job_id)
        shutil.rmtree(job, ignore_errors=True)


def _stream(cmd: list[str], deadline_s: float, on_line) -> tuple[int, list[dict], bytes]:
    """Chạy cmd, đọc stdout từng dòng JSON ngay khi có (runner flush sau mỗi test).
    stderr ghi ra tệp tạm để không bao giờ nghẽn ống; quá deadline_s thì giết và ném SandboxError."""
    lines: list[dict] = []
    expired = threading.Event()
    with tempfile.TemporaryFile() as err, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err) as p:
        timer = threading.Timer(deadline_s, lambda: (expired.set(), p.kill()))
        timer.start()
        try:
            for raw in p.stdout:
                if raw.strip():
                    lines.append(json.loads(raw))
                    on_line(lines[-1], len(lines))
            p.wait()
        finally:
            timer.cancel()
        if expired.is_set():
            raise SandboxError("Container chạy vượt thời gian chặn trên của Worker")
        err.seek(0)
        return p.returncode, lines, err.read()


def _run(job, job_id, lang, source, tl_ms, ml_kb, tests, on_run, on_test=None) -> Outcome:
    src, box, inp, out, exp = (job / d for d in ("src", "box", "in", "out", "expected"))
    for d, mode in ((src, 0o755), (box, 0o777), (inp, 0o700), (out, 0o700), (exp, 0o700)):
        d.mkdir()
        d.chmod(mode)  # mkdir bị umask cắt quyền
    target = (src if lang in COMPILE else box) / SOURCE_NAME[lang]
    target.write_text(source, encoding="utf-8")
    target.chmod(0o644)
    for i, (data_in, data_out) in enumerate(tests, 1):
        (inp / f"{i}.in").write_bytes(data_in)
        (exp / f"{i}.out").write_bytes(data_out)  # không bao giờ gắn vào container

    if lang in COMPILE:
        cmd = _docker(job_id) + [
            "--user", "10000:10000", "--memory", "512m", "--memory-swap", "512m",
            "--tmpfs", "/tmp:size=64m,nosuid", "-v", f"{src}:/src:ro", "-v", f"{box}:/box",
            IMAGES[lang], "timeout", "-s", "KILL", str(COMPILE_WALL_S), *COMPILE[lang],
        ]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=COMPILE_WALL_S + 30)
        except subprocess.TimeoutExpired:
            raise SandboxError("Container biên dịch không kết thúc") from None
        if p.returncode == 137:
            return Outcome(compile_error="Biên dịch quá 10 giây hoặc vượt 512 MB bộ nhớ")
        if p.returncode != 0:
            if p.returncode >= 125 and not p.stderr:  # 125-127: lỗi của chính docker run
                raise SandboxError(f"docker run biên dịch trả {p.returncode}")
            return Outcome(compile_error=p.stderr[:MESSAGE_LIMIT].decode(errors="replace") or "Lỗi biên dịch")

    if on_run:
        on_run()
    ml_mb = -(-ml_kb // 1024) + 64
    config = json.dumps({"lang": lang, "tl": tl_ms, "ml": ml_kb, "tests": len(tests)})
    cmd = _docker(job_id) + [
        "--cap-add", "SETUID", "--cap-add", "SETGID", "--cap-add", "KILL",
        "--memory", f"{ml_mb}m", "--memory-swap", f"{ml_mb}m", "--tmpfs", "/tmp:size=16m,noexec,nosuid",
        "-v", f"{box}:/box:ro", "-v", f"{inp}:/in:ro", "-v", f"{out}:/out",
        IMAGES[lang], "python3", "-I", "/opt/runner/runner.py", config,
    ]
    deadline = sum(2 * tl_ms / 1000 + 1 for _ in tests) + 10 + (10 if lang == "PYTHON" else 0)

    def line_done(line: dict, i: int) -> None:
        if on_test and "ce" not in line and i <= len(tests):
            on_test(i)

    returncode, lines, stderr = _stream(cmd, deadline, line_done)
    if lines and "ce" in lines[0]:
        return Outcome(compile_error=lines[0]["ce"][:MESSAGE_LIMIT] or "Lỗi cú pháp")
    if returncode != 0 or len(lines) != len(tests):
        # Runner chết hoặc in thiếu: không cho điểm, để Worker giao lại (gian lận kiểu này không có lợi)
        raise SandboxError(f"Runner trả {returncode}, {len(lines)}/{len(tests)} kết quả: {stderr[-300:]!r}")

    result = Outcome()
    for i, r in enumerate(lines, 1):
        verdict, note = classify(r, tl_ms, ml_kb)
        if not verdict:
            verdict = "AC" if same_output((out / f"{i}.out").read_bytes(), (exp / f"{i}.out").read_bytes()) else "WA"
        result.tests.append(TestOutcome(verdict, r["cpu_ms"], r["mem_kb"], note))
    return result
