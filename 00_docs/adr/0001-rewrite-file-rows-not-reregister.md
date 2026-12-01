# Rewrite File rows while Streama is stopped

Streama plays library video from `FILE.LOCAL_FILE`. After a **Storage folder** moves to another **Library volume**, those strings still name the old volume. We stop `elanflix.service`, SQL-`REPLACE` the volume prefix on `LOCAL_FILE` (and `TRANSCODED_AUDIO_PATH` when set), then start the service. Playback keeps the same **File row**.

## Considered Options

- **addLocalFile / streama-probe re-register** on the new path: would create new File rows (or leave orphans) and needs Streama credentials in the move path.
- **Symlink the old volume path** to the new volume: keeps Streama ignorant but fights sortify, mergerfs, and the next rebalance.

## Consequences

Streama is down for one window per phase, not per folder. Stale File rows that never matched disk stay stale; we do not invent files or fix case.
