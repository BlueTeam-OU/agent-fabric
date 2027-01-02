"""tools/fabric/secretstore/trust.py — who may write a store (ADR-042): signed commits, the trusted base, writers, and refusals.
A part of secret_store.py, which re-exports it; its docstring is the contract."""
from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
from typing import TypedDict

import roots  # noqa: E402
from .core import (
    UID_DOMAIN,
    CLIENT_PATTERN,
    StoreError,
    login,
    AGENT_ID_RE,
    own_agent_id,
    store_dir,
    children_dir,
    _run,
    _failure,
    gpg,
    git,
)
from .keys import key_of_store, _signing_args, _signing_subkeys
from .lock import require_write_lock, write_lock


# The records status, fabric-ctl keys and the drain read. The optional keys
# live in a total=False subclass: under `from __future__ import annotations`
# TypedDict counts a NotRequired[...] key as required. tests/test_types.py
# holds both to the values built here.
class _RefusalKeys(TypedDict):
    reason: str


class RefusalRecord(_RefusalKeys, total=False):
    """A store's last refusal (ADR-042 rule 5): the commit and when, as
    _record_refusal writes it; or a record that could not be read
    (unreadable, with why). refusals() names the store it is of."""
    commit: str
    at: str
    unreadable: bool
    store: str


class _BaseKeys(TypedDict):
    state: str


class BaseRecord(_BaseKeys, total=False):
    """A store with no trusted base: "no base", or "unreadable" with why.
    bases() names the store and its path."""
    reason: str
    store: str
    path: str


def _git_env() -> dict:
    """The store's own identity for every commit it makes, a rebase's
    included: the writing login, whatever the account's git config says
    (a new account may have none yet), addressed by its agent id once
    it has one, as its key is."""
    try:
        addr = f"{own_agent_id() or login()}@{UID_DOMAIN}"
    except StoreError:
        addr = f"{login()}@{UID_DOMAIN}"
    return {**os.environ, "GIT_AUTHOR_NAME": login(), "GIT_AUTHOR_EMAIL": addr,
            "GIT_COMMITTER_NAME": login(), "GIT_COMMITTER_EMAIL": addr}


def _commit(store: str, message: str) -> None:
    # The store's commits are its own history, attributed by message:
    # the writer ("agent <login>" or "parent <login>") and what changed,
    # never a value. Signed with the writer's own key (ADR-042 rule 1): a
    # writer that cannot sign does not write — and leaves nothing staged:
    # an entry left in the index made every later set, pull and sync fail
    # on the dirty store (review of ADR-042, F2). Back to HEAD, or, on a
    # store with no commit yet, unstaged. The reset discards every tracked
    # change, so each writer starts from a clean store (_require_clean).
    # "could not sign" only when signing is what failed — the key not
    # found, or git saying gpg failed: a hook or a lock is another failure
    # (review of #94). git's own words are read in the C locale.
    require_write_lock(store)
    try:
        signing = _signing_args()
    except StoreError as e:
        failed, what = e, "could not sign the commit"
    else:
        r = _run(["git", "-C", store, *signing, "commit", "-q", "-m", message],
                 env={**_git_env(), "LC_ALL": "C"}, check=False)
        if r.returncode == 0:
            return
        failed = _failure("git commit", r)
        what = "could not sign the commit" if b"failed to sign the data" in r.stderr else "could not commit"
    unborn = git(store, "rev-parse", "-q", "--verify", "HEAD", check=False).returncode != 0
    r = git(store, "rm", "-r", "-q", "--cached", ".", check=False) if unborn else \
        git(store, "reset", "-q", "--hard", "HEAD", check=False)
    if r.returncode != 0:
        why = ([l for l in r.stderr.decode(errors="replace").splitlines() if l.strip()] or [f"exit {r.returncode}"])[-1]
        raise StoreError(f"{what} ({failed}); and {store} could not be reset ({why}) "
                         "— reset it before the next write") from failed
    raise StoreError(f"{what} ({failed}); nothing written") from failed


# ── who may write a store (ADR-042) ───────────────────────────────────
# Every commit to a store is signed by its writer: the agent's own key in
# its store, the parent's own key in the mirror of a child's — always the
# key of the account running this, key_of_store(store_dir()). A store takes
# in only commits signed by a signing subkey of its writers: the agent's
# own primary key and its recorded parent's (the root agent: its own
# alone), read with `git show` at the fabric checkout's origin/main, never
# its working tree, so an uncommitted edit names no writer. History the
# store held before the decision is trusted once, at its trusted base:
# agent-fabric.trustedbase in the store's own .git/config, never in a
# commit, which the remote could write. `store trust-base` records it (the
# migration, run once per store; a new store's init records its own first
# commit), and a verified fetch moves it forward to what it verified. A
# store with no base verifies nothing, and so takes nothing in.
TRUST_KEY = "agent-fabric.trustedbase"
REFUSAL_FILE = "agent-fabric-refusal.json"


def _read_base(store: str) -> tuple[str | None, str | None]:
    """(the base, None), (None, None) when there is none, or (None, why)
    when the store's config cannot be read. --local: a plain get also read
    ~/.gitconfig, the system's and GIT_CONFIG_* from the environment, and a
    base set there trusted every store. The config is opened first: git
    reads one it cannot open as one without the key (exit 1, a warning),
    which would say "no base" for "unreadable"."""
    try:
        with open(os.path.join(store, ".git", "config"), "rb"):
            pass
    except OSError as e:
        return None, f".git/config could not be read ({type(e).__name__})"
    r = git(store, "config", "--local", "--get", TRUST_KEY, check=False)
    if r.returncode not in (0, 1):
        return None, str(_failure(".git/config", r))
    v = r.stdout.decode().strip()
    return (v if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", v) else None), None


def trusted_base(store: str) -> str | None:
    return _read_base(store)[0]


def _full(store: str, rev: str) -> str:
    r = git(store, "rev-parse", "-q", "--verify", f"{rev}^{{commit}}", check=False)
    if r.returncode != 0:
        raise StoreError(f"{rev} is no commit in {store}")
    return r.stdout.decode().strip()


def _is_ancestor(store: str, older: str, newer: str) -> bool:
    return git(store, "merge-base", "--is-ancestor", older, newer, check=False).returncode == 0


def _set_base(store: str, commit: str) -> None:
    git(store, "config", TRUST_KEY, commit)


def _keep_base(store: str, verified_tip: str) -> None:
    """Called by a write whose rebase of its unpushed commits onto the verified
    remote tip orphaned a base that HEAD descended from before it (init's
    first commit, a trust-base at an unpushed head). A base left there
    would stop every later launch: addenda.load refuses a HEAD that does
    not descend from it. The base goes back to the commit it and HEAD still
    share, which only trusts less: _verify_incoming excludes all of HEAD
    already, so nothing is lost by it. With no commit in common (an unrelated
    root rebased onto the remote's history) it goes to verified_tip, whose
    whole history _verify_incoming has just checked. Never called to repair
    a HEAD that was already off its base before the write: that stays the
    tamper refusal addenda.load makes (ADR-060 rule 7)."""
    base = trusted_base(store)
    if not base or _is_ancestor(store, base, "HEAD"):
        return
    common = git(store, "merge-base", base, "HEAD", check=False)
    _set_base(store, common.stdout.decode().strip() if common.returncode == 0 and common.stdout.strip() else verified_tip)


_BASE_REMEDY = "fabric-secrets store trust-base --replace-orphaned [--store DIR]"


def trust_base(commit: str | None = None, store: str | None = None, *, replace_orphaned: bool = False) -> dict:
    """The store's trusted base: the commit up to which its history is taken
    unsigned (ADR-042 rule 4). Set once — the migration — and only ever
    moved forward: a base that is not a descendant of the one recorded is
    refused, never a way to trust more of the past. replace_orphaned: the
    one exception, for a recorded base that HEAD does not descend from (a
    commit a reset or rebase orphaned, so nothing "forward" of it exists):
    the owner has checked HEAD against the remote and records it."""
    store = store or store_dir()
    key_of_store(store)
    # Read, checked and written under the store's lock: a write's fetch
    # moves the base forward too (_taken), and one between the read and
    # the write here was overwritten with the older base (review of #110).
    with write_lock(store):
        new = _full(store, commit or "HEAD")
        if not _is_ancestor(store, new, "HEAD"):
            raise StoreError(f"{new[:12]} is not in this store's history; a base is a commit the store already holds")
        old = trusted_base(store)
        orphaned = bool(old) and not _is_ancestor(store, old, "HEAD")
        if old and not _is_ancestor(store, old, new) and not (replace_orphaned and orphaned):
            raise StoreError(f"the trusted base is {old[:12]}; {new[:12]} does not follow it, and a base only moves forward"
                             + (f" — but HEAD {_full(store, 'HEAD')[:12]} does not descend from that base either: after checking HEAD against the remote, "
                                f"{_BASE_REMEDY}" if orphaned else ""))
        _set_base(store, new)
        return {"store": store, "trusted_base": new, "was": old}


def _no_base(store: str) -> StoreError:
    return StoreError(f"{store} has no trusted base, so nothing it is given can be verified (ADR-042): "
                      "fabric-secrets store trust-base, once, at the head it holds")


def _carries_pgp_signature(store: str, commit: str) -> bool:
    """Whether the commit object holds PGP armour in the signature header
    git verifies for this store's hash (gpgsig for sha1, gpgsig-sha256 for
    sha256). Read from the object, never from verify-commit's silence: it
    is silent both for an unsigned commit and when it could not run. Any
    other header — the other hash's, other armour, text in no PGP format —
    is refused even when gpg could not run: git signs a commit only with
    PGP SIGNATURE armour, so nothing a writer made is lost."""
    fmt = git(store, "rev-parse", "--show-object-format").stdout.strip()
    name = {b"sha1": b"gpgsig ", b"sha256": b"gpgsig-sha256 "}.get(fmt)
    raw = git(store, "cat-file", "commit", commit).stdout
    headers = raw.split(b"\n\n", 1)[0].split(b"\n")
    return name is not None and any(h.startswith(name + b"-----BEGIN PGP SIGNATURE-----") for h in headers)


def _main_source(fabric: str | None = None) -> roots.OperatorGit:
    """Where the operator's committed files are read: `git -C <git_dir> show <ref>:<path(...)>`. A checkout with
    no origin/main is an error, never a fallback."""
    root = fabric or roots.operator_root()
    # The operator repository CI names, or no root to ask after move-plan step D (review of #870, F3).
    try:
        foreign = roots.reads_operator_repository(root)
    except ValueError as e:
        raise StoreError(f"cannot read the store's writers: {e}") from None
    if foreign:
        try:
            og = roots.operator_repository()
        except ValueError as e:
            raise StoreError(f"cannot name the operator repository to read the store's writers from: {e}") from None
        return _operator_ref(og)
    if _run(["git", "-C", root, "rev-parse", "-q", "--verify", "refs/remotes/origin/main"], check=False).returncode:
        raise StoreError(f"{root} has no origin/main to read the store's writers from: fetch the fabric")
    # `git show <rev>:<path>` spells the path from the repository's top whatever -C names, so the
    # operator prefix is the operator's place under that top, not under `root` (which is the
    # operator itself when no fabric was handed in).
    top = _run(["git", "-C", root, "rev-parse", "-q", "--show-toplevel"], check=False)
    if top.returncode or not top.stdout.strip():
        raise StoreError(f"{root} is not a git working tree: fetch the fabric")
    main = "refs/remotes/origin/main"
    try:
        # A symlink shim would not serve `git show`: the path is the one main stores, and after move-plan
        # step D it is the operator repository's, not this checkout's (roots.operator_git).
        og = roots.operator_git(os.fsdecode(top.stdout).strip(), main)
    except ValueError as e:
        raise StoreError(f"cannot name the operator's tree on origin/main of {root}: {e}") from None
    return _operator_ref(og) if og.foreign else og


def _operator_ref(og: roots.OperatorGit) -> roots.OperatorGit:
    """`og`, the operator's own repository, once its ref is a commit there: one that cannot be read is said,
    never answered by the engine's tree, and never read as "no writer known"."""
    if _run(["git", "-C", og.git_dir, "rev-parse", "-q", "--verify", f"{og.ref}^{{commit}}"],
            check=False, env=og.env()).returncode:
        raise StoreError(f"the operator repository {og.git_dir} has no {og.ref} to read the store's writers "
                         "from: clone or fetch it")
    return og


def _show(og: roots.OperatorGit, rel: str) -> bytes | None:
    """`rel` as `og` stores it; None when its ref has no such file."""
    try:
        stored = og.path(*rel.split("/"))
    except ValueError as e:
        raise StoreError(f"cannot name {rel} in {og.git_dir}: {e}") from None
    r = _run(["git", "-C", og.git_dir, "show", f"{og.ref}:{stored}"], check=False, env=og.env())
    return r.stdout if r.returncode == 0 else None


def _fetch(og: roots.OperatorGit) -> str:
    """The remedy for a writer not yet on main, naming the repository whose main was read."""
    return f"fetch the operator repository {og.git_dir}" if og.foreign else "fetch the fabric"


def _main_of(og: roots.OperatorGit) -> str:
    """The main `og` reads, as a message names it: after move-plan step D the operator repository's, never the
    fabric's."""
    return f"the operator repository's {og.ref} ({og.git_dir})" if og.foreign else "the fabric's main"


def _at(og: roots.OperatorGit) -> str:
    """Where a file of `og` was read, as a message names it."""
    return f"at {og.ref} in the operator repository {og.git_dir}" if og.foreign else "on origin/main"


def _writers(agent_id: str, fabric: str | None = None) -> tuple[roots.OperatorGit, dict[str, bytes]]:
    """writers() and the repository it read them from, for a message that names it."""
    og = _main_source(fabric)
    raw = _show(og, "identities/keys/lineage.json")
    try:
        doc = json.loads(raw) if raw is not None else {}
    except ValueError as e:
        raise StoreError(f"identities/keys/lineage.json {_at(og)} is not JSON: {e}") from None
    rec = doc.get(agent_id) if isinstance(doc, dict) else None
    if not isinstance(rec, dict):
        where = f"lineage.json at {og.ref} in {og.git_dir}" if og.foreign else "lineage.json at origin/main"
        raise StoreError(f"agent {agent_id} is not yet on {_main_of(og)} ({where}): "
                         f"its writers cannot be known — {_fetch(og)}")
    out: dict[str, bytes] = {}
    for who in [agent_id] + ([rec["parent"]] if rec.get("parent") else []):
        r = doc.get(who) if isinstance(doc.get(who), dict) else {}
        fpr, key = r.get("fingerprint"), _show(og, f"identities/keys/{who}.asc")
        if not fpr or key is None:
            raise StoreError(f"agent {who}'s key is not yet on {_main_of(og)}: {_fetch(og)}")
        out[fpr] = key
    return og, out


def writers(agent_id: str, fabric: str | None = None) -> dict[str, bytes]:
    """{primary fingerprint: its armored public key} for the keys allowed to
    write this agent's store (ADR-042 rule 2), from the fabric's main (after move-plan step D, the operator
    repository's)."""
    return _writers(agent_id, fabric)[1]


def parent_writer(agent_id: str, fabric: str | None = None) -> dict[str, bytes]:
    """{primary fingerprint: its armored public key} of the agent's parent
    alone — the one signer of what only the parent installs (ADR-060 rule
    3), the agent's own key excluded. From the fabric's main as writers()
    reads it; the root agent has no parent, and so no such writer."""
    og, allowed = _writers(agent_id, fabric)
    raw = _show(og, "identities/keys/lineage.json")
    rec = json.loads(raw or b"{}").get(agent_id) or {}
    parent = rec.get("parent")
    if not parent:
        where = f"at {og.ref} in the operator repository {og.git_dir}" if og.foreign else "at origin/main"
        raise StoreError(f"agent {agent_id} has no parent in lineage.json {where}: nobody may install its addenda")
    fpr = (json.loads(raw)[parent] or {}).get("fingerprint")
    if fpr not in allowed:
        raise StoreError(f"agent {parent}'s key is not among the writers of {agent_id}: {_fetch(og)}")
    return {fpr: allowed[fpr]}


def _record_refusal(store: str, commit: str, reason: str) -> None:
    """A refusal is a security event (ADR-042 rule 5): it is kept beside the
    store until a verified fetch succeeds, for status and fabric-ctl keys."""
    import datetime
    path = os.path.join(store, ".git", REFUSAL_FILE)
    # A temporary name of its own: two runs refusing on one store at once
    # must not write through each other's half-written file.
    fd, tmp = tempfile.mkstemp(prefix=REFUSAL_FILE + ".", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"commit": commit, "reason": reason,
                       "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, fh)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _record_refusal_or_say(store: str, commit: str, reason: str) -> str:
    """_record_refusal for a caller that is about to raise the refusal: a
    record that cannot be written must not replace the refusal with an
    OSError, or the caller's cleanup (a fresh clone removed under
    `except StoreError`) is skipped. "" when written, else the clause that
    says it was not."""
    try:
        _record_refusal(store, commit, reason)
    except OSError as e:
        return f" (its refusal record could not be written: {type(e).__name__}: {e})"
    return ""


def _kept_refusal(store: str) -> str | None:
    """Where a child's mirror's refusal is kept once the mirror is gone:
    beside it, as its lock is, so removing the mirror leaves it. None for a
    store that is no mirror."""
    store = os.path.normpath(store)
    return store + ".refusal.json" if os.path.dirname(store) == os.path.normpath(children_dir()) else None


def refusal(store: str | None = None) -> RefusalRecord | None:
    """The store's last refusal, or None when it has no record. A record
    that cannot be read or parsed is no clean bill: it comes back marked
    unreadable, and status stays non-OK on it (review of #94). A mirror
    with no record of its own is read beside it (_kept_refusal)."""
    store = store or store_dir()
    try:
        try:
            fh = open(os.path.join(store, ".git", REFUSAL_FILE), encoding="utf-8")
        except FileNotFoundError:
            kept = _kept_refusal(store)
            if kept is None:
                raise
            fh = open(kept, encoding="utf-8")
        with fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return {"unreadable": True, "reason": f"{REFUSAL_FILE} could not be read ({type(e).__name__})"}
    return doc if isinstance(doc, dict) else {"unreadable": True, "reason": f"{REFUSAL_FILE} is not a JSON object"}


def _mirror_ids(*, kept: bool = False) -> list[str]:
    """The agent ids of the children's mirrors this account holds; kept:
    also those whose mirror is gone and whose refusal is kept beside it. No
    children directory is none; one that cannot be listed is an error, never
    an empty answer: status would read clean on it (review of #94)."""
    try:
        names = os.listdir(children_dir())
        ids = {n for n in names if AGENT_ID_RE.fullmatch(n)}
        if kept:
            ids |= {n[:-len(".refusal.json")] for n in names
                    if n.endswith(".refusal.json") and AGENT_ID_RE.fullmatch(n[:-len(".refusal.json")])}
        return sorted(ids)
    except FileNotFoundError:
        return []
    except OSError as e:
        raise StoreError(f"{children_dir()} could not be listed ({type(e).__name__})") from None


def refusals() -> list[RefusalRecord]:
    """Every refusal this account holds, each named: its own store's
    ("store": "own") and each child's mirror's ("store": the child's agent
    id). A mirror's refusal is the parent's to repair, and was said nowhere
    while only the own store was read (review of ADR-042, F3)."""
    out = []
    own = refusal()
    if own:
        out.append({**own, "store": "own"})
    for aid in _mirror_ids(kept=True):
        r = refusal(os.path.join(children_dir(), aid))
        if r:
            out.append({**r, "store": aid})
    return out


def base_state(store: str) -> BaseRecord | None:
    """None when the store has a trusted base; else its state, in the names
    fabric-ctl keys uses: "no base", or "unreadable" with why. Read as the
    verifier reads it (_read_base), so status cannot disagree with it."""
    base, why = _read_base(store)
    if why:
        return {"state": "unreadable", "reason": why}
    return None if base else {"state": "no base"}


def bases() -> list[BaseRecord]:
    """Every store this account holds that has no trusted base, and so
    refuses every verified operation (ADR-042): its own ("store": "own"),
    when there is one, and each child's mirror ("store": the agent id),
    with its path. Said by status as a refusal is (review of #94). The own
    store is read when its directory exists at all, not when its .git does:
    a store whose .git is gone still has every env/*.gpg status checks, and
    status read OK on it with no repository and no base (#96 review)."""
    out = []
    own = store_dir()
    stores = ([("own", own)] if os.path.lexists(own) else []) + \
        [(aid, os.path.join(children_dir(), aid)) for aid in _mirror_ids()]
    for name, path in stores:
        st = base_state(path)
        if st:
            out.append({**st, "store": name, "path": path})
    return out


def _clear_refusal(store: str) -> None:
    for path in filter(None, (os.path.join(store, ".git", REFUSAL_FILE), _kept_refusal(store))):
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


@contextlib.contextmanager
def _keyring(keys):
    """A temporary GNUPGHOME holding only these public keys, with the
    signing subkeys each carries and the environment verify-commit runs in.
    Only the writers' keys: the account's own keyring would make any key it
    trusts a signer. The agent gpg started there is stopped on the way out."""
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o700)
        try:
            for key in keys:
                gpg("--import", stdin=key, homedir=tmp)
            # git's own lines in C, so the cut in _unsigned_reason finds
            # "fatal:"/"error:" under any locale (LANGUAGE=de says
            # "Fehler:"); gpg's [GNUPG:] status lines are never translated.
            env = {**{k: v for k, v in os.environ.items() if k != "LANGUAGE"}, "GNUPGHOME": tmp, "LC_ALL": "C"}
            yield _signing_subkeys(tmp), env
        finally:
            _run(["gpgconf", "--homedir", tmp, "--kill", "all"], check=False)


def _unknown_key(og: roots.OperatorGit) -> str:
    """Why a commit signed by a key outside the writers `og`'s main lists is refused, naming that main."""
    return (f"signed by a key that is no writer of this store on {_main_of(og)} "
            f"(a new or rotated key not yet merged: {_fetch(og)})")


# Before move-plan step D, and for a caller that names no repository: the fabric's main.
_UNKNOWN_KEY = _unknown_key(roots.OperatorGit("", "origin/main", "operator/", False))


def _unsigned_reason(store: str, c: str, allowed: dict[str, bytes], subkeys: dict[str, str], env: dict,
                     unknown_key: str = _UNKNOWN_KEY) -> str | None:
    """None when commit `c` is signed by a signing subkey of one of the
    `allowed` primaries; else why not, in the words a refusal records.
    StoreError (nothing shown wrong with the commit) when gpg never ran."""
    r = _run(["git", "-C", store, "--no-replace-objects", "-c", "gpg.program=gpg", "verify-commit", "--raw", c], env=env, check=False)
    # The same stderr carries git's own error after gpg's status,
    # and "bad/incompatible signature" quotes the header, newlines
    # and all: whoever pushes the commit writes that text, a
    # "[GNUPG:] VALIDSIG <a writer's public fingerprints>" or a
    # REVKEYSIG choosing the refusal's reason included. So status
    # is read only above git's first own line, and a VALIDSIG
    # counts only when verify-commit succeeded.
    lines = r.stderr.decode(errors="replace").splitlines()
    gits = next((i for i, l in enumerate(lines) if l.startswith(("fatal:", "error:"))), len(lines))
    status = [l.split() for l in lines[:gits] if l.startswith("[GNUPG:] ")]
    tags = {f[1] for f in status if len(f) > 1}
    valid = next((f for f in status if len(f) > 2 and f[1] == "VALIDSIG"), None) if r.returncode == 0 else None
    if tags & {"EXPKEYSIG", "REVKEYSIG", "BADSIG", "EXPSIG"}:
        bad = sorted(tags & {"EXPKEYSIG", "REVKEYSIG", "BADSIG", "EXPSIG"})[0]
        return {"BADSIG": "its signature does not verify", "EXPSIG": "its signature has expired",
                "EXPKEYSIG": "signed by an expired key", "REVKEYSIG": "signed by a revoked key"}[bad]
    if not valid and tags & {"ERRSIG", "NO_PUBKEY"}:
        return unknown_key
    if not status and _carries_pgp_signature(store, c):
        # A PGP signature git would hand to gpg, and not one
        # status line: gpg never ran (no usable TMPDIR, no gpg,
        # a full disk). Fail closed, but nothing was shown wrong
        # with the commit, so no refusal is recorded, as for
        # unknown writers above (fabric-coordinator,
        # 01a117f0-1fff). Junk inside the armour makes gpg run
        # and say NODATA: status, so that is refused below.
        said = _failure("git verify-commit", r).args[0]
        said = "".join(ch if ch.isprintable() else "?" for ch in said)
        raise StoreError(f"commit {c[:12]} could not be verified ({said}); nothing applied")
    if not valid:
        return "not signed"
    signer, primary = valid[2], valid[-1]
    # Defence in depth, not dead code: gpg already refuses a
    # signature by a key that is no signing key of its primary,
    # and the keyring holds only writers' keys, so no test can
    # make this fail today (its mutation survives). It holds the
    # rule should gpg's behaviour or the keyring's contents change.
    if primary not in allowed or subkeys.get(signer) != primary:
        return f"signed by {signer[-16:]}, no signing key of this store's writers"
    return None


def verify_signed_by(store: str, commit: str, keys: dict[str, bytes], *, unknown_key: str = _UNKNOWN_KEY) -> str:
    """`commit` is signed by a signing subkey of one of `keys` ({primary
    fingerprint: armored public key}) and by no other key: verified in a
    temporary GNUPGHOME holding only those keys. Returns the full commit
    id. Raises StoreError, naming the commit and why, for a signature that
    is absent, bad or another's, and for a verification that could not run
    (gpg missing); neither is recorded as a store refusal — the caller
    decides what an unsigned commit means for what it was about to read."""
    commit = _full(store, commit)
    with _keyring(keys.values()) as (subkeys, env):
        reason = _unsigned_reason(store, commit, keys, subkeys, env, unknown_key)
    if reason:
        raise StoreError(f"commit {commit[:12]} refused: {reason}")
    return commit


# What a store holds (entries.py, statecopy.py, backup.py, the store's own two
# id files); settings/ takes any name settings_put can commit (_settings_ok).
#
# The last four alternatives are ADR-076's and ADR-038 rule 10's: a client's
# credential, a sender's sealed outbox, its grant records, and the parent's relay
# records. This expression is the shape only; what it cannot say (the client is
# one clients.json lists, relays/ only in a parent's store) is _context_reason's,
# and both are one boundary: a path is a store's when _tree_reason says so.
# Every id is a UUIDv7 as the commands mint it, so a path that is not one is
# refused rather than guessed at. The client segment carries no dot, so no `..`
# or `.git` part can be spelt by it.
_V7 = r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
_CLIENT = CLIENT_PATTERN
_NAME = r"[A-Z][A-Z0-9_]{0,63}"
_STORE_PATH_RE = re.compile(
    r"\.gpg-id|\.agent-id"
    r"|env/[A-Z][A-Z0-9_]{0,63}\.gpg"
    r"|state/[0-9a-f-]{36}\.(?:tar\.gpg|meta)"
    r"|recovery/[0-9a-f-]{36}\.(?:key\.gpg|recipient)"
    rf"|client/{_CLIENT}/{_NAME}\.gpg"
    rf"|outbox/{_V7}/client/{_CLIENT}/{_NAME}\.gpg"
    rf"|grants/{_V7}\.json"
    rf"|relays/{_V7}/{_V7}\.json")
_CLIENT_OF_PATH_RE = re.compile(rf"(?:outbox/{_V7}/)?client/({_CLIENT})/{_NAME}\.gpg")
# A tree judged from the root is diffed against the empty tree; `--root` is no
# substitute: it compares a non-root commit with its first parent, and a merge
# with nothing. The empty tree's id is the store's own object format's (a
# sha256 store has another), so git is asked for it.
def _empty_tree(store: str) -> str:
    return git(store, "hash-object", "-t", "tree", "/dev/null").stdout.decode().strip()


def _settings_ok(path: str) -> bool:
    """settings_put's own rule (settings._read_tree): any name that git does
    not read as its own, in directories; never a dot part."""
    parts = path.split("/")
    return parts[0] == "settings" and len(parts) > 1 and not any(
        p in ("", ".", "..") or p.startswith(".git") for p in parts)


class _PathFacts:
    """What the operator's main says about a path that the expression alone cannot:
    the clients projects/clients.json lists, and whether the store's agent is a
    parent in lineage.json. Read once, and only when a path asks (a store of
    the old layout never reads either). A fact that cannot be read is a StoreError
    saying so, never a refusal of the path: the operator's main not fetched yet
    shows nothing wrong with a commit, as _writers's own failure does not."""

    def __init__(self, store: str, agent_id: str | None, fabric: str | None):
        self.store, self.agent_id, self.fabric = store, agent_id, fabric
        self._og: roots.OperatorGit | None = None
        self._clients: set[str] | None = None
        self._parent: bool | None = None

    def _source(self) -> roots.OperatorGit:
        if self._og is None:
            self._og = _main_source(self.fabric)
        return self._og

    def _json(self, rel: str) -> object:
        og = self._source()
        raw = _show(og, rel)
        if raw is None:
            raise StoreError(f"{rel} is not {_at(og)}, so the store's paths cannot be judged: {_fetch(og)}; nothing applied")
        try:
            return json.loads(raw)
        except ValueError as e:
            raise StoreError(f"{rel} {_at(og)} is not JSON: {e}; nothing applied") from None

    def clients(self) -> set[str]:
        if self._clients is None:
            doc = self._json("projects/clients.json")
            listed = doc.get("clients") if isinstance(doc, dict) else None
            if not isinstance(listed, dict):
                raise StoreError(f"projects/clients.json {_at(self._source())} has no `clients` object; nothing applied")
            self._clients = set(listed)
        return self._clients

    def client_listed(self, client: str) -> bool:
        return client in self.clients()

    def is_parent(self) -> bool:
        if self._parent is None:
            aid = self.agent_id or own_agent_id(self.store)
            if not aid:
                raise StoreError(f"{self.store} names no agent, so it cannot be said to be a parent; nothing applied")
            doc = self._json("identities/keys/lineage.json")
            if not isinstance(doc, dict):
                raise StoreError(f"identities/keys/lineage.json {_at(self._source())} is not an object; nothing applied")
            self._parent = any(isinstance(r, dict) and r.get("parent") == aid for r in doc.values())
        return self._parent


def operator_clients(fabric: str | None = None) -> set[str]:
    """The keys of projects/clients.json at the operator's main: the one list the verifier, `put --client` and sync
    all read, so an entry that verified is never reported unrecognised because a checkout lags. StoreError when it
    cannot be read."""
    return _PathFacts("", None, fabric).clients()


def operator_files(*rels: str, required: tuple[str, ...] = (), fabric: str | None = None) -> dict[str, bytes | None]:
    """Each of `rels` as the operator's origin/main stores it, all from the one commit main names when the read
    begins: None for a file main does not have, a StoreError for one in `required` (saying where to fetch) and for a
    main that cannot be read. The reader a command uses for a fact that judges another login, as the verifier reads
    clients.json and lineage.json."""
    og = _main_source(fabric)
    # The ref is symbolic and a fetch moves it: each file read by its name could come from another commit than the last.
    pinned = _run(["git", "-C", og.git_dir, "rev-parse", "--verify", "-q", f"{og.ref}^{{commit}}"], check=False, env=og.env())
    read = og._replace(ref=pinned.stdout.decode().strip()) if pinned.returncode == 0 and pinned.stdout.strip() else og
    out: dict[str, bytes | None] = {}
    for rel in rels:
        out[rel] = _show(read, rel)
        if out[rel] is None and rel in required:
            raise StoreError(f"{rel} is not {_at(og)}: {_fetch(og)}")
    return out


def _context_reason(path: str, facts: _PathFacts) -> str | None:
    """Why a path _STORE_PATH_RE admits is still not this store's, or None."""
    m = _CLIENT_OF_PATH_RE.fullmatch(path)
    if m and not facts.client_listed(m.group(1)):
        return f"it holds {path!r}, whose client is no key of projects/clients.json"
    if path.startswith("relays/") and not facts.is_parent():
        return f"it holds {path!r}, a relay record, and this store's agent is no parent in lineage.json"
    return None


def _tree_reason(store: str, base: str | None, tip: str, *, agent_id: str | None = None,
                 fabric: str | None = None) -> str | None:
    """Why the tree `tip` is not one to apply, or None: every path it adds or
    changes since `base` (everything, from the root) is one a store holds, as
    a regular non-executable file; a link, a submodule or an executable is
    refused before any checkout can write through it. Deletions of a path are
    judged by the path alone: taking away what a store holds needs no
    context, and a client no longer listed must still be removable.
    agent_id: the store's agent, for the paths only a parent's store holds;
    its own .agent-id when not given."""
    out = git(store, "diff-tree", "-r", "--no-renames", "--raw", "-z", base or _empty_tree(store), tip).stdout
    fields = out.split(b"\0")
    facts = _PathFacts(store, agent_id, fabric)
    added: list[str] = []
    for meta, raw in zip(fields[0::2], fields[1::2]):
        mode = meta.split()[1].decode()
        path = raw.decode("utf-8", "replace")
        if not (_STORE_PATH_RE.fullmatch(path) or _settings_ok(path)):
            return f"it holds {path!r}, which is no path of a store"
        if mode not in ("100644", "000000"):
            return f"it holds {path!r} as mode {mode}, not a regular file"
        if mode != "000000":
            added.append(path)
    # Context only after every path's shape is judged, and a fact that cannot be read is raised only when no path is
    # refused: a raise from an early good path must not hide a later refusal, a recorded security event.
    unknown: StoreError | None = None
    for path in added:
        try:
            why = _context_reason(path, facts)
        except StoreError as e:
            unknown = unknown or e
            continue
        if why:
            return why
    if unknown:
        raise unknown
    return None


def require_tree(store: str, tip: str, *, agent_id: str | None = None, fabric: str | None = None) -> None:
    """The whole tree of `tip` judged, for a head taken without a signature
    check (a first-contact bundle, a fresh clone of a verified remote):
    StoreError, nothing applied."""
    reason = _tree_reason(store, None, tip, agent_id=agent_id, fabric=fabric)
    if reason:
        commit = _full(store, tip)
        lost = _record_refusal_or_say(store, commit, reason)
        raise StoreError(f"commit {commit[:12]} refused: {reason}; nothing applied (ADR-042){lost}")


def _verify_incoming(store: str, tip: str, agent_id: str | None = None, fabric: str | None = None,
                     *, from_root: bool = False) -> str:
    """Every commit `tip` would bring that the store neither holds nor trusts
    (tip, not HEAD, not the base), each signed by a writer of this agent's
    store (ADR-042 rule 3). Any other refuses the whole operation: nothing
    is applied, the refusal is recorded and names the commit and why, never
    an entry. from_root: every commit of tip's history, for a store that
    holds nothing and trusts nothing yet. Returns the verified tip's full id."""
    base = trusted_base(store)
    if not base and not from_root:
        raise _no_base(store)
    tip = _full(store, tip)
    revs = git(store, "rev-list", "--reverse", tip, *([] if from_root else ["^HEAD", f"^{base}"])).stdout.decode().split()
    if not revs:
        return tip
    aid = agent_id or own_agent_id(store)

    def refuse(commit: str, reason: str) -> StoreError:
        lost = _record_refusal_or_say(store, commit, reason)
        return StoreError(f"commit {commit[:12]} refused: {reason}; nothing applied (ADR-042){lost} — "
                          "the store's parent or the owner repairs it")
    try:
        og, allowed = _writers(aid, fabric)
    except StoreError as e:
        # The writers are not known yet (a new child before its keys merge,
        # a fabric not fetched): the operation stops, nothing applied, but
        # nothing was shown wrong with the commit — no refusal recorded, no
        # security event said until a repair (review of ADR-042).
        raise StoreError(f"{e}; nothing applied") from None
    with _keyring(allowed.values()) as (subkeys, env):
        for c in revs:
            reason = _unsigned_reason(store, c, allowed, subkeys, env, _unknown_key(og))
            if reason:
                raise refuse(c, reason)
    # A writer's signature vouches for who wrote the tree, not for what is in
    # it: a signed link or a path outside the store's layout would be written
    # through by the checkout that follows.
    reason = _tree_reason(store, None if from_root else base, tip, agent_id=aid, fabric=fabric)
    if reason:
        raise refuse(tip, reason)
    return tip


FIRST_CONTACT_KEY = "agent-fabric.firstcontact"


def on_main(agent_id: str, fabric: str | None = None) -> bool:
    """Whether the fabric's main records this agent (its keys PR merged; after move-plan step D, the operator
    repository's main)."""
    og = _main_source(fabric)
    raw = _show(og, "identities/keys/lineage.json")
    try:
        doc = json.loads(raw) if raw is not None else {}
    except ValueError as e:
        raise StoreError(f"identities/keys/lineage.json {_at(og)} is not JSON: {e}") from None
    return isinstance(doc, dict) and isinstance(doc.get(agent_id), dict)


def _taken(store: str, tip: str) -> None:
    """What a verified fetch applied moves the trusted base forward to it,
    and a refusal recorded earlier is over: the store took a verified head."""
    base = trusted_base(store)
    if base and _is_ancestor(store, base, tip) and _is_ancestor(store, tip, "HEAD"):
        _set_base(store, tip)
    _clear_refusal(store)


def _take_verified(store: str, ref: str, agent_id: str | None = None) -> str:
    """`ref` verified, then taken as a fast-forward only (ADR-042 rule 3)."""
    require_write_lock(store)
    tip = _verify_incoming(store, ref, agent_id)
    git(store, "merge", "-q", "--ff-only", tip)
    _taken(store, tip)
    return tip
