"""tools/fabric/control/space.py — the free space of the filesystem that holds $HOME, said by the account's own control agent (j206).

WHY. /home on the host filled twice (2026-10-20, 2026-11-13) with cargo `target/` directories, and each
time it surfaced as a red suite ("No space left on device"), not as an alarm: nothing watched the one resource that stops every
agent of the host at once. The reading is cheap (one statvfs), so it is a `space` section of `status` and a flag in the account's
state record, which disk_alarm.py (on the coordinator, beside the deaf alarm) turns into one message per episode.

THE RULE. low <=> the filesystem holding $HOME has LESS than LOW_FREE_PERCENT of its blocks free to an unprivileged user
(statvfs f_bavail, what a build can still write; not f_bfree, which counts the root reserve): at exactly 10 % it is not low. Exact
integer arithmetic, never a rounded percentage. A filesystem that cannot be asked, or reports no blocks, is UNKNOWN: the section says
so and the state record carries no flag, never `low: false`. The threshold is a constant here; runtime/control/config.json is the
coordinator's, and a value there would be a hunk for it. The shown percentage is rounded DOWN to a tenth, so a low disk never reads as "10%"."""
from __future__ import annotations

import math
import os
import shutil
from typing import Any, Callable

LOW_FREE_PERCENT = 10


def section(home: str | None = None, usage: Callable[[str], Any] = shutil.disk_usage) -> dict:
    path = os.path.expanduser("~") if home is None else home
    try:
        u = usage(path)
    except OSError as e:
        return {"status": "unknown", "path": path, "reason": f"{path} cannot be asked ({e.strerror or e})"}
    if not u.total or u.total < 0 or u.free < 0:
        return {"status": "unknown", "path": path, "reason": f"{path}'s filesystem reports no usable size"}
    return {"status": "ok", "path": path, "total_bytes": u.total, "free_bytes": u.free,
            "free_percent": math.floor(1000 * u.free / u.total) / 10, "threshold_percent": LOW_FREE_PERCENT,
            "low": u.free * 100 < u.total * LOW_FREE_PERCENT}


def fs_id(home: str | None = None, stat: Callable[[str], Any] = os.stat) -> str | None:
    """The filesystem holding $HOME as "major:minor" of its st_dev, or None when it cannot be asked (the key is then left out, never
    guessed). The alarm groups accounts by it: one full filesystem is one event, however many accounts share it."""
    path = os.path.expanduser("~") if home is None else home
    try:
        dev = stat(path).st_dev
    except OSError:
        return None
    return f"{os.major(dev)}:{os.minor(dev)}"


def low_flag(home: str | None = None, usage: Callable[[str], Any] = shutil.disk_usage) -> bool | None:
    """The state record's `disk_low`: True or False when measured, None (the key left out) when it could not be."""
    s = section(home, usage)
    return s["low"] if s["status"] == "ok" else None
