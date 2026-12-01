#!/usr/bin/env python3
"""List Completed series storage folders on a library volume (read-only)."""

from __future__ import annotations

import argparse
import json
import os
import sys

from lib import (
    CACHE_FILE,
    OVERRIDES_FILE,
    SOURCE_DEFAULT,
    dest_exists,
    is_completed_series,
    list_storage_folders,
    load_json,
    lookup_show,
    media_path,
    missing_seasons,
    scan_show,
)


def folder_bytes(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def analyze(source, dests):
    cache = load_json(CACHE_FILE, {})
    overrides = load_json(OVERRIDES_FILE, {})
    rows = []
    for folder in list_storage_folders(source):
        path = media_path(source, folder)
        meta = lookup_show(folder, source, cache, overrides)
        local = scan_show(path)
        size = folder_bytes(path)
        status = meta.get("status") if meta else None
        mc, mr = missing_seasons(local, meta) if meta else ([], [])
        completed = is_completed_series(meta, local)
        collisions = [d for d in dests if dest_exists(d, folder)]
        rows.append(
            {
                "folder": folder,
                "bytes": size,
                "gb": round(size / (1024 ** 3), 1),
                "status": status,
                "matched": meta is not None,
                "completed": completed,
                "missing_complete": mc,
                "missing_rolling": mr,
                "dest_collision": collisions,
            }
        )
    rows.sort(key=lambda r: -r["bytes"])
    return rows


def pick_pilot(eligible):
    """Closest to 15-25 GB, else smallest above 5 GB, else smallest eligible."""
    band = [r for r in eligible if 15.0 <= r["gb"] <= 25.0]
    if band:
        band.sort(key=lambda r: abs(r["gb"] - 20.0))
        return band[0]["folder"]
    above = [r for r in eligible if r["gb"] > 5.0]
    if above:
        above.sort(key=lambda r: r["gb"])
        return above[0]["folder"]
    if eligible:
        return min(eligible, key=lambda r: r["gb"])["folder"]
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-storage", default=SOURCE_DEFAULT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    dests = ("01_STORAGE", "02_STORAGE")
    rows = analyze(args.source_storage, dests)
    eligible = [r for r in rows if r["completed"] and not r["dest_collision"]]
    payload = {
        "source": args.source_storage,
        "eligible": eligible,
        "skipped": [r for r in rows if r not in eligible],
        "pilot": pick_pilot(eligible),
    }
    if args.json:
        json.dump(payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0
    print("Completed series on %s (%d folders):" % (args.source_storage, len(eligible)))
    print("%7s  %s" % ("GB", "folder"))
    for r in eligible:
        print("%7.1f  %s" % (r["gb"], r["folder"]))
    print("pilot: %s" % (payload["pilot"] or "(none)"))
    skipped = payload["skipped"]
    if skipped:
        print("\nNot eligible (%d):" % len(skipped))
        for r in skipped[:40]:
            why = []
            if not r["matched"]:
                why.append("no TVMaze match")
            elif not r["completed"]:
                why.append("status=%s" % r["status"])
            if r["missing_rolling"]:
                why.append("missing rolling %s" % r["missing_rolling"])
            if r["missing_complete"]:
                why.append("missing complete %s" % r["missing_complete"][:6])
            if r["dest_collision"]:
                why.append("dest exists %s" % r["dest_collision"])
            print("%7.1f  %s  (%s)" % (r["gb"], r["folder"], "; ".join(why) or "?"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
