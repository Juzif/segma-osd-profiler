#!/usr/bin/env bash
set -euo pipefail

rm -f "$HOME/.local/bin/m32uc-osd-profiles" \
      "$HOME/.local/bin/m32uc-color-mode-tray" \
      "$HOME/.local/bin/blackrog-monitor-autostart" \
      "$HOME/.local/share/applications/m32uc-osd-profiles.desktop" \
      "$HOME/.local/share/applications/m32uc-color-mode-tray.desktop" \
      "$HOME/.config/autostart/m32uc-color-mode-tray.desktop"

if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

printf 'Segam OSD Profiler application files removed.\n'
printf 'User profiles/config were kept at ~/.config/m32uc-osd-profiles/\n'
printf 'Logs were kept at ~/.cache/blackrog-monitor-profiles/\n'
