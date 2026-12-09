"""tools/fabric/jobsparts/base.py — the module's constants, the Job types, the one refusal, the list's lock (identity) and mutate().
A part of tools/fabric/jobs.py, whose docstring is the contract."""
from __future__ import annotations

from typing import Any
from typing import TypedDict
import importlib.util
import os
import re


HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # tools/fabric/, where jobs.py is


# A job as jobs.json keeps it (tools/fabric/control/jobs.py reads it too). The
# keys a state change adds live in a total=False subclass: under `from
# __future__ import annotations` TypedDict counts NotRequired[...] as
# required. tests/test_types.py holds every job the CLI writes to it.
class _JobKeys(TypedDict):
    id: str
    title: str
    topic: str | None
    project: str | None
    working_copy: str | None
    state: str
    source: dict[str, Any]
    artifacts: list[str]
    created: str
    updated: str
    log: list[dict[str, str]]


class Job(_JobKeys, total=False):
    blocked_on: str
    reason: str
    no_artifact: str
    priority: str
    waits_on: str
    blockers: list[str]
    branch: str
    worktree: str
    deliver_to: str
    project_from: str
    handover: dict[str, str]


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# By path, as the parts below: the one place that knows where the fabric is must not be a name a fixture could answer.
FABRIC_ROOT = _load("fabric_roots", os.path.join(HERE, "roots.py")).engine_root()

identity = _load("fabric_identity", os.path.join(FABRIC_ROOT, "runtime", "identity.py"))


# The owner of the work lifecycle (ADR-037 rule 14): the table, and the only code that writes a job's state. A package loaded by
# path like the parts themselves; jobs.py has dropped any copy of it a second tool in this process loaded before.
work = _load("fabric_by_path", os.path.join(HERE, "by_path.py")).load_package("fabric_work", os.path.join(HERE, "work"))


# The registry-id grammar, loaded by path like identity: the parts never import
# a top-level name a fixture fabric on sys.path could answer.
PROJECT_SLUG = _load("fabric_registry_id", os.path.join(HERE, "registry_id.py")).REGISTRY_ID


# Which process is the harness session, loaded by path for the same reason (leave_targets.py asks it who the session's own
# processes are).
session_proc = _load("fabric_session_proc", os.path.join(HERE, "session_proc.py"))


# The fleet hold's reader (ADR-037 rule 13), loaded by path for the same reason.
hold_view = _load("fabric_hold_view", os.path.join(HERE, "hold_view.py"))


STATES = work.table.JOB_STATES


OPEN = work.table.OPEN


TERMINAL = work.table.TERMINAL


# A GZCoord MESSAGE-ID as gzmsg mints it; tools/fabric/control/sessions.py
# MESSAGE_ID says only ids of this shape, so a relay seq is refused here.
MESSAGE_ID = work.MESSAGE_ID


POOL_ID = re.compile(r"p[1-9][0-9]{0,8}", re.ASCII)   # tools/fabric/control/pool.py POOL_ID


# The title of a REQUEST's job (work/request_title.py): the id rides in it, last.
TITLE_NAMES_REQUEST = work.TITLE_NAMES_REQUEST
request_id_of = work.request_id_of


PRIORITIES = ("blocking", "high", "normal", "low")


DEFAULT_PRIORITY = "normal"


# A change the list does not allow; the message is the whole answer. The owner raises it, so it is the owner's class.
Refused = work.Refusal


class NothingQueued(Refused):
    """`next` found no queued job; the pool is asked after the lock is let go."""


# A waiting address whose state record is older than the stream's bound:
# its age in seconds, None when the record's time could not be read.
Stale = dict[str, int | None]


def mutate(fn):
    """Run fn(doc) under the lock and return what it returns; a Refused
    leaves the file as it was."""
    out = {}

    def edit(doc):
        out["value"] = fn(doc)
        return doc
    identity.update_jobs(edit)
    return out.get("value")
