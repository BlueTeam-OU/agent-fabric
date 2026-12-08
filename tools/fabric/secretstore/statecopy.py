"""tools/fabric/secretstore/statecopy.py — a login's working state, kept in its own store and carried to Proton Drive by its parent's backup.
A part of secret_store.py's family; the owner's j179 (2026-10-13) is the request, fabric-coordinator's REPLY 01a13920-de38 the file set.

CONTRACT of `state_copy(state_dir, claude_dir)`
  input   what the login worked on, nothing else (a closed list, never a
          walk of the home):
            <state_dir>/jobs.json, role-history.jsonl, gzcoord-sent.jsonl,
            reflect-cursor.json
            <state_dir>/<carrier>/deliveries.jsonl, delivered.jsonl
                                           the second carrier's outbox, <carrier>
                                           being gzcoord.carrier.CARRIER_NAME (W15: with the
                                           relay's database gone, a sender's
                                           text and its deliveries' state live
                                           here and in the journal)
            <state_dir>/reviews/**
            <state_dir>/episodic.db        through sqlite's online backup,
                                           never a copy of the live file
            <claude_dir>/projects/*/memory/**   the harness's memory
            <claude_dir>/plans/**
          Never settings, never a secret (those are the store's own), never
          a session transcript (size, and a transcript can quote what a
          secret looked like). A file that is absent is absent; a link, a
          device or any other non-regular entry is skipped and named in the
          result, never followed.
  effect  one tar of it (name-sorted, owner and times zeroed, so the same
          content is the same bytes), encrypted to this login's key and, when
          identities/recovery.asc exists, to the owner's recovery key too —
          the login's key dies with its home, and the recovery key is how the
          owner reaches the store's key again. Written under the store's write
          lock, after the store is brought up to its remote, as
          state/<agent id>.tar.gpg and state/<agent id>.meta (the tar's sha256
          and the recovery recipient), ONE signed commit, pushed. The parent's
          backup() uploads state/<agent id>.tar.gpg of every store it holds, and
          nothing else from state/, to Proton
          Drive as new revisions, names them in the manifest and checks them in
          --verify. A content and recipient that match the meta make no commit
          (a daily timer must not grow every store's history by a blob a day
          for nothing); an earlier failed push is caught up.
  refused before anything is written: a tar over MAX_BYTES (a runaway
          reviews/ is a finding, not a backup), an unreadable listed file, a
          store with no agent id or no remote.

CONTRACT of `state_restore(dest, source)`
  into an EMPTY directory (made if absent), never over live state: the
  operator moves what they want by hand. The members are checked first — a
  regular file, a name that stays inside dest under one of the two roots
  (state/, claude/) — and written 0600 with O_EXCL. Anything else in the tar
  refuses the whole restore before the first file.

CONTRACT of `state_apply(state_dir, claude_dir, rev, skip)` (j199, the move's restore step)
  the copy as COMMITTED at store revision `rev` (a full commit id; never the working
  tree's, which a later backup may have replaced), each member put back at its home
  path: state/ under state_dir, claude/ under claude_dir. A member must be a name
  collect() produces (file_class), else the whole backup is refused before the first
  write. A file already there with the same bytes is "present"; one whose mtime is
  later than the commit that took the backup is "kept", never overwritten, and named,
  except an append-only member (role-history.jsonl), which is merged: the backup's
  lines, then the target's own that the backup lacks; an older, different one is replaced. Written atomically, 0600; a link below the root
  is refused. `skip` names members another step carries (the jobs). Idempotent: a
  repeat finds every file present or kept, an interrupted one converges.
  Unknown stays unknown: no copy at `rev`, no commit time, a decryption that fails
  is a refusal, never "nothing to restore".
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import sqlite3
import stat
import tarfile
import tempfile

from .core import check_confined, write_confined, StoreError, login, own_agent_id, store_dir, gpg
from .keys import key_of_store, _key_file_fingerprint
from .trust import _commit
from .entries import _require_clean, _before_write, _push_if_ahead, _after_commit
from .backup import recovery_pub
from .lock import write_lock
from .core import git
from gzcoord.carrier import CARRIER_NAME

MAX_BYTES = 64 << 20
# reflect-cursor.json (fabric-reflect, ADR-058) goes with the journal it is a
# position in: restored alone it would re-read the whole history, and the
# cursor itself refuses a journal that does not hold its episode.
#
# The outbox is read as a plain file while the carrier may be appending or compacting it: a compaction replaces the
# file whole, so a read sees the old or the new, and a torn last line is what the carrier's own load repairs
# (carrier/jsonl.py repair). The lock file, the spool, the sockets and the ledger are not copied: the lock holds
# nothing, and the spool's arrivals are held by the journal.
STATE_FILES = ("jobs.json", "role-history.jsonl", "gzcoord-sent.jsonl", "reflect-cursor.json",
               f"{CARRIER_NAME}/deliveries.jsonl", f"{CARRIER_NAME}/delivered.jsonl")
STATE_TREES = ("reviews",)
EPISODIC = "episodic.db"
# The harness's own folder under ~/.claude/projects/<p>/, not the operator's
# memory/ corpus: a name held apart so tests/test_roots_seam.py's scan for
# instance paths joined outside roots.py does not take it for one.
HARNESS_MEMORY = "memory"
ROOTS = ("state", "claude")


def _read_regular(path: str, dir_fd: int | None = None) -> bytes | None:
    """The file's bytes, None when it is absent or not a regular file. Opened
    without following a link: a link in a listed place is not this login's
    state to copy, and following it could put any file the login can read
    into a store that is pushed. With `dir_fd` the file is its basename in
    that directory, and `path` names it in errors."""
    at = os.path.basename(path) if dir_fd is not None else path
    try:
        fd = os.open(at, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except FileNotFoundError:
        return None
    except OSError:
        try:
            linked = stat.S_ISLNK(os.lstat(at, dir_fd=dir_fd).st_mode)
        except OSError:
            linked = False
        return None if linked else _unreadable(path)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            return None
        try:
            return fh.read(MAX_BYTES + 1)
        except OSError:
            return _unreadable(path)


def _read_listed(state_dir: str, name: str, skipped: list) -> bytes | None:
    """A STATE_FILES entry's bytes; one that is not a regular file, or that sits
    below a directory that is a link or no directory at all, is named in skipped
    (that entry, once) and None. Each directory below state_dir is opened
    O_NOFOLLOW and the next name read relative to it: checking the components
    by path first and opening the joined path after would leave a window in
    which a directory is swapped for a link."""
    *dirs, leaf = name.split("/")
    fds: list[int] = []
    try:
        here = state_dir
        for part in dirs:
            here = os.path.join(here, part)
            at = part if fds else here
            try:
                fds.append(os.open(at, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fds[-1] if fds else None))
            except FileNotFoundError:
                return None
            except OSError:
                try:
                    real_dir = stat.S_ISDIR(os.lstat(at, dir_fd=fds[-1] if fds else None).st_mode)
                except OSError:
                    real_dir = False
                if real_dir:
                    _unreadable(here)
                if here not in skipped:
                    skipped.append(here)
                return None
        path = os.path.join(here, leaf)
        data = _read_regular(path, dir_fd=fds[-1] if fds else None)
        if data is None and os.path.lexists(path):
            skipped.append(path)
        return data
    finally:
        for fd in fds:
            os.close(fd)


def _unreadable(path: str):
    raise StoreError(f"{path}: cannot be read; nothing was backed up")


def _walk(root: str, arc: str, out: dict, skipped: list) -> None:
    """Every regular file below root as arc/<relative>; the rest is named in skipped."""
    # A link at the root of a tree is the same hazard as one inside it: scandir
    # follows it, and whatever it points at would be committed and pushed.
    try:
        mode = os.lstat(root).st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISDIR(mode):
        skipped.append(root)
        return
    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name)
    except OSError as e:
        raise StoreError(f"{root}: {e.strerror}; nothing was backed up") from None
    for e in entries:
        name = f"{arc}/{e.name}"
        if e.is_symlink():
            skipped.append(e.path)
        elif e.is_dir(follow_symlinks=False):
            _walk(e.path, name, out, skipped)
        elif not e.is_file(follow_symlinks=False):
            skipped.append(e.path)       # a socket, device: opening one can block or fail
        else:
            data = _read_regular(e.path)
            if data is None:
                skipped.append(e.path)
            else:
                out[name] = data


def _episodic(path: str, skipped: list) -> bytes | None:
    """sqlite's online backup of the journal: the live file has a wal and a
    shm beside it, and a copy of the three is not a consistent database."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            skipped.append(path)
            return None
    except FileNotFoundError:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, EPISODIC)
        try:
            src = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
            try:
                dst = sqlite3.connect(copy)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
        except sqlite3.Error as e:
            raise StoreError(f"{path}: sqlite backup failed ({e}); nothing was backed up") from None
        with open(copy, "rb") as fh:
            return fh.read(MAX_BYTES + 1)


def collect(state_dir: str, claude_dir: str) -> tuple[dict[str, bytes], list[str]]:
    """{archive name: bytes} of the file set, and the entries skipped."""
    files: dict[str, bytes] = {}
    skipped: list[str] = []
    for name in STATE_FILES:
        data = _read_listed(state_dir, name, skipped)
        if data is not None:
            files[f"state/{name}"] = data
    for tree in STATE_TREES:
        _walk(os.path.join(state_dir, tree), f"state/{tree}", files, skipped)
    db = _episodic(os.path.join(state_dir, EPISODIC), skipped)
    if db is not None:
        files[f"state/{EPISODIC}"] = db
    projects = os.path.join(claude_dir, "projects")
    try:
        if not stat.S_ISDIR(os.lstat(projects).st_mode):
            skipped.append(projects)
            names = []
        else:
            names = sorted(os.listdir(projects))
    except FileNotFoundError:
        names = []
    for p in names:
        if os.path.islink(os.path.join(projects, p)):
            skipped.append(os.path.join(projects, p))
            continue
        _walk(os.path.join(projects, p, HARNESS_MEMORY), f"claude/projects/{p}/{HARNESS_MEMORY}", files, skipped)
    _walk(os.path.join(claude_dir, "plans"), "claude/plans", files, skipped)
    if sum(len(b) for b in files.values()) > MAX_BYTES:
        big = max(files, key=lambda n: len(files[n]))
        raise StoreError(f"the working state is over {MAX_BYTES >> 20} MiB (largest: {big}); nothing was backed up")
    return files, skipped


def make_tar(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(files[name]), 0o600, 0
            tar.addfile(info, io.BytesIO(files[name]))
    return buf.getvalue()


def _recipient_note() -> tuple[str, list[str]]:
    """The owner's recovery key, when there is one: its fingerprint for the
    meta, and the gpg arguments naming it."""
    pub = recovery_pub()
    if not os.path.exists(pub):
        return "-", []
    return _key_file_fingerprint(pub), ["--recipient-file", pub]


def state_copy(state_dir: str, claude_dir: str) -> dict:
    store = store_dir()
    files, skipped = collect(state_dir, claude_dir)
    tar = make_tar(files)
    digest = hashlib.sha256(tar).hexdigest()
    rfpr, rargs = _recipient_note()
    meta_line = f"{digest} {rfpr}\n"
    with write_lock(store):
        mine = key_of_store(store)
        _require_clean(store)
        _before_write(store)
        aid = own_agent_id(store)
        if not aid:
            raise StoreError("this store has no agent id yet (store_enroll.py)")
        if not git(store, "remote", check=False).stdout.strip():
            raise StoreError("the store has no remote (fabric-secrets store init --remote URL); a copy that reaches no one is no backup")
        path = os.path.join(store, "state", f"{aid}.tar.gpg")
        meta = os.path.join(store, "state", f"{aid}.meta")
        try:
            same = os.path.exists(path) and open(meta, encoding="utf-8").read() == meta_line
        except FileNotFoundError:
            same = False
        if same:
            _push_if_ahead(store)
            return {"path": path, "changed": False, "files": len(files), "skipped": skipped}
        for rel in (f"state/{aid}.tar.gpg", f"state/{aid}.meta"):
            check_confined(store, rel)   # both before either: a refusal on the second must not follow a replaced first
        sealed = gpg("--trust-model", "always", "--no-encrypt-to", "--encrypt", "--recipient", mine, *rargs,
                     stdin=tar).stdout
        write_confined(store, f"state/{aid}.tar.gpg", sealed)
        write_confined(store, f"state/{aid}.meta", meta_line.encode("utf-8"), 0o644)
        git(store, "add", os.path.relpath(path, store), os.path.relpath(meta, store))
        _commit(store, f"agent {login()}: working-state backup, {len(files)} file(s)")
        _after_commit(store)
        return {"path": path, "changed": True, "files": len(files), "skipped": skipped}


def _member_name(name: str) -> str:
    parts = name.split("/")
    if name.startswith("/") or "" in parts or ".." in parts or "." in parts or parts[0] not in ROOTS or len(parts) < 2:
        raise StoreError(f"the backup holds {name!r}, which is not under state/ or claude/; nothing was restored")
    return name


def _members(plain: bytes, source: str) -> list[tuple[str, bytes]]:
    """The backup's regular files, each (archive name, bytes), the whole tar checked before a caller writes any."""
    try:
        tar = tarfile.open(fileobj=io.BytesIO(plain), mode="r:")
    except tarfile.TarError as e:
        raise StoreError(f"{source}: not a state backup ({e}); nothing was restored") from None
    with tar:
        names = set()
        out = []
        for m in tar.getmembers():
            if not m.isreg():
                raise StoreError(f"the backup holds {m.name!r}, which is not a regular file; nothing was restored")
            _member_name(m.name)
            if m.name in names:
                raise StoreError(f"the backup holds {m.name!r} twice; nothing was restored")
            names.add(m.name)
            out.append((m.name, tar.extractfile(m).read()))
    for n in names:
        parts = n.split("/")
        if any("/".join(parts[:i]) in names for i in range(1, len(parts))):
            raise StoreError(f"the backup holds {n!r} below a file of the same name; nothing was restored")
    return out


def _decrypt(sealed: bytes) -> bytes:
    plain = gpg("--decrypt", stdin=sealed, check=False)
    if plain.returncode != 0:
        raise StoreError("the copy could not be decrypted with this login's key (the owner's recovery key opens it otherwise)")
    return plain.stdout


def state_restore(dest: str, source: str | None = None) -> dict:
    if os.path.islink(dest) or (os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest))):
        raise StoreError(f"{dest} is not an empty directory; a restore never writes over anything")
    if source is None:
        aid = own_agent_id()
        if not aid:
            raise StoreError("this store has no agent id yet; name the copy with --from")
        source = os.path.join(store_dir(), "state", f"{aid}.tar.gpg")
    if not os.path.isfile(source):
        raise StoreError(f"{source}: no such backup copy")
    try:
        with open(source, "rb") as fh:
            sealed = fh.read()
    except OSError:
        raise StoreError("the copy could not be decrypted with this login's key (the owner's recovery key opens it otherwise)") from None
    members = _members(_decrypt(sealed), source)
    os.makedirs(dest, mode=0o700, exist_ok=True)
    for name, data in members:
        target = os.path.join(dest, name)
        os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
        except OSError as e:
            raise StoreError(f"{target}: {e.strerror}; the restore stopped here") from None
    return {"dest": dest, "files": len(members)}


# ---- the working state, back at its home paths (j199: the move's restore step) -------------------------------------------
# Members that are only ever appended to: a newer file on the target is merged with the backup's lines, never kept whole (which
# would drop the source's history) and never overwritten (which would drop the target's).
APPEND_ONLY = ("state/role-history.jsonl",)
REV = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
CLASSES = ("memory", "plans", "state")
_STATE_NAMES = {f"state/{n}" for n in STATE_FILES} | {f"state/{EPISODIC}"}


def file_class(name: str) -> str | None:
    """Which class a collected archive name is in, None for a name collect() never produces: state_apply refuses the whole
    backup on one, because the home paths it writes are a closed list and a tar is not the authority for them."""
    parts = name.split("/")
    if name in _STATE_NAMES or (parts[:2] == ["state", "reviews"] and len(parts) > 2):
        return "state"
    if parts[:2] == ["claude", "plans"] and len(parts) > 2:
        return "plans"
    if parts[:2] == ["claude", "projects"] and len(parts) > 4 and parts[3] == HARNESS_MEMORY:
        return "memory"
    return None


def class_counts(names) -> dict[str, int]:
    counts = dict.fromkeys(CLASSES, 0)
    for n in names:
        c = file_class(n)
        if c is not None:
            counts[c] += 1
    return counts


def _home_path(name: str, state_dir: str, claude_dir: str) -> tuple[str, str]:
    """(the root a file belongs under, its path)."""
    root, rest = name.split("/", 1)
    base = state_dir if root == "state" else claude_dir
    return base, os.path.join(base, rest)


def _lay(root: str, path: str, data: bytes) -> None:
    """`data` at `path` whole or not at all: a temporary file in the same directory, renamed over it. A directory below `root`
    that is a link is refused, never followed (a link in a login's own home is not this backup's to write through); `root`
    itself may be reached through one, as a home on a symlinked mount is."""
    here = root
    for part in os.path.relpath(os.path.dirname(path), root).split(os.sep):
        if part == ".":
            continue
        here = os.path.join(here, part)
        try:
            if stat.S_ISLNK(os.lstat(here).st_mode):
                raise StoreError(f"{here}: is a link; the restore stopped here")
        except FileNotFoundError:
            pass
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".restore-")
    except OSError as e:
        raise StoreError(f"{path}: {e.strerror}; the restore stopped here") from None
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except OSError as e:
        raise StoreError(f"{path}: {e.strerror}; the restore stopped here") from None
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def backup_at(rev: str, aid: str | None = None) -> tuple[bytes, int]:
    """This store's copy as committed at `rev` (never the working tree's, which a later commit may have moved on) and the time
    of the commit that last changed it, the moment the backup was taken."""
    store = store_dir()
    aid = aid or own_agent_id(store)
    if not aid:
        raise StoreError("this store has no agent id yet")
    rel = f"state/{aid}.tar.gpg"
    blob = git(store, "cat-file", "blob", f"{rev}:{rel}", check=False)
    if blob.returncode != 0:
        raise StoreError(f"the store holds no backup of this login at {rev[:12]}")
    when = git(store, "log", "-1", "--format=%ct", rev, "--", rel, check=False).stdout.decode().strip()
    if not when.isdigit():
        raise StoreError(f"the time of the backup at {rev[:12]} could not be read")
    return blob.stdout, int(when)


def state_apply(state_dir: str, claude_dir: str, rev: str, skip: tuple[str, ...] = ()) -> dict:
    """The backup committed at store revision `rev`, each file of the collect set put back at its home path.
    A file already there with the same bytes is left; one the login changed after the backup was taken (its mtime is later than
    the backup's commit) is kept and named, never overwritten, except an APPEND_ONLY member, which is merged with the backup's lines;
    the rest is laid atomically, 0600. A journal to be laid beside a -wal or -shm file refuses the whole restore before any write. `skip` names files another step
    carries (the jobs). Returns {class: {"restored", "present", "kept"}, "kept": [paths], "taken": unix time}."""
    if not REV.fullmatch(rev):
        raise StoreError("the store revision is not a full commit id")
    sealed, taken = backup_at(rev)
    members = _members(_decrypt(sealed), f"the backup at {rev[:12]}")
    for name, _ in members:
        if file_class(name) is None:
            raise StoreError(f"the backup holds {name!r}, which is not a file of the working-state set; nothing was restored")
    res: dict = {c: {"restored": 0, "present": 0, "kept": 0} for c in CLASSES}
    kept: list[str] = []
    todo = []
    for name, data in members:
        if name in skip:
            continue
        root, path = _home_path(name, state_dir, claude_dir)
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            todo.append((name, root, path, data))
            continue
        except OSError as e:
            raise StoreError(f"{path}: {e.strerror}; nothing was restored") from None
        if not stat.S_ISREG(st.st_mode):
            raise StoreError(f"{path}: is not a regular file; nothing was restored")
        try:
            with open(path, "rb") as fh:
                mine = fh.read(MAX_BYTES + 1)
        except OSError as e:
            raise StoreError(f"{path}: {e.strerror}; nothing was restored") from None
        if name in APPEND_ONLY and st.st_mtime > taken:
            # The target wrote its own first lines (the role bind of the move's own finish step): the backup's history, then
            # what the target added, so neither is lost; a repeat finds the merge already there and changes nothing.
            have = set(data.splitlines())
            extra = [ln for ln in mine.splitlines() if ln not in have]
            data = data + (b"" if data.endswith(b"\n") or not data else b"\n") + b"".join(ln + b"\n" for ln in extra)
        if mine == data:
            res[file_class(name)]["present"] += 1
        elif st.st_mtime > taken and name not in APPEND_ONLY:
            res[file_class(name)]["kept"] += 1
            kept.append(path)
        else:
            todo.append((name, root, path, data))
    for name, root, path, data in todo:
        # Before the first write, so "nothing was restored" is true: members are laid in name order and claude/ comes first.
        if name == f"state/{EPISODIC}" and any(os.path.lexists(path + sfx) for sfx in ("-wal", "-shm")):
            raise StoreError(f"{path} has a write-ahead log or shared-memory file beside it, which sqlite would replay onto the restored journal; nothing was restored")
    for name, root, path, data in todo:
        _lay(root, path, data)
        res[file_class(name)]["restored"] += 1
    res["kept"], res["taken"] = kept, taken
    return res


def state_counts(state_dir: str, claude_dir: str) -> dict[str, int]:
    """The collect set of the live home, counted per class: what a move compares between the two hosts."""
    files, _ = collect(state_dir, claude_dir)
    return class_counts(files)
