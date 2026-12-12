"""tools/fabric/control/carrier_plugin.py — `<carrier>-plugin-install`, the signed ACTION that retires this account's user-scope copy of
the carrier's Claude Code plugin (<carrier> is gzcoord.carrier.CARRIER_NAME) once the host's managed settings carry it
(agent-fabric ADR-043 rules 1 and 3, ADR-064; j1359).

WHY IT NO LONGER INSTALLS. The plugin used to be installed per account, at user scope, from a directory the login owns, so a session
could rewrite the bridge its next launch starts (the owner's exception to rule 3, A 2026-12-08). The way out is a root-owned directory
marketplace that the host's managed settings name; with those keys Claude Code loads the plugin from there, takes its options from the
managed `pluginConfigs`, and itself withdraws a user-scope record at session start (read back by fabric-coordinator for j1359,
2026-12-08, claude 2.1.332: operator/docs/live-checks/2026-12-08-channel-plugin-managed-marketplace.md, which lands with the root
side's pull request). So what is left of this action is cleanup, never the
security boundary. The op name and its signing stay: `upgrade fabric` still ends with it, and the operator still sends it.

THE REQUEST has no arguments; nothing in a request names a path or a name. The plugin and marketplace names are the pin's channel_plugin.

THE SEQUENCE, as that login and with no root:
  1. a lock for the account (a second run at once is refused, not queued);
  2. the installed managed settings must carry the plugin (gzcoord.carrier.managed_channel, the launcher's own check): enabled, from a
     directory marketplace that exists. Anything else (absent, unreadable, not enabled, a path that is gone) is "refused", names what
     was found and the operator's reinstall, and changes nothing: a copy that is the only one loading must never be removed;
  3. `claude plugin list --json`: a user-scope entry for the plugin is uninstalled (`claude plugin uninstall --scope user`);
     `claude plugin marketplace list --json`: the marketplace of that name whose directory is THIS account's copy is removed
     (`claude plugin marketplace remove`); an entry pointing anywhere else (the managed directory) is left alone. A list that cannot be
     read is a failure, never "nothing to retire";
  4. ~/.local/share/<carrier>/claude-plugin and the old install's marker are removed;
  5. the plugin list is read back: no user-scope entry for the plugin may remain.

THE REPLY, data["<carrier>-plugin-install"]: status "managed" | "refused" | "failed"; plugin; retired, the list of what this run
removed (empty when nothing was left: running it again is a no-op, which `upgrade fabric` relies on); reason on a refusal or failure. A
failure leaves what the steps before it did; a retry runs the whole sequence again, which every step tolerates."""
from __future__ import annotations

import errno
import fcntl
import json
import os
import shutil
import subprocess
import sys
from typing import Any, Callable

if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from control import carrier_install as ci  # noqa: E402
from control import opsutil as util  # noqa: E402
import managed_settings  # noqa: E402
from gzcoord import carrier as carrier_names  # noqa: E402
from gzcoord.carrier import CARRIER_NAME  # noqa: E402

PLUGIN_OP = f"{CARRIER_NAME}-plugin-install"
ARCHIVE_DIR = "claude-plugin"
# The old install's marker; a file of this name is retired with the directory it described.
MARKER = f"{PLUGIN_OP}.json"
LOCK = f"{PLUGIN_OP}.lock"
CLAUDE_TIMEOUT_S = 60
LIST_TIMEOUT_S = 30
# The longest the action can take: the two lists before, the uninstall and the marketplace remove, and the plugin list read back,
# each at its own bound.
CARRIER_PLUGIN_BUDGET_S = 3 * LIST_TIMEOUT_S + 2 * CLAUDE_TIMEOUT_S + 30
MAX_JSON_BYTES = 4 * 1024 * 1024


def reinstall(root: str, home: str) -> str:
    """The remedy for a host whose managed settings do not carry the plugin: the install line from the engine at
    `root`, with the operator's sha after ADR-045 step D read from the clone in `home`, the account's
    (roots.managed_install_line)."""
    import roots
    line = roots.managed_install_line(root, sha="<main's sha>", home=home)
    return f"the operator reinstalls the host's managed settings ({line})"


def marketplace_dir(home: str) -> str:
    return os.path.join(home, ".local", "share", CARRIER_NAME, ARCHIVE_DIR)


def claude_env(home: str) -> dict[str, str]:
    env = {"HOME": home, "PATH": f"{ci.bin_dir(home)}:/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C.UTF-8"}
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg:
        env["CLAUDE_CONFIG_DIR"] = cfg
    return env


def _refused(reason: str) -> dict:
    return {"status": "refused", "reason": reason}


def _failed(reason: str, retired: list[str] | None = None) -> dict:
    out: dict = {"status": "failed", "reason": reason}
    if retired:
        out["retired"] = retired
    return out


class _Unknown(Exception):
    """What Claude Code holds could not be read: unknown, which is not 'nothing to retire'."""


def plugin_id(cp: dict) -> str:
    return f"{cp['plugin']}@{cp['marketplace']}"


def _json_of(argv: list[str], home: str, run: Callable[..., Any], what: str) -> list:
    claude = os.path.join(ci.bin_dir(home), "claude")
    try:
        r = run([claude, *argv], capture_output=True, encoding="utf-8", errors="replace", timeout=LIST_TIMEOUT_S,
                check=False, stdin=subprocess.DEVNULL, env=claude_env(home))
    except subprocess.TimeoutExpired:
        raise _Unknown(f"`claude {what}` did not answer within {LIST_TIMEOUT_S} s") from None
    except OSError as e:
        raise _Unknown(f"claude could not be run ({ci._oneline(e)})") from None
    if r.returncode != 0:
        raise _Unknown(f"`claude {what}` exited {r.returncode}")
    if len(r.stdout) > MAX_JSON_BYTES:
        raise _Unknown(f"`claude {what}` printed more than 4 MiB")
    try:
        listed = json.loads(r.stdout)
    except ValueError:
        raise _Unknown(f"`claude {what}` printed no JSON") from None
    if not isinstance(listed, list):
        raise _Unknown(f"`claude {what}` printed no list")
    return listed


def user_plugin_listed(home: str, run: Callable[..., Any], cp: dict) -> bool:
    rows = _json_of(["plugin", "list", "--json"], home, run, "plugin list")
    return any(isinstance(p, dict) and p.get("id") == plugin_id(cp) and p.get("scope") == "user" for p in rows)


def user_marketplace_declared(home: str, run: Callable[..., Any], cp: dict) -> bool:
    """Whether the marketplace of the plugin's name is the one this account declared: a directory source that is this account's copy.
    The list says no scope, so the path decides; an entry of that name pointing at the managed directory is never ours to remove."""
    rows = _json_of(["plugin", "marketplace", "list", "--json"], home, run, "plugin marketplace list")
    # Compared as written, never resolved: this account's copy may be a link to the managed directory, and an entry that names that
    # directory itself is the managed one (review F1).
    mine = os.path.abspath(marketplace_dir(home))
    return any(isinstance(m, dict) and m.get("name") == cp["marketplace"] and m.get("source") == "directory"
               and isinstance(m.get("path"), str) and os.path.abspath(m["path"]) == mine for m in rows)


def _claude(argv: list[str], home: str, run: Callable[..., Any]) -> str | None:
    """None when `claude <argv>` exited 0; else one line saying which call failed."""
    shown = " ".join(argv[:3])
    try:
        r = run([os.path.join(ci.bin_dir(home), "claude"), *argv], capture_output=True, encoding="utf-8", errors="replace",
                timeout=CLAUDE_TIMEOUT_S, check=False, stdin=subprocess.DEVNULL, env=claude_env(home))
    except subprocess.TimeoutExpired:
        return f"`claude {shown}` did not finish within {CLAUDE_TIMEOUT_S} s"
    except OSError as e:
        return f"claude could not be run ({ci._oneline(e)})"
    if r.returncode != 0:
        lines = [ln for ln in ((r.stderr or "") + (r.stdout or "")).splitlines() if ln.strip()]
        return f"`claude {shown}` exited {r.returncode}" + (f": {lines[-1][:160]}" if lines else "")
    return None


def _remove(path: str, retired: list[str], label: str, *, tree: bool) -> str | None:
    """None when `path` is gone afterwards (and `label` is added to `retired` if this run removed it); else one line."""
    try:
        if not os.path.lexists(path):
            return None
        # A symlink at the marketplace path is removed as a link: its target is not this action's to delete.
        if tree and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.unlink(path)
    except FileNotFoundError:
        return None
    except OSError as e:
        return f"{path} could not be removed ({errno.errorcode.get(e.errno or 0) or e})"
    retired.append(label)
    return None


def plugin_install(request: Any, root: str | None = None, home: str | None = None, state: str | None = None,
                   run: Callable[..., Any] = subprocess.run, managed_path: str | None = None, **_unused: Any) -> dict:
    a = request.get("args") if isinstance(request, dict) else None
    if not (a is None or a == {}):
        return _refused(f"{PLUGIN_OP} takes no argument: it retires this account's copy of the plugin the host's managed settings carry")
    root = ci._code_root() if root is None else root
    home = os.path.expanduser("~") if home is None else home
    state = util.state_dir() if state is None else state
    # The plugin's name is the pin's to say (runtime/interweave/release.json channel_plugin), the one the managed settings allow and the
    # launcher passes to --channels; spelled here it would drift from them in a release that renames it.
    try:
        with open(os.path.join(root, ci.PIN_REL), encoding="utf-8") as fh:
            cp = managed_settings.channel_plugin(fh.read())
    except (OSError, managed_settings.Failed) as e:
        return _failed(f"the pin names no usable channel_plugin ({ci._oneline(e)})")
    carried, why = carrier_names.managed_channel(cp["plugin"], cp["marketplace"], managed_path)
    if not carried:
        return _refused(f"the host's managed settings do not carry {plugin_id(cp)} ({why}); nothing was changed — {reinstall(root, home)}")
    try:
        os.makedirs(state, mode=0o700, exist_ok=True)
        lock_fd = os.open(os.path.join(state, LOCK), os.O_WRONLY | os.O_CREAT, 0o600)
    except OSError as e:
        return _failed(f"the state directory cannot be prepared ({errno.errorcode.get(e.errno or 0) or e})")
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return _refused(f"another {PLUGIN_OP} is running on this account")
        return _retire(cp, state, home, run)
    finally:
        os.close(lock_fd)


def _retire(cp: dict, state: str, home: str, run: Callable[..., Any]) -> dict:
    pid = plugin_id(cp)
    ok = {"status": "managed", "plugin": pid}
    claude = os.path.join(ci.bin_dir(home), "claude")
    if not os.path.isfile(claude):
        return _failed(f"claude is not installed for this account ({claude} is missing); nothing was changed")
    retired: list[str] = []
    try:
        listed = user_plugin_listed(home, run, cp)
        declared = user_marketplace_declared(home, run, cp)
    except _Unknown as e:
        return _failed(f"what Claude Code holds for {pid} is not known ({e}); nothing was changed")
    if listed:
        failed = _claude(["plugin", "uninstall", pid, "--scope", "user"], home, run)
        if failed:
            return _failed(failed, retired)
        retired.append("user-scope plugin")
    if declared:
        failed = _claude(["plugin", "marketplace", "remove", cp["marketplace"]], home, run)
        if failed:
            return _failed(failed, retired)
        retired.append("user marketplace")
    # After the marketplace entry: a listing that still named a directory the install had deleted would be a broken one.
    for path, label, tree in ((marketplace_dir(home), "marketplace directory", True), (os.path.join(state, MARKER), "install marker", False)):
        failed = _remove(path, retired, label, tree=tree)
        if failed:
            return _failed(failed, retired)
    try:
        if user_plugin_listed(home, run, cp):
            return _failed(f"Claude Code still lists {pid} at user scope after the uninstall", retired)
    except _Unknown as e:
        return _failed(f"the plugin was retired but what Claude Code holds is not known ({e})", retired)
    return {**ok, "retired": retired}
