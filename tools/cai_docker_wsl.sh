#!/usr/bin/env bash
# Cài Docker Engine (không phải Docker Desktop) trong Ubuntu chạy trên WSL2.
# Theo hướng dẫn chính thức: https://docs.docker.com/engine/install/ubuntu/
# Chạy trong Ubuntu (WSL):  bash /mnt/d/code/do_an_2/tools/cai_docker_wsl.sh
# Lý do không dùng Docker Desktop: thiết kế Sandbox tuần 6 cần Docker Engine trên Linux
# (về sau chuyển sang chế độ rootless), Docker Desktop không hỗ trợ chế độ đó.
set -euo pipefail

if ! grep -qi microsoft /proc/version; then
    echo "Script này dành cho Ubuntu trong WSL2." >&2
    exit 1
fi
if ! ps -p 1 -o comm= | grep -q systemd; then
    echo "WSL chưa bật systemd. Thêm vào /etc/wsl.conf:" >&2
    printf '[boot]\nsystemd=true\n' >&2
    echo "rồi chạy 'wsl --shutdown' trong PowerShell, mở lại Ubuntu và chạy lại script." >&2
    exit 1
fi

sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker

# Cho user hiện tại dùng docker không cần sudo (có hiệu lực sau khi mở lại terminal)
sudo usermod -aG docker "$USER"

sudo docker run --rm hello-world
echo
echo "Xong. Đóng Ubuntu, mở lại rồi kiểm tra: docker version && docker compose version"
echo "cgroup đang dùng: $(stat -fc %T /sys/fs/cgroup) (cgroup2fs = cgroup v2, cần cho tuần 8)"
