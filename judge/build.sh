#!/bin/sh
# Build ảnh sandbox trên Docker rootless và sinh hồ sơ seccomp. Chạy trong Ubuntu (WSL2) / máy ảo Judge:
#   sh judge/build.sh
# In ra digest để ghim vào cấu hình Worker (JUDGE_IMAGE_C, JUDGE_IMAGE_PYTHON).
set -eu
cd "$(dirname "$0")"
export DOCKER_HOST="${DOCKER_HOST:-unix:///run/user/$(id -u)/docker.sock}"
docker build -q -t judge-c -f images/c.Dockerfile .
docker build -q -t judge-python -f images/python.Dockerfile .
if [ ! -f seccomp/judge.json ]; then
  curl -fsSL -o /tmp/moby-default.json https://raw.githubusercontent.com/moby/profiles/main/seccomp/default.json
  python3 seccomp/make_profile.py /tmp/moby-default.json > seccomp/judge.json
fi
docker image inspect --format '{{.RepoTags}} {{.Id}}' judge-c judge-python
