"""tools/fabric/control/fleet_hold.py — the account's fleet hold, said in `status` (j293).

WHY. `fabric-ctl all unhold` named a missed account once, in its own output (2026-12-01: 32 of 33 released, one silent, held until
2026-12-04), and nothing in the control plane showed the hold afterwards: only the account's own fabric-status did. The `planning`
flag of the session and presence sections is the planning hold of the inbox, a different thing.

CONTRACT. section() answers, from runtime/identity.py read_hold (its rule kept: a hold.json it refuses is never "not held"):
  {"status": "ok", "held": False}
  {"status": "ok", "held": True, "reason", "decision", "set_by", "set_at"}   (the record's own values, as written)
  {"status": "unknown", "reason": <why the file could not be read>}
No other shape: a file that cannot be read says unknown, never held and never not held."""
from __future__ import annotations

from typing import Any, Callable

RECORD_KEYS = ("reason", "decision", "set_by", "set_at")


def section(read: Callable[[], Any] | None = None) -> dict:
    if read is None:
        from control import hold
        read = hold.identity_module().read_hold
    try:
        record = read()
    except SystemExit as e:     # read_hold refuses with SystemExit(message); a daemon must not exit on it
        return {"status": "unknown", "reason": str(e.code)}
    except RecursionError as e:  # read_hold's json.load refuses a document nested past the stack with this, not ValueError
        return {"status": "unknown", "reason": f"hold.json cannot be parsed ({str(e)[:100]})"}
    except OSError as e:        # an unreadable hold.json is as unknown as a corrupt one
        return {"status": "unknown", "reason": f"hold.json cannot be read ({e.strerror or e})"}
    if record is None:
        return {"status": "ok", "held": False}
    return {"status": "ok", "held": True, **{k: record.get(k) for k in RECORD_KEYS}}
