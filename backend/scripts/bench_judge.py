"""Đo Sandbox (kế hoạch tuần 6 -> tuần 8). Chạy trong Ubuntu/máy ảo Judge:
    DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock python -m scripts.bench_judge

1. Thời gian khởi động container rỗng: Docker rootless (đủ tham số bảo mật) so với Docker thường.
2. Dao động thời gian CPU: một bài C chạy ~0,3 s CPU, 30 lần, có và không ghim lõi (--cpuset-cpus).
3. Sàn bộ nhớ đo được của chương trình rỗng (ru_maxrss gồm RSS của runner lúc fork).
"""

import os
import statistics
import subprocess
import time

from app.judge import sandbox

ROOTLESS = os.environ["DOCKER_HOST"]


def stats(xs):
    return f"TB {statistics.mean(xs):7.1f}  ĐLC {statistics.stdev(xs):6.1f}  min {min(xs):7.1f}  max {max(xs):7.1f}"


def container_start(host: str, secure: bool, n=20) -> list[float]:
    args = sandbox._docker("bench") if secure else ["docker", "run", "--rm"]
    out = []
    for _ in range(n):
        t = time.monotonic()
        subprocess.run(args + ["judge-c", "true"], check=True, capture_output=True,
                       env={**os.environ, "DOCKER_HOST": host})
        out.append((time.monotonic() - t) * 1000)
    return out


BUSY = r"""#include <stdio.h>
int main(){ volatile unsigned long long s = 0; for (unsigned long long i = 0; i < 300000000ULL; i++) s += i ^ (s >> 3);
printf("%llu\n", s); return 0; }"""

if __name__ == "__main__":
    print("1. Khởi động container `true` (ms), 20 lần")
    print("   rootless, đủ tham số :", stats(container_start(ROOTLESS, True)))
    print("   rootless, mặc định   :", stats(container_start(ROOTLESS, False)))
    print("   Docker thường (root) :", stats(container_start("unix:///var/run/docker.sock", False)))

    expected = sandbox.run("bench", "C", BUSY, 5000, 65536, [(b"", b"")]).tests[0]  # làm nóng, lấy thời gian mẫu
    print(f"\n2. Bài C bận CPU, 30 lần (ms); lần làm nóng: {expected.time_ms} ms")
    for cpuset in (None, "2"):
        sandbox.CPUSET = cpuset
        cpu, total = [], []
        for _ in range(30):
            t = time.monotonic()
            cpu.append(sandbox.run("bench", "C", BUSY, 5000, 65536, [(b"", b"")]).tests[0].time_ms)
            total.append((time.monotonic() - t) * 1000)
        print(f"   ghim lõi {cpuset or 'không':5s} CPU :", stats(cpu), f" hệ số biến thiên {statistics.stdev(cpu) / statistics.mean(cpu):.1%}")
        print(f"   ghim lõi {cpuset or 'không':5s} tổng:", stats(total), " (biên dịch + chạy, 2 container)")
    sandbox.CPUSET = None

    print("\n3. Sàn bộ nhớ của chương trình rỗng (KB)")
    for lang, src in (("C", "int main(){return 0;}"), ("CPP", "int main(){return 0;}"), ("PYTHON", "pass")):
        print(f"   {lang:6s}", sandbox.run("bench", lang, src, 1000, 65536, [(b"", b"")]).tests[0].memory_kb)
