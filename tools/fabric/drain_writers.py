"""tools/fabric/drain_writers.py — who last wrote each slice section, kept in a file of its own beside the drain report.

The report once carried this as `section_writers`; it was 72% of the lines a drain added (j360), too many for a reviewer to read, and its
grammar is closed (keys "<slice path>#<heading>", values exactly {agent, host, observed}), so a machine can check it where a person cannot.
Two files hold it, one per repository, because a writers file holds only keys of the repository it is committed in:
  the project's, layout.project_writers_path(project), every key but `operator/...`;
  the operator repository's, layout.fabric_writers_path(), the keys the report spells `operator/<path>`, written here as `<path>`
  (a path at that repository's head, which is what the gate resolves them against).
`where` is the layout module that knows the paths: the assembler holds its own configured copy, never the importable one.
`read` joins them back into the report's spelling, so every reader sees the one map it always saw.

A report written before the split carries the map as its `section_writers` key: that is read as the previous writers, and the files override it
key by key. The first drain after the split thereby loses no writer the gate accepts, and drops the key from the report: a legacy value
that is not whole (no observed date, the placeholder host, a field more or fewer) is not carried, and its section goes to the running holder."""
from __future__ import annotations

import json
import os
from typing import Any

import corpus_place
import roots

NAME = "drain-writers.json"
UNKNOWN_HOST = "unknown"   # what an origin that names no host is given (assembler.core): a placeholder, never a writer's host
REPORT_CORPUS_PREFIX = corpus_place.DEFAULT + "/"   # how the report spells a project's own corpus, wherever it is kept
OPERATOR_PREFIX = "operator/"   # assembler.core.OPERATOR_KEY_PREFIX: the report's spelling of a path in the operator repository


def split(writers: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """(the project's keys, the operator repository's keys without their prefix)."""
    own = {k: v for k, v in writers.items() if not k.startswith(OPERATOR_PREFIX)}
    operator = {k[len(OPERATOR_PREFIX):]: v for k, v in writers.items() if k.startswith(OPERATOR_PREFIX)}
    return own, operator


def whole(value: Any) -> bool:
    """A writer the gate accepts: exactly agent, host and observed, each a non-empty string, the host not the placeholder."""
    return (isinstance(value, dict) and set(value) == {"agent", "host", "observed"}
            and all(isinstance(v, str) and v for v in value.values()) and value["host"] != UNKNOWN_HOST)


def corpus_prefix(project: str, where: Any) -> str | None:
    """`projects/<id>/memory/` when the project's corpus is the operator's (agent-fabric ADR-075), else None. Its writers file is
    committed in the operator repository, where a key is a path of that repository: the report spells its project keys
    `.agent-fabric/memory/<path>`, which is no path there, and the gate refuses a key outside the tree it checks the file against."""
    if where.project_memory_place(project)[1] != corpus_place.OPERATOR:
        return None
    return os.path.relpath(roots.project_memory(project, root="/r"), "/r").replace(os.sep, "/") + "/"


def _rebase(keys: dict[str, Any], old: str, new: str) -> dict[str, Any]:
    return {new + k[len(old):] if k.startswith(old) else k: v for k, v in keys.items()}


def _load(path: str) -> tuple[dict[str, Any] | None, str | None]:
    """(the file's object, None); (None, None) when there is no file; (None, why) when there is one that cannot be read, which a
    writer must neither take for absent nor overwrite."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError) as exc:
        return None, f"{path} cannot be read ({type(exc).__name__}: {exc})"
    if not isinstance(doc, dict):
        return None, f"{path} is not a JSON object"
    return doc, None


def read(project: str, report: dict[str, Any] | None, where: Any) -> tuple[dict[str, Any], str | None]:
    """(the writers as the report once spelled them, None), or ({}, why) when a file of them cannot be read. `report` is the project's
    report as read, whose `section_writers`, when it still has one, are the earlier map the files override."""
    own, why = _load(where.project_writers_path(project))
    if why:
        return {}, why
    operator, why = _load(where.fabric_writers_path())
    if why:
        return {}, why
    legacy = (report or {}).get("section_writers")
    # A legacy value the writer of that time left short (no observed date, the placeholder host) is not carried into a file the gate checks
    # whole: the section has no entry, and rule 3 routes it to the running holder.
    writers: dict[str, Any] = {k: v for k, v in legacy.items() if whole(v)} if isinstance(legacy, dict) else {}
    held = corpus_prefix(project, where)
    writers.update(_rebase(own or {}, held, REPORT_CORPUS_PREFIX) if held else own or {})
    writers.update({OPERATOR_PREFIX + k: v for k, v in (operator or {}).items()})
    return writers, None


def _dump(path: str, doc: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write(project: str, writers: dict[str, Any], where: Any) -> None:
    """The writers into their files, each replaced whole by rename. The operator's file is written only when there are operator keys or
    it already exists: a project with no operator tree must not create one. Called before the report is written, so a failure between
    the two leaves the report's earlier `section_writers` key, which `read` still honours, never a report with no writers anywhere."""
    own, operator = split(writers)
    held = corpus_prefix(project, where)
    _dump(where.project_writers_path(project), _rebase(own, REPORT_CORPUS_PREFIX, held) if held else own)
    operator_path = where.fabric_writers_path()
    if operator or os.path.exists(operator_path):
        _dump(operator_path, operator)
