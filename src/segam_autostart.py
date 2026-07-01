#!/usr/bin/env bash
set -u

APP="$HOME/.local/bin/m32uc-osd-profiles"
TRAY="$HOME/.local/bin/m32uc-color-mode-tray"
LOGDIR="$HOME/.cache/blackrog-monitor-profiles"
LOG="$LOGDIR/autostart.log"
mkdir -p "$LOGDIR"

{
  printf '\n===== %s Segam OSD Profiler autostart =====\n' "$(date --iso-8601=seconds)"
  printf 'Applying saved default monitor profiles before tray startup...\n'

  if [[ -x "$APP" ]]; then
    printf '\n--- Saved defaults ---\n'
    "$APP" --defaults || true

    printf '\n--- Applying saved defaults to all monitors ---\n'
    "$APP" --apply-defaults
    rc=$?
    printf 'Apply defaults exit code: %s\n' "$rc"

    printf '\n--- Final snapshots ---\n'
    "$APP" --monitor gigabyte --current || true
    "$APP" --monitor samsung --current || true
  else
    printf 'ERROR: profile app is not executable: %s\n' "$APP"
  fi

  printf '\nStarting tray utility: %s\n' "$TRAY"
} >>"$LOG" 2>&1

exec "$TRAY"



