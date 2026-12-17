#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ]; then
    py=.venv/bin/python
else
    py=/config/memwatch-venv/bin/python
fi
if [ ! -x "$py" ]; then
    echo '먼저 README의 Python 설치 단계를 진행하세요.'
    exit 1
fi
if ! "$py" -c 'import socket
with socket.socket() as s:
    s.settimeout(1)
    if s.connect_ex(("127.0.0.1", 5000)) == 0:
        raise SystemExit(1)'; then
    echo '5000번 포트를 사용 중입니다. 실행 중인 대시보드가 있는지 확인하세요.'
    exit 1
fi
"$py" -m tests.build_demo
echo 'MemWatch v4 · http://127.0.0.1:5000 · 종료 Ctrl+C'
exec "$py" app.py --demo --data /config/memwatch-data-v4
