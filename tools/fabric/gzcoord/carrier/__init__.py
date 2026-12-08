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
import re as _re

# The pin every account installs from (ADR-064 §5 rule 4), beside this package's tree.
# This file is tools/fabric/gzcoord/carrier/__init__.py: five dirnames up is the fabric's root.
_FABRIC = _os.path.realpath(__file__)
for _ in range(5):
    _FABRIC = _os.path.dirname(_FABRIC)
RELEASE = _os.path.join(_FABRIC, "runtime", CARRIER_NAME, "release.json")


# managed_settings.PLUGIN_PART's rule, a copy (see channel_plugin).
_PLUGIN_PART = _re.compile(r"[a-z0-9][a-z0-9-]*", _re.ASCII)


def channel_plugin(release: str = RELEASE) -> tuple[str, str] | None:
    """(plugin, marketplace) of the session channel, from the pin's `channel_plugin` (ADR-043 rule 1, A 2026-12-08):
    the launcher's --channels and the prompt read it here. None when the pin cannot be read or names none; the launcher
    then starts without the channel. managed_settings.channel_plugin parses the same field for the allowlist and the
    plugin install, since root imports nothing of a login's tree; the two accept exactly the same pins, held equal by
    tests/test_managed_settings.py."""
    try:
        with open(release, encoding="utf-8") as fh:
            cp = _json.load(fh)["channel_plugin"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not (isinstance(cp, dict) and set(cp) == {"plugin", "marketplace"}
            and all(isinstance(v, str) and _PLUGIN_PART.fullmatch(v) for v in cp.values())):
        return None
    return (cp["plugin"], cp["marketplace"])
