#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
AUTOSTART_DIR="$HOME/.config/autostart"
CONFIG_DIR="$HOME/.config/m32uc-osd-profiles"
CACHE_DIR="$HOME/.cache/blackrog-monitor-profiles"
ICC_DIR="$HOME/.local/share/icc"

mkdir -p "$BIN_DIR" "$APP_DIR" "$AUTOSTART_DIR" "$CONFIG_DIR" "$CACHE_DIR" "$ICC_DIR"

install -m 0755 "$ROOT/src/segam_osd_profiler.py" "$BIN_DIR/m32uc-osd-profiles"
install -m 0755 "$ROOT/src/segam_tray.py" "$BIN_DIR/m32uc-color-mode-tray"
install -m 0755 "$ROOT/src/segam_autostart.py" "$BIN_DIR/blackrog-monitor-autostart"

render_desktop() {
  local template="$1" target="$2"
  python3 - "$template" "$target" "$BIN_DIR" <<'PY'
from pathlib import Path
import sys

template, target, bin_dir = sys.argv[1:]
escaped = bin_dir
for old, new in (("\\", "\\\\\\\\"), ('"', '\\\\\\"'), ("$", "\\\\$"), ("`", "\\\\`"), ("%", "%%")):
    escaped = escaped.replace(old, new)
content = Path(template).read_text(encoding="utf-8").replace("@BIN_DIR@", escaped)
Path(target).write_text(content, encoding="utf-8")
PY
  chmod 0644 "$target"
}

render_desktop "$ROOT/packaging/desktop/segam-osd-profiler.desktop" "$APP_DIR/m32uc-osd-profiles.desktop"
render_desktop "$ROOT/packaging/desktop/segam-osd-profiler-tray.desktop" "$APP_DIR/m32uc-color-mode-tray.desktop"
render_desktop "$ROOT/packaging/desktop/segam-osd-profiler-autostart.desktop" "$AUTOSTART_DIR/m32uc-color-mode-tray.desktop"

if [[ ! -f "$CONFIG_DIR/default-profiles.json" ]]; then
  install -m 0644 "$ROOT/config/default-profiles.example.json" "$CONFIG_DIR/default-profiles.json"
fi
if [[ ! -f "$CONFIG_DIR/custom-profiles.json" ]]; then
  install -m 0644 "$ROOT/config/custom-profiles.example.json" "$CONFIG_DIR/custom-profiles.json"
fi

python3 -m py_compile "$BIN_DIR/m32uc-osd-profiles" "$BIN_DIR/m32uc-color-mode-tray"
bash -n "$BIN_DIR/blackrog-monitor-autostart"

if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$APP_DIR/m32uc-osd-profiles.desktop" || true
  desktop-file-validate "$APP_DIR/m32uc-color-mode-tray.desktop" || true
  desktop-file-validate "$AUTOSTART_DIR/m32uc-color-mode-tray.desktop" || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

printf 'Segam OSD Profiler installed.\n'
printf 'Start tray now with: %s\n' "$BIN_DIR/m32uc-color-mode-tray"
printf 'Open app with: %s\n' "$BIN_DIR/m32uc-osd-profiles"
