#!/usr/bin/env python3
"""Stop Streama, REPLACE File-row volume prefixes, start Streama.

Reads JSON lines from --map: {"folder": "...", "dest": "01_STORAGE"}.
Always attempts to start elanflix.service on exit.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from lib import SOURCE_DEFAULT

STREAMA_JAR = os.environ.get(
    "ELANFLIX_STREAMA_JAR", "/home/ubuntu/elanflix/streama-latest.jar"
)
H2_URL = os.environ.get("ELANFLIX_H2_URL", "jdbc:h2:/home/ubuntu/elanflix/streama")
H2_CACHE = Path(
    os.environ.get("ELANFLIX_H2_JAR", "/tmp/elanflix-storage-reorg-h2/h2.jar")
)


def run(cmd, check=True):
    return subprocess.run(cmd, check=check)


def ensure_h2_jar():
    if H2_CACHE.is_file():
        return H2_CACHE
    H2_CACHE.parent.mkdir(parents=True, exist_ok=True)
    listing = subprocess.check_output(["jar", "tf", STREAMA_JAR], text=True)
    inner = None
    for line in listing.splitlines():
        if line.startswith("BOOT-INF/lib/h2-") and line.endswith(".jar"):
            inner = line.strip()
            break
    if not inner:
        raise SystemExit("no h2 jar inside %s" % STREAMA_JAR)
    work = tempfile.mkdtemp(prefix="h2extract-")
    subprocess.check_call(["jar", "xf", STREAMA_JAR, inner], cwd=work)
    extracted = Path(work) / inner
    os.replace(str(extracted), str(H2_CACHE))
    return H2_CACHE


def h2_sql(sql):
    jar = ensure_h2_jar()
    proc = subprocess.run(
        [
            "java",
            "-cp",
            str(jar),
            "org.h2.tools.Shell",
            "-url",
            H2_URL,
            "-user",
            "root",
            "-password",
            "",
            "-sql",
            sql,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def stop_streama():
    run(["sudo", "-n", "/usr/bin/systemctl", "stop", "elanflix.service"])


def start_streama():
    run(["sudo", "-n", "/usr/bin/systemctl", "start", "elanflix.service"], check=False)
    run(["sudo", "-n", "/usr/bin/systemctl", "is-active", "elanflix.service"], check=False)


def load_map(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        raw = fh.read().strip()
    if not raw:
        return rows
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "assigned" in data:
            for a in data["assigned"]:
                rows.append({"folder": a["folder"], "dest": a["dest"]})
            return rows
        if isinstance(data, list):
            return data
    except ValueError:
        pass
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def _ident(s):
    if not s or any(c in s for c in "'\";"):
        raise SystemExit("refusing unsafe name %r" % (s,))
    return s


def rewrite(source, mappings):
    source = _ident(source)
    statements = []
    for item in mappings:
        folder = _ident(item["folder"])
        dest = _ident(item["dest"])
        old = "/%s/%s" % (source, folder)
        new = "/%s/%s" % (dest, folder)
        statements.append(
            "UPDATE FILE SET LOCAL_FILE = REPLACE(LOCAL_FILE, '%s', '%s') "
            "WHERE LOCAL_FILE LIKE '%%%s%%';" % (old, new, old)
        )
        statements.append(
            "UPDATE FILE SET TRANSCODED_AUDIO_PATH = "
            "REPLACE(TRANSCODED_AUDIO_PATH, '%s', '%s') "
            "WHERE TRANSCODED_AUDIO_PATH LIKE '%%%s%%';" % (old, new, old)
        )
        statements.append(
            "SELECT '%s' AS FOLDER, COUNT(*) AS STILL_OLD FROM FILE "
            "WHERE LOCAL_FILE LIKE '%%%s%%' OR TRANSCODED_AUDIO_PATH LIKE '%%%s%%';"
            % (folder, old, old)
        )
        statements.append(
            "SELECT '%s' AS FOLDER, COUNT(*) AS NOW_NEW FROM FILE "
            "WHERE LOCAL_FILE LIKE '%%%s%%';" % (folder, new)
        )
    return h2_sql("\n".join(statements))


def list_stale(source, mappings):
    stale = []
    for item in mappings:
        folder = item["folder"]
        dest = item["dest"]
        new = "/%s/%s" % (dest, folder)
        out = h2_sql(
            "SELECT LOCAL_FILE FROM FILE WHERE LOCAL_FILE LIKE '%%%s%%';" % new
        )
        for line in out.splitlines():
            line = line.strip()
            if not line.startswith("/"):
                continue
            if not os.path.isfile(line):
                stale.append({"folder": folder, "path": line})
    return stale


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-storage", default=SOURCE_DEFAULT)
    parser.add_argument("--map", required=True, help="JSON pack output or JSONL folder/dest")
    args = parser.parse_args()
    mappings = load_map(args.map)
    if not mappings:
        print("no mappings", file=sys.stderr)
        return 1
    started = False
    try:
        stop_streama()
        print(rewrite(args.source_storage, mappings))
        stale = list_stale(args.source_storage, mappings)
        json.dump({"stale_file_rows": stale}, sys.stdout, indent=2)
        sys.stdout.write("\n")
        for row in stale:
            print("STALE %s %s" % (row["folder"], row["path"]), file=sys.stderr)
    finally:
        start_streama()
        started = True
    if not started:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
