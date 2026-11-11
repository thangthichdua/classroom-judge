# Ảnh chấm Python (thiết kế tuần 6, Mục 4.1). Build: judge/build.sh
FROM python:3.12-slim
RUN useradd -u 10000 -M -s /usr/sbin/nologin sv
COPY runner/runner.py /opt/runner/runner.py
