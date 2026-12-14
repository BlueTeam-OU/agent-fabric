"""Where this runtime's agent-fabric checkout is, and where GZCoord's own
files ship. paths.mjs's counterpart: a module of its own so i18n and gzmsg
can both read it without importing each other (the validator's
diagnostics are dictionary lines)."""
from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import os
import sys
import threading
from types import ModuleType

# tools/fabric/gzcoord/ -> the checkout. Real paths: the commands are links
# in ~/.local/bin, and a link's directory is not the checkout's.
_HERE = os.path.dirname(os.path.realpath(__file__))
CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
# What ships WITH the tools — the default dictionary, the scripts' paths —
# is found from the code, never from AGENT_FABRIC_ROOT.
GZCOORD_DIR = os.path.join(CHECKOUT, "communication", "gzcoord")

sys.path.insert(0, os.path.dirname(_HERE))
import roots  # noqa: E402


class _FromSource(importlib.machinery.SourceFileLoader):
    """Compiles from the source, never from a __pycache__ entry (a reload's loader: see load_by_path). importlib trusts a .pyc whose recorded mtime (whole
    seconds) and size match the source's, so a replacement that keeps both (cp -p, rsync -a) would run the old code
    and a chmod 000 would not raise: the cache key below must be the only judge of what a version is."""

    def get_code(self, fullname):
        code = compile(self.get_data(self.path), self.path, "exec", dont_inherit=True)
        # The entry beside the source is what this loader exists to distrust: left there, the next process to start
        # takes importlib's own loader, trusts it, and (a restarted agentd) keeps the old code for its whole life
        # (#852 F3). Removed, that process compiles the source and writes a fresh one.
        with contextlib.suppress(OSError):
            os.unlink(importlib.util.cache_from_source(self.path))
        return code


_LOADED: dict[tuple[str, str], tuple[tuple[int, int, int, int], ModuleType]] = {}
_LOADED_LOCK = threading.Lock()


def load_by_path(name: str, file: str) -> ModuleType:
    """`file` executed as module `name`, once per version of the file. A long-lived process (agentd) asks for
    runtime/identity.py on every request. Every execution of that file registers an os.register_at_fork hook
    that holds the execution's globals for the life of the process, so loading it afresh per call kept every
    copy: about 180 KB a call, 300 MB after a day's polling (j244). The version keys the cache, so a pull that
    rewrites the file is still read on the next call, as the per-call load did; ctime and inode are in it
    because a replacement that keeps size and mtime (cp -p, rsync -a) or a chmod must not be served stale. A reload compiles from the source and removes the stale
    __pycache__ entry, so the next process compiles too. What a first load still trusts is a .pyc left by a
    replacement that no reload saw (made while no process ran, or by a process that never reloads): the same as any
    Python import, and the accepted cost of not compiling identity.py in every short-lived tool (tens of ms). An
    unreadable file with a valid .pyc beside it loads on a first load without raising, as it did before this.
    The module is not put in sys.modules: nothing imports it by name."""
    st = os.stat(file)
    version = (st.st_mtime_ns, st.st_size, st.st_ino, st.st_ctime_ns)
    with _LOADED_LOCK:
        hit = _LOADED.get((name, file))
        if hit is not None and hit[0] == version:
            return hit[1]
        # A process's first load keeps importlib's own .pyc: compiling identity.py costs a short-lived CLI 20-150 ms
        # (j244 measure) and it never asks twice. Only a reload, which only a long-lived process reaches, is
        # compiled from the source.
        loader = _FromSource(name, file) if hit is not None else importlib.machinery.SourceFileLoader(name, file)
        spec = importlib.util.spec_from_file_location(name, file, loader=loader)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {file}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LOADED[(name, file)] = (version, module)
        return module


def fabric_root() -> str:
    """AGENT_FABRIC_ROOT when set (a test, a fixture, a session that
    exported it), else the checkout this code is in — the engine's tree.
    The roles, the catalogue and the projects' integrations are read under
    operator_root(). Set but
    empty is set, as `??` read it in paths.mjs: the port keeps what the
    Node did, and an empty root names nothing found."""
    return roots.engine_root(empty_is_set=True)


def operator_root() -> str:
    """Where the roles, the catalogue and the projects' integrations are
    read under: AGENT_FABRIC_OPERATOR when exported, else the operator clone
    of the login this runs as (roots.operator_root), never fabric_root()."""
    return roots.operator_root()


def identity():
    """runtime/identity.py of the checkout this code is in: the one source
    of the agent's state directory, its lock and its atomic write
    (ADR-003), loaded when a caller first writes state."""
    runtime = os.path.join(CHECKOUT, "runtime")
    if runtime not in sys.path:
        sys.path.insert(0, runtime)
    import identity as module  # noqa: E402 — runtime/, found by its path
    return module
