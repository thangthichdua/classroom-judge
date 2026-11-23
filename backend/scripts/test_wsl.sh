#!/usr/bin/env bash
# Chạy kiểm thử backend trong WSL: bật CSDL, chờ Postgres sẵn sàng rồi chạy pytest (tham số truyền thẳng cho pytest).
set -e
cd "$(dirname "$0")/.."
docker compose up -d >/dev/null 2>&1
for _ in $(seq 1 60); do
  docker compose exec -T postgres pg_isready -q && break
  sleep 1
done
source ~/.venvs/do_an_2/bin/activate
python -m pytest -q -p no:cacheprovider "$@"
