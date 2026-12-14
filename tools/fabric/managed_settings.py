#!/usr/bin/env python3
"""tools/fabric/managed_settings.py — each host's /etc/claude-code/managed-settings.json, the root-owned
snapshot of the guards it runs, and the root-owned marketplace of the carrier's channel plugin it enables
(agent-fabric ADR-043 rules 1, 2 and 3).

    managed_settings.py render [--prefix P]                      the managed file for this host, on stdout
    managed_settings.py install --sha <40-hex> [--operator-sha <40-hex>] [--repo R] [--operator-repo O]
                                [--plugin-archive A]             (root) install the snapshot of that commit
    managed_settings.py check [--repo R] [--ref REF] [--operator-repo O] [--operator-ref REF] [--json]
                                                                 in force | missing | drifted | tampered | unreadable
    managed_settings.py probe                                    the live test (rule 6), as the login
    managed_settings.py restore                                  (root) the boot path: the kept file back to /etc

Run by the host's own /usr/bin/python3, as python_pin.py is (bin/fabric-managed), standard library only: the
installer cannot need what it installs.

WHAT ROOT RUNS. Root runs this file and git, and nothing else from the login's checkout. The snapshot is read
from the git object store with plumbing only (`cat-file --batch`, `ls-tree`), never `git archive` or a checkout:
both apply attribute filters and drivers from the repository's config, which the login writes, and would run
them as root. git runs under a config that names no hook, fsmonitor or transport, so nothing in the repository's
config runs a program and a missing object is never fetched. The store itself is the login's too, and git does
not re-hash an object it reads, so a planted loose object could answer for the operator's sha with other bytes:
every object, the commit, each tree and each blob, is hashed here and refused unless its content names it.
That is what makes the sha the operator names (`git ls-remote origin refs/heads/main`, not the checkout's own
view of main) exactly what is installed.

THE LAYOUT, under <prefix> (/usr/local/lib/agent-fabric, which survives a Qubes AppVM's reboot):
    managed/fabric-<sha>/        runtime/ tools/ routing/ policies/ projects/ identities/roles/ and their operator/ counterparts at <sha>, with a
                                 MANIFEST (the sha, then `<mode> <blob>\\t<path>` per file); root:root, files 0644
                                 (0755 where git says 100755), dirs 0755; compiled with checked-hash .pyc files
    managed/fabric-<sha>-<operator sha>/
                                 the same for an engine commit that keeps no operator/ tree (after ADR-045 step D):
                                 the engine's files at <sha>, and under operator/ the operator repository's at
                                 <operator sha>; its MANIFEST's second line is `operator <operator sha>`
    managed/current              a link to either, swapped by one os.replace: the only moment the guards change
    managed/managed-settings.json   the rendered file, kept for `restore` and the AppVM's boot script
    marketplace/<m>-<version>-<archive sha256[:12]>/
                                 the pinned carrier archive's <root>/claude-plugin/ tree and its MANIFEST (a
                                 `marketplace <m> <version> <archive sha256>` line, then `<mode> <sha256>\t<path>`
                                 per file); root:root, files 0644 (0755 where the tar member is executable), dirs
                                 0755, only the directories its files need
    marketplace/<m>              a link to that directory, swapped by one os.replace; the path the managed file names,
                                 so the rendered file is the same bytes whatever the version
A snapshot is built beside its final name and renamed into it, so a failure at any step leaves `current` on a
snapshot that runs. The previous snapshot is kept (a hook started a moment before the swap still reads it);
older ones are removed. The marketplace's version directories are kept and removed the same way. Everything
lives under /usr/local, so `restore` brings back only the /etc file: the snapshot and the marketplace it names
are already where a reboot left them.

THE CHANNEL PLUGIN (ADR-043 rules 1 and 3, A 2026-12-08). Where the template names the marketplace
(@MARKETPLACE_PATH@), the managed file registers the carrier's channel plugin from a directory only root
writes, enables it and fixes its two options, host-wide (the read-back: blueteam-fabric's docs/live-checks/
2026-12-08-channel-plugin-managed-marketplace.md), so no login can rewrite the bridge its sessions start. The
pin is the snapshot's runtime/interweave/release.json, a file of the hash-checked tree, never the login's
checkout: its current build for this architecture gives the archive's size and SHA-256, its `root`, and
`channel_bridge_sha256`. Root does not check the archive's minisign signature (that needs a program this file
cannot run): the digest the reviewed pin carries, read from a tree whose every object was hashed against the
operator's sha, is the trust anchor, and fabric-coordinator computed it from the minisign-verified archive.
Root never downloads: the operator fetches the asset as the login (`gh release download`, the line a refusal
prints) and names it with --plugin-archive, needed only while the pinned version's directory is not already in
place with a matching MANIFEST. The archive is opened without following a link, copied into a 0700 directory of
root's while hashed, and refused unless the copy's size and SHA-256 are the pin's; it is read from that copy
alone. Every member is judged as the accounts' own install judges it (no absolute name, no `..`, nothing outside
<root>, regular files and directories only, no name twice); only <root>/claude-plugin/ is written, by this file
with fixed modes and never by tarfile's extract. The tree is then judged as carrier_plugin.judge_tree judges it
(the marketplace's and the plugin's names, the plugin's version the pin's current, the bridge an executable
file) and its bridge must hash to channel_bridge_sha256. All of it, and the link's swap, happens before
`current` moves and /etc is written; a later failure puts the link back with `current`.

The overrides (AGENT_FABRIC_MANAGED_PREFIX, _ETC, _RC) are for a non-root test; as root they are ignored, as
python_pin.py ignores its own, whatever `sudo -E` carried in. Without root and without an override, install
and restore refuse.

THE OPERATOR'S DATA AFTER ADR-045 STEP D (ADR-043 rule 2, A 2026-12-12; the owner's Option A, 2026-12-11). Step D
takes operator/ out of the engine, and roots.operator_root() then falls back to the login's clone of the operator
repository, which the login writes. The guards must still read root-owned copies, so install takes the operator
repository's commit too (--operator-sha, from --operator-repo, by default the clone beside the engine's:
<home>/projects/blueteam-fabric, as roots.operator_clone places it) and reads its files exactly as the engine's:
plumbing only, every object hashed against its id. They land at <snapshot>/operator/, the paths the guards read
today, and hook_entry.py exports AGENT_FABRIC_OPERATOR=<snapshot>/operator, so the clone is never the fallback.
Which layout a commit has is decided from its verified tree as roots.operator_git decides it: no operator/ tree,
the engine's own code (ENGINE_MARKER) and not the pre-move layout (PRE_MOVE_MARKER). An engine commit that still
carries operator/ is installed as before, and an --operator-sha given with it is said and not read: one command
line serves both sides of step D, and the MANIFEST records only what was read. The snapshot of a split commit is
named by both shas, so a new operator commit under the same engine sha is a new directory beside the one in force,
never the one in force rebuilt in place.

exit 0 done (check: in force), 1 failed or not in force (one line), 2 usage (an install of a split engine commit
without --operator-sha among them).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import zlib

FABRIC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATE = "runtime/claude-code/managed/managed-settings.template.json"
ENTRY = "runtime/claude-code/managed/hook_entry.py"
PLACEHOLDER = "@ENTRY@"
# The carrier's pin names the session channel's plugin (ADR-043 rule 1, A 2026-12-08): read from the same tree as the
# template, never spelled in it, so the snapshot's file and the accounts' plugin install agree by construction.
RELEASE = "runtime/interweave/release.json"
CHANNEL_PLACEHOLDER = "@CHANNEL_PLUGIN@"
PLUGIN_PART = re.compile(r"[a-z0-9][a-z0-9-]*", re.ASCII)
# The root-owned marketplace (ADR-043 rule 3, A 2026-12-08). Each of these is a whole key or a whole string value,
# never part of one: a key has to be filled too (`enabledPlugins` and `pluginConfigs` are keyed by the plugin's id),
# and a whole-string rule cannot half-fill one. @MARKETPLACE_PATH@ is what makes a template ask for the marketplace
# (template_asks_marketplace): a template older than it renders without the pin's build or the roster.
ROSTER = "runtime/interweave/roster.json"
MARKETPLACE_PLACEHOLDER = "@MARKETPLACE@"
PLUGIN_ID_PLACEHOLDER = "@CHANNEL_PLUGIN_ID@"
MARKETPLACE_PATH_PLACEHOLDER = "@MARKETPLACE_PATH@"
PROFILE_PLACEHOLDER = "@ROSTER_PROFILE@"
WHOLE_PLACEHOLDERS = (MARKETPLACE_PLACEHOLDER, PLUGIN_ID_PLACEHOLDER, MARKETPLACE_PATH_PLACEHOLDER, PROFILE_PLACEHOLDER)
ANY_PLACEHOLDER = re.compile(r"@[A-Z][A-Z_]*@", re.ASCII)
# Copies of what root cannot import, each held equal by a test: gzcoord.carrier.roster.PROFILE_RE and
# control.gateway.ARCHES.
PROFILE_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
ARCHES = {"x86_64": "x86_64", "amd64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}
# What the pin's build names: a path component or a word on the `gh` line a refusal prints, so nothing a shell or a
# path would read twice.
PIN_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,199}", re.ASCII)
HEX64 = re.compile(r"[0-9a-f]{64}", re.ASCII)
ASSET_URL = re.compile(r"https://api\.github\.com/repos/([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*)"
                       r"/releases/assets/[0-9]+", re.ASCII)
ARCHIVE_DIR = "claude-plugin"
BRIDGE = ("bin", "claude-channel")
# The accounts' own extraction allows 1000 members (control/carrier_install.py); the plugin's tree is a few files
# and one ~18 MB program.
MAX_MEMBERS = 1000
MAX_PLUGIN_BYTES = 256 * 1024 * 1024
MAX_PLUGIN_JSON = 4 * 1024 * 1024
ARCHIVE_TMP = re.compile(r"\.archive-[0-9a-f]{12}", re.ASCII)
# What the guards read: their scripts, the modules they import (tools/fabric/), routing/, the policies, the
# project registry, aliases.json and the role catalogue. A guard that comes to read outside these fails closed
# in the snapshot (a missing file), which is the signal to add its path here.
# The operator's counterparts ride at their stored paths: a guard installed from the snapshot resolves
# `<snapshot>/operator`, which hook_entry.py exports as AGENT_FABRIC_OPERATOR (hook_entry.OPERATOR, held equal to
# OPERATOR_DIR by a test). A pre-move commit has no operator/ tree, and those entries then simply list nothing.
SNAPSHOT = ("runtime", "tools", "routing", "policies", "projects", "identities/roles",
            "operator/routing", "operator/policies", "operator/projects", "operator/identities/roles",
            "operator/runtime/hosts")
# After step D the operator/ entries come from the operator repository, which stores them at its root: the same list,
# prefix off, so only runtime/hosts of the operator's runtime/ is read, as before.
OPERATOR_DIR = "operator"
OPERATOR_PATHS = tuple(p[len(OPERATOR_DIR) + 1:] for p in SNAPSHOT if p.startswith(OPERATOR_DIR + "/"))
# Copies of roots.ENGINE_MARKER and roots.PRE_MOVE_MARKER (root imports nothing of the checkout), held equal by a test:
# an engine commit with neither operator/ nor the old layout keeps its operator data in the operator repository.
ENGINE_MARKER = "tools/fabric/roots.py"
PRE_MOVE_MARKER = "policies/authority.json"
# What an operator commit must hold: the authority policy every fence reads. An --operator-sha that names an engine
# commit (the likeliest slip, two shas on one line) holds none at its root after step D, and is refused.
OPERATOR_MARKER = "policies/authority.json"
# The operator clone's directory beside the engine's (roots.operator_clone), held equal by a test.
OPERATOR_CLONE = "blueteam-fabric"
# The old paths ADR-045 step B left as symlink shims over operator/. Root runs this file alone and never imports
# the login's checkout, so the list is a copy of tools/fabric/roots.py's move list, held equal by a test.
SHIMMED = (
    ("identities", "roles"), ("policies", "forge-keys"), ("projects", "registry.json"),
    ("projects", "clients.json"), ("runtime", "hosts", "registry.json"),
    *(("policies", f"{name}.json") for name in ("arming", "authority", "auto-mode", "host-load", "hygiene", "signing")),
    ("routing", "profiles.json"), ("routing", "policies"),
)
SHIM_MODE = "120000"
MANIFEST = "MANIFEST"
FABRIC_PYTHON = "/usr/local/bin/fabric-python"
JQ_DIRS = ("/usr/bin", "/usr/local/bin")
GIT = "/usr/bin/git"
SHA = re.compile(r"[0-9a-f]{40}", re.ASCII)
SNAP_NAME = re.compile(r"fabric-([0-9a-f]{40})(?:-([0-9a-f]{40}))?", re.ASCII)

_AS_ROOT = os.geteuid() == 0
OVERRIDES = ("AGENT_FABRIC_MANAGED_PREFIX", "AGENT_FABRIC_MANAGED_ETC", "AGENT_FABRIC_MANAGED_RC")
PREFIX = "/usr/local/lib/agent-fabric" if _AS_ROOT else os.environ.get(OVERRIDES[0], "/usr/local/lib/agent-fabric")
ETC = "/etc/claude-code" if _AS_ROOT else os.environ.get(OVERRIDES[1], "/etc/claude-code")
RC = "/rw/config/rc.local.d/agent-fabric-managed.rc" if _AS_ROOT else os.environ.get(
    OVERRIDES[2], "/rw/config/rc.local.d/agent-fabric-managed.rc")
# The boot script writes the real /etc: it runs only as root, at boot, from /rw.
BOOT_ETC = "/etc/claude-code"

# Nothing of the caller's environment reaches git but what it needs to find itself: no global or system config,
# no replace refs, no lazy fetch of a missing object (a promisor remote would run a transport).
GIT_ENV = {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "HOME": "/nonexistent", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin",
           "LC_ALL": "C"}
GIT_CONFIG = ("-c", "core.fsmonitor=", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never",
              # Root reads a repository the login owns; without this git refuses it as dubious. Command-line
              # config is the one place git honours it, for this call only.
              "-c", "safe.directory=*")


class Failed(Exception):
    """The whole answer, in one line."""


class Usage(Failed):
    """A refusal that is the caller's to fix on the command line: exit 2, with the usage."""


# --- render ----------------------------------------------------------------------------------------------------

def entry_path(prefix: str) -> str:
    return os.path.join(prefix, "managed", "current", ENTRY)


def channel_plugin(release_text: str | None) -> dict:
    """The pin's `channel_plugin`, both parts checked: a value root writes into every account's managed settings."""
    if release_text is None:
        raise Failed(f"the tree has no {RELEASE}, so it names no channel_plugin")
    try:
        cp = json.loads(release_text)["channel_plugin"]
    except (ValueError, KeyError, TypeError) as e:
        raise Failed(f"{RELEASE} names no channel_plugin ({e.__class__.__name__})") from None
    if not (isinstance(cp, dict) and set(cp) == {"plugin", "marketplace"}
            and all(isinstance(v, str) and PLUGIN_PART.fullmatch(v) for v in cp.values())):
        raise Failed(f"{RELEASE}'s channel_plugin is not {{plugin, marketplace}}, each a lower-case name")
    return {"plugin": cp["plugin"], "marketplace": cp["marketplace"]}


def marketplace_path(prefix: str, marketplace: str) -> str:
    """The link the managed file names: the same path whatever version it points at."""
    return os.path.join(prefix, "marketplace", marketplace)


def roster_profile(roster_text: str | None) -> str:
    """The committed roster's profile, the channel plugin's `profile` option for every account on the host."""
    if roster_text is None:
        raise Failed(f"the tree has no {ROSTER}, so it names no profile")
    try:
        profile = json.loads(roster_text)["profile"]
    except (ValueError, KeyError, TypeError) as e:
        raise Failed(f"{ROSTER} names no profile ({e.__class__.__name__})") from None
    if not (isinstance(profile, str) and PROFILE_NAME.fullmatch(profile)):
        raise Failed(f"{ROSTER}'s profile is not a profile name")
    return profile


def _template_doc(template_text: str) -> dict:
    doc = json.loads(template_text)
    if not isinstance(doc, dict):
        raise Failed("the template is not a JSON object")
    # The comment names the placeholders; only what is rendered counts.
    doc.pop("_comment", None)
    return doc


def _placeholders(doc) -> set[str]:
    """Every @NAME@ the document holds, in a key or a string."""
    found: set[str] = set()
    if isinstance(doc, str):
        found.update(ANY_PLACEHOLDER.findall(doc))
    elif isinstance(doc, list):
        for x in doc:
            found |= _placeholders(x)
    elif isinstance(doc, dict):
        for k, x in doc.items():
            found.update(ANY_PLACEHOLDER.findall(k))
            found |= _placeholders(x)
    return found


def template_asks_marketplace(template_text: str) -> bool:
    """Does this template register the root-owned marketplace? install places it and check reads it back only then."""
    return MARKETPLACE_PATH_PLACEHOLDER in _placeholders(_template_doc(template_text))


def render(template_text: str, prefix: str, release_text: str | None = None, roster_text: str | None = None) -> str:
    """The managed file for a host whose snapshot lives under `prefix`: the template without its comment, every
    @ENTRY@ filled, a @CHANNEL_PLUGIN@ list item replaced by the pin's channel_plugin, and each whole key or
    string @MARKETPLACE@, @CHANNEL_PLUGIN_ID@, @MARKETPLACE_PATH@ (the link under `prefix`) and @ROSTER_PROFILE@
    filled from the same tree (`release_text`, the tree's RELEASE, and `roster_text`, its ROSTER; each needed
    only when the template holds a placeholder it fills, as one older than them does not). Any @NAME@ left
    refuses the render, and so does a filled key that meets another key of its object.
    Byte-stable (sorted keys, two-space indent, ASCII, one trailing newline): check compares bytes."""
    doc = _template_doc(template_text)
    entry = entry_path(prefix)
    held = _placeholders(doc)
    plugin = None
    if held & {CHANNEL_PLACEHOLDER, MARKETPLACE_PLACEHOLDER, PLUGIN_ID_PLACEHOLDER, MARKETPLACE_PATH_PLACEHOLDER}:
        plugin = channel_plugin(release_text)
    whole: dict[str, str] = {}
    if plugin is not None:
        whole[MARKETPLACE_PLACEHOLDER] = plugin["marketplace"]
        whole[PLUGIN_ID_PLACEHOLDER] = f"{plugin['plugin']}@{plugin['marketplace']}"
        whole[MARKETPLACE_PATH_PLACEHOLDER] = marketplace_path(prefix, plugin["marketplace"])
    if PROFILE_PLACEHOLDER in held:
        whole[PROFILE_PLACEHOLDER] = roster_profile(roster_text)

    def fill_whole(s: str, what: str) -> str:
        if s in whole:
            return whole[s]
        for ph in WHOLE_PLACEHOLDERS:
            if ph in s:
                raise Failed(f"{ph} is a whole {what}, never part of one")
        return s

    def fill(v):
        if v == CHANNEL_PLACEHOLDER:
            return plugin
        if isinstance(v, str):
            if CHANNEL_PLACEHOLDER in v:
                raise Failed(f"{CHANNEL_PLACEHOLDER} is a whole list item, never part of a string")
            return fill_whole(v, "string").replace(PLACEHOLDER, entry)
        if isinstance(v, list):
            return [fill(x) for x in v]
        if isinstance(v, dict):
            out: dict = {}
            for k, x in v.items():
                key = fill_whole(k, "key")
                # A pin naming the plugin `cc-plugin-sec-default` from `builtin` would otherwise replace the built-in
                # guard's own options in pluginConfigs.
                if key in out:
                    raise Failed(f"the filled key {key!r} meets another key of the same object")
                out[key] = fill(x)
            return out
        return v
    out = json.dumps(fill(doc), sort_keys=True, indent=2) + "\n"
    if PLACEHOLDER in out:
        raise Failed(f"{PLACEHOLDER} left in the rendered file (a key holds it)")
    left = sorted(set(ANY_PLACEHOLDER.findall(out)))
    if left:
        raise Failed(f"{', '.join(left)} left in the rendered file: no tree value fills it there")
    return out


def _read_optional(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


# --- git, read and verified ----------------------------------------------------------------------------------------

def _git(repo: str, *args: str, timeout: int = 60) -> bytes:
    try:
        r = subprocess.run([GIT, "--no-pager", *GIT_CONFIG, "-C", repo, *args], env=GIT_ENV,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Failed(f"git {args[0]} could not run: {e}") from None
    if r.returncode != 0:
        last = (r.stderr.decode("utf-8", "replace").strip().splitlines() or [f"exit {r.returncode}"])[-1]
        raise Failed(f"git {args[0]} failed: {last}")
    return r.stdout


def blob_id(data: bytes) -> str:
    """A file's git blob id: sha1 of `blob <len>\\0` and the content."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Store:
    """One `git cat-file --batch`, every object it answers hashed against the name it was asked by."""

    def __init__(self, repo: str):
        try:
            self.p = subprocess.Popen([GIT, "--no-pager", *GIT_CONFIG, "-C", repo, "cat-file", "--batch"],
                                      env=GIT_ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL)
        except OSError as e:
            raise Failed(f"git cat-file could not run: {e}") from None

    def read(self, oid: str, want: str) -> bytes:
        self.p.stdin.write(oid.encode() + b"\n")
        self.p.stdin.flush()
        head = self.p.stdout.readline().decode("ascii", "replace").split()
        if len(head) != 3 or head[0] != oid:
            raise Failed(f"object {oid} is not in the repository")
        kind, size = head[1], int(head[2])
        data = self.p.stdout.read(size)
        self.p.stdout.read(1)
        if kind != want:
            raise Failed(f"object {oid} is a {kind}, not a {want}")
        if len(data) != size or hashlib.sha1(b"%s %d\0" % (kind.encode(), size) + data).hexdigest() != oid:
            raise Failed(f"object {oid}'s content does not hash to its name: the object store was altered; "
                         "nothing installed")
        return data

    def close(self) -> None:
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


def _tree_entries(data: bytes):
    i = 0
    while i < len(data):
        sp = data.index(b" ", i)
        nul = data.index(b"\0", sp)
        yield data[i:sp].decode("ascii"), data[sp + 1:nul], data[nul + 1:nul + 21].hex()
        i = nul + 21


def _safe_name(name: bytes) -> str:
    try:
        s = name.decode("utf-8")
    except UnicodeDecodeError:
        raise Failed(f"a path at the commit is not UTF-8 ({name!r})") from None
    if s in ("", ".", "..", ".git") or "/" in s or any(c in s for c in "\0\n\t\r"):
        raise Failed(f"a path at the commit has a name no snapshot may hold ({s!r})")
    return s


def without_shims(entries: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """`entries` less the links ADR-045 step B left at the old paths. A link counts as a shim only at exactly a
    moved path and only while the same commit holds the operator/ counterpart: a link anywhere else, and a link
    at a moved path of a commit with no operator/ tree, stays and is refused by the caller."""
    paths = {p for _m, _o, p in entries}

    def shim(mode: str, path: str) -> bool:
        parts = tuple(path.split("/"))
        moved = parts in SHIMMED or (len(parts) == 2 and parts[0] == "projects"
                                      and parts[1] not in ("schemas", "registry.json", "clients.json"))
        return (mode == SHIM_MODE and moved
                and any(q == f"operator/{path}" or q.startswith(f"operator/{path}/") for q in paths))
    return [e for e in entries if not shim(e[0], e[2])]


def listed_entries(repo: str, rev: str, paths: tuple[str, ...] = SNAPSHOT) -> list[tuple[str, str, str]]:
    """git's own `ls-tree` of `paths` at `rev`, shims dropped as snapshot_entries drops them, sorted by path."""
    listed = _git(repo, "ls-tree", "-r", "-z", "--full-tree", rev, "--", *paths)
    theirs = []
    for rec in listed.split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, _kind, oid = meta.decode("ascii").split(" ")
            theirs.append((mode, oid, path.decode("utf-8", "surrogateescape")))
    theirs = without_shims(theirs)
    theirs.sort(key=lambda e: e[2].encode("utf-8", "surrogateescape"))
    return theirs


def verified_entries(repo: str, sha: str, paths: tuple[str, ...]) -> list[tuple[str, str, str]]:
    """(mode, blob id, path) for every file under `paths` at commit `sha`, read through a verified walk from
    the commit object down, then checked against git's own `ls-tree` of the same paths."""
    if not SHA.fullmatch(sha):
        raise Failed(f"{sha!r} is not a 40-hex commit id")
    store = Store(repo)
    out: list[tuple[str, str, str]] = []
    try:
        commit = store.read(sha, "commit")
        first = commit.split(b"\n", 1)[0].split()
        if len(first) != 2 or first[0] != b"tree" or not SHA.fullmatch(first[1].decode("ascii", "replace")):
            raise Failed(f"commit {sha} names no tree")
        wanted = {tuple(p.split("/")) for p in paths}

        def walk(oid: str, at: tuple[str, ...]) -> None:
            for mode, raw, child in _tree_entries(store.read(oid, "tree")):
                name = _safe_name(raw)
                path = at + (name,)
                inside = any(path[:len(w)] == w for w in wanted)
                above = any(w[:len(path)] == path and len(w) > len(path) for w in wanted)
                if not (inside or above):
                    continue
                if mode == "40000":
                    walk(child, path)
                elif inside:
                    out.append((mode, child, "/".join(path)))
        walk(first[1].decode("ascii"), ())
    finally:
        store.close()
    out = without_shims(out)
    for mode, _oid, path in out:
        if mode not in ("100644", "100755"):
            raise Failed(f"{path} at {sha} is a {'link' if mode == SHIM_MODE else 'submodule'} "
                         f"(mode {mode}): a snapshot holds regular files only")
    out.sort(key=lambda e: e[2].encode())
    theirs = listed_entries(repo, sha, paths)
    if theirs != out:
        raise Failed(f"git ls-tree and the verified walk of {sha} disagree; nothing installed")
    return out


def snapshot_entries(repo: str, sha: str) -> list[tuple[str, str, str]]:
    """The engine's half: every file under SNAPSHOT at commit `sha`, verified (verified_entries)."""
    out = verified_entries(repo, sha, SNAPSHOT)
    if not {TEMPLATE, ENTRY} <= {p for _m, _o, p in out}:
        raise Failed(f"commit {sha} carries no {TEMPLATE} or no {ENTRY}: it predates ADR-043's install")
    return out


def split_layout(entries: list[tuple[str, str, str]]) -> bool:
    """Does the engine commit these entries list keep its operator data in the operator repository (after ADR-045
    step D)? As roots.operator_git reads it: no operator/ tree, the engine's own code, not the pre-move layout. A
    commit that is none of these (a fixture laid out as the old tree) keeps its data at its old paths."""
    paths = {p for _m, _o, p in entries}
    return (not any(p.startswith(OPERATOR_DIR + "/") for p in paths)
            and ENGINE_MARKER in paths and PRE_MOVE_MARKER not in paths)


def operator_entries(repo: str, sha: str) -> list[tuple[str, str, str]]:
    """The operator's half: every file under OPERATOR_PATHS at the operator repository's commit `sha`, verified as
    the engine's are, at its snapshot path under operator/."""
    out = verified_entries(repo, sha, OPERATOR_PATHS)
    if OPERATOR_MARKER not in {p for _m, _o, p in out}:
        raise Failed(f"operator commit {sha} carries no {OPERATOR_MARKER}: it is not the operator repository's "
                     f"(an engine sha given as --operator-sha?); nothing installed")
    return [(m, o, f"{OPERATOR_DIR}/{p}") for m, o, p in out]


def default_operator_repo(repo: str) -> str:
    """The operator clone beside the engine clone `repo`: <home>/projects/blueteam-fabric beside
    <home>/projects/agent-fabric, as roots.operator_clone places it. Read from the engine's place, never from a
    home: under sudo the process's own home is root's, and $HOME is the caller's to set."""
    return os.path.join(os.path.dirname(os.path.abspath(repo)), OPERATOR_CLONE)


def snapshot_name(sha: str, operator_sha: str | None) -> str:
    return f"fabric-{sha}" + (f"-{operator_sha}" if operator_sha else "")


def manifest_text(sha: str, entries: list[tuple[str, str, str]], operator_sha: str | None = None) -> str:
    return (f"sha {sha}\n" + (f"operator {operator_sha}\n" if operator_sha else "")
            + "".join(f"{m} {o}\t{p}\n" for m, o, p in entries))


def parse_manifest(text: str) -> tuple[str, str | None, list[tuple[str, str, str]]]:
    """(the engine sha, the operator sha or None, the entries)."""
    lines = text.split("\n")
    if not lines or not lines[0].startswith("sha ") or lines[-1] != "":
        raise ValueError("no sha line")
    sha = lines[0][4:]
    operator_sha = None
    body = lines[1:-1]
    if body and body[0].startswith("operator "):
        operator_sha = body[0][len("operator "):]
        body = body[1:]
    entries = []
    for line in body:
        meta, path = line.split("\t", 1)
        mode, oid = meta.split(" ")
        entries.append((mode, oid, path))
    return sha, operator_sha, entries


# --- install -------------------------------------------------------------------------------------------------------

def _own(fd_or_path, root: bool) -> None:
    if root:
        if isinstance(fd_or_path, int):
            os.fchown(fd_or_path, 0, 0)
        else:
            os.chown(fd_or_path, 0, 0, follow_symlinks=False)


def _mkdir(path: str, root: bool) -> None:
    os.mkdir(path, 0o755)
    os.chmod(path, 0o755)
    _own(path, root)


def _write_new(path: str, data: bytes, mode: int, root: bool) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    written = False
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fchmod(fd, mode)
        _own(fd, root)
        os.fsync(fd)
        written = True
    finally:
        os.close(fd)
        if not written:
            # Its name is random: no later run would find it to sweep (#484 F3).
            os.unlink(path)


def _write_atomic(path: str, data: bytes, mode: int, root: bool) -> None:
    """`path` replaced in one rename by a file written beside it."""
    d = os.path.dirname(path)
    tmp = os.path.join(d, f".{os.path.basename(path)}.tmp-{os.urandom(6).hex()}")
    _write_new(tmp, data, mode, root)
    try:
        os.replace(tmp, path)
    except OSError:
        os.unlink(tmp)
        raise


def _point(link: str, target: str, root: bool) -> None:
    """`link` made to name `target` in one rename, never absent in between."""
    tmp = os.path.join(os.path.dirname(link), f".{os.path.basename(link)}-{os.urandom(6).hex()}")
    os.symlink(target, tmp)
    try:
        _own(tmp, root)
        os.replace(tmp, link)
    except BaseException:
        os.unlink(tmp)  # a random name no sweep matches (#484 round 2)
        raise


def _ensure_dir(path: str, root: bool) -> None:
    if not os.path.isdir(path):
        os.makedirs(path, 0o755, exist_ok=True)
    os.chmod(path, 0o755)
    _own(path, root)


def snapshot_problems(snap: str, sha: str, entries: list[tuple[str, str, str]] | None, owner: int,
                      operator_sha: str | None = None) -> list[str]:
    """What is wrong with the snapshot at `snap` against its own MANIFEST (and `entries`, when given): an owner
    other than `owner`, anything group- or other-writable, a file whose content or mode is not its MANIFEST
    line's, a file the MANIFEST does not hold (a .pyc in __pycache__ aside), a MANIFEST of another sha or of
    another operator sha (none for a snapshot whose operator data came with the engine's commit)."""
    return [why for _op, why in snapshot_findings(snap, sha, entries, owner, operator_sha)]


def _operator_rel(rel: str) -> bool:
    return rel == OPERATOR_DIR or rel.startswith(OPERATOR_DIR + os.sep)


def snapshot_findings(snap: str, sha: str, entries: list[tuple[str, str, str]] | None, owner: int,
                      operator_sha: str | None = None) -> list[tuple[bool, str]]:
    """snapshot_problems, each with whether it is the operator half's: a path at or under <snap>/operator (the
    directory itself too: writable or foreign-owned, it takes new files), or the MANIFEST's operator sha. Told
    by the path before the message is formatted, so no message's wording decides it (#874 F3)."""
    problems: list[tuple[bool, str]] = []
    try:
        with open(os.path.join(snap, MANIFEST), encoding="utf-8") as f:
            text = f.read()
        msha, mop, mentries = parse_manifest(text)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [(False, f"{snap}/{MANIFEST} unreadable: {e}")]
    if msha != sha:
        problems.append((False, f"{snap}/{MANIFEST} names {msha}, not {sha}"))
    if mop != operator_sha:
        problems.append((True, f"{snap}/{MANIFEST} names operator {mop or '(none)'}, not {operator_sha or '(none)'}"))
    if entries is not None and mentries != entries:
        problems.append((False, f"{snap}/{MANIFEST} does not list the files of {sha}"))
    listed = {p: (m, o) for m, o, p in mentries}
    seen = set()
    for d, dirs, files in os.walk(snap):
        for path in [d, *(os.path.join(d, n) for n in files), *(os.path.join(d, n) for n in dirs if
                                                                  os.path.islink(os.path.join(d, n)))]:
            st = os.lstat(path)
            op = _operator_rel(os.path.relpath(path, snap))
            if st.st_uid != owner:
                problems.append((op, f"{path} is owned by uid {st.st_uid}, not {owner}"))
            if st.st_mode & 0o022:
                problems.append((op, f"{path} is group- or other-writable ({stat.filemode(st.st_mode)})"))
            if stat.S_ISLNK(st.st_mode):
                problems.append((op, f"{path} is a link"))
        for n in files:
            path = os.path.join(d, n)
            rel = os.path.relpath(path, snap)
            if rel == MANIFEST:
                continue
            if rel not in listed:
                if not (os.path.basename(d) == "__pycache__" and n.endswith(".pyc")):
                    problems.append((_operator_rel(rel), f"{rel}: in the snapshot, not in its MANIFEST"))
                continue
            seen.add(rel)
            mode, oid = listed[rel]
            st = os.lstat(path)
            if not stat.S_ISREG(st.st_mode):
                continue
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError as e:
                problems.append((_operator_rel(rel), f"{rel}: unreadable ({e})"))
                continue
            if blob_id(data) != oid:
                problems.append((_operator_rel(rel), f"{rel}: content is not its MANIFEST blob {oid}"))
            want = 0o755 if mode == "100755" else 0o644
            if stat.S_IMODE(st.st_mode) != want:
                problems.append((_operator_rel(rel), f"{rel}: mode {stat.S_IMODE(st.st_mode):o}, not {want:o}"))
    for rel in sorted(set(listed) - seen):
        problems.append((_operator_rel(rel), f"{rel}: in the MANIFEST, not in the snapshot"))
    return problems


def _compile(tree: str, final: str, root: bool) -> str:
    """The snapshot's modules compiled by the interpreter that runs them, as checked-hash .pyc files: a .pyc is
    used only while it matches its source's hash, so one that does not match is never what runs. The paths
    recorded are the final name's."""
    if not os.access(FABRIC_PYTHON, os.X_OK):
        return f"not compiled: {FABRIC_PYTHON} is absent (the guards then compile in memory)"
    try:
        r = subprocess.run([FABRIC_PYTHON, "-I", "-S", "-m", "compileall", "-q", "--invalidation-mode",
                            "checked-hash", "-s", tree, "-p", final, tree],
                           env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Failed(f"compileall could not run: {e}") from None
    if r.returncode != 0:
        last = (r.stdout.decode("utf-8", "replace").strip().splitlines() or [f"exit {r.returncode}"])[-1]
        raise Failed(f"compileall failed: {last}; nothing installed")
    for d, dirs, files in os.walk(tree):
        os.chmod(d, 0o755)
        _own(d, root)
        if os.path.basename(d) == "__pycache__":
            for n in files:
                os.chmod(os.path.join(d, n), 0o644)
                _own(os.path.join(d, n), root)
    return f"compiled with {FABRIC_PYTHON} (checked-hash .pyc)"


def _build(sources: list[tuple[str, list[tuple[str, str, str]]]], sha: str, operator_sha: str | None,
           entries, managed: str, root: bool) -> tuple[str, str]:
    """The snapshot written under a temporary name beside its final one; (that name, how it was compiled).
    `sources` pairs each repository with the entries read from it (the engine's, and the operator's when split);
    `entries` is all of them, the MANIFEST's."""
    final = os.path.join(managed, snapshot_name(sha, operator_sha))
    tmp = f"{final}.tmp-{os.urandom(6).hex()}"
    _mkdir(tmp, root)
    os.chmod(tmp, 0o700)          # nothing reads a half-written snapshot
    made = {tmp}
    try:
        for repo, part in sources:
            store = Store(repo)
            try:
                for mode, oid, path in part:
                    parts = path.split("/")
                    d = tmp
                    for p in parts[:-1]:
                        d = os.path.join(d, p)
                        if d not in made:
                            _mkdir(d, root)
                            made.add(d)
                    _write_new(os.path.join(d, parts[-1]), store.read(oid, "blob"),
                               0o755 if mode == "100755" else 0o644, root)
            finally:
                store.close()
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    _write_new(os.path.join(tmp, MANIFEST), manifest_text(sha, entries, operator_sha).encode(), 0o644, root)
    try:
        compiled = _compile(tmp, final, root)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    os.chmod(tmp, 0o755)
    return tmp, compiled


# --- the channel plugin's marketplace ------------------------------------------------------------------------------

def _arch(machine: str | None = None) -> str | None:
    return ARCHES.get((machine or os.uname().machine).lower())


def channel_pin(release_text: str | None, machine: str | None = None) -> dict:
    """What root takes from the pin for the marketplace, each value checked: channel_plugin's two names, and the
    current release's version and tag, and its build for this architecture: the asset's name, size, SHA-256 and
    `root`, `channel_bridge_sha256`, and the repository its url names."""
    cp = channel_plugin(release_text)
    arch = _arch(machine)
    try:
        doc = json.loads(release_text or "")
        version = doc["current"]
        release = doc["releases"][version]
        build = release[arch] if arch else None
        tag = release["tag"]
    except (ValueError, KeyError, TypeError) as e:
        raise Failed(f"{RELEASE} names no current release with a build for {arch or os.uname().machine} "
                     f"({e.__class__.__name__})") from None
    if not (isinstance(build, dict) and isinstance(version, str) and PIN_WORD.fullmatch(version)
            and isinstance(tag, str) and PIN_WORD.fullmatch(tag)):
        raise Failed(f"{RELEASE}'s current release has no usable version, tag or {arch} build")
    for key, rule in (("name", PIN_WORD), ("root", PIN_WORD), ("sha256", HEX64), ("channel_bridge_sha256", HEX64)):
        if not (isinstance(build.get(key), str) and rule.fullmatch(build[key])):
            raise Failed(f"{RELEASE}'s {version} {arch} build has no usable {key}")
    if not (type(build.get("size")) is int and build["size"] > 0):
        raise Failed(f"{RELEASE}'s {version} {arch} build has no usable size")
    # The repository is the asset url's, never spelled here: a generic file names no managed project, and the url is
    # what the accounts' own install fetches, so the refusal's `gh` line names the same release.
    m = ASSET_URL.fullmatch(build["url"]) if isinstance(build.get("url"), str) else None
    if not m:
        raise Failed(f"{RELEASE}'s {version} {arch} build has no usable url (a GitHub release asset)")
    return {**cp, "version": version, "tag": tag, "name": build["name"], "size": build["size"],
            "sha256": build["sha256"], "root": build["root"], "bridge_sha256": build["channel_bridge_sha256"],
            "repo": m.group(1)}


def version_dir(pin: dict) -> str:
    return f"{pin['marketplace']}-{pin['version']}-{pin['sha256'][:12]}"


def _version_dir_re(marketplace: str, leftovers: bool = False) -> re.Pattern:
    tail = r"(\.(tmp|bad)-[0-9a-f]{12})?" if leftovers else ""
    return re.compile(re.escape(marketplace) + r"-([A-Za-z0-9][A-Za-z0-9._+-]{0,199})-([0-9a-f]{12})" + tail, re.ASCII)


def bridge_path(plugin: str) -> str:
    return "/".join((plugin, *BRIDGE))


def market_manifest_text(pin: dict, entries: list[tuple[str, str, str]]) -> str:
    return (f"marketplace {pin['marketplace']} {pin['version']} {pin['sha256']}\n"
            + "".join(f"{m} {h}\t{p}\n" for m, h, p in entries))


def parse_market_manifest(text: str) -> tuple[tuple[str, str, str], list[tuple[str, str, str]]]:
    lines = text.split("\n")
    head = lines[0].split(" ")
    if len(head) != 4 or head[0] != "marketplace" or lines[-1] != "":
        raise ValueError("no marketplace line")
    entries = []
    for line in lines[1:-1]:
        meta, path = line.split("\t", 1)
        mode, digest = meta.split(" ")
        entries.append((mode, digest, path))
    return (head[1], head[2], head[3]), entries


def _file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def marketplace_problems(vdir: str, owner: int, pin: dict | None = None) -> list[str]:
    """What is wrong with the version directory `vdir` against its own MANIFEST: a MANIFEST whose line does not
    name the directory, an owner other than `owner`, anything group- or other-writable, a link or anything not a
    file or a directory, a file whose content or mode is not its MANIFEST line's, a file or directory the
    MANIFEST does not account for. With `pin` (the directory the pin names), also its line against the pin's and
    the bridge's digest against channel_bridge_sha256."""
    problems: list[str] = []
    try:
        with open(os.path.join(vdir, MANIFEST), encoding="utf-8") as f:
            (market, version, digest), entries = parse_market_manifest(f.read())
    except (OSError, ValueError, UnicodeDecodeError) as e:
        return [f"{vdir}/{MANIFEST} unreadable: {e}"]
    if f"{market}-{version}-{digest[:12]}" != os.path.basename(vdir) or not HEX64.fullmatch(digest):
        problems.append(f"{vdir}/{MANIFEST} names {market} {version} {digest[:12]}, not its directory")
    listed = {p: (m, h) for m, h, p in entries}
    if pin is not None:
        if (market, version, digest) != (pin["marketplace"], pin["version"], pin["sha256"]):
            problems.append(f"{vdir}/{MANIFEST} names {market} {version} {digest}, not the pin's "
                            f"{pin['marketplace']} {pin['version']} {pin['sha256']}")
        if listed.get(bridge_path(pin["plugin"])) != ("0755", pin["bridge_sha256"]):
            problems.append(f"{vdir}/{MANIFEST} lists no executable {bridge_path(pin['plugin'])} of "
                            f"channel_bridge_sha256 {pin['bridge_sha256'][:12]}")
    needed = {""} | {"/".join(p.split("/")[:i]) for p in listed for i in range(1, p.count("/") + 1)}
    seen = set()
    for d, dirs, files in os.walk(vdir):
        for path in [d, *(os.path.join(d, n) for n in files), *(os.path.join(d, n) for n in dirs
                                                                 if os.path.islink(os.path.join(d, n)))]:
            st = os.lstat(path)
            if st.st_uid != owner:
                problems.append(f"{path} is owned by uid {st.st_uid}, not {owner}")
            if st.st_mode & 0o022:
                problems.append(f"{path} is group- or other-writable ({stat.filemode(st.st_mode)})")
            if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                problems.append(f"{path} is a link or not a file")
        rel_d = os.path.relpath(d, vdir)
        if (rel_d if rel_d != "." else "") not in needed:
            problems.append(f"{rel_d}/: in the marketplace, holding no file of its MANIFEST")
        for n in files:
            path = os.path.join(d, n)
            rel = os.path.relpath(path, vdir)
            if rel == MANIFEST:
                continue
            if rel not in listed:
                problems.append(f"{rel}: in the marketplace, not in its MANIFEST")
                continue
            seen.add(rel)
            mode, want = listed[rel]
            st = os.lstat(path)
            if not stat.S_ISREG(st.st_mode):
                continue
            try:
                got = _file_sha256(path)
            except OSError as e:
                problems.append(f"{rel}: unreadable ({e})")
                continue
            if got != want:
                problems.append(f"{rel}: content is not its MANIFEST sha256 {want[:12]}")
            if f"{stat.S_IMODE(st.st_mode):04o}" != mode:
                problems.append(f"{rel}: mode {stat.S_IMODE(st.st_mode):o}, not {mode}")
    for rel in sorted(set(listed) - seen):
        problems.append(f"{rel}: in the MANIFEST, not in the marketplace")
    return problems


def _copy_archive(src: str, dest: str, pin: dict, root: bool) -> None:
    """`src` copied to `dest` (a new file in root's own directory) while hashed; Failed unless the copy is the pin's
    size and SHA-256. Opened without following a link at its last component and never blocking (a FIFO named for
    the archive would hold root), and read no further than the pin's size."""
    try:
        fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as e:
        raise Failed(f"--plugin-archive {src} cannot be opened as a file, links not followed ({e.strerror})") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Failed(f"--plugin-archive {src} is not a regular file")
        if st.st_size != pin["size"]:
            raise Failed(f"--plugin-archive {src} is {st.st_size} bytes, the pin's {pin['name']} {pin['size']}; "
                         "nothing installed")
        out = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            _own(out, root)
            h = hashlib.sha256()
            n = 0
            while n <= pin["size"]:
                chunk = os.read(fd, 1 << 20)
                if not chunk:
                    break
                n += len(chunk)
                h.update(chunk)
                view = memoryview(chunk)
                while view:
                    view = view[os.write(out, view):]
        finally:
            os.close(out)
    finally:
        os.close(fd)
    if n != pin["size"] or h.hexdigest() != pin["sha256"]:
        raise Failed(f"--plugin-archive {src} does not hash to the pin's {pin['name']} "
                     f"(sha256 {h.hexdigest()[:12]}…, {n} bytes; the pin says {pin['sha256'][:12]}…, {pin['size']}); "
                     "nothing installed")


def _archive_part(part: str, name: str) -> str:
    try:
        part.encode("utf-8")
    except UnicodeEncodeError:
        raise Failed(f"the archive has a member whose name is not UTF-8: {name[:60]!r}") from None
    if part == MANIFEST or not part.isprintable() or len(part.encode("utf-8")) > 255:
        raise Failed(f"the archive has a member whose name no marketplace may hold: {name[:60]!r}")
    return part


def _extract_plugin(archive: str, pin: dict, dest: str, root: bool) -> list[tuple[str, str, str]]:
    """The archive's <root>/claude-plugin/ files written under `dest` (an empty directory), by this file and with
    fixed modes; (mode, sha256, path) per file, sorted by path. Every member is judged first, as the accounts' own
    install judges it, whether or not it is written."""
    entries: list[tuple[str, str, str]] = []
    seen: set[tuple[str, ...]] = set()
    made = {dest}
    total = 0
    count = 0
    try:
        with open(archive, "rb") as fh, tarfile.open(fileobj=fh, mode="r|gz") as tf:
            for info in tf:
                count += 1
                if count > MAX_MEMBERS:
                    raise Failed(f"the archive has more than {MAX_MEMBERS} members")
                name = info.name
                if "\0" in name or name.startswith("/"):
                    raise Failed(f"the archive has a member that is absolute or not a name: {name[:60]!r}")
                parts = tuple(p for p in name.split("/") if p not in ("", "."))
                if ".." in parts:
                    raise Failed(f"the archive has a member with '..': {name[:60]!r}")
                if not parts or parts[0] != pin["root"]:
                    raise Failed(f"the archive has a member outside {pin['root']}: {name[:60]!r}")
                if not (info.isreg() or info.isdir()):
                    raise Failed(f"the archive has a member that is not a file or a directory (a link or a device): "
                                 f"{name[:60]!r}")
                if parts in seen:
                    raise Failed(f"the archive has {name[:60]!r} twice")
                seen.add(parts)
                if parts[1:2] != (ARCHIVE_DIR,) or len(parts) == 2 or info.isdir():
                    # Directories are made for the files they hold, so the tree holds none the MANIFEST cannot account for.
                    continue
                rel = [_archive_part(p, name) for p in parts[2:]]
                total += info.size
                if total > MAX_PLUGIN_BYTES:
                    raise Failed(f"the archive's {ARCHIVE_DIR}/ unpacks to more than {MAX_PLUGIN_BYTES} bytes")
                src = tf.extractfile(info)
                data = src.read(info.size + 1) if src is not None else b""
                if len(data) != info.size:
                    raise Failed(f"{name[:60]!r} is not the size its header says")
                d = dest
                for p in rel[:-1]:
                    d = os.path.join(d, p)
                    if d not in made:
                        _mkdir(d, root)
                        made.add(d)
                mode = 0o755 if info.mode & 0o111 else 0o644
                _write_new(os.path.join(d, rel[-1]), data, mode, root)
                entries.append((f"{mode:04o}", hashlib.sha256(data).hexdigest(), "/".join(rel)))
    except Failed:
        raise
    except (tarfile.TarError, OSError, EOFError, zlib.error, ValueError) as e:
        raise Failed(f"the archive could not be read ({str(e).splitlines()[0][:160] if str(e) else type(e).__name__}); "
                     "nothing installed") from None
    entries.sort(key=lambda e: e[2].encode("utf-8"))
    return entries


def _read_plugin_json(path: str):
    with open(path, "rb") as f:
        raw = f.read(MAX_PLUGIN_JSON + 1)
    if len(raw) > MAX_PLUGIN_JSON:
        raise ValueError("larger than 4 MiB")
    return json.loads(raw.decode("utf-8"))


def judge_plugin(tree: str, pin: dict) -> str | None:
    """Why the marketplace tree at `tree` is not the plugin the pin names, or None: carrier_plugin.judge_tree's
    tests (which root cannot import), and the bridge's digest against channel_bridge_sha256."""
    bridge_at = os.path.join(tree, pin["plugin"], *BRIDGE)
    try:
        market = _read_plugin_json(os.path.join(tree, ".claude-plugin", "marketplace.json"))
        plugin = _read_plugin_json(os.path.join(tree, pin["plugin"], ".claude-plugin", "plugin.json"))
        bridge = os.lstat(bridge_at)
    except (OSError, ValueError) as e:
        return f"the archive has no usable {ARCHIVE_DIR}/ ({str(e).splitlines()[0][:160] if str(e) else type(e).__name__})"
    if not (isinstance(market, dict) and market.get("name") == pin["marketplace"]):
        return f"the archive's marketplace is not named {pin['marketplace']}"
    if not (isinstance(plugin, dict) and plugin.get("name") == pin["plugin"]):
        return f"the archive's plugin is not named {pin['plugin']}"
    if plugin.get("version") != pin["version"]:
        return f"the archive's plugin says version {json.dumps(plugin.get('version'))[:40]}, the pin says {pin['version']}"
    if not (stat.S_ISREG(bridge.st_mode) and bridge.st_mode & 0o100):
        return f"the archive's bridge ({'/'.join(BRIDGE)}) is not an executable file"
    got = _file_sha256(bridge_at)
    if got != pin["bridge_sha256"]:
        return f"the archive's bridge has sha256 {got[:12]}…, the pin's channel_bridge_sha256 is {pin['bridge_sha256'][:12]}…"
    return None


def _build_marketplace(pin: dict, archive: str, mk: str, root: bool, say) -> str:
    """The version directory written under a temporary name beside its final one, from a hashed copy of
    `archive` that is removed however this ends; returns that temporary name."""
    work = os.path.join(mk, f".archive-{os.urandom(6).hex()}")
    _mkdir(work, root)
    os.chmod(work, 0o700)
    try:
        copy = os.path.join(work, "archive")
        _copy_archive(archive, copy, pin, root)
        say(f"read {archive}: {pin['size']} bytes, sha256 {pin['sha256'][:12]}…, the pin's {pin['name']}")
        tmp = os.path.join(mk, f"{version_dir(pin)}.tmp-{os.urandom(6).hex()}")
        _mkdir(tmp, root)
        os.chmod(tmp, 0o700)          # nothing reads a half-written marketplace
        try:
            entries = _extract_plugin(copy, pin, tmp, root)
            why = judge_plugin(tmp, pin)
            if why:
                raise Failed(f"{why}; nothing installed")
            _write_new(os.path.join(tmp, MANIFEST), market_manifest_text(pin, entries).encode(), 0o644, root)
            os.chmod(tmp, 0o755)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        say(f"{ARCHIVE_DIR}/ extracted: {len(entries)} files, the bridge's sha256 the pin's channel_bridge_sha256")
        return tmp
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _marketplace_ready(pin: dict, archive: str | None, prefix: str, root: bool, again: str, say) -> str:
    """The pin's version directory in place under <prefix>/marketplace, reused when its MANIFEST matches, else
    built from `archive`; its name. The link is not touched here."""
    mk = os.path.join(prefix, "marketplace")
    _ensure_dir(mk, root)
    name = version_dir(pin)
    final = os.path.join(mk, name)
    owner = 0 if root else os.geteuid()
    if os.path.isdir(final) and not os.path.islink(final) and not marketplace_problems(final, owner, pin):
        say(f"marketplace {final} already in place, its MANIFEST matching"
            + ("; --plugin-archive not read" if archive else ""))
        return name
    if archive is None:
        raise Failed(f"the channel plugin's marketplace {name} is not in place and needs --plugin-archive: as the login, "
                     f"gh release download {pin['tag']} -R {pin['repo']} -p {pin['name']} -D <dir>, then "
                     f"sudo fabric-managed install {again} --plugin-archive <dir>/{pin['name']}")
    built = _build_marketplace(pin, archive, mk, root, say)
    if os.path.lexists(final):
        bad = f"{final}.bad-{os.urandom(6).hex()}"
        os.rename(final, bad)
        os.rename(built, final)
        shutil.rmtree(bad, ignore_errors=True)
        say(f"marketplace {final} replaced: the one there did not match its MANIFEST")
    else:
        os.rename(built, final)
        say(f"marketplace {final} written")
    return name


def _repoint(link: str, before: str | None, root: bool) -> None:
    """`link` put back to what it named before an install began, or removed if it named nothing."""
    if before is not None:
        _point(link, before, root)
    elif os.path.lexists(link):
        os.unlink(link)


def install(sha: str, repo: str = FABRIC, prefix: str = PREFIX, etc: str = ETC, rc: str = RC,
            say=print, plugin_archive: str | None = None, machine: str | None = None,
            operator_sha: str | None = None, operator_repo: str | None = None) -> None:
    """Install the snapshot of commit `sha` (with the operator repository's commit `operator_sha` under operator/
    when the engine commit keeps no operator tree), the channel plugin's marketplace where its template asks for
    it (from `plugin_archive` unless the pinned version is already in place), and the managed file it renders,
    step by step, each said in a line."""
    root = os.geteuid() == 0
    os.umask(0o022)
    engine = snapshot_entries(repo, sha)
    say(f"read {len(engine)} files at {sha}, every object hashed against its id")
    sources = [(repo, engine)]
    if split_layout(engine):
        if operator_sha is None:
            # Raised before anything is written: the operator data would otherwise be missing from the snapshot,
            # and the guards would fall back to the login's clone.
            raise Usage(f"commit {sha} keeps no {OPERATOR_DIR}/ tree (after ADR-045 step D): name the operator "
                        f"repository's commit with --operator-sha (git -C <operator clone> ls-remote origin "
                        f"refs/heads/main); nothing installed")
        op_repo = operator_repo or default_operator_repo(repo)
        ops = operator_entries(op_repo, operator_sha)
        say(f"read {len(ops)} operator files at {operator_sha} in {op_repo}, every object hashed against its id")
        sources.append((op_repo, ops))
    else:
        if operator_sha is not None:
            say(f"commit {sha} carries the operator's data in its own {OPERATOR_DIR}/ tree; "
                f"--operator-sha {operator_sha} not read")
        operator_sha = None
    entries = sorted((e for _r, part in sources for e in part), key=lambda e: e[2].encode())
    again = f"--sha {sha}" + (f" --operator-sha {operator_sha}" if operator_sha else "")
    managed = os.path.join(prefix, "managed")
    _ensure_dir(prefix, root)
    _ensure_dir(managed, root)
    final = os.path.join(managed, snapshot_name(sha, operator_sha))
    owner = 0 if root else os.geteuid()
    if (os.path.isdir(final) and not os.path.islink(final)
            and not snapshot_problems(final, sha, entries, owner, operator_sha)):
        say(f"snapshot {final} already in place, its MANIFEST matching")
    else:
        built, compiled = _build(sources, sha, operator_sha, entries, managed, root)
        say(compiled)
        if os.path.lexists(final):
            # A snapshot under this name that does not match (altered, or cut off mid-build by an older layout):
            # moved aside, not reused, and removed once the new one stands.
            bad = f"{final}.bad-{os.urandom(6).hex()}"
            os.rename(final, bad)
            os.rename(built, final)
            shutil.rmtree(bad, ignore_errors=True)
            say(f"snapshot {final} replaced: the one there did not match its MANIFEST")
        else:
            os.rename(built, final)
            say(f"snapshot {final} written")
    # Everything that can refuse runs before `current` moves, and a failed /etc write moves it back: the managed
    # file in force names hook_entry under `current`, so a swap left behind a failure would run the new snapshot's
    # code from the old file (review of #451, F15). The kept copy, which only a reboot reads, is written beside
    # its name first and renamed after /etc: written after /etc, its failure left a reboot to restore the old file
    # under the new `current` (#451 fold, F19).
    # The marketplace's link moves beside `current` and goes back with it: the managed file names the link, so a
    # link left on a new version behind a failure would start the new bridge under the old file.
    with open(os.path.join(final, TEMPLATE), encoding="utf-8") as f:
        template_text = f.read()
    release_text = _read_optional(os.path.join(final, RELEASE))
    rendered = render(template_text, prefix, release_text, _read_optional(os.path.join(final, ROSTER))).encode()
    market = None
    if template_asks_marketplace(template_text):
        pin = channel_pin(release_text, machine)
        market = (os.path.join(prefix, "marketplace"), pin["marketplace"],
                  _marketplace_ready(pin, plugin_archive, prefix, root, again, say))
    elif plugin_archive is not None:
        say(f"the template at {sha} names no marketplace; --plugin-archive not read")
    _ensure_dir(etc, root)
    kept = os.path.join(managed, "managed-settings.json")
    staged_kept = os.path.join(managed, f".managed-settings.json.tmp-{os.urandom(6).hex()}")
    _write_new(staged_kept, rendered, 0o644, root)
    mlink = os.path.join(market[0], market[1]) if market else None
    mbefore = os.readlink(mlink) if mlink and os.path.islink(mlink) else None
    if market:
        try:
            _point(mlink, market[2], root)
        except BaseException:
            os.unlink(staged_kept)
            raise
        say(f"{mlink} -> {market[2]}" + (f" (was {mbefore})" if mbefore and mbefore != market[2] else ""))
    link = os.path.join(managed, "current")
    before = os.readlink(link) if os.path.islink(link) else None
    try:
        _point(link, os.path.basename(final), root)
    except BaseException:
        os.unlink(staged_kept)
        if mlink:
            _repoint(mlink, mbefore, root)
            say(f"{mlink} put back to {mbefore or '(none)'}: {link} could not be swapped")
        raise
    say(f"{link} -> {os.path.basename(final)}" + (f" (was {before})" if before and before != os.path.basename(final)
                                                  else ""))
    try:
        _write_atomic(os.path.join(etc, "managed-settings.json"), rendered, 0o644, root)
    except BaseException:
        os.unlink(staged_kept)
        _repoint(link, before, root)
        say(f"{link} put back to {before or '(none)'}: the managed file could not be written")
        if mlink:
            _repoint(mlink, mbefore, root)
            say(f"{mlink} put back to {mbefore or '(none)'}")
        raise
    try:
        os.replace(staged_kept, kept)
    except BaseException:
        os.unlink(staged_kept)
        raise
    say(f"{os.path.join(etc, 'managed-settings.json')} written (a copy kept at {kept})")
    if os.path.isdir(os.path.dirname(rc)):
        script = ("#!/bin/sh\n# agent-fabric ADR-043: /etc does not survive this AppVM's reboot and /usr/local does;"
                  " written by tools/fabric/managed_settings.py install.\n"
                  f"install -D -m 0644 {shlex.quote(kept)} {shlex.quote(os.path.join(BOOT_ETC, 'managed-settings.json'))}\n")
        _write_atomic(rc, script.encode(), 0o755, root)
        say(f"{rc} written: the managed file is restored at boot")
    for name in sorted(os.listdir(managed)):
        path = os.path.join(managed, name)
        keep = name in (os.path.basename(final), before, "current", "managed-settings.json")
        stale = SNAP_NAME.fullmatch(name) or re.fullmatch(r"fabric-[0-9a-f]{40}(-[0-9a-f]{40})?\.(tmp|bad)-[0-9a-f]{12}",
                                                          name)
        if not keep and stale and os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
            say(f"removed {path}")
    if market:
        mk, name, target = market
        mine = _version_dir_re(name, leftovers=True)
        for entry in sorted(os.listdir(mk)):
            path = os.path.join(mk, entry)
            keep = entry in (target, mbefore, name)
            stale = mine.fullmatch(entry) or ARCHIVE_TMP.fullmatch(entry)
            if not keep and stale and os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path, ignore_errors=True)
                say(f"removed {path}")
    say(f"installed: managed settings in force from {os.path.basename(final)}"
        + (f", the channel plugin from {market[2]}" if market else ""))


def restore(prefix: str = PREFIX, etc: str = ETC, say=print) -> None:
    root = os.geteuid() == 0
    kept = os.path.join(prefix, "managed", "managed-settings.json")
    st = os.lstat(kept)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != (0 if root else os.geteuid()) or st.st_mode & 0o022:
        raise Failed(f"{kept} is not a regular file only its owner writes; not restored")
    with open(kept, "rb") as f:
        data = f.read()
    os.umask(0o022)
    _ensure_dir(etc, root)
    _write_atomic(os.path.join(etc, "managed-settings.json"), data, 0o644, root)
    say(f"{os.path.join(etc, 'managed-settings.json')} restored from {kept}")


# --- check ---------------------------------------------------------------------------------------------------------

# The worst finding names the state: an altered install outranks one that is not there (nothing is in force, whatever
# else cannot be read), which outranks one that cannot be read, which outranks one merely behind the ref.
SEVERITY = ("tampered", "missing", "unreadable", "drifted")
MAX_REASONS = 20


def _owned_safely(path: str, owner: int) -> str | None:
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        return f"{path} is a link"
    if st.st_uid != owner:
        return f"{path} is owned by uid {st.st_uid}, not {owner}"
    if st.st_mode & 0o022:
        return f"{path} is group- or other-writable ({stat.filemode(st.st_mode)})"
    return None


def _git_optional(repo: str, ref: str, path: str) -> str | None:
    try:
        return _git(repo, "show", f"{ref}:{path}").decode("utf-8")
    except Failed:
        return None


def _ancestor_problems(path: str, owner: int, top: str) -> list[str]:
    """Each directory from `path` up to `top` (/ on a host) that root does not own, or the expected owner, or
    that a group or others may write: any of them could swap what lies below it."""
    problems = []
    p, top = os.path.realpath(path), os.path.realpath(top)
    while True:
        st = os.lstat(p)
        if st.st_uid not in (0, owner):
            problems.append(f"{p} is owned by uid {st.st_uid}, not root")
        if st.st_mode & 0o022:
            problems.append(f"{p} is group- or other-writable ({stat.filemode(st.st_mode)})")
        if p == top or p == os.path.dirname(p):
            return problems
        p = os.path.dirname(p)


def marketplace_findings(prefix: str, pin: dict, owner: int, top: str = "/", ref: str = "origin/main") -> list[tuple[str, str]]:
    """The channel plugin's marketplace against `pin` (the pin at `ref`): (state, reason) pairs, none when it is in
    force."""
    mk = os.path.join(prefix, "marketplace")
    link = marketplace_path(prefix, pin["marketplace"])
    if not os.path.lexists(link):
        return [("missing", f"{link} is absent: the channel plugin's marketplace is not installed")]
    if not os.path.islink(link):
        return [("tampered", f"{link} is not a link")]
    found: list[tuple[str, str]] = []
    if os.lstat(link).st_uid != owner:
        found.append(("tampered", f"{link} is owned by uid {os.lstat(link).st_uid}, not {owner}"))
    target = os.readlink(link)
    vdir = os.path.join(mk, target)
    if not _version_dir_re(pin["marketplace"]).fullmatch(target):
        return found + [("tampered", f"{link} points at {target}, not a {pin['marketplace']}-<version>-<digest> beside it")]
    if not os.path.isdir(vdir) or os.path.islink(vdir):
        return found + [("missing", f"{link} points at {target}, which is not a marketplace directory")]
    want = version_dir(pin)
    if target != want:
        found.append(("drifted", f"{link} points at {target}; the pin at {ref} names {want}"))
    for why in marketplace_problems(vdir, owner, pin if target == want else None):
        found.append(("unreadable" if "MANIFEST unreadable" in why else "tampered", why))
    for why in _ancestor_problems(mk, owner, top):
        found.append(("tampered", why))
    return found


def _drift(snapshot: str, mine: set, theirs: set, where: str) -> list[tuple[str, str]]:
    if mine == theirs:
        return []
    paths = sorted({p for _m, _o, p in mine ^ theirs})
    return [("drifted", f"the snapshot {snapshot} differs from {where} in {len(paths)} path(s): "
                        f"{', '.join(paths[:5])}" + (" …" if len(paths) > 5 else ""))]


def _state(found: list[tuple[str, str]]) -> str:
    return next((s for s in SEVERITY if any(k == s for k, _w in found)), "in force")


def check(repo: str = FABRIC, ref: str = "origin/main", prefix: str = PREFIX, etc: str = ETC, owner: int = 0,
          fabric_python: str = FABRIC_PYTHON, jq_dirs: tuple[str, ...] = JQ_DIRS, top: str = "/",
          machine: str | None = None, operator_repo: str | None = None, operator_ref: str = "origin/main") -> dict:
    """Is ADR-043 rules 1-2's install in force on this host against `ref`, with the channel plugin's marketplace
    where that ref's template asks for it? Cheap: files and git plumbing only, no session is started (that is
    `probe`). `top` is where the marketplace's walk up its directories stops: / on a host, a scratch directory
    in a test. Where the engine at `ref` keeps no operator tree (after ADR-045 step D), the snapshot's operator/
    is held against `operator_ref` in `operator_repo` (default: the clone beside `repo`), and its drift is said
    apart from the engine's: `operator_state` (in force, tampered, drifted or unreadable: the snapshot's problems
    with the operator's files, then its drift from that main) and `operator_reasons`, keys present only then."""
    found: list[tuple[str, str]] = []
    # The operator half's own verdict against the operator's main, after step D only: (state, reasons).
    operator: tuple[str, list[str]] | None = None
    op_problems: list[tuple[str, str]] = []
    etc_file = os.path.join(etc, "managed-settings.json")
    managed = os.path.join(prefix, "managed")
    snapshot = None
    operator_snapshot = None
    have = None
    if not os.path.lexists(etc_file):
        found.append(("missing", f"{etc_file} is absent"))
    else:
        for p in (etc, etc_file):
            why = _owned_safely(p, owner)
            if why:
                found.append(("tampered", why))
        try:
            with open(etc_file, "rb") as f:
                have = f.read()
        except OSError as e:
            found.append(("unreadable", f"{etc_file}: {e}"))
    pin = None
    try:
        # A tree without the pin or the roster renders only if its template names nothing they fill.
        release_text = _git_optional(repo, ref, RELEASE)
        template_text = _git(repo, "show", f"{ref}:{TEMPLATE}").decode("utf-8")
        want = render(template_text, prefix, release_text, _git_optional(repo, ref, ROSTER)).encode()
        if template_asks_marketplace(template_text):
            pin = channel_pin(release_text, machine)
    except (Failed, ValueError, UnicodeDecodeError) as e:
        want = None
        found.append(("unreadable", f"the template at {ref}: {e}"))
    if have is not None and want is not None and have != want:
        found.append(("drifted", f"{etc_file} is not the template at {ref} rendered for {prefix}"))
    kept = os.path.join(managed, "managed-settings.json")
    if have is not None and os.path.isfile(kept):
        try:
            with open(kept, "rb") as f:
                if f.read() != have:
                    found.append(("drifted", f"{kept} is not {etc_file}: a reboot's restore would bring back another file"))
        except OSError as e:
            found.append(("unreadable", f"{kept}: {e}"))
    link = os.path.join(managed, "current")
    if not os.path.lexists(link):
        found.append(("missing", f"{link} is absent"))
    elif not os.path.islink(link):
        found.append(("tampered", f"{link} is not a link"))
    else:
        target = os.readlink(link)
        m = SNAP_NAME.fullmatch(target)
        snap = os.path.join(managed, target)
        if not m:
            found.append(("tampered", f"{link} points at {target}, not a fabric-<sha> beside it"))
        elif not os.path.isdir(snap) or os.path.islink(snap):
            found.append(("missing", f"{link} points at {target}, which is not a snapshot directory"))
        else:
            snapshot, operator_snapshot = m.group(1), m.group(2)
            for p in (prefix, managed, link):
                why = _owned_safely(p, owner) if p != link else (
                    None if os.lstat(p).st_uid == owner else f"{p} is owned by uid {os.lstat(p).st_uid}, not {owner}")
                if why:
                    found.append(("tampered", why))
            for op, why in snapshot_findings(snap, snapshot, None, owner, operator_snapshot):
                found.append(("unreadable" if "MANIFEST unreadable" in why else "tampered", why))
                # A problem of the operator's files is the operator half's too: compared with its main alone, a
                # copy edited in place would read as in force.
                if op:
                    op_problems.append(found[-1])
            try:
                with open(os.path.join(snap, MANIFEST), encoding="utf-8") as f:
                    _sha, _op, mine = parse_manifest(f.read())
                theirs = listed_entries(repo, ref)
                if not split_layout(theirs):
                    found += _drift(target, set(mine), set(theirs), ref)
                else:
                    ours = {e for e in mine if not e[2].startswith(OPERATOR_DIR + "/")}
                    found += _drift(target, ours, set(theirs), ref)
                    op_repo = operator_repo or default_operator_repo(repo)
                    op_found = list(op_problems)
                    try:
                        op = {(m_, o, f"{OPERATOR_DIR}/{p}")
                              for m_, o, p in listed_entries(op_repo, operator_ref, OPERATOR_PATHS)}
                    except Failed as e:
                        drift = [("unreadable", f"the operator's paths at {operator_ref} in {op_repo}: {e}")]
                    else:
                        drift = _drift(target, set(mine) - ours, op, f"the operator's {operator_ref} ({op_repo})")
                    found += drift
                    op_found += drift
                    operator = _state(op_found), [w for _k, w in op_found]
            except (OSError, ValueError):
                pass   # an unreadable MANIFEST is reported by snapshot_problems above
            except Failed as e:
                found.append(("unreadable", f"the snapshot paths at {ref}: {e}"))
    if pin is not None:
        found += marketplace_findings(prefix, pin, owner, top, ref)
    if not os.access(fabric_python, os.X_OK):
        found.append(("missing", f"{fabric_python} is absent: every guard runs on it"))
    if not any(os.access(os.path.join(d, "jq"), os.X_OK) for d in jq_dirs):
        found.append(("missing", f"no jq in {' or '.join(jq_dirs)}: the guards ask without it"))
    state = _state(found)
    # A snapshot altered wholesale names every file; the first lines say what it is, the count the rest.
    reasons = [w for _k, w in found]
    if len(reasons) > MAX_REASONS:
        reasons = reasons[:MAX_REASONS] + [f"… and {len(reasons) - MAX_REASONS} more"]
    out = {"state": state, "reasons": reasons, "snapshot": snapshot, "operator_snapshot": operator_snapshot,
           "etc": etc_file, "ref": ref, "prefix": prefix}
    if operator is not None:
        # Said apart, since the whole's first reason may be the engine's: in force, tampered, drifted or unreadable.
        out["operator_state"], out["operator_reasons"] = operator[0], operator[1][:MAX_REASONS]
    return out


# --- probe ---------------------------------------------------------------------------------------------------------

PROBE_PAYLOAD = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "cwd": "/",
                 "tool_input": {"subagent_type": "code-medium", "description": "managed-settings probe",
                                "prompt": "nothing"}}


def probe(prefix: str = PREFIX, claude: str = "claude") -> list[tuple[bool, str]]:
    """Rule 6's live test on this host: a managed guard answers (a class dispatch with no model is denied through
    the installed hook_entry.py), and a session refuses --plugin-dir (disableSideloadFlags)."""
    out = []
    entry = entry_path(prefix)
    try:
        r = subprocess.run([FABRIC_PYTHON, "-I", "-S", entry, "agent-dispatch-guard"], input=json.dumps(PROBE_PAYLOAD).encode(),
                           capture_output=True, timeout=60)
        said = r.stdout.decode("utf-8", "replace")
        out.append(('"permissionDecision":"deny"' in said.replace(" ", ""),
                    f"hook_entry.py agent-dispatch-guard on a class dispatch with no model: {said.strip()[:200] or 'nothing'}"))
    except (OSError, subprocess.TimeoutExpired) as e:
        out.append((False, f"hook_entry.py could not run: {e}"))
    try:
        # --strict-mcp-config (ADR-064 rule 15): where the managed settings are not in force, -p x runs a whole
        # session, and without the flag its channel bridge could win the login's endpoint lease for that time.
        r = subprocess.run([claude, "--strict-mcp-config", "--plugin-dir", "/nonexistent", "-p", "x"],
                           stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=120)
        text = (r.stdout + r.stderr).decode("utf-8", "replace")
        out.append((r.returncode == 1 and "disableSideloadFlags" in text,
                    f"claude --plugin-dir: exit {r.returncode}, {text.strip().splitlines()[-1][:200] if text.strip() else 'nothing'}"))
    except (OSError, subprocess.TimeoutExpired) as e:
        out.append((False, f"claude could not run: {e}"))
    return out


# --- the command -----------------------------------------------------------------------------------------------------

USAGE = """usage: fabric-managed render [--prefix P]
       fabric-managed install --sha <40-hex> [--operator-sha <40-hex>] [--repo <path>] [--operator-repo <path>]
                              [--plugin-archive <file>]   (root)
       fabric-managed check [--repo <path>] [--ref origin/main] [--operator-repo <path>]
                            [--operator-ref origin/main] [--json]
       fabric-managed probe
       fabric-managed restore                                   (root)
The sha is main's as the remote has it, read by the operator: git ls-remote origin refs/heads/main
(then: sudo fabric-managed install --sha <that sha>). Once the engine keeps no operator/ tree (ADR-045 step D),
--operator-sha is the operator repository's main read the same way in its clone (--operator-repo, by default
the blueteam-fabric clone beside the engine's), and install refuses without it. --plugin-archive is the
carrier's pinned release archive, downloaded as the login; install says when it needs one and how to fetch it."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"fabric-managed: {message}\n{USAGE}", file=sys.stderr)
        sys.exit(2)


def _may_write() -> bool:
    return os.geteuid() == 0 or any(os.environ.get(k) for k in OVERRIDES)


def main(argv: list[str]) -> int:
    ap = _Parser(prog="fabric-managed", usage=USAGE, add_help=False)
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    r = sub.add_parser("render", add_help=False)
    r.add_argument("--prefix", default=PREFIX)
    i = sub.add_parser("install", add_help=False)
    i.add_argument("--sha", required=True)
    i.add_argument("--repo", default=FABRIC)
    i.add_argument("--operator-sha")
    i.add_argument("--operator-repo")
    i.add_argument("--plugin-archive")
    c = sub.add_parser("check", add_help=False)
    c.add_argument("--repo", default=FABRIC)
    c.add_argument("--ref", default="origin/main")
    c.add_argument("--operator-repo")
    c.add_argument("--operator-ref", default="origin/main")
    c.add_argument("--json", action="store_true")
    sub.add_parser("probe", add_help=False)
    sub.add_parser("restore", add_help=False)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "render":
            with open(os.path.join(FABRIC, TEMPLATE), encoding="utf-8") as f:
                sys.stdout.write(render(f.read(), args.prefix, _read_optional(os.path.join(FABRIC, RELEASE)),
                                        _read_optional(os.path.join(FABRIC, ROSTER))))
            return 0
        if args.cmd == "install":
            for flag, value in (("--sha", args.sha), ("--operator-sha", args.operator_sha)):
                if value is not None and not SHA.fullmatch(value):
                    print(f"fabric-managed: {flag} {value!r} is not a 40-hex commit id\n{USAGE}", file=sys.stderr)
                    return 2
            if not _may_write():
                raise Failed(f"install writes {PREFIX}, {ETC} and {RC}: run it as root "
                             f"(sudo fabric-managed install --sha {args.sha}"
                             + (f" --operator-sha {args.operator_sha})" if args.operator_sha else ")"))
            install(args.sha, os.path.abspath(args.repo),
                    plugin_archive=os.path.abspath(args.plugin_archive) if args.plugin_archive else None,
                    operator_sha=args.operator_sha,
                    operator_repo=os.path.abspath(args.operator_repo) if args.operator_repo else None)
            return 0
        if args.cmd == "restore":
            if not _may_write():
                raise Failed(f"restore writes {ETC}: run it as root (sudo fabric-managed restore)")
            restore()
            return 0
        if args.cmd == "check":
            res = check(os.path.abspath(args.repo), args.ref,
                        operator_repo=os.path.abspath(args.operator_repo) if args.operator_repo else None,
                        operator_ref=args.operator_ref)
            if args.json:
                print(json.dumps(res, sort_keys=True))
            else:
                name = snapshot_name(res["snapshot"], res["operator_snapshot"]) if res["snapshot"] else None
                print(f"managed settings: {res['state']}" + (f" ({name})" if name else ""))
                for why in res["reasons"]:
                    print(f"  {why}")
            return 0 if res["state"] == "in force" else 1
        if args.cmd == "probe":
            if os.geteuid() == 0:
                raise Failed("probe runs as the login whose sessions it tests, not as root")
            results = probe()
            for good, line in results:
                print(f"  {'ok  ' if good else 'FAIL'} {line}")
            return 0 if all(g for g, _l in results) else 1
    except Usage as e:
        print(f"fabric-managed: {e}\n{USAGE}", file=sys.stderr)
        return 2
    except Failed as e:
        print(f"fabric-managed: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"fabric-managed: {e}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
