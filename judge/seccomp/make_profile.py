"""Sinh hồ sơ seccomp judge.json từ hồ sơ mặc định của Docker (thiết kế tuần 6, Mục 4.6).

Nguồn: https://github.com/moby/profiles/blob/main/seccomp/default.json (Apache-2.0).
Chạy:  python3 make_profile.py default.json > judge.json
"""

import json
import sys

# Bỏ khỏi mọi luật cho phép: đọc/ghi bộ nhớ tiến trình khác, io_uring, tạo/nhập namespace
BLOCK = {
    "ptrace", "process_vm_readv", "process_vm_writev",
    "io_uring_setup", "io_uring_enter", "io_uring_register",
    "unshare", "setns",
}

profile = json.load(open(sys.argv[1]))
kept = []
for rule in profile["syscalls"]:
    if rule["action"] == "SCMP_ACT_ALLOW":
        rule["names"] = [n for n in rule["names"] if n not in BLOCK]
        if not rule["names"]:
            continue
    kept.append(rule)
profile["syscalls"] = kept
allowed = {n for r in kept if r["action"] == "SCMP_ACT_ALLOW" for n in r["names"]}
assert not allowed & BLOCK
json.dump(profile, sys.stdout, indent=1)
