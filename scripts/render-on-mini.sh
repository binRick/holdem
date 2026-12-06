#!/bin/bash
# Keep video encoding off Richard's working Mac.
set -euo pipefail
if [ "$#" -lt 2 ]; then
  echo "Usage: scripts/render-on-mini.sh MATCH.json OUTPUT.mp4 [MAX_FRAMES]" >&2
  exit 1
fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TAPE="$1"
OUTPUT="$2"
LIMIT="${3:-0}"
case "$LIMIT" in *[!0-9]*) echo 'MAX_FRAMES must be an integer' >&2; exit 1;; esac
REMOTE="$(ssh -o BatchMode=yes mini 'mktemp -d /tmp/holdem-render.XXXXXX')"
# mktemp returns a generated path with no shell metacharacters.
[[ "$REMOTE" =~ ^/tmp/holdem-render\.[a-zA-Z0-9]+$ ]] || exit 1
trap 'ssh mini "rm -rf -- $REMOTE"' EXIT
rsync -a --exclude '__pycache__' "$ROOT/holdem" "$ROOT/web" "$ROOT/scripts" "mini:$REMOTE/"
scp -q "$TAPE" "mini:$REMOTE/match.json"
ssh mini "cd $REMOTE && PATH=/opt/homebrew/bin:\$PATH /opt/homebrew/bin/node scripts/render.mjs match.json output.mp4 $LIMIT"
mkdir -p "$(dirname "$OUTPUT")"
scp -q "mini:$REMOTE/output.mp4" "$OUTPUT"
echo "Saved $OUTPUT"
