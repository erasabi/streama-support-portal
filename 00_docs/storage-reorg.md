# Storage reorg (completed series)

When `03_STORAGE` is low on free space, move **Completed series** **Storage folders** onto `01_STORAGE` and `02_STORAGE`, rewrite Streama **File rows**, then delete the source. Cursor: `/elanflix-storage-reorg`. Language: [GLOSSARY.md](GLOSSARY.md). Why SQL rewrite: [adr/0001-rewrite-file-rows-not-reregister.md](adr/0001-rewrite-file-rows-not-reregister.md). Related: [showify](agents-pipeline/pipeline-docs/showify/README.md), [media-sftp](agents-pipeline/pipeline-docs/media-sftp.md).

## Rules

- Source is `03_STORAGE` unless `--source-storage` / `ELANFLIX_SOURCE`.
- Dests are the other two volumes, largest-first, **50 GB** unused on each (`ELANFLIX_RESERVE_GB`).
- TV directories only. Top-level movie files stay.
- Dest folder exists → skip (no merge).
- Do not pause sortify-agent. If the source grows during copy, file maps mismatch → keep source.
- Copy is correct iff every relative file exists on dest with the same size (walk files). Ignore `du -sb`.
- Start rsync with nohup on the host. The Mac SSH session only polls.
- Stop `elanflix.service` **once per phase**, rewrite all copied folders, start Streama (`trap`).
- Stale File rows (wrong case, missing season paths) do not block delete. Do not rewrite case.
- Paths stay under Local Video Files `/home/ubuntu/elanflix/media`. `/mnt/<uuid>/…` is a Streama 406.

## Scripts

On the host, catalog `remote_root` (typically `/home/ubuntu/streama-support-portal`):

```sh
cd scripts/storage-reorg
python3 analyze_tier_a.py --json > ~/elanflix-storage-reorg/analyze.json
python3 pack_shows.py --analyze-json ~/elanflix-storage-reorg/analyze.json --json \
  > ~/elanflix-storage-reorg/pack.json
bash run_phase.sh --phase pilot --pack-json ~/elanflix-storage-reorg/pack.json
bash run_phase.sh --phase batch --pack-json ~/elanflix-storage-reorg/pack.json --batch-size 3
bash run_phase.sh --phase bulk --pack-json ~/elanflix-storage-reorg/pack.json --offset 3
```

| Script | Role |
|---|---|
| `analyze_tier_a.py` | Completed series on the source volume; suggests a 15–25 GB pilot |
| `pack_shows.py` | Greedy 01/02 assignment |
| `move_show.sh` | Nohup rsync + file-walk (no Streama, no delete) |
| `rewrite_paths.py` | One Streama stop; REPLACE File-row prefixes |
| `verify_paths.py` | `DELETE_OK` / `KEEP_SOURCE` |
| `run_phase.sh` | Copies, one rewrite, deletes `DELETE_OK` sources |

Move log (not git): `~/elanflix-storage-reorg/moves.log`.

## Gates

Pilot, then three, then the rest — confirm between phases unless the operator said to run through. Finish with the move log and `df -h` for all three **Library volumes**.

## Optional local overrides

Untracked `.my-local-ai/context/elanflix-storage-reorg.md` (via local-ai-extensions) may set:

- `ELANFLIX_SSH` — SSH alias (default `elanflix`)
- `ELANFLIX_RESERVE_GB` — dest reserve (default `50`)

Do not put credentials there. Streama H2 rewrite uses passwordless `sudo -n systemctl stop|start elanflix.service`.
