# Ảnh chấm C/C++ (thiết kế tuần 6, Mục 4.1). Build: judge/build.sh
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc g++ libc6-dev python3 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -u 10000 -M -s /usr/sbin/nologin sv
COPY runner/runner.py /opt/runner/runner.py
