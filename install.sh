#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
DEST_DIR="${1:-}"

if [[ -z "$DEST_DIR" ]]; then
  echo "Usage: bash install.sh <absolute-or-relative-skill-directory>" >&2
  echo "Example: bash install.sh \"$HOME/.workbuddy/skills/talking-head-visual-director\"" >&2
  exit 2
fi

DEST_DIR="$(python3 - "$DEST_DIR" <<'PY'
import os,sys
print(os.path.abspath(os.path.expanduser(sys.argv[1])))
PY
)"

if [[ "$DEST_DIR" == "$SRC_DIR" || "$DEST_DIR" == "$SRC_DIR"/* ]]; then
  echo "Refusing to install inside the source package directory." >&2
  exit 2
fi
if [[ ! -f "$SRC_DIR/SKILL.md" || ! -f "$SRC_DIR/VERSION" ]]; then
  echo "Source package is missing SKILL.md or VERSION." >&2
  exit 2
fi

mkdir -p "$(dirname "$DEST_DIR")"
if [[ -e "$DEST_DIR" ]]; then
  BACKUP="${DEST_DIR}.backup.$(date +%Y%m%d-%H%M%S)"
  mv "$DEST_DIR" "$BACKUP"
  echo "Existing skill backed up to: $BACKUP"
fi

mkdir -p "$DEST_DIR"
cp -R "$SRC_DIR"/. "$DEST_DIR"/
find "$DEST_DIR" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$DEST_DIR" -type f -name '*.pyc' -delete

python3 "$DEST_DIR/scripts/selftest.py"
echo "Installed alpha skill at: $DEST_DIR"
echo "NOTE: This alpha is a director/camera module, not a complete speech-cleaning or final-composition pipeline."
