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


MANAGED_SETTINGS = "/etc/claude-code/managed-settings.json"
# The same override tools/fabric/status.py reads, for a test or a host whose file is elsewhere. It only moves where the
# launcher and the retire step LOOK: whether the plugin loads is Claude Code's own reading of the real file.
MANAGED_ETC_ENV = "AGENT_FABRIC_MANAGED_ETC"
_MANAGED_MAX = 4 * 1024 * 1024


def managed_settings_path(environ=None) -> str:
    etc = (_os.environ if environ is None else environ).get(MANAGED_ETC_ENV)
    return _os.path.join(etc, "managed-settings.json") if etc else MANAGED_SETTINGS


def managed_channel(plugin: str, marketplace: str, path: str | None = None) -> tuple[bool, str]:
    """(True, "") when the installed managed settings carry the channel plugin from a root-owned directory marketplace
    (ADR-043 rule 3): enabledPlugins["<plugin>@<marketplace>"] is true, and extraKnownMarketplaces["<marketplace>"].source is a
    directory whose path exists. Otherwise (False, the one-line reason). Fail-closed: a file that is absent, unreadable, not a
    JSON object or short of either key reads as not managed, and the reason keeps those apart. The reader is shared by the
    launcher (which passes --channels) and the retire step (which deletes this account's copy only where this is true)."""
    path = managed_settings_path() if path is None else path
    pid = f"{plugin}@{marketplace}"
    try:
        with open(path, "rb") as fh:
            raw = fh.read(_MANAGED_MAX + 1)
    except FileNotFoundError:
        return False, f"{path} is absent"
    except OSError as e:
        return False, f"{path} cannot be read ({e.__class__.__name__})"
    if len(raw) > _MANAGED_MAX:
        return False, f"{path} is larger than 4 MiB"
    try:
        doc = _json.loads(raw.decode("utf-8"))
    except ValueError:
        return False, f"{path} is not JSON"
    if not isinstance(doc, dict):
        return False, f"{path} is not a JSON object"
    enabled = doc.get("enabledPlugins")
    if not (isinstance(enabled, dict) and enabled.get(pid) is True):
        return False, f"{path} does not enable {pid}"
    known = doc.get("extraKnownMarketplaces")
    entry = known.get(marketplace) if isinstance(known, dict) else None
    source = entry.get("source") if isinstance(entry, dict) else None
    if not (isinstance(source, dict) and source.get("source") == "directory"):
        return False, f"{path} declares no directory marketplace {marketplace}"
    where = source.get("path")
    if not (isinstance(where, str) and _os.path.isabs(where)):
        return False, f"{path}: the marketplace {marketplace} has no absolute path"
    if not _os.path.isdir(where):
        return False, f"{path}: the marketplace directory {where} does not exist"
    return True, ""
