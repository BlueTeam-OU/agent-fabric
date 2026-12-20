#!/usr/bin/env python3
"""The readers of a project's corpus follow it into the operator (agent-fabric ADR-075 §5 rule 1): the memory index the
fabric-memory server serves (memory_index.build, from the operator's committed tree), the session-start index pointer, the
harvest's watermark and applied corrections, fabric-query's roots and labels, the index ids an INDEX.md entry maps to,
and the recall counter's paths. A pointer the
registry does not back is no corpus, said, never the working copy's.

Each case builds its operator and names it in AGENT_FABRIC_OPERATOR (ADR-045 rule 3); the ids are fixtures."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
from git_env import git_env  # noqa: E402
import corpus_place  # noqa: E402
import layout  # noqa: E402
import memory_index  # noqa: E402
import query  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402
from control import ops  # noqa: E402

PID, PRIV = "fixture-pub", "fixture-priv"
FAILS = 0


def check(label: str, good: bool, detail: object = "") -> None:
    global FAILS
    print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
    FAILS += not good


def write(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def git(cwd: str, *args: str) -> None:
    subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, env=git_env(), timeout=60)


def commit_all(directory: str) -> None:
    if not os.path.isdir(os.path.join(directory, ".git")):
        git(directory, "init", "-q", "-b", "main")
    git(directory, "add", "-A")
    git(directory, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture", "--allow-empty")


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SLICE = """---
role: role-a
class: workflow
description: how the fixture builds
---

## Build with the fixture tool

The fixture tool builds the zanzibar artefact.

*Observed 2026-12-01 (role-a)*
"""


def main() -> int:
    saved = {k: os.environ.get(k) for k in (roots.ENV_OPERATOR, "AGENT_FABRIC_WORKING_COPY")}
    os.environ.pop("AGENT_FABRIC_WORKING_COPY", None)
    with tempfile.TemporaryDirectory() as tmp:
        # Named as the operator clone is: the recall counter knows an operator-held corpus by that directory.
        op = os.path.join(tmp, os.path.basename(roots.operator_clone("")))
        os.environ[roots.ENV_OPERATOR] = op
        wc, priv = os.path.join(tmp, "ws", "pub"), os.path.join(tmp, "ws", "priv")
        write(roots.projects_registry(root=op), json.dumps({"projects": {
            PID: {"memory": corpus_place.operator_value(PID)}, PRIV: {}}}))
        write(roots.project_memory(PID, "role-a", "workflow", "build.md"), SLICE)
        write(roots.project_memory(PID, "role-a", "INDEX.md"), "# index\n")
        write(roots.project_memory(PID, "last-drain-report.json"), json.dumps({
            "watermarks": {"agent@host": 1234},
            "applied_corrections": [{"slice": ".agent-fabric/memory/role-a/workflow/build.md", "heading": "h", "replaced": "r",
                                     "memory": "m", "replaced_key": "k1", "applied_key": "k2"}]}))
        os.makedirs(os.path.join(op, "memory"))
        commit_all(op)
        write(corpus_place.pointer_file(wc), corpus_place.pointer_line(PID) + "\n")
        write(os.path.join(wc, workingcopy.MARKER), PID)
        commit_all(wc)
        write(corpus_place.pointer_file(priv), corpus_place.pointer_line(PRIV) + "\n")
        write(os.path.join(priv, workingcopy.MARKER), PRIV)
        commit_all(priv)
        try:
            print("memory_index.build: the operator's committed corpus")
            with redirect_stderr(io.StringIO()):
                index = memory_index.build(os.path.join(op, "memory"), wc, PID)
            ids = sorted({s.slice_id for s in index.sections})
            check("the operator-held slice is served under its logical id",
                  ids == [".agent-fabric/memory/role-a/workflow/build.md"], ids)
            check("its INDEX.md is the role's index", "role-a" in index.indexes, sorted(index.indexes))
            with redirect_stderr(io.StringIO()):
                found = memory_index.build(os.path.join(op, "memory"), wc)
            check("the project is resolved from the checkout when not given",
                  [s.slice_id for s in found.sections] == [s.slice_id for s in index.sections])
            write(roots.project_memory(PID, "role-a", "workflow", "later.md"), SLICE.replace("zanzibar", "uncommitted"))
            with redirect_stderr(io.StringIO()):
                again = memory_index.build(os.path.join(op, "memory"), wc, PID)
            check("an uncommitted slice in the operator is not served",
                  not any("later" in s.slice_id for s in again.sections))
            err = io.StringIO()
            with redirect_stderr(err):
                refused = memory_index.build(os.path.join(op, "memory"), priv, PRIV)
            check("a pointer the registry does not back serves nothing and says so",
                  not refused.sections and any(PRIV in u for u in refused.unread), (refused.unread, err.getvalue()))
            label = f"{layout.OPERATOR_LINK_PREFIX}/projects/{PID}/memory/role-a/workflow/build.md"
            check("an index entry through the operator's clone maps to the served id",
                  memory_index.index_slice_id(label) == ".agent-fabric/memory/role-a/workflow/build.md",
                  memory_index.index_slice_id(label))
            check("a fabric slice still maps as before (control)",
                  memory_index.index_slice_id(f"{layout.OPERATOR_LINK_PREFIX}/memory/domains/x.md") == "memory/domains/x.md")

            print("session start: the index pointer")
            hook = load("session_start_corpus", os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
            out = "\n".join(hook.project_layer("role-a", PID, wc))
            check("the operator-held INDEX.md gives the knowledge line", "Your knowledge of" in out, out)
            out = "\n".join(hook.project_layer("role-b", PID, wc))
            check("a role with none names the operator's directory", roots.project_memory(PID, "role-b") in out, out)
            out = "\n".join(hook.project_layer("role-a", PRIV, priv))
            check("a pointer the registry does not back is said, not taken for no knowledge",
                  "not served here" in out and "points to the operator" in out, out)

            print("harvest: the report in the corpus")
            harvest = load("harvest_corpus", os.path.join(ROOT, "tools", "fabric", "harvest_memory.py"))
            mark, path = harvest.previous_watermark(wc, "host", "agent", project=PID)
            check("the watermark is read from the operator-held report",
                  (mark, path) == (1234, roots.project_memory(PID, "last-drain-report.json")), (mark, path))
            check("…and the applied corrections", len(harvest.applied_corrections_of(wc, PID)) == 1)
            check("a pointer the registry does not back has no report", harvest.previous_watermark(priv, "host", "agent", project=PRIV) == (0, None))

            print("fabric-query: the roots it searches")
            os.environ["AGENT_FABRIC_WORKING_COPY"] = wc
            found_roots = query.project_roots(os.path.join(tmp, "no-engine"), os.path.join(op, "memory"))
            check("a working copy's project held in the operator is searched there",
                  roots.project_memory(PID) in found_roots, found_roots)
            os.environ.pop("AGENT_FABRIC_WORKING_COPY")
            check("a crossref of an operator-held corpus is labelled by its project",
                  query.label_of(roots.project_memory(PID, "role-a", "crossref.json")) == f"{PID}/role-a",
                  query.label_of(roots.project_memory(PID, "role-a", "crossref.json")))
            check("a working copy's is labelled by its checkout (control)",
                  query.label_of(os.path.join(wc, ".agent-fabric", "memory", "role-a", "crossref.json")) == "pub/role-a")

            print("the recall counter")
            got = ops.recall_kind("Read", {"file_path": roots.project_memory(PID, "role-a", "INDEX.md")})
            check("a read of an operator-held INDEX.md counts as an index", (got or {}).get("kind") == "index", got)
            got = ops.recall_kind("Read", {"file_path": roots.project_memory(PID, "role-a", "workflow", "build.md")})
            check("…and of a slice there as a slice", (got or {}).get("kind") == "slice", got)
            check("a read under the operator's projects/<id>/integration/ is no recall",
                  ops.recall_kind("Read", {"file_path": os.path.join(op, "projects", PID, "integration", "x.md")}) is None)
            got = ops.recall_kind("Read", {"file_path": f"projects/{PID}/memory/role-a/INDEX.md"})
            check("…a repository-relative read in the operator's tree counts", (got or {}).get("kind") == "index", got)
            for other in (os.path.join(tmp, "home", ".claude", "projects", "-home-x-projects-y", "memory", "note.md"),
                          os.path.join(tmp, "home", "projects", "some-clone", "memory", "note.md")):
                check(f"a projects/<x>/memory/ outside the operator's clone is no recall ({os.path.relpath(other, tmp)})",
                      ops.recall_kind("Read", {"file_path": other}) is None)
            got = ops.recall_kind("Bash", {"command": f"cat {roots.project_memory(PID, 'role-a', 'INDEX.md')}"})
            check("a command naming an operator-held slice is a search", (got or {}).get("kind") == "search", got)
            check("…and one naming the harness's memory is not",
                  ops.recall_kind("Bash", {"command": "cat ~/.claude/projects/-home-x/memory/note.md"}) is None)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    print(f"test_corpus_readers: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
