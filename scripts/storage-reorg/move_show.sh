#!/bin/bash
# Copy one storage folder with nohup rsync, then file-walk verify.
# Does not rewrite Streama and does not delete the source.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
MEDIA="${ELANFLIX_MEDIA:-/home/ubuntu/elanflix/media}"
SOURCE="${ELANFLIX_SOURCE:-03_STORAGE}"
FOLDER="${1:-}"
DEST="${2:-}"
if [ -z "$FOLDER" ] || [ -z "$DEST" ]; then
  echo "usage: move_show.sh <folder> <01_STORAGE|02_STORAGE>" >&2
  exit 2
fi
SRC="$MEDIA/$SOURCE/$FOLDER"
DST="$MEDIA/$DEST/$FOLDER"
if [ ! -d "$SRC" ]; then
  echo "SKIP missing source $SRC" >&2
  exit 1
fi
if [ -e "$DST" ]; then
  echo "SKIP dest exists $DST" >&2
  exit 3
fi
LOGDIR="${ELANFLIX_REORG_LOG:-$HOME/elanflix-storage-reorg}"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/rsync-${FOLDER}.log"
nohup rsync -aH "$SRC/" "$DST/" >"$LOG" 2>&1 &
PID=$!
echo "$PID" >"$LOGDIR/rsync-${FOLDER}.pid"
echo "rsync pid $PID log $LOG"
while kill -0 "$PID" 2>/dev/null; do
  sleep 15
done
wait "$PID"
RC=$?
if [ "$RC" -ne 0 ]; then
  echo "rsync failed rc=$RC" >&2
  tail -20 "$LOG" >&2 || true
  exit "$RC"
fi
python3 "$HERE/verify_paths.py" --source-storage "$SOURCE" --dest-storage "$DEST" --folder "$FOLDER" --json
exit $?
