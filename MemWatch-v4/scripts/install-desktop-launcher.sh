#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
desktop="${HOME}/Desktop"
mkdir -p "$desktop"
launcher="$desktop/MemWatch v4 실행.desktop"
cat > "$launcher" <<DESKTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=MemWatch v4 실행
Comment=지뢰찾기 시연과 자동 측정 대시보드
Path=$PWD
Exec=sh scripts/memwatch-v4-execute.sh
Terminal=true
Icon=utilities-system-monitor
Categories=Utility;
DESKTOP
chmod +x "$launcher"
echo "$launcher"
