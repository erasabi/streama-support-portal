#!/usr/bin/env python3
"""Compare source and dest file maps. DELETE_OK iff maps match."""

from __future__ import annotations

import argparse
import json
import sys

from lib import SOURCE_DEFAULT, file_map, maps_match, media_path


def verify_folder(source, dest, folder):
    src = media_path(source, folder)
    dst = media_path(dest, folder)
    if not src.is_dir():
        return {
            "folder": folder,
            "verdict": "KEEP_SOURCE",
            "reason": "source_missing",
            "src_files": 0,
            "dst_files": 0,
        }
    if not dst.is_dir():
        return {
            "folder": folder,
            "verdict": "KEEP_SOURCE",
            "reason": "dest_missing",
            "src_files": 0,
            "dst_files": 0,
        }
    sm = file_map(src)
    dm = file_map(dst)
    ok = maps_match(sm, dm)
    only_src = sorted(set(sm) - set(dm))
    only_dst = sorted(set(dm) - set(sm))
    size_diff = sorted(rel for rel in set(sm) & set(dm) if sm[rel] != dm[rel])
    return {
        "folder": folder,
        "dest": dest,
        "verdict": "DELETE_OK" if ok else "KEEP_SOURCE",
        "reason": "match" if ok else "file_map_mismatch",
        "src_files": len(sm),
        "dst_files": len(dm),
        "only_src": only_src[:20],
        "only_dst": only_dst[:20],
        "size_diff": size_diff[:20],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-storage", default=SOURCE_DEFAULT)
    parser.add_argument("--dest-storage", required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = verify_folder(args.source_storage, args.dest_storage, args.folder)
    if args.json:
        json.dump(result, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        print(
            "%s %s files src=%s dst=%s"
            % (
                result["folder"],
                result["verdict"],
                result["src_files"],
                result["dst_files"],
            )
        )
    return 0 if result["verdict"] == "DELETE_OK" else 1


if __name__ == "__main__":
    sys.exit(main())
