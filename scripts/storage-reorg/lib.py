#!/usr/bin/env python3
"""Shared helpers for ElanFlix storage-reorg scripts. Run on the library host."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import date, datetime
from pathlib import Path

MEDIA_ROOT = os.environ.get("ELANFLIX_MEDIA", "/home/ubuntu/elanflix/media")
SOURCE_DEFAULT = "03_STORAGE"
DESTS = ("01_STORAGE", "02_STORAGE")
RESERVE_GB = float(os.environ.get("ELANFLIX_RESERVE_GB", "50"))
CONFIG_DIR = Path(
    os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
) / "elanflix"
CACHE_FILE = CONFIG_DIR / "cache.json"
OVERRIDES_FILE = CONFIG_DIR / "overrides.json"
LOG_DIR = Path(os.environ.get("ELANFLIX_REORG_LOG", os.path.expanduser("~/elanflix-storage-reorg")))

RE_SXXEXX = re.compile(r"[Ss](\d{1,2})[ ._-]?[Ee](\d{1,2})")
RE_WORDS = re.compile(r"[Ss]eason[ ._-]+(\d{1,2})[ ._-]+[Ee]pisode[ ._-]+(\d{1,2})")
RE_SEASON_DIR = re.compile(r"^[Ss](?:eason)?[ ._-]?(\d{1,2})$")
VIDEO_EXTS = {".m4v", ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".ts", ".m2ts", ".mpg", ".mpeg"}


def media_path(*parts):
    return Path(MEDIA_ROOT).joinpath(*parts)


def normalize_name(name):
    n = name.replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", n).strip()


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def scan_show(show_path):
    seasons = {}

    def add(season, episode):
        if season is None or season < 1:
            return
        seasons.setdefault(season, set())
        if episode is not None:
            seasons[season].add(episode)

    for root, dirs, files in os.walk(show_path):
        dirs[:] = [
            d
            for d in dirs
            if not (d.lower() == "subs" or d.lower().startswith("subs-"))
        ]
        parent_season = None
        base = os.path.basename(root)
        m_dir = RE_SEASON_DIR.match(base)
        if m_dir:
            parent_season = int(m_dir.group(1))
        for fname in files:
            ext = os.path.splitext(fname)[1].lower()
            if ext not in VIDEO_EXTS:
                continue
            m = RE_SXXEXX.search(fname)
            if m:
                add(int(m.group(1)), int(m.group(2)))
                continue
            mw = RE_WORDS.search(fname)
            if mw:
                add(int(mw.group(1)), int(mw.group(2)))
                continue
            if parent_season is not None:
                add(parent_season, None)
    return seasons


def lookup_show(folder, storage, cache, overrides):
    okey = "%s/%s" % (storage, folder)
    oid = overrides.get(okey) or overrides.get(folder)
    key = "id:%s" % oid if oid else "q:%s" % normalize_name(folder).lower()
    entry = cache.get(key)
    if entry:
        return entry.get("data")
    for v in cache.values():
        data = v.get("data") if isinstance(v, dict) else None
        if not data:
            continue
        name = data.get("name") or ""
        if normalize_name(folder).lower() in name.lower():
            return data
    return None


def premiered_in_past(premiere, today):
    if not premiere:
        return False
    try:
        return datetime.strptime(premiere[:10], "%Y-%m-%d").date() <= today
    except ValueError:
        return False


def season_aired(end_date, today):
    if not end_date:
        return False
    try:
        return datetime.strptime(end_date[:10], "%Y-%m-%d").date() <= today
    except ValueError:
        return False


def missing_seasons(local, meta, today=None):
    today = today or date.today()
    missing_complete, missing_rolling = [], []
    for s in meta.get("seasons") or []:
        num = s.get("number")
        if num is None or num in local:
            continue
        if not premiered_in_past(s.get("premiereDate"), today):
            continue
        end = s.get("endDate")
        if end and season_aired(end, today):
            missing_complete.append(num)
        else:
            missing_rolling.append(num)
    return missing_complete, missing_rolling


def is_completed_series(meta, local, today=None):
    if not meta:
        return False
    if meta.get("status") not in ("Ended", "Canceled"):
        return False
    mc, mr = missing_seasons(local, meta, today)
    return not mc and not mr


def file_map(root):
    """relpath -> size for every file under root."""
    out = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            try:
                out[rel] = path.stat().st_size
            except OSError:
                out[rel] = -1
    return out


def maps_match(src_map, dst_map):
    return src_map == dst_map


def df_avail_bytes(path):
    usage = shutil.disk_usage(path)
    return usage.free


def df_avail_gb(path):
    return df_avail_bytes(path) / (1024 ** 3)


def list_storage_folders(storage):
    spath = media_path(storage)
    if not spath.is_dir():
        return []
    names = []
    for entry in sorted(spath.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            names.append(entry.name)
    return names


def dest_exists(dest_storage, folder):
    return media_path(dest_storage, folder).exists()


def append_move_log(line):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / "moves.log"
    with log.open("a", encoding="utf-8") as fh:
        fh.write(line.rstrip() + "\n")
