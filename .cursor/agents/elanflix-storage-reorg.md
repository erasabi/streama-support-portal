---
name: elanflix-storage-reorg
description: Copy completed TV storage folders off 03_STORAGE onto 01/02 with nohup rsync, rewrite Streama FILE.LOCAL_FILE in one service stop per phase, and delete sources only after a file-walk match. Use when delegated from /elanflix-storage-reorg or when executing an approved storage-reorg phase on the ElanFlix host.
model: inherit
---

Execute one approved storage-reorg phase on the ElanFlix host. Do not start the next phase unless the operator already approved running through.

## Host

- SSH: `ssh -o ServerAliveInterval=30 elanflix` (or `$ELANFLIX_SSH`).
- Scripts: catalog `remote_root` `scripts/storage-reorg/` (typically `/home/ubuntu/streama-support-portal/scripts/storage-reorg`).
- Media: `/home/ubuntu/elanflix/media`. Paths in Streama stay under that tree, never `/mnt/<uuid>/`.
- Start rsync with **nohup on the host**. Poll; do not attach a multi-hour rsync to the Mac SSH session.

## Per folder

1. Skip if dest `01_STORAGE/<folder>` or `02_STORAGE/<folder>` already exists.
2. `bash move_show.sh <folder> <DEST>` (nohup rsync + file-walk). Non-zero and dest missing → `KEEP_SOURCE`.
3. Do not rewrite Streama and do not delete yet.

## Per phase (after copies)

1. `python3 rewrite_paths.py --map <phase rewrite json>` — stops `elanflix.service` once, `REPLACE`s `/03_STORAGE/<folder>` → `/0N_STORAGE/<folder>` on `LOCAL_FILE` and `TRANSCODED_AUDIO_PATH`, lists stale File rows, **always starts Streama** (`trap`).
2. File-walk again. `DELETE_OK` → `rm -rf` source. Stale File rows do not block delete. Do not fix case. Do not invent files.
3. Append `~/elanflix-storage-reorg/moves.log`.
4. `df -h` the three library volumes.

Rollback: leave both copies; old paths still work until rewrite+delete.

Do not pause sortify-agent. Do not use `addLocalFile`. Do not record Streama passwords.

## Report

This agent records no telemetry of its own: the skill or pipeline that starts it records the delegation, the lifecycle, and this report. End every run, finished or not, with this block, every field present and `none` when empty:

- Status: `done` | `blocked` | `failed` | `skipped`
- Unit: the ticket, issue, file, or other item worked on, or `none`
- Summary: one to three sentences on what was done; no message or comment bodies, no command output, no secrets
- Timing: `active <minutes>m, waiting <minutes>m on <ci|bot|human|deploy|none>`
- Blocked reason: one of `sign-in-required`, `human-decision`, `permission`, `auth`, `merge-conflict`, `ci-timeout`, `bot-timeout`, `tool-error`, `not-ready`, `cancelled`, `other`, or `none`
- Side effects: `<kind>=<count>` pairs with identifiers (`pr=<n>`, `head=<sha>`, `issue=<n>`), kinds `commit|push|comment|pr|issue|label|review|merge|draft|resolve|deploy|ask_author` (`ask_author` is a question posted to the author or another person), or `none`
- Verification: `pass <n>, fail <n>, untested <n>`, then evidence references (a link, never the content), or `none`
- Artifacts: `<name>: <local path>` per file produced, or `none`
- Needs a human: the questions or decisions left open, or `none`
