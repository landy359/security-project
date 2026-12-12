#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
desktop="${HOME}/Desktop"
mkdir -p "$desktop"
launcher="$desktop/MemWatch v6 실행.desktop"
terminal=true
command="sh scripts/memwatch-v6-execute.sh"
if command -v xfce4-terminal >/dev/null && xfce4-terminal --help | grep -q -- '--minimize'; then
    terminal=false
    command="xfce4-terminal --minimize --title=MemWatch-v6 --execute sh scripts/memwatch-v6-execute.sh"
fi
cat > "$launcher" <<DESKTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=v6 MemWatch 실행
Comment=이미지 뷰어·지뢰찾기 시연과 자동 측정 대시보드
Path=$PWD
Exec=$command
Terminal=$terminal
Icon=$PWD/static/icon.svg
Categories=Utility;
DESKTOP
chmod +x "$launcher"
echo "$launcher"
