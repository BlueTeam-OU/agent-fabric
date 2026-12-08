"""tools/fabric/control/carrier_plugin.py — `<carrier>-plugin-install`, the signed ACTION that installs the carrier's Claude Code
plugin (<carrier> is gzcoord.carrier.CARRIER_NAME) on this account, so a Claude Code session receives the control and data plane
over the carrier's channel and not only through the inbox watch (agent-fabric ADR-043 rule 1, ADR-064).

THE SOURCE is the pinned release archive, fetched, size- and SHA-256-checked and minisign-verified by carrier_install's own
fetch_and_unpack (the same pin, runtime/<carrier>/release.json, never a checkout build), under the host's download lease. The archive
carries the plugin as `claude-plugin/`, a Claude Code marketplace holding the plugin (both named by the pin's channel_plugin).

THE REQUEST has no arguments: the release is the pin's `current`, the options are the account's roster profile and the `claude`
endpoint (roster.CLAUDE_ENDPOINT), and nothing in a request names a url, a digest or a path.

THE SEQUENCE, as that login and with no root:
  1. a lock for the account (a second install at once is refused, not queued);
  2. "current", nothing downloaded: the marker names this release and digest, and `claude plugin list --json` shows the plugin
     enabled at user scope on the pinned version, loading from the marketplace directory below, and the user settings hold exactly
     the two options. A list that cannot be read is a failure, never "not installed";
  3. otherwise the archive is fetched (step 3 of carrier_install), the marketplace's manifest and the plugin's version must be the
     pinned release's, and its bridge an executable file;
  4. the marketplace is put whole in ~/.local/share/<carrier>/claude-plugin by rename (Claude Code loads a directory marketplace
     in place, so this directory is where the plugin lives and must outlive the install);
  5. `claude plugin marketplace add`, `claude plugin install <plugin> --scope user --config profile=P --config endpoint=E` (which
     also rewrites the options of an installed plugin), `claude plugin enable` when it is disabled, and `claude plugin update` when its
     recorded version is not the pinned one (a directory marketplace loads the new files in place but keeps the old version until then);
  6. the state is read back as in step 2 and only then is the marker written, by rename.

THE REPLY, data["<carrier>-plugin-install"]: status "installed" | "current" | "refused" | "failed"; version; sha256 (the pin's, the
verified archive's when installed); options {profile, endpoint}; reason on a refusal or failure. A failure after step 4 leaves the
marketplace directory on the new release and no marker: a retry runs the whole sequence again, which every step tolerates."""
from __future__ import annotations

import errno
import fcntl
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any, Callable

if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from control import carrier_install as ci  # noqa: E402
from control import opsutil as util  # noqa: E402
import managed_settings  # noqa: E402
from control.gateway import PinError, _fsync_dir, download  # noqa: E402
from control.upgrade import LEASE_HELD, LeaseRefused, hold_lease  # noqa: E402
from gzcoord.carrier import CARRIER_NAME  # noqa: E402
from gzcoord.carrier.roster import CLAUDE_ENDPOINT  # noqa: E402

PLUGIN_OP = f"{CARRIER_NAME}-plugin-install"
ARCHIVE_DIR = "claude-plugin"
MARKER = f"{PLUGIN_OP}.json"
LOCK = f"{PLUGIN_OP}.lock"
WORK = PLUGIN_OP
CLAUDE_TIMEOUT_S = 60
LIST_TIMEOUT_S = 30
# The longest the action can take: the lock, the lease and download of carrier_install, the extraction, then the worst case of
# _install's sequence: four claude calls (marketplace add, install, enable, update) and four lists (the state read first and the
# read-back after install, enable and update), each at its own bound.
CARRIER_PLUGIN_BUDGET_S = (ci.LEASE_WAIT_S + ci.LEASE_GRACE_S + ci.DOWNLOAD_TIMEOUT_S + ci.EXTRACT_BUDGET_S + 4 * CLAUDE_TIMEOUT_S + 4 * LIST_TIMEOUT_S + 30)
MAX_JSON_BYTES = 4 * 1024 * 1024


def marketplace_dir(home: str) -> str:
    return os.path.join(home, ".local", "share", CARRIER_NAME, ARCHIVE_DIR)


def config_dir(home: str, environ: Any = None) -> str:
    """Where Claude Code keeps the user settings: the launcher's own rule (CLAUDE_CONFIG_DIR, else ~/.claude)."""
    cfg = (os.environ if environ is None else environ).get("CLAUDE_CONFIG_DIR")
    return cfg if cfg else os.path.join(home, ".claude")


def claude_env(home: str) -> dict[str, str]:
    env = {"HOME": home, "PATH": f"{ci.bin_dir(home)}:/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C.UTF-8"}
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg:
        env["CLAUDE_CONFIG_DIR"] = cfg
    return env


def _read_json(path: str) -> Any:
    with open(path, "rb") as fh:
        raw = fh.read(MAX_JSON_BYTES + 1)
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("larger than 4 MiB")
    return json.loads(raw.decode("utf-8"))


def _refused(reason: str) -> dict:
    return {"status": "refused", "reason": reason}


def _failed(version: str | None, reason: str) -> dict:
    out: dict = {"status": "failed", "reason": reason}
    if version:
        out["version"] = version
    return out


class _Unknown(Exception):
    """What is installed could not be read: unknown, which is not 'absent'."""


def plugin_id(cp: dict) -> str:
    return f"{cp['plugin']}@{cp['marketplace']}"


def read_state(home: str, run: Callable[..., Any], options: dict[str, str], cp: dict) -> dict:
    """What Claude Code holds for the plugin: {"installed": bool, "version", "enabled", "scope", "from", "options_ok"}.
    _Unknown when `claude plugin list --json` or the settings cannot be read, so a broken claude is never an install to repeat."""
    claude = os.path.join(ci.bin_dir(home), "claude")
    try:
        r = run([claude, "plugin", "list", "--json"], capture_output=True, encoding="utf-8", errors="replace", timeout=LIST_TIMEOUT_S,
                check=False, stdin=subprocess.DEVNULL, env=claude_env(home))
    except subprocess.TimeoutExpired:
        raise _Unknown(f"`claude plugin list` did not answer within {LIST_TIMEOUT_S} s") from None
    except OSError as e:
        raise _Unknown(f"claude could not be run ({ci._oneline(e)})") from None
    if r.returncode != 0:
        raise _Unknown(f"`claude plugin list` exited {r.returncode}")
    try:
        listed = json.loads(r.stdout)
    except ValueError:
        raise _Unknown("`claude plugin list --json` printed no JSON") from None
    if not isinstance(listed, list):
        raise _Unknown("`claude plugin list --json` printed no list")
    mine = [p for p in listed if isinstance(p, dict) and p.get("id") == plugin_id(cp) and p.get("scope") == "user"]
    if not mine:
        return {"installed": False}
    plugin = mine[0]
    settings_path = os.path.join(config_dir(home), "settings.json")
    try:
        settings = _read_json(settings_path)
    except (OSError, ValueError) as e:
        raise _Unknown(f"the user settings cannot be read ({ci._oneline(e)})") from None
    cfg = settings.get("pluginConfigs") if isinstance(settings, dict) else None
    held = (cfg.get(plugin_id(cp)) or {}).get("options") if isinstance(cfg, dict) and isinstance(cfg.get(plugin_id(cp)), dict) else None
    return {"installed": True, "version": plugin.get("version"), "enabled": plugin.get("enabled") is True,
            "from": plugin.get("readFromFolder"), "options_ok": isinstance(held, dict) and all(held.get(k) == v for k, v in options.items())}


def is_current(state: dict, version: str, home: str, cp: dict) -> bool:
    return bool(state.get("installed") and state.get("enabled") and state.get("version") == version and state.get("options_ok")
                and state.get("from") == os.path.join(marketplace_dir(home), cp["plugin"]))


def _read_marker(state: str) -> dict | None:
    try:
        m = _read_json(os.path.join(state, MARKER))
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) else None


def _write_marker(state: str, marker: dict) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{MARKER}.", dir=state)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(marker, fh, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.rename(tmp, os.path.join(state, MARKER))
        _fsync_dir(state)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def judge_tree(tree: str, version: str, cp: dict) -> str | None:
    """Why the extracted archive is not the plugin the pin names, or None."""
    src = os.path.join(tree, ARCHIVE_DIR)
    try:
        market = _read_json(os.path.join(src, ".claude-plugin", "marketplace.json"))
        plugin = _read_json(os.path.join(src, cp["plugin"], ".claude-plugin", "plugin.json"))
        bridge = os.lstat(os.path.join(src, cp["plugin"], "bin", "claude-channel"))
    except (OSError, ValueError) as e:
        return f"the archive has no usable {ARCHIVE_DIR}/ ({ci._oneline(e)})"
    if not (isinstance(market, dict) and market.get("name") == cp["marketplace"]):
        return f"the archive's marketplace is not named {cp['marketplace']}"
    if not (isinstance(plugin, dict) and plugin.get("name") == cp["plugin"]):
        return f"the archive's plugin is not named {cp['plugin']}"
    if plugin.get("version") != version:
        return f"the archive's plugin says version {json.dumps(plugin.get('version'))[:40]}, the pin says {version}"
    if not (stat.S_ISREG(bridge.st_mode) and bridge.st_mode & 0o100):
        return "the archive's bridge (bin/claude-channel) is not an executable file"
    return None


def place(tree: str, home: str) -> None:
    """The marketplace into its stable directory, by rename: a reader sees the old tree or the new, never a half."""
    dest = marketplace_dir(home)
    parent = os.path.dirname(dest)
    os.makedirs(parent, mode=0o700, exist_ok=True)
    stage = f"{dest}.new.{os.getpid()}"
    old = f"{dest}.old.{os.getpid()}"
    shutil.rmtree(stage, ignore_errors=True)
    shutil.copytree(os.path.join(tree, ARCHIVE_DIR), stage, symlinks=True)
    try:
        if os.path.lexists(dest):
            os.rename(dest, old)
        os.rename(stage, dest)
    except OSError:
        if os.path.lexists(old) and not os.path.lexists(dest):
            os.rename(old, dest)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    _fsync_dir(parent)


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


def plugin_install(request: Any, root: str | None = None, home: str | None = None, state: str | None = None,
                   fetch: Callable[..., tuple[int, str]] = download, run: Callable[..., Any] = subprocess.run,
                   token: Callable[[str], str | None] | None = None, machine: str | None = None,
                   lease: Callable[..., Any] = hold_lease, **_unused: Any) -> dict:
    a = request.get("args") if isinstance(request, dict) else None
    if not (a is None or a == {}):
        return _refused(f"{PLUGIN_OP} takes no argument: it installs the plugin of the release the reviewed pin names")
    root = ci._code_root() if root is None else root
    home = os.path.expanduser("~") if home is None else home
    state = util.state_dir() if state is None else state
    try:
        pin = ci.load_pin(root)
        version, build = ci.pinned_build(pin, machine)
    except PinError as e:
        return _failed(None, str(e))
    except ci.InstallError as e:
        return _refused(str(e))
    unsigned = ci.unsigned_reason(version, pin["releases"][version])
    if unsigned:
        return _refused(unsigned)
    # The plugin's name is the pin's to say (runtime/interweave/release.json channel_plugin), the one the managed settings allow and the
    # launcher passes to --channels; spelled here it would drift from them in a release that renames it.
    try:
        with open(os.path.join(root, ci.PIN_REL), encoding="utf-8") as fh:
            cp = managed_settings.channel_plugin(fh.read())
    except (OSError, managed_settings.Failed) as e:
        return _failed(version, f"the pin names no usable channel_plugin ({ci._oneline(e)})")
    try:
        options = {"profile": ci.roster_profile(root), "endpoint": CLAUDE_ENDPOINT}
    except ci.InstallError as e:
        return _failed(version, str(e))
    try:
        os.makedirs(state, mode=0o700, exist_ok=True)
        lock_fd = os.open(os.path.join(state, LOCK), os.O_WRONLY | os.O_CREAT, 0o600)
    except OSError as e:
        return _failed(version, f"the state directory cannot be prepared ({errno.errorcode.get(e.errno or 0) or e})")
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return _refused(f"another {PLUGIN_OP} is running on this account")
        return _install(version, pin["releases"][version], build, options, cp, state, home, root, fetch, run, token, lease)
    finally:
        os.close(lock_fd)


def _install(version: str, release: dict, build: dict, options: dict[str, str], cp: dict, state: str, home: str, root: str,
             fetch: Callable[..., tuple[int, str]], run: Callable[..., Any], token: Callable[[str], str | None] | None,
             lease: Callable[..., Any]) -> dict:
    pid = plugin_id(cp)
    ok = {"version": version, "sha256": build["sha256"], "options": options, "plugin": pid}
    if not os.path.isfile(os.path.join(ci.bin_dir(home), "claude")):
        return _failed(version, f"claude is not installed for this account ({os.path.join(ci.bin_dir(home), 'claude')} is missing)")
    marker = _read_marker(state)
    try:
        seen = read_state(home, run, options, cp)
    except _Unknown as e:
        return _failed(version, f"what Claude Code holds for {pid} is not known ({e}); nothing was changed")
    if (marker and marker.get("version") == version and marker.get("sha256") == build["sha256"] and marker.get("options") == options and marker.get("plugin") == pid
            and is_current(seen, version, home, cp)):
        return {"status": "current", **ok}
    work = os.path.join(state, WORK)
    shutil.rmtree(work, ignore_errors=True)
    if token is None:
        from gzcoord.inbox_parts.tokens import synced_var
        token = lambda name: synced_var(name, home)   # noqa: E731
    tok = token("GH_TOKEN")
    if not tok:
        return _failed(version, "no GH_TOKEN is synced for this account (fabric-secrets sync): the release asset needs one")
    tree_dir = os.path.join(work, "tree")
    try:
        os.makedirs(tree_dir, mode=0o700)
    except OSError as e:
        return _failed(version, f"the install directories cannot be prepared ({ci._why(e, tok)})")
    try:
        try:
            turn = lease(root, wait_s=ci.LEASE_WAIT_S, name=ci.DOWNLOAD_LEASE)
        except LeaseRefused as e:
            return _failed(version, f"the host's download lease stayed held for {ci.LEASE_WAIT_S} s; nothing was fetched — run it again"
                           if e.code == LEASE_HELD else f"the host's download queue is unavailable ({e.line[:160]}); nothing was fetched")
        try:
            tree = ci.fetch_and_unpack(release, build, tok, tree_dir, fetch)
        except ci.InstallError as e:
            return _failed(version, str(e))
        finally:
            turn.release()
        bad = judge_tree(tree, version, cp)
        if bad:
            return _failed(version, f"{bad}; nothing was installed")
        try:
            place(tree, home)
        except OSError as e:
            return _failed(version, f"the marketplace could not be put in {marketplace_dir(home)} ({ci._why(e, tok)})")
        steps = [["plugin", "marketplace", "add", marketplace_dir(home)],
                 ["plugin", "install", pid, "--scope", "user", *[x for k, v in options.items() for x in ("--config", f"{k}={v}")]]]
        for argv in steps:
            failed = _claude(argv, home, run)
            if failed:
                return _failed(version, failed)
        try:
            after = read_state(home, run, options, cp)
            if after.get("installed") and not after.get("enabled"):
                # `install` of a plugin that is installed and disabled rewrites its options and leaves it disabled.
                failed = _claude(["plugin", "enable", pid, "--scope", "user"], home, run)
                if failed:
                    return _failed(version, failed)
                after = read_state(home, run, options, cp)
            if after.get("installed") and after.get("version") != version:
                # An installed plugin of a directory marketplace loads the new files in place but keeps its recorded version until updated.
                failed = _claude(["plugin", "update", pid, "--scope", "user"], home, run)
                if failed:
                    return _failed(version, failed)
                after = read_state(home, run, options, cp)
        except _Unknown as e:
            return _failed(version, f"the plugin was installed but what Claude Code holds is not known ({e}); no marker was written")
        if not is_current(after, version, home, cp):
            return _failed(version, "Claude Code does not show the plugin enabled at user scope on the pinned version with the two options "
                           f"({json.dumps({k: after.get(k) for k in ('installed', 'version', 'enabled', 'options_ok')})}); no marker was written")
        try:
            _write_marker(state, {"version": version, "tag": release["tag"], "sha256": build["sha256"], "options": options, "plugin": pid})
        except OSError as e:
            return _failed(version, f"the plugin is installed but could not be recorded ({ci._why(e, tok)}); a retry installs it again")
        return {"status": "installed", **ok}
    finally:
        try:
            shutil.rmtree(work)
        except FileNotFoundError:
            pass
        except OSError as e:
            print(f"{PLUGIN_OP}: could not remove {work} ({errno.errorcode.get(e.errno or 0) or e})", file=sys.stderr)
