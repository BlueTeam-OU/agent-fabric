"""The second transport's carrier of GZCOORD/1 (agent-fabric ADR-064).

The names other tools use for it are exported here, so that a generic file
refers to the carrier through them and not by the transport's name."""

# The carrier name in a journal row's provenance and in the arrival log, and the
# `via` of a claim (CARRIER-CONTRACT.md §5, §6): a wire value, not a label.
CARRIER_NAME = "interweave"
# What a person reads where a dictionary line has {carrier}: the transport's own spelling.
CARRIER_LABEL = "InterWeave"

import json as _json
import os as _os

# The pin every account installs from (ADR-064 §5 rule 4), beside this package's tree.
# This file is tools/fabric/gzcoord/carrier/__init__.py: five dirnames up is the fabric's root.
_FABRIC = _os.path.realpath(__file__)
for _ in range(5):
    _FABRIC = _os.path.dirname(_FABRIC)
RELEASE = _os.path.join(_FABRIC, "runtime", CARRIER_NAME, "release.json")


def channel_plugin(release: str = RELEASE) -> tuple[str, str] | None:
    """(plugin, marketplace) of the session channel, from the pin's `channel_plugin` (ADR-043 rule 1, A 2026-12-08):
    the one source the managed allowlist, the plugin install and the launcher's --channels share. None when the pin
    cannot be read or names none; each caller decides what that costs (the launcher starts without the channel, the
    install refuses). managed_settings reads the same field for itself: root imports nothing of a login's tree."""
    try:
        with open(release, encoding="utf-8") as fh:
            cp = _json.load(fh)["channel_plugin"]
        plugin, market = cp["plugin"], cp["marketplace"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    ok = all(isinstance(v, str) and v and all(c.islower() or c.isdigit() or c == "-" for c in v) for v in (plugin, market))
    return (plugin, market) if ok else None
