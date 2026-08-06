#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT/dist"
OUTPUT="$DIST_DIR/segam-osd-profiler.tar.gz"
TEMP_OUTPUT="$DIST_DIR/.segam-osd-profiler.tar.gz.$$"
STAGE_DIR=""

mkdir -p "$DIST_DIR"
STAGE_DIR="$(mktemp -d "$DIST_DIR/.build.XXXXXX")"
cleanup() {
  rm -f "$TEMP_OUTPUT"
  rm -rf "$STAGE_DIR"
}
trap cleanup EXIT

# Export exactly the files recorded in the Git index. This excludes every
# ignored or untracked workspace artifact while retaining staged release work.
git -C "$ROOT" checkout-index --all --prefix="$STAGE_DIR/segam-osd-profiler/"
rm -rf "$STAGE_DIR/segam-osd-profiler/dist"

LC_ALL=C tar \
  -C "$STAGE_DIR" \
  --sort=name \
  --mtime='@0' \
  --owner=0 \
  --group=0 \
  --numeric-owner \
  --mode='u+rwX,go+rX,go-w' \
  -cf - \
  segam-osd-profiler \
  | gzip -n > "$TEMP_OUTPUT"

mv -f "$TEMP_OUTPUT" "$OUTPUT"
rm -rf "$STAGE_DIR"
STAGE_DIR=""
trap - EXIT
printf 'Built %s from the Git index\n' "$OUTPUT"
