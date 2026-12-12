#!/bin/sh
set -eu
notify_user() {
    printf '%s\n' "$1"
    if command -v notify-send >/dev/null; then
        notify-send -t 6000 "MemWatch v6" "$1" || true
    fi
}
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ]; then
    py=.venv/bin/python
else
    py=/config/memwatch-venv/bin/python
fi
if [ ! -x "$py" ]; then
    notify_user '먼저 README의 Python 설치 단계를 진행하세요.'
    exit 1
fi
if ! "$py" -c 'import socket
with socket.socket() as s:
    s.settimeout(1)
    if s.connect_ex(("127.0.0.1", 5000)) == 0:
        raise SystemExit(1)'; then
    notify_user '5000번 포트를 사용 중입니다. 실행 중인 대시보드가 있는지 확인하세요.'
    exit 1
fi
if ! "$py" -c "import tkinter, flask" || ! "$py" -m tests.build_demo; then
    notify_user '실행 준비 실패 · README에서 Flask, Tk, C 컴파일러 설치를 확인하세요.'
    exit 1
fi
notify_user '호스트 브라우저에서 http://127.0.0.1:5000 을 여세요. 종료는 MemWatch-v6 터미널에서 Ctrl+C를 누르세요.'
exec "$py" app.py --demo --target viewer_demo --data /config/memwatch-data-v6
