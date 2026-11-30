#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
desktop_dir=$(xdg-user-dir DESKTOP)
mkdir -p "$desktop_dir"
ln -sfn "$script_dir/memwatch-v3-execute.sh" /config/memwatch-v3-launcher.sh
install -m 755 "$script_dir/memwatch-v3.desktop" "$desktop_dir/MemWatch v3 실행.desktop"
