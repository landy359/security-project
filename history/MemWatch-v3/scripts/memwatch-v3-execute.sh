#!/bin/sh
set -eu

script_path=$(readlink -f "$0")
cd "$(dirname "$script_path")/.."
if [ -x .venv/bin/python ]; then
    python=.venv/bin/python
elif [ -x /config/memwatch-venv/bin/python ]; then
    python=/config/memwatch-venv/bin/python
else
    printf '%s\n' 'README의 가상환경 설정을 먼저 완료하세요.' >&2
    exit 1
fi

if [ -n "$(ss -H -ltn 'sport = :5000')" ]; then
    printf '%s\n' '5000 포트가 사용 중입니다. 기존 MemWatch 서버를 종료한 뒤 다시 실행하세요.' >&2
    exit 1
fi

"$python" -m tests.build_demo
data=$(mktemp -d /config/memwatch-v3-demo.XXXXXX)
exec "$python" app.py --demo --target demo --bind 0.0.0.0 --data "$data"
