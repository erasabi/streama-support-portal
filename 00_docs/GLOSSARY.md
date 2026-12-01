# ElanFlix library

Language for the Streama library volumes and moving completed TV folders between them.

## Language

**Storage folder**:
A top-level directory on a **Library volume**. It is the unit that is copied, rewritten, and deleted. It is not a Streama title, a season, or a movie file.
_Avoid_: show, series folder, title

**Completed series**:
A **Storage folder** whose TVMaze status is Ended or Canceled and that has no missing aired seasons (fully aired or still airing) in the showify cache. A title still marked Running is not a Completed series.
_Avoid_: finished show, cancelled show, safe to archive, Tier A

**Library volume**:
One of the three Streama media mounts: `01_STORAGE`, `02_STORAGE`, or `03_STORAGE`.
_Avoid_: disk, drive, mount, STORAGE

**File row**:
A Streama `FILE` record whose `LOCAL_FILE` is the path the player uses.
_Avoid_: local file, video record, Streama file
