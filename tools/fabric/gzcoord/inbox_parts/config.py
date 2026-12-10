"""tools/fabric/gzcoord/inbox_parts/config.py — the project's integration: the relay, the channel, the inbox's root.
A part of tools/fabric/gzcoord/inbox.py, whose docstring is the contract."""
from __future__ import annotations

import json
import os
import subprocess
from typing import Any
from .. import i18n
from .. import paths
import roots  # noqa: E402
from ..gzmsg import en
from ..carrier import CARRIER_NAME


# ── the project's integration ────────────────────────────────────────

def workspace() -> str:
    """The projects/ directory the fabric checkout sits in: where the relay's
    database, token and venv live — host state, never inside a repository."""
    return os.path.dirname(paths.fabric_root())


def relay_runtime_dir(cfg: dict, ws: str | None = None) -> str:
    v = cfg.get("relay_runtime_dir")
    return os.path.abspath(os.path.join(workspace() if ws is None else ws, ".gzcoord" if v is None else v))


def integration_config(project: str | None, env: dict | None = None, t: i18n.Printer | None = None) -> dict:
    """Which relay, which channel, where the token and the hosted relay's
    runtime live: from the PROJECT (projects/<id>/integration/gzcoord/
    config.json) or from the environment (CLAUDE_BRIDGE_URL and
    GZCOORD_CHANNEL together). Nothing else: until 2026-09-16 the defaults
    were one project's, and a working copy of any other silently joined
    that project's channel with its token file."""
    env = os.environ if env is None else env
    t = t or en()
    file = roots.project_integration(project, "gzcoord", "config.json", root=paths.operator_root()) if project else None
    if file:
        try:
            with open(file, encoding="utf-8") as fh:
                own = json.load(fh)
            if isinstance(own, dict) and own.get("relay_url") and own.get("channel"):
                return {"configured": True, "source": file, "relay_runtime_dir": ".gzcoord", **own,
                        "relay_url": env.get("CLAUDE_BRIDGE_URL", own["relay_url"]),
                        "channel": env.get("GZCOORD_CHANNEL", own["channel"])}
        except (OSError, ValueError):
            pass   # no file, or not JSON: the environment may still configure it
    if env.get("CLAUDE_BRIDGE_URL") and env.get("GZCOORD_CHANNEL"):
        return {"configured": True, "source": "environment", "relay_url": env["CLAUDE_BRIDGE_URL"],
                "channel": env["GZCOORD_CHANNEL"], "relay_runtime_dir": ".gzcoord"}
    where = f"projects/{project}/integration/gzcoord/config.json" if project else t("config.where-registered")
    what = t("config.for-project", {"project": project}) if project else t("config.for-working-copy")
    return {"configured": False, "source": None, "reason": t("config.not-configured", {"what": what, "where": where})}


# What a command shows where the relay's channel used to be shown: GZCoord's send and inbox have no channel of the relay's
# (cutover W15).
CARRIER_ONLY_CHANNEL = CARRIER_NAME


def default_relay() -> str:
    """Where a caller that names no relay posts (the Node read it once at
    import; a process reads it once either way)."""
    return os.environ.get("CLAUDE_BRIDGE_URL", "http://127.0.0.1:8765")


class ControlChannel(ValueError):
    pass


def assert_not_control_channel(channel: Any, t: i18n.Printer | None = None) -> None:
    """A channel ending in ":control" carries the fabric's machine records
    (runtime/control/), and no session may drain or send on it — a control
    record printed into a session's context is what the control plane
    exists to avoid, and GZCOORD_CHANNEL could otherwise name one
    (2026-09-17)."""
    t = t or en()
    if isinstance(channel, str) and channel.endswith(":control"):
        raise ControlChannel(t("config.control-channel", {"channel": channel}))


def git_toplevel() -> str | None:
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def inbox_root(who: dict) -> str:
    """The working copy the token and integration are read from: the
    checkout this runs in; outside one (a session in the workspace), the
    binding's working copy — found live on architect-cto-01, 2026-09-14,
    when a workspace launch drained nothing; the cwd is the last resort."""
    top = git_toplevel()
    if top:
        return top
    if who.get("working_copy"):
        return who["working_copy"]
    if who.get("bound_working_copy") and os.path.exists(who["bound_working_copy"]):
        return who["bound_working_copy"]
    return os.getcwd()


def watch_can_run(role: str | None) -> bool:
    """The hooks' policy, not the inbox's: whether they remind a session to arm its watch. Only a fabric-launched login (a
    binding with a role) is reminded. The inbox never calls this and a roleless watch does run; the inbox also reads no relay
    section and no CLAUDE_BRIDGE_URL, GZCOORD_CHANNEL (integration_config stays for the control plane, which still has a relay
    until W16), so a project with no relay integration file is reminded like one with it. Three hooks ask it: session-start,
    watch-on-stop (which also needs the context's agent and project) and watch-nudge (through watch-on-stop.integrated). A
    second "configured" rule of their own is how they came to say "not configured" beside an inbox that worked (j927)."""
    return bool(role)
