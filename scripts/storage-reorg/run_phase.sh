#!/bin/bash
# Run one phase: copy assigned folders, one Streama rewrite, delete DELETE_OK sources.
# Usage: run_phase.sh --phase pilot|batch|bulk --pack-json FILE [--batch-size N] [--offset N]
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
MEDIA="${ELANFLIX_MEDIA:-/home/ubuntu/elanflix/media}"
SOURCE="${ELANFLIX_SOURCE:-03_STORAGE}"
PHASE=""
PACK=""
BATCH=3
OFFSET=0
while [ $# -gt 0 ]; do
  case "$1" in
    --phase) PHASE="$2"; shift 2 ;;
    --pack-json) PACK="$2"; shift 2 ;;
    --batch-size) BATCH="$2"; shift 2 ;;
    --offset) OFFSET="$2"; shift 2 ;;
    *) echo "unknown arg $1" >&2; exit 2 ;;
  esac
done
if [ -z "$PHASE" ] || [ -z "$PACK" ]; then
  echo "usage: run_phase.sh --phase pilot|batch|bulk --pack-json FILE" >&2
  exit 2
fi

LOGDIR="${ELANFLIX_REORG_LOG:-$HOME/elanflix-storage-reorg}"
mkdir -p "$LOGDIR"
SLICE="$LOGDIR/phase-slice.json"
python3 - "$PACK" "$PHASE" "$BATCH" "$OFFSET" "$SLICE" << 'PY'
import json, sys
pack_path, phase, batch, offset, out_path = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
pack = json.load(open(pack_path))
assigned = pack.get("assigned") or []
pilot = pack.get("pilot")
if phase == "pilot":
    if not pilot:
        raise SystemExit("pack json has no pilot")
    rows = [a for a in assigned if a["folder"] == pilot]
    if not rows:
        raise SystemExit("pilot %s not in assigned" % pilot)
elif phase == "batch":
    rest = [a for a in assigned if a["folder"] != pilot]
    rows = rest[offset:offset + batch]
elif phase == "bulk":
    rest = [a for a in assigned if a["folder"] != pilot]
    rows = rest[offset:]
else:
    raise SystemExit("phase must be pilot, batch, or bulk")
json.dump({"assigned": rows, "source": pack.get("source", "03_STORAGE")}, open(out_path, "w"), indent=2)
print("%d folders" % len(rows), file=sys.stderr)
for a in rows:
    print("%s -> %s" % (a["folder"], a["dest"]), file=sys.stderr)
PY

COPIED="$LOGDIR/phase-copied.jsonl"
: >"$COPIED"
python3 - "$SLICE" << 'PY' | while IFS= read -r line; do
import json, sys
data = json.load(open(sys.argv[1]))
for a in data["assigned"]:
    print("%s\t%s" % (a["folder"], a["dest"]))
PY
  folder="${line%%	*}"
  dest="${line#*	}"
  set +e
  bash "$HERE/move_show.sh" "$folder" "$dest"
  rc=$?
  set -e
  if [ "$rc" -eq 0 ]; then
    echo "{\"folder\":\"$folder\",\"dest\":\"$dest\",\"copy\":\"ok\"}" >>"$COPIED"
  elif [ "$rc" -eq 3 ]; then
    echo "{\"folder\":\"$folder\",\"dest\":\"$dest\",\"copy\":\"skipped_exists\"}" >>"$COPIED"
  else
    echo "{\"folder\":\"$folder\",\"dest\":\"$dest\",\"copy\":\"failed\"}" >>"$COPIED"
  fi
done

REWRITE_MAP="$LOGDIR/phase-rewrite.json"
python3 - "$SLICE" "$COPIED" "$REWRITE_MAP" << 'PY'
import json, sys
slice_path, copied_path, out_path = sys.argv[1:4]
assigned = json.load(open(slice_path)).get("assigned") or []
ok = set()
if open(copied_path).read().strip():
    for line in open(copied_path):
        row = json.loads(line)
        if row.get("copy") == "ok":
            ok.add(row["folder"])
rewrite = [a for a in assigned if a["folder"] in ok]
json.dump({"assigned": rewrite}, open(out_path, "w"), indent=2)
print("rewrite %d folders" % len(rewrite), file=sys.stderr)
PY

if [ ! -s "$REWRITE_MAP" ] || ! grep -q '"folder"' "$REWRITE_MAP"; then
  echo "nothing to rewrite" >&2
  exit 1
fi

python3 "$HERE/rewrite_paths.py" --source-storage "$SOURCE" --map "$REWRITE_MAP"

python3 - "$REWRITE_MAP" "$SOURCE" "$MEDIA" "$HERE" << 'PY'
import json, os, subprocess, sys
from datetime import datetime
rewrite = json.load(open(sys.argv[1]))
source, media, here = sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, here)
from lib import append_move_log
from verify_paths import verify_folder
for a in rewrite.get("assigned") or []:
    folder, dest = a["folder"], a["dest"]
    result = verify_folder(source, dest, folder)
    print(json.dumps(result))
    if result["verdict"] != "DELETE_OK":
        print("KEEP_SOURCE %s" % folder, file=sys.stderr)
        continue
    src = os.path.join(media, source, folder)
    subprocess.check_call(["rm", "-rf", src])
    if os.path.exists(src):
        print("delete failed %s" % src, file=sys.stderr)
        sys.exit(1)
    append_move_log("%s %s -> %s %.1fG" % (
        datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        folder,
        dest,
        a.get("gb") or 0,
    ))
    print("SOURCE_GONE %s" % folder)
PY
echo "phase $PHASE done"
