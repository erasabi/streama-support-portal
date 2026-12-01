#!/usr/bin/env python3
"""Greedy largest-first assignment onto 01_STORAGE and 02_STORAGE."""

from __future__ import annotations

import argparse
import json
import sys

from lib import DESTS, RESERVE_GB, SOURCE_DEFAULT, df_avail_gb, media_path


def pack(eligible, reserve_gb):
    usable = {}
    for dest in DESTS:
        free = df_avail_gb(media_path(dest))
        usable[dest] = free - reserve_gb
    assigned = []
    skipped = []
    for row in eligible:
        gb = row["gb"]
        dest = max(usable, key=usable.get)
        if usable[dest] < gb:
            skipped.append({"folder": row["folder"], "gb": gb, "reason": "no_room"})
            continue
        usable[dest] -= gb
        assigned.append(
            {
                "folder": row["folder"],
                "gb": gb,
                "bytes": row["bytes"],
                "dest": dest,
                "usable_01": round(usable["01_STORAGE"], 1),
                "usable_02": round(usable["02_STORAGE"], 1),
            }
        )
    return assigned, skipped, {k: round(v, 1) for k, v in usable.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-storage", default=SOURCE_DEFAULT)
    parser.add_argument("--reserve-gb", type=float, default=RESERVE_GB)
    parser.add_argument("--analyze-json", help="Path to analyze_tier_a.py --json output")
    parser.add_argument("--pilot", help="Folder to assign first (still greedy dest)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.analyze_json:
        with open(args.analyze_json, encoding="utf-8") as fh:
            payload = json.load(fh)
        eligible = payload.get("eligible") or []
        if args.pilot is None:
            args.pilot = payload.get("pilot")
    else:
        from analyze_tier_a import analyze

        eligible = [
            r
            for r in analyze(args.source_storage, DESTS)
            if r["completed"] and not r["dest_collision"]
        ]
        if args.pilot is None:
            from analyze_tier_a import pick_pilot

            args.pilot = pick_pilot(eligible)

    if args.pilot:
        rest = [r for r in eligible if r["folder"] != args.pilot]
        rest.sort(key=lambda r: -r["bytes"])
        head = [r for r in eligible if r["folder"] == args.pilot]
        eligible = head + rest
    else:
        eligible = sorted(eligible, key=lambda r: -r["bytes"])

    assigned, skipped, leftover = pack(eligible, args.reserve_gb)
    out = {
        "source": args.source_storage,
        "reserve_gb": args.reserve_gb,
        "pilot": args.pilot,
        "assigned": assigned,
        "skipped": skipped,
        "usable_left_gb": leftover,
    }
    if args.json:
        json.dump(out, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0
    print("%-12s %-7s %s" % ("dest", "GB", "folder"))
    for a in assigned:
        print("%-12s %7.1f %s" % (a["dest"], a["gb"], a["folder"]))
    print("usable left GB: %s" % leftover)
    if skipped:
        print("skipped: %s" % [s["folder"] for s in skipped])
    return 0


if __name__ == "__main__":
    sys.exit(main())
