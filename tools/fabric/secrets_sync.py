#!/usr/bin/env python3
"""tools/fabric/secrets_sync.py — an identity's secrets, from its own store
(ADR-038), into the places the tools read them. Runs AS THE ACCOUNT, behind
`fabric-secrets sync|status`.

    fabric-secrets sync [--force] [--json] [--quiet] [--no-pull]
                                  pull this login's store, apply it (--quiet:
                                  one line, only when something is missing
                                  or failed; --no-pull: apply it as it is,
                                  once, right after `store take-bundle` — a
                                  new account has no key to pull with yet)
    fabric-secrets status [--json] [--quiet]
                                  what is present, missing, applied; and
                                  each store (its own, each child's mirror)
                                  that refused a commit or has no trusted
                                  base (ADR-042), which is NOT OK (exit 1)

The store is this login's pass-format repository (secret_store.py). sync
writes
    ~/.config/agent-fabric/secrets.env   (0600) — the string secrets, read
                                         from the file by the tools that need
                                         one and never sourced by a shell:
                                         OPENROUTER_API_KEY, GH_TOKEN,
                                         CLAUDE_BRIDGE_AUTH_TOKEN, and the
                                         registry's per-agent names but
                                         STORE_ONLY's, which a tool
                                         decrypts itself when it needs one
    ~/.config/agent-fabric/clients/<client>.env
                                         (0600, dir 0700) — a client's credentials, the store's
                                         client/<client>/<NAME> entries (ADR-038 rule 10), one file
                                         per client, never in secrets.env or env.sh; a file of a
                                         client the store no longer holds is removed, an entry of a
                                         client projects/clients.json does not list is reported by
                                         path (`unrecognised`) and written nowhere
    ~/.config/agent-fabric/env.sh        (0600) — only the names the registry
                                         marks `plain_env`: values that are
                                         the login's, not secrets
    /run/user/<uid>/agent-fabric/gateway/chatgpt-signin.json
                                         (0600, tmpfs) — CODEX_CHATGPT_ACCESS_TOKEN and
                                         CODEX_CHATGPT_ACCOUNT_ID as {"access_token", "account_id"},
                                         for the Codex review (ADR-053 rule 8; chatgpt_signin.py):
                                         agents only, removed when the store holds neither, or
                                         either is not what the backend takes; never in
                                         secrets.env or env.sh
    /run/user/<uid>/agent-fabric/gateway/claude-subscription.token
                                         (0600, tmpfs) — CLAUDE_CODE_OAUTH_TOKEN
                                         again, for the gateway to read per
                                         request (gateway_token.py): a changed
                                         token is a new file, so an account
                                         switch needs no restart. Removed when
                                         the store holds none. A login without
                                         that directory, or a sandbox HOME, is
                                         skipped, said, and sync still succeeds.
    ~/.bashrc                            one marked line sourcing env.sh
    gh's own configuration               GH_TOKEN, by `gh auth login
                                         --with-token`, so gh needs nothing
                                         in the environment
    ~/.gitconfig                         user.name/email, signing key and
                                         program (strings; the key material
                                         stays in the keyring). The program
                                         (GIT_GPG_PROGRAM) is an optional
                                         override, written only when it is an
                                         executable on this host
    ~/.ssh/id_ed25519(.pub)              only when absent; --force replaces
It applies whatever the store holds, and refuses when the store's
AGENT_LOGIN is not this login — location and configuration never decide
who an agent is, the login does. The names it REQUIRES are the login's
kind's (runtime/hosts/registry.json `kinds`, ADR-044): every name above
for an agent (GIT_GPG_PROGRAM excepted: optional), only its identity and CLAUDE_BRIDGE_AUTH_TOKEN for a human
(HUMAN_NAMES); an agent's names in a human's store are `withheld` — never
applied, and status and sync fail on them.

The contract (ADR-038 §5 rule 7), frozen when this moved from the bash
heredoc and its Doppler reader retired: the exit codes — 0 applied, 1
unreadable, 2 applied with required names missing (or gh refusing
GH_TOKEN, the login's kind unreadable, an agent's names withheld from a
human, or a client's entry that could not be applied, named by its path in `error`), 3 the store names another login and nothing is applied; the JSON report's `error` and
`missing`, which the control agent reads (tools/fabric/control/secrets.py);
the `--quiet` line on stderr, which moveto's shell entry shows. status
exits 0 or 1; its JSON lists `refused` and `no_trusted_base` per store
("store": "own" or the child's agent id; a base's "state" is "no base" or
"unreadable", as fabric-ctl keys names it).

An agent's own entries — a name the fabric does not reserve
(secretstore/reserved.py), which `fabric-secrets store set` took — are
reported as `own` (names; the text says "own: N") and written nowhere:
fabric-secret-run decrypts one for one command. `unexpected` is left for a
reserved name nothing applies.

Nothing here prints a secret value: names, presence, ages and modes only.
"""
from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
import pwd
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", ".."))
MARKER = "# agent-fabric secrets"
# The names, and which are reserved, are secretstore/reserved.py's: set and
# rm refuse exactly the names this applies or reports as known.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatgpt_signin  # noqa: E402
import gateway_token  # noqa: E402
import roots  # noqa: E402
from secretstore.core import CLIENT_RE, StoreError  # noqa: E402
from secretstore.entries import client_entries, client_strays, client_values  # noqa: E402
from secretstore.trust import operator_clients  # noqa: E402
from secretstore.reserved import (  # noqa: E402
    ENV_NAMES, GIT_NAMES, STORE_ONLY, CODEX_NAMES, ALL_NAMES, RegistryUnreadable, registry_agent_env, reserved,
)
USAGE = "usage: fabric-secrets sync [--force] [--json] [--quiet] [--no-pull] | status [--json] | store …"


def login() -> str:
    return pwd.getpwuid(os.getuid()).pw_name


def home() -> str:
    return os.environ.get("HOME") or pwd.getpwuid(os.getuid()).pw_dir


def env_file() -> str:
    return os.path.join(home(), ".config", "agent-fabric", "secrets.env")


def shell_env_file() -> str:
    return os.path.join(home(), ".config", "agent-fabric", "env.sh")


def store_path() -> str:
    return os.environ.get("AGENT_FABRIC_SECRET_STORE") or os.path.join(home(), ".local", "share", "agent-fabric", "secrets")


# Where the gateway's token file lives, from where its path is checked and how the filesystem is told: a test names a
# scratch directory.
GATEWAY_RUNTIME_ROOT = gateway_token.RUNTIME_ROOT
GATEWAY_CHECK_FROM = os.sep
GATEWAY_FS_OF = gateway_token.filesystem_of


def home_is_login_home() -> bool:
    """A sync under a HOME that is not the login's own is a sandbox (a test, a one-off): it must not write, or remove,
    the running login's gateway token file."""
    try:
        return os.path.realpath(home()) == os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
    except KeyError:
        return False


def apply_gateway_token(values: dict[str, str]) -> tuple[str | None, str | None]:
    """(applied, skipped): one line each, or None. The token file follows the store: written when it holds
    CLAUDE_CODE_OAUTH_TOKEN, removed when it holds none. Never fatal and never carrying the token: a login that
    runs no gateway has nothing to fail for, and the report says what was not done."""
    what = "CLAUDE_CODE_OAUTH_TOKEN into the gateway token file"
    if not home_is_login_home():
        return None, f"{what} (HOME is not the login's home: a sandbox)"
    uid = os.getuid()
    try:
        if values.get("CLAUDE_CODE_OAUTH_TOKEN"):
            done = gateway_token.write(values["CLAUDE_CODE_OAUTH_TOKEN"], uid, GATEWAY_RUNTIME_ROOT, GATEWAY_FS_OF, GATEWAY_CHECK_FROM)
            return (what if done == "written" else None), None
        done = gateway_token.remove(uid, GATEWAY_RUNTIME_ROOT)
        return ("the gateway token file removed: the store holds no CLAUDE_CODE_OAUTH_TOKEN" if done == "removed" else None), None
    except (gateway_token.TokenFileError, OSError) as e:
        return None, f"{what} ({e})"


def apply_signin_file(values: dict[str, str], human: bool) -> tuple[str | None, str | None]:
    """(applied, skipped): one line each, or None. The Codex review's synced sign-in follows the store like the gateway
    token does: written, whole and by a new file, when it holds both CODEX_CHATGPT_ACCESS_TOKEN and
    CODEX_CHATGPT_ACCOUNT_ID and they are what the backend takes (chatgpt_signin.checked); removed when it holds
    neither, or one, or a malformed pair: a login must refuse the review, naming why, never send half a sign-in.
    A human login runs no review. Never fatal and never carrying a value."""
    what = "CODEX_CHATGPT_* into the Codex sign-in file"
    if human:
        return None, None
    if not home_is_login_home():
        return None, f"{what} (HOME is not the login's home: a sandbox)"
    uid, name = os.getuid(), gateway_token.SIGNIN_NAME
    access, account = values.get(CODEX_NAMES[0]), values.get(CODEX_NAMES[1])
    try:
        if access and account:
            try:
                chatgpt_signin.checked(access, account, "the store's CODEX_CHATGPT_* entries")
            except chatgpt_signin.Refused as e:
                gateway_token.remove(uid, GATEWAY_RUNTIME_ROOT, name)
                return None, f"{what} (not applied, and the file removed: {e})"
            done = gateway_token.write(chatgpt_signin.synced_text(access, account), uid, GATEWAY_RUNTIME_ROOT, GATEWAY_FS_OF,
                                       GATEWAY_CHECK_FROM, name=name)
            return (what if done == "written" else None), None
        done = gateway_token.remove(uid, GATEWAY_RUNTIME_ROOT, name)
        if access or account:
            return None, f"{what} (the store holds only one of the two: the file removed)"
        return ("the Codex sign-in file removed: the store holds no CODEX_CHATGPT_* entry" if done == "removed" else None), None
    except (gateway_token.TokenFileError, OSError) as e:
        return None, f"{what} ({e})"


def project_agent_env(root: str | None = None) -> list[str]:
    """Names the registry declares as per-agent environment — fabric-wide
    (top-level `agent_env`) or per project (`projects.<id>.agent_env`):
    secrets a script reads directly (OPENAI_API_KEY), or values that
    belong to the login rather than to a clone — a project's per-login port
    offset, whose per-clone home (a table keyed by the clone's basename)
    stopped meaning anything once every clone was named after its project.
    Exported when the store has them; their absence is never a missing name."""
    try:
        declared = registry_agent_env(root)
    except RegistryUnreadable:
        return []
    # Fabric-wide names first (registry top-level agent_env), then each project's.
    # CODEX_NAMES are applied into a token file only: a registry that declares them must not export them (secrets.env, env.sh).
    return [n for n in declared if n not in ENV_NAMES and n not in STORE_ONLY and n not in CODEX_NAMES]


# What a human login's work needs (ADR-044 rule 3): who it is, and the
# relay credential its reads and its messages use. No session, so none of
# an agent's keys, git identity or SSH key.
HUMAN_NAMES = ["AGENT_LOGIN", "AGENT_HOST", "CLAUDE_BRIDGE_AUTH_TOKEN"]
# gpg.program is the account's own signing shim, which bootstrap writes per
# working copy (ADR-057 rule 2); a store entry for it is an optional override,
# never required, so a store without one (or one sync just cleaned) is complete.
REQUIRED_NAMES = [n for n in ALL_NAMES if n != "GIT_GPG_PROGRAM"]


def required_names() -> tuple[list[str], str | None]:
    """The names this login's store must hold, by its kind in the hosts
    registry (ADR-044 rule 1: a login `kinds` does not name is an agent).
    A registry that cannot be read, or a kind that is neither, is no
    answer: the agent's names are judged, and the error is said, so a
    human is never taken for an agent quietly, nor the reverse."""
    path = roots.hosts_registry()
    try:
        with open(path, encoding="utf-8") as fh:
            reg = json.load(fh)
    except (OSError, ValueError) as e:
        return REQUIRED_NAMES, f"this login's kind could not be read ({path}: {e.__class__.__name__})"
    kinds = (reg.get("kinds") or {}) if isinstance(reg, dict) else None
    kind = kinds.get(login(), "agent") if isinstance(kinds, dict) else None
    if kind == "human":
        return HUMAN_NAMES, None
    if kind == "agent":
        return REQUIRED_NAMES, None
    return REQUIRED_NAMES, f"this login's kind could not be read ({path}: kinds is not a table of agent or human)"


def withheld_names(required: list[str], held, optional: list[str]) -> list[str]:
    """An agent's names in a human's store (ADR-044 rules 2-3: a human
    holds what its work needs): never applied, and said, so status fails
    where it would otherwise call the store complete (#118, Codex). For an
    agent, none."""
    if required is not HUMAN_NAMES:
        return []
    return [n for n in ALL_NAMES + optional if n in held and n not in HUMAN_NAMES]


def own_and_unexpected(names, known: list[str], root: str | None = None) -> tuple[list[str], list[str]]:
    """Of the names the fabric does not apply, the agent's own (not
    reserved: set, rm and fabric-secret-run take them) and the unexpected
    (a reserved name nothing applies, CLAUDE_X or FABRIC_X, or one whose
    standing the registry could not tell). Names only; never written."""
    own, unexpected = [], []
    for n in sorted(x for x in names if x not in known):
        try:
            (unexpected if reserved(n, root) else own).append(n)
        except RegistryUnreadable:
            unexpected.append(n)
    return own, unexpected


def plain_env_names(root: str | None = None) -> list[str]:
    """The per-agent names the registry marks `plain_env` — fabric-wide or
    per project — the only ones a shell may carry. Everything else synced is
    a secret, read from secrets.env by the tool that needs it: a name nobody
    marked is never exported, so a new secret is safe by default."""
    try:
        reg = json.load(open(roots.projects_registry(root or None), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    names: list[str] = []
    for holder in [reg, *((reg.get("projects") or {}).values())]:
        for n in (holder.get("plain_env") or []):
            if n not in names and n not in ENV_NAMES and n not in STORE_ONLY and n not in CODEX_NAMES:
                names.append(n)
    return names


def load_store():
    spec = importlib.util.spec_from_file_location("fabric_secret_store", os.path.join(ROOT, "tools", "fabric", "secret_store.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# A decoder's message quotes the bytes it could not read, which may be a
# value's: said by its class only, wherever the store's error is reported.
NOT_TEXT = "store: a value is not UTF-8 text"


def fetch_names() -> tuple[list[str] | None, str | None]:
    try:
        return load_store().names(), None
    except UnicodeError:
        return None, NOT_TEXT
    except Exception as e:  # noqa: BLE001 — reported as the store's error, never a value
        return None, f"store: {e}"


def fetch_values(pull: bool = True) -> tuple[dict[str, str] | None, str | None]:
    # A pull that fails is an error, not a note: a stale copy would be
    # applied as if it were the store, and the sync would say applied.
    # Skipped only when asked: the copy was just taken from the parent's
    # bundle, and the key to pull with is what this sync writes.
    # Only the names sync applies are decrypted: an agent's own entries are
    # listed by name (fetch_names) and never read here, so one holding
    # bytes that are not text cannot stop the sync (review of the
    # own-secrets PR). STORE_ONLY is never applied, so never decrypted.
    try:
        st = load_store()
        if pull:
            st.pull()
        return st.values(only=ALL_NAMES + project_agent_env() + CODEX_NAMES), None
    except UnicodeError:
        return None, NOT_TEXT
    except Exception as e:  # noqa: BLE001 — the store's error, never a value
        return None, f"store: {e}"


def fetch_verification() -> tuple[list[dict], list[dict], str | None]:
    """The last refused commit of the own store and of each child's mirror
    (ADR-042 rule 5), and every one of them with no trusted base, each
    named. Either reading that fails is said, never an empty list: status
    read clean whenever it could not look (review of #94)."""
    try:
        st = load_store()
        return st.refusals(), st.bases(), None
    except Exception as e:  # noqa: BLE001 — said as the error; names and paths only, never a value
        return [], [], f"the stores' refusals and trusted bases could not be read: {e}"


def fetch_relay() -> tuple[dict | None, str | None]:
    """(the parent's last relay cycle, as `{"at", "attention"}`, or None on an account whose cycle never wrote one; an
    error). A report that cannot be read is said, never taken for a clean one."""
    try:
        from secretstore import relay
        doc = relay.read_report()
        if doc is None:
            return None, None
        late = relay.stale_line(doc["at"], datetime.now(timezone.utc))
        return {"at": doc["at"], "attention": relay.attention(doc) + ([late] if late else [])}, None
    except Exception as e:  # noqa: BLE001 — the report's error, names and ids only
        return None, f"the relay's report could not be read: {e}"


def clients_file_dir() -> str:
    return os.path.join(os.path.dirname(env_file()), "clients")


def listed_clients() -> tuple[set[str] | None, str | None]:
    """The keys of projects/clients.json at the operator's main, read as the verifier reads them (trust.operator_clients).
    Unknown is unknown: a main that cannot be read says so, and sync then writes and removes no client file, rather
    than treat every client as gone."""
    try:
        return operator_clients(), None
    except StoreError as e:
        return None, str(e)


def fetch_clients() -> tuple[dict[str, list[str]], list[str], str | None]:
    """(the client entries by client, the paths under client/ that are none, an error). Names and paths only."""
    try:
        return client_entries(store_path()), client_strays(store_path()), None
    except Exception as e:  # noqa: BLE001 — reported as the store's error, never a value
        return {}, [], f"store: {e}"


def classify_clients(held: dict[str, list[str]], strays: list[str]) -> tuple[dict[str, list[str]], list[str], str | None]:
    """(the entries of clients clients.json lists, the paths of everything else, an error when the list is unknown)."""
    if not held:
        return {}, list(strays), None
    listed, err = listed_clients()
    if listed is None:
        return {}, list(strays), err
    known = {c: n for c, n in held.items() if c in listed}
    other = [f"client/{c}/{n}.gpg" for c, names in held.items() if c not in listed for n in names]
    return known, sorted(other + strays), None


def write_client_files(known: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    """clients/<client>.env for each client the store holds, 0600, and none for a client it does not. Returns the
    names written as `client/<client>/<NAME>` and the errors. A value that does not decrypt or is not UTF-8 text
    leaves that client's file as it was and is reported by its path; the other clients, and the rest of a sync, go on:
    one bad entry must not cut a login off from its gh token, git identity and ssh key."""
    d, applied, errors = clients_file_dir(), [], []
    for client, names in sorted(known.items()):
        try:
            vals = client_values(client, store_path())
        except Exception as e:  # noqa: BLE001 — the store's error, never a value
            errors.append(f"store: {e}")
            continue
        lines = [f"{MARKER}: client {client}, written by fabric-secrets sync, {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}; do not edit"]
        lines += [f"export {n}={shlex.quote(vals[n])}" for n in names if n in vals]
        write_private(os.path.join(d, f"{client}.env"), "\n".join(lines) + "\n", 0o600)
        applied += [f"client/{client}/{n}" for n in names if n in vals]
    with contextlib.suppress(FileNotFoundError):
        for f in os.listdir(d):
            client = f[:-4]
            if f.endswith(".env") and CLIENT_RE.fullmatch(client) and client not in known:
                os.unlink(os.path.join(d, f))
    return applied, errors


def git_get(key: str) -> str:
    r = subprocess.run(["git", "config", "--global", "--get", key], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def git_set(key: str, value: str) -> None:
    subprocess.run(["git", "config", "--global", key, value], check=True)


def git_unset(key: str) -> None:
    subprocess.run(["git", "config", "--global", "--unset", key], check=True)


def remove_store_entry(name: str) -> None:
    load_store().rm_entry(name)


def gpg_program_here(value: str) -> bool:
    """Whether git could exec VALUE as gpg.program on this host. A path a
    parent shared from another host (ots-git-gpg-wrapper.sh on fabric-h2)
    made every commit fail, so one that is not an executable here is never
    written, and a global gpg.program an earlier sync wrote from the same
    value is unset (apply step 3), since bootstrap sets gpg.program only
    in the working copies signing.json lists (ADR-057 rule 2)."""
    return bool(value) and shutil.which(value) is not None


def write_private(path: str, content: str, mode: int) -> None:
    """Written beside the target and renamed over it. The temporary file is
    made new by mkstemp (O_EXCL, 0600) before a byte of the secret reaches
    it: the fixed `<path>.tmp` this once opened with O_TRUNC followed a
    symlink planted there and kept a looser mode an earlier file had. One
    such file an older sync left is removed, never written through."""
    d = os.path.dirname(path)
    os.makedirs(d, mode=0o700, exist_ok=True)
    with contextlib.suppress(FileNotFoundError):
        os.unlink(path + ".tmp")
    fd, tmp = tempfile.mkstemp(dir=d, prefix=f".{os.path.basename(path)}.")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(content)
            os.fchmod(fh.fileno(), mode)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise


def file_mode(path: str) -> int | None:
    try:
        return stat.S_IMODE(os.stat(path).st_mode)
    except FileNotFoundError:
        return None


def bashrc() -> str:
    return os.path.join(home(), ".bashrc")


def bashrc_marked_lines() -> list[str]:
    try:
        return [line.rstrip("\n") for line in open(bashrc(), encoding="utf-8") if MARKER in line]
    except FileNotFoundError:
        return []


def source_line() -> str:
    f = shlex.quote(shell_env_file())
    return f"[ -r {f} ] && . {f}  {MARKER}"


def bashrc_sources(which: str) -> bool:
    """Whether a marked ~/.bashrc line sources `which` (a path)."""
    return any(which in line or shlex.quote(which) in line for line in bashrc_marked_lines())


def settle_bashrc() -> str | None:
    """Exactly one marked line, sourcing env.sh. A line an older sync wrote
    sources secrets.env, and every shell, session and subagent of the
    account then held every secret (ADR-038 rule 9): it is replaced in
    place, the rest of the file kept byte for byte and its mode kept.
    Returns what was done, or None when the file was already right."""
    want = source_line()
    # Through a symlink to its target: a dotfiles-managed ~/.bashrc replaced
    # by a regular file would leave the target, still sourcing secrets.env,
    # for anything that reads it directly.
    path = os.path.realpath(bashrc())
    try:
        lines = open(path, encoding="utf-8").read().split("\n")
        mode = file_mode(path)
    except FileNotFoundError:
        lines, mode = [], None
    marked = [i for i, line in enumerate(lines) if MARKER in line]
    if [lines[i] for i in marked] == [want]:
        return None
    if marked:
        lines[marked[0]] = want
        lines = [line for i, line in enumerate(lines) if i not in marked[1:]]
        done = "bashrc (now sources env.sh, not secrets.env)"
    else:
        lines += [want, ""] if lines and lines[-1] == "" else ["", want, ""]
        done = "bashrc"
    write_private(path, "\n".join(lines), mode if mode is not None else 0o644)
    return done


# gh reads GH_TOKEN from the environment first and its own configuration
# second; the token goes to the second, so no shell needs the first. The
# binary is AGENT_FABRIC_GH where a test points it at a fake: a sync in a
# sandbox HOME must never sign the real gh in, nor reach the network.
GH_ENV_TOKENS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
GH_TIMEOUT_S = 60


def gh_binary() -> str | None:
    """A sandbox HOME (a test, a probe) never reaches the login's real gh:
    gh follows XDG_CONFIG_HOME and the keyring, not HOME, and a test once
    read the runner's token and tried a network login with a fixture."""
    if os.environ.get("AGENT_FABRIC_GH"):
        return os.environ["AGENT_FABRIC_GH"]
    if os.path.realpath(home()) != os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir):
        return None
    return shutil.which("gh")


def _gh(args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess | None:
    gh = gh_binary()
    if not gh:
        return None
    # gh's own resolution of its configuration (GH_CONFIG_DIR, then
    # XDG_CONFIG_HOME, then ~/.config) is the one the account's shells use.
    # A sandbox HOME gets here only when AGENT_FABRIC_GH names a fake
    # (gh_binary), and that caller clears GH_CONFIG_DIR and XDG_CONFIG_HOME
    # itself, or the fake writes where they point.
    env = {k: v for k, v in os.environ.items() if k not in GH_ENV_TOKENS}
    try:
        return subprocess.run([gh, *args], input=stdin if stdin is not None else "", env=env, capture_output=True,
                              text=True, timeout=GH_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None


def gh_token_matches(token: str | None = None) -> bool | None:
    """Whether gh's own configuration holds a token for github.com (and,
    given one, that token). Compared in this process; never printed. None:
    no gh to ask."""
    r = _gh(["auth", "token", "--hostname", "github.com"])
    if r is None:
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return False
    return token is None or r.stdout.strip() == token.strip()


def apply_gh_token(token: str) -> str:
    """'unchanged', 'applied', or why not — never the token."""
    if gh_token_matches(token):
        return "unchanged"
    if gh_binary() is None:
        return "no gh (not on PATH, or a sandbox HOME)"
    r = _gh(["auth", "login", "--hostname", "github.com", "--with-token", "--insecure-storage"], stdin=token.strip() + "\n")
    if r is None:
        return f"gh auth login did not finish within {GH_TIMEOUT_S} s"
    if r.returncode != 0:
        return f"gh auth login exit {r.returncode}"
    return "applied" if gh_token_matches(token) else "gh auth login reported success, but gh holds another token"


def ssh_key() -> str:
    return os.path.join(home(), ".ssh", "id_ed25519")


def gateway_token_mode() -> str | None:
    """The token file's mode as text, None when it is not there or its directory cannot be entered."""
    try:
        mode = file_mode(gateway_token.token_path(os.getuid(), GATEWAY_RUNTIME_ROOT))
    except OSError:
        return None
    return f"{mode:04o}" if mode is not None else None


def signin_file_mode() -> str | None:
    """The Codex sign-in file's mode as text, None when it is not there or its directory cannot be entered."""
    try:
        mode = file_mode(gateway_token.token_path(os.getuid(), GATEWAY_RUNTIME_ROOT, gateway_token.SIGNIN_NAME))
    except OSError:
        return None
    return f"{mode:04o}" if mode is not None else None


def local_state() -> dict:
    f = env_file()
    mode = file_mode(f)
    age = int(time.time() - os.stat(f).st_mtime) if mode is not None else None
    exported = []
    if mode is not None:
        for line in open(f, encoding="utf-8"):
            if line.startswith("export ") and "=" in line:
                exported.append(line[len("export "):].split("=", 1)[0])
    return {
        "env_file": f, "env_file_mode": (f"{mode:04o}" if mode is not None else None),
        "env_file_age_seconds": age, "env_file_exports": exported,
        "bashrc_sources_shell_env": bashrc_sources(shell_env_file()),
        "bashrc_sources_secrets": bashrc_sources(f),
        "gh_has_token": gh_token_matches(),
        "ssh_key_present": os.path.exists(ssh_key()),
        "gateway_token_file_mode": gateway_token_mode(),
        "codex_signin_file_mode": signin_file_mode(),
        "git": {key: bool(git_get(key)) for key in GIT_NAMES.values()},
        "commit_gpgsign": git_get("commit.gpgsign") == "true",
    }


def values_digest(values: dict[str, str], known: list[str]) -> str:
    """sha256 over every name sync applies and its value, in a canonical
    form, the SSH key and the git strings included, which secrets.env does
    not carry: two syncs applied the same values when it is equal. Only
    the hash is printed. STORE_ONLY is known but never applied, so not in
    it (review of #96)."""
    applied = {n: values[n] for n in known if n in values and n not in STORE_ONLY}
    return hashlib.sha256(json.dumps(applied, sort_keys=True).encode()).hexdigest()


def _refused_line(r: dict) -> str:
    which = "the store" if r.get("store") == "own" else f"the mirror of agent {r.get('store')}"
    who = "the store's parent or the owner" if r.get("store") == "own" else "this account, the child's parent, or the owner"
    if r.get("unreadable"):
        return (f"REFUSAL UNREADABLE: {which}: {r.get('reason', '?')} — a refusal may stand; {who} looks at it "
                "(ADR-042)")
    return (f"REFUSED: {which} refused commit {str(r.get('commit', '?'))[:12]} at {r.get('at', '?')}: "
            f"{r.get('reason', '?')} — {who} repairs it (ADR-042)")


def _base_line(b: dict) -> str:
    """A store with no trusted base refuses every verified operation, so it
    is said as a refusal is, with its repair (the coordinator's ruling of
    2026-10-04): the own store's base is its head, once; a mirror's history
    came from the child's remote, so its base is set with the owner."""
    own = b.get("store") == "own"
    which = "the store" if own else f"the mirror of agent {b.get('store')}"
    if b.get("state") == "unreadable":
        who = "this account" if own else "this account, the child's parent, or the owner"
        return f"BASE UNREADABLE: {which}: {b.get('reason', '?')} — its trusted base cannot be read; {who} looks at it (ADR-042)"
    if own:
        return (f"NO BASE: {which} has no trusted base, so it takes nothing in — "
                "fabric-secrets store trust-base, once, at the head it holds (ADR-042)")
    return (f"NO BASE: {which} has no trusted base, so it takes nothing in — "
            f"fabric-secrets store trust-base --store {b.get('path', '?')}, with the owner where its history "
            "cannot be verified (ADR-042)")


def _verification_lines(obj: dict) -> list[str]:
    return [_refused_line(r) for r in obj.get("refused") or []] + \
        [_base_line(b) for b in obj.get("no_trusted_base") or []] + \
        [f"RELAY: {line} (ADR-076; the cycle of {obj['relay'].get('at', '?')})" for line in (obj.get("relay") or {}).get("attention") or []]


def report(obj: dict, as_json: bool, quiet: bool, ok: bool) -> None:
    if quiet:
        # For a shell entry (moveto): silence when all is well, one line otherwise.
        if not ok:
            said = _verification_lines(obj)
            what = obj.get("error") or ("; ".join(said) if said else
                                        f"missing in the store: {', '.join(obj.get('missing', []))}")
            print(f"fabric-secrets: {what}", file=sys.stderr)
        return
    if as_json:
        print(json.dumps(obj, indent=2, sort_keys=True))
        return
    print(f"fabric-secrets: login={obj['login']} store={obj['store']}")
    if obj.get("error"):
        print(f"  error: {obj['error']}")
    for line in _verification_lines(obj):
        print(f"  {line}")
    if "present" in obj:
        print(f"  present: {', '.join(obj['present']) or '(none)'}")
        print(f"  missing: {', '.join(obj['missing']) or '(none)'}")
        print(f"  own: {len(obj.get('own') or [])}" + (f" ({', '.join(obj['own'])})" if obj.get("own") else ""))
    for client, names in sorted((obj.get("clients") or {}).items()):
        print(f"  client {client}: {', '.join(names)}")
    if obj.get("unrecognised"):
        print(f"  unrecognised: {', '.join(obj['unrecognised'])} — held by the store and written nowhere")
    if "applied" in obj:
        print(f"  applied: {', '.join(obj['applied']) or '(none)'}")
        if obj.get("skipped"):
            print(f"  skipped: {', '.join(obj['skipped'])}")
    ls = obj["local"]
    env = f"{ls['env_file']} mode={ls['env_file_mode']} age={ls['env_file_age_seconds']}s exports={','.join(ls['env_file_exports'])}" \
        if ls["env_file_mode"] else f"{ls['env_file']} (absent)"
    print(f"  env file: {env}")
    if ls["bashrc_sources_secrets"]:
        print("  ~/.bashrc SOURCES secrets.env: every shell holds every secret — fabric-secrets sync replaces the line")
    print(f"  bashrc sources env.sh: {ls['bashrc_sources_shell_env']}   gh has a token: {ls['gh_has_token']}   ssh key: {ls['ssh_key_present']}   "
          f"git: {', '.join(k for k, v in ls['git'].items() if v) or '(unset)'}   commit.gpgsign: {ls['commit_gpgsign']}")
    print("  " + ("OK" if ok else "NOT OK"))


def status(as_json: bool, quiet: bool = False) -> int:
    optional = project_agent_env()
    known = ALL_NAMES + optional + STORE_ONLY + CODEX_NAMES
    obj = {"login": login(), "source": "store", "store": store_path(), "local": local_state()}
    names, err = fetch_names()
    required, kind_err = required_names()
    ok = True
    if err:
        obj["error"] = err
        ok = False
    else:
        obj["present"] = [n for n in required if n in names]
        obj["missing"] = [n for n in required if n not in names]
        obj["optional"] = [n for n in optional if n in names]
        obj["own"], obj["unexpected"] = own_and_unexpected(names, known)
        obj["withheld"] = withheld_names(required, names, optional)
        ok = not obj["missing"] and not obj["withheld"]
        if obj["withheld"]:
            obj["error"] = f"a human login's store holds an agent's names: {', '.join(obj['withheld'])}"
    if kind_err:
        obj["error"] = f"{obj['error']}; {kind_err}" if obj.get("error") else kind_err
        ok = False
    held_clients, strays, cerr = fetch_clients()
    if not cerr:
        obj["clients"], obj["unrecognised"], cerr = classify_clients(held_clients, strays)
    if cerr:
        obj["error"] = f"{obj['error']}; {cerr}" if obj.get("error") else cerr
        ok = False
    # A refused commit is a security event (ADR-042 rule 5): said here until
    # the store is repaired, whatever else is well. So is a store with no
    # trusted base, which refuses everything it is given; and so is not
    # being able to tell.
    refused, unbased, verr = fetch_verification()
    if refused:
        obj["refused"] = refused
        ok = False
    if unbased:
        obj["no_trusted_base"] = unbased
        ok = False
    if verr:
        obj["error"] = f"{obj['error']}; {verr}" if obj.get("error") else verr
        ok = False
    relayed, rerr = fetch_relay()
    if relayed:
        obj["relay"] = relayed
        ok = ok and not relayed["attention"]
    if rerr:
        obj["error"] = f"{obj['error']}; {rerr}" if obj.get("error") else rerr
        ok = False
    ls = obj["local"]
    ok = ok and ls["env_file_mode"] == "0600" and ls["bashrc_sources_shell_env"] and not ls["bashrc_sources_secrets"] \
        and (ls["gh_has_token"] is not False or "GH_TOKEN" not in obj.get("present", []))
    report(obj, as_json, quiet, ok)
    return 0 if ok else 1


def sync(force: bool, as_json: bool, quiet: bool = False, pull: bool = True) -> int:
    me = login()
    optional = project_agent_env()
    known = ALL_NAMES + optional + STORE_ONLY + CODEX_NAMES
    obj = {"login": me, "source": "store", "store": store_path(), "applied": [], "skipped": []}
    values, err = fetch_values(pull)
    if err:
        obj["error"] = err
        obj["local"] = local_state()
        report(obj, as_json, quiet, False)
        return 1
    held, err = fetch_names()   # every name, own ones included; after the pull above
    if err:
        obj["error"] = err
        obj["local"] = local_state()
        report(obj, as_json, quiet, False)
        return 1
    held_clients, strays, cerr = fetch_clients()
    if not cerr:
        known_clients, obj["unrecognised"], cerr = classify_clients(held_clients, strays)
        obj["clients"] = {c: list(n) for c, n in known_clients.items()}
    if cerr:
        obj["error"] = cerr
        obj["local"] = local_state()
        report(obj, as_json, quiet, False)
        return 1
    required, kind_err = required_names()
    obj["withheld"] = withheld_names(required, values, optional)
    values = {k: v for k, v in values.items() if k not in obj["withheld"]}
    obj["present"] = [n for n in required if n in values]
    obj["missing"] = [n for n in required if n not in values]
    obj["optional"] = [n for n in optional if n in values]
    obj["own"], obj["unexpected"] = own_and_unexpected(held, known)
    # Decided before the digest: it covers what sync applies, and a program
    # that is skipped is not applied.
    stale_gpg = values.pop("GIT_GPG_PROGRAM") if "GIT_GPG_PROGRAM" in values and not gpg_program_here(values["GIT_GPG_PROGRAM"]) else None
    obj["values_sha256"] = values_digest(values, known)
    # The invariant, enforced: a store that does not name this login is
    # someone else's, whatever key opened it.
    if values.get("AGENT_LOGIN") != me:
        obj["error"] = (f"the store names AGENT_LOGIN={values.get('AGENT_LOGIN') or '(unset)'}, "
                        f"this login is {me}; nothing applied")
        obj["local"] = local_state()
        report(obj, as_json, quiet, False)
        return 3
    # 1. the env files: secrets.env holds every string a tool reads; env.sh
    #    only what the registry marks plain, the one a shell sources
    stamp = f"{MARKER}: written by fabric-secrets sync, {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}; do not edit"
    plain = plain_env_names()
    lines, shell_lines = [stamp], [stamp + " (plain values only: never a secret)"]
    for name in ENV_NAMES + optional:
        if name in values:
            lines.append(f"export {name}={shlex.quote(values[name])}")
            if name in plain:
                shell_lines.append(lines[-1])
            obj["applied"].append(name)
    write_private(env_file(), "\n".join(lines) + "\n", 0o600)
    write_private(shell_env_file(), "\n".join(shell_lines) + "\n", 0o600)
    # 1a. a client's credentials, one file per client, beside secrets.env and never in it
    written, client_errs = write_client_files(known_clients)
    obj["applied"] += written
    # 1b. the same credential as the gateway's token file (gateway_token.py)
    applied_token, skipped_token = apply_gateway_token(values)
    if applied_token:
        obj["applied"].append(applied_token)
    if skipped_token:
        obj["skipped"].append(skipped_token)
    # 1c. the Codex review's sign-in, as a file beside it (chatgpt_signin.py)
    applied_signin, skipped_signin = apply_signin_file(values, required is HUMAN_NAMES)
    if applied_signin:
        obj["applied"].append(applied_signin)
    if skipped_signin:
        obj["skipped"].append(skipped_signin)
    # 2. ~/.bashrc sources env.sh, once, and secrets.env never
    done = settle_bashrc()
    if done:
        obj["applied"].append(done)
    # 2b. gh holds GH_TOKEN itself
    gh_failed = None
    if "GH_TOKEN" in values:
        gh = apply_gh_token(values["GH_TOKEN"])
        if gh == "applied":
            obj["applied"].append("GH_TOKEN into gh")
        elif gh.startswith("no gh"):
            obj["skipped"].append(f"GH_TOKEN into gh ({gh}): nothing here can use it")
        elif gh != "unchanged":
            gh_failed = f"GH_TOKEN into gh ({gh})"
            obj["skipped"].append(gh_failed)
    # 3. git identity and signing — strings, not key material
    if stale_gpg is not None:
        # A parent's share of another host's path. Removed from the store as
        # well, so the next sync does not say it again; a failed removal is
        # said, and the name is still not written.
        note = f"GIT_GPG_PROGRAM ({stale_gpg!r} is not an executable on this host; not written)"
        # An earlier sync wrote the same value, and every commit then fails
        # on it: unset, so git uses the working copy's own gpg.program where
        # bootstrap set one (signing.json), and its default gpg elsewhere.
        # git_get strips, so the stored value is compared stripped.
        if git_get("gpg.program") == stale_gpg.strip():
            git_unset("gpg.program")
            note += "; the global gpg.program an earlier sync wrote from it is unset"
        try:
            remove_store_entry("GIT_GPG_PROGRAM")
            note += "; the stale entry is removed from the store"
        except Exception as e:  # noqa: BLE001 — said; the sync's own result does not depend on it
            note += f"; the stale entry could not be removed from the store: {e}"
        obj["skipped"].append(note)
    for name, key in GIT_NAMES.items():
        if name not in values:
            continue
        git_set(key, values[name])
        obj["applied"].append(name)
    if "GIT_SIGNING_KEY" in values:
        git_set("commit.gpgsign", "true")
        git_set("tag.gpgsign", "true")
    # 4. the SSH key — never silently replace one that is already there
    if "SSH_PRIVATE_KEY" in values:
        if os.path.exists(ssh_key()) and not force:
            obj["skipped"].append("SSH_PRIVATE_KEY (present; --force replaces)")
        else:
            write_private(ssh_key(), values["SSH_PRIVATE_KEY"].rstrip("\n") + "\n", 0o600)
            obj["applied"].append("SSH_PRIVATE_KEY")
            if "SSH_PUBLIC_KEY" in values:
                write_private(ssh_key() + ".pub", values["SSH_PUBLIC_KEY"].rstrip("\n") + "\n", 0o644)
                obj["applied"].append("SSH_PUBLIC_KEY")
    obj["local"] = local_state()
    ok = not obj["missing"] and not gh_failed and not kind_err and not obj["withheld"] and not client_errs
    if client_errs:
        obj["error"] = "; ".join(client_errs)
    if gh_failed:
        why = f"applied, but gh does not hold the token: {gh_failed}"
        obj["error"] = f"{obj['error']}; {why}" if obj.get("error") else why
    if obj["withheld"]:
        why = f"a human login's store holds an agent's names, not applied: {', '.join(obj['withheld'])}"
        obj["error"] = f"{obj['error']}; {why}" if obj.get("error") else why
    if kind_err:
        obj["error"] = f"{obj['error']}; applied, but {kind_err}" if obj.get("error") else f"applied, but {kind_err}"
    report(obj, as_json, quiet, ok)
    return 0 if ok else 2


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 0 if argv else 2
    cmd, flags = argv[0], argv[1:]
    if cmd not in ("sync", "status") or [f for f in flags if f not in ("--force", "--json", "--quiet", "--no-pull")] \
            or (cmd == "status" and "--no-pull" in flags):
        print(USAGE, file=sys.stderr)
        return 2
    if cmd == "status":
        return status("--json" in flags, "--quiet" in flags)
    return sync("--force" in flags, "--json" in flags, "--quiet" in flags, pull="--no-pull" not in flags)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
