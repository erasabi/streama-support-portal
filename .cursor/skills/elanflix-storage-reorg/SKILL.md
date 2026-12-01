---
name: elanflix-storage-reorg
description: Rebalance completed TV storage folders off 03_STORAGE onto 01_STORAGE and 02_STORAGE, rewrite Streama File rows, and delete sources after a file-walk match. Use when 03_STORAGE is low on free space, when moving completed series between library volumes, or when the operator runs /elanflix-storage-reorg.
disable-model-invocation: true
---

# ElanFlix storage reorg

Move **Completed series** **Storage folders** off `03_STORAGE` (unless `--source`) onto `01_STORAGE` / `02_STORAGE`. Streama keeps the same **File rows**; playback paths stay under `Local Video Files` (`/home/ubuntu/elanflix/media`), never `/mnt/<uuid>/`.

Terms: [00_docs/GLOSSARY.md](../../../00_docs/GLOSSARY.md). Operator steps: [00_docs/storage-reorg.md](../../../00_docs/storage-reorg.md). Decision: [00_docs/adr/0001-rewrite-file-rows-not-reregister.md](../../../00_docs/adr/0001-rewrite-file-rows-not-reregister.md).

Control plane: this Mac, `ssh elanflix` (`ServerAliveInterval=30`). Scripts run **on the host** from catalog `remote_root` `scripts/storage-reorg/` after git/deploy. Do not leave a permanent copy under `/tmp`.

Override SSH alias or reserve with untracked `.my-local-ai/context/elanflix-storage-reorg.md` (`ELANFLIX_SSH`, `ELANFLIX_RESERVE_GB`). Default alias `elanflix`, reserve 50 GB.

## Do not

- Pause sortify-agent
- Merge into a dest folder that already exists (skip that folder)
- Delete source until dest file-size map matches source (`DELETE_OK`)
- Rewrite File-row case or invent missing files
- Re-register with `addLocalFile` / streama-probe
- Finish an in-progress drain unless the operator asked for a live run (implementing this skill is not a drain)

## Gates

Stop after each phase unless the operator already approved running through.

| Phase | What | Stop |
|---|---|---|
| Preflight | `df -h` on the three **Library volumes**; dest collisions | report |
| Analyze | `analyze_tier_a.py --json` | operator picks all eligible vs subset |
| Pack | `pack_shows.py --analyze-json …` | operator confirms dests |
| Pilot | eligible folder closest to 15–25 GB (else smallest above 5 GB) | **yes** + `df` |
| Batch | next 3 by size | **yes** + `df` |
| Bulk | remaining that fit the reserve | after operator approved bulk |
| Finish | `~/elanflix-storage-reorg/moves.log` and `df -h` verbatim | always |

Delegate copies, rewrite, and deletes to the `elanflix-storage-reorg` subagent. Record phase summaries only.

## Host commands

`SSH=elanflix` (or `$ELANFLIX_SSH`). `ROOT` is catalog `remote_root` on the host (typically `/home/ubuntu/streama-support-portal`).

```sh
ssh -o ServerAliveInterval=30 "$SSH" "df -h \$ELANFLIX_MEDIA/01_STORAGE \$ELANFLIX_MEDIA/02_STORAGE \$ELANFLIX_MEDIA/03_STORAGE"
# ELANFLIX_MEDIA defaults to /home/ubuntu/elanflix/media on the host

ssh -o ServerAliveInterval=30 "$SSH" "cd $ROOT/scripts/storage-reorg && python3 analyze_tier_a.py --json" > /tmp/reorg-analyze.json

ssh -o ServerAliveInterval=30 "$SSH" "cd $ROOT/scripts/storage-reorg && python3 pack_shows.py --analyze-json /tmp/reorg-analyze.json --json" > /tmp/reorg-pack.json
# copy pack json to the host log dir, then:

ssh -o ServerAliveInterval=30 "$SSH" "cd $ROOT/scripts/storage-reorg && bash run_phase.sh --phase pilot --pack-json \$HOME/elanflix-storage-reorg/pack.json"
```

Phases `batch` (`--batch-size 3`) and `bulk` use the same pack file.

## Subagent

Long rsync must be **nohup on the host**; the SSH session only polls. One Streama stop per phase (`rewrite_paths.py`). Rollback is keep both copies; never delete source on `KEEP_SOURCE`.
