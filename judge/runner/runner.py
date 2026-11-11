"""Runner trong container chạy (thiết kế tuần 6, Mục 5.2). Chạy bằng uid 0 *trong container* rootless.

Đối số: JSON {"lang": "C|CPP|PYTHON", "tl": ms, "ml": KB, "tests": n}.
Với mỗi test i (1..n): stdin = /in/i.in, stdout = /out/i.out, chương trình chạy bằng uid/gid 10000.
In ra stdout của runner mỗi test một dòng JSON; bài Python lỗi cú pháp thì in một dòng {"ce": "..."}.
Runner không quyết định phán quyết: Worker phân loại và so khớp đáp án bên ngoài container.
"""

import json
import os
import resource
import signal
import subprocess
import sys
import threading
import time

SV = 10000
OUTPUT_LIMIT = 64 << 20
NOFILE = 64

cfg = json.loads(sys.argv[1])
TL, ML = cfg["tl"], cfg["ml"]
CMD = ["/box/main"] if cfg["lang"] in ("C", "CPP") else [sys.executable, "-I", "-B", "/box/main.py"]


def limits():  # chạy trong tiến trình con, ngay trước exec
    cpu = -(-TL // 1000) + 1  # ceil(TL/1000) + 1 giây: chốt chặn, phán quyết vẫn so theo TL
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    stack = min(ML, 256 << 10) << 10
    resource.setrlimit(resource.RLIMIT_STACK, (stack, stack))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT, OUTPUT_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (NOFILE, NOFILE))


def spawn(cmd, stdin, stdout, stderr, wall_s):
    """Chạy cmd bằng uid sinh viên; trả (status, rusage, wall_ms, wall_exceeded)."""
    p = subprocess.Popen(
        cmd, stdin=stdin, stdout=stdout, stderr=stderr, cwd="/tmp", env={"PATH": "/usr/bin:/bin"},
        user=SV, group=SV, extra_groups=[], start_new_session=True, preexec_fn=limits, close_fds=True,
    )
    killed = threading.Event()

    def on_timeout():
        killed.set()
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    timer = threading.Timer(wall_s, on_timeout)
    start = time.monotonic()
    timer.start()
    _, status, ru = os.wait4(p.pid, 0)
    wall_ms = int((time.monotonic() - start) * 1000)
    timer.cancel()
    p.returncode = 0  # đã thu hồi bằng wait4; tránh Popen tự wait lại
    sweep()
    return status, ru, wall_ms, killed.is_set()


def sweep():
    """Diệt mọi tiến trình còn sót của uid sinh viên (kể cả đã setsid để trốn nhóm)."""
    pid = os.fork()
    if pid == 0:
        try:
            os.setgroups([])
            os.setgid(SV)
            os.setuid(SV)
            os.kill(-1, signal.SIGKILL)  # Linux: mọi tiến trình được phép, trừ PID 1 và chính nó
        except OSError:
            pass
        os._exit(0)
    # Runner là PID 1: tiến trình mồ côi bị diệt thành zombie của runner và vẫn chiếm chỗ trong --pids-limit
    while True:
        try:
            os.waitpid(-1, 0)
        except ChildProcessError:
            break


def python_syntax_check():
    with open("/tmp/ce.txt", "w+b") as err:
        status, *_ = spawn(
            [sys.executable, "-I", "-B", "-c", "import sys; compile(open('/box/main.py','rb').read(), 'main.py', 'exec')"],
            subprocess.DEVNULL, subprocess.DEVNULL, err, 10,
        )
        if os.waitstatus_to_exitcode(status) != 0:
            err.seek(0)
            text = err.read().decode(errors="replace")
            print(json.dumps({"ce": text[text.find("  File \"main.py\""):][-4096:]}), flush=True)
            sys.exit(0)


def main():
    if cfg["lang"] == "PYTHON":
        python_syntax_check()
    wall_s = 2 * TL / 1000 + 1
    for i in range(1, cfg["tests"] + 1):
        with open(f"/in/{i}.in", "rb") as fin:
            fd = os.open(f"/out/{i}.out", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fout:
                status, ru, wall_ms, wall_exceeded = spawn(CMD, fin, fout, subprocess.DEVNULL, wall_s)
        print(json.dumps({
            "test": i,
            "cpu_ms": int((ru.ru_utime + ru.ru_stime) * 1000),
            "wall_ms": wall_ms,
            "mem_kb": ru.ru_maxrss,
            "exit_code": os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
            "signal": os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
            "wall_exceeded": wall_exceeded,
        }), flush=True)


main()
