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


def raises_elsewhere(call) -> bool:
    try:
        call()
    except layout.CorpusElsewhere:
        return True
    return False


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
        # Checkouts no registry names (no marker, no remote): the pointer, a file that is no pointer, and a corpus
        # directory as every checkout had before ADR-075, with its own report.
        anon_ptr, anon_bad, anon_dir = (os.path.join(tmp, "ws", n) for n in ("anon-ptr", "anon-bad", "anon-dir"))
        write(corpus_place.pointer_file(anon_ptr), corpus_place.pointer_line(PID) + "\n")
        commit_all(anon_ptr)
        write(corpus_place.pointer_file(anon_bad), "not a pointer\n")
        commit_all(anon_bad)
        anon_corpus = os.path.join(anon_dir, ".agent-fabric", "memory")
        write(os.path.join(anon_corpus, "role-a", "workflow", "build.md"), SLICE)
        write(os.path.join(anon_corpus, "role-a", "INDEX.md"), "# index\n")
        write(os.path.join(anon_corpus, "last-drain-report.json"), json.dumps({"watermarks": {"agent@host": 77}}))
        commit_all(anon_dir)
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

            print("a checkout no registry names (ADR-075 §5 rule 1: the pointer, never a hand join)")
            check("its directory corpus is the working copy's (control)",
                  corpus_place.working_copy_corpus(anon_dir) == anon_corpus, corpus_place.working_copy_corpus(anon_dir))
            check("…and so is an absent one (control)",
                  corpus_place.working_copy_corpus(os.path.join(tmp, "ws", "none")) ==
                  os.path.join(tmp, "ws", "none", ".agent-fabric", "memory"))
            why = ""
            try:
                corpus_place.working_copy_corpus(anon_ptr)
            except layout.CorpusElsewhere as exc:
                why = str(exc)
            check("the pointer is CorpusElsewhere, naming the operator's corpus", corpus_place.operator_value(PID) in why, why)
            check("a file that is no pointer is CorpusElsewhere, never a Misdeclared that ends a reader",
                  raises_elsewhere(lambda: corpus_place.working_copy_corpus(anon_bad)))

            err = io.StringIO()
            with redirect_stderr(err):
                served = memory_index.build(os.path.join(op, "memory"), anon_ptr)
            check("memory_index: the pointer is said as unread, not taken for no corpus",
                  not served.sections and any("points to the operator" in u for u in served.unread)
                  and "is not served" in err.getvalue(), (served.unread, err.getvalue()))
            with redirect_stderr(io.StringIO()):
                served = memory_index.build(os.path.join(op, "memory"), anon_bad)
            check("memory_index: a file that is no pointer is unread too", bool(served.unread), served.unread)
            err = io.StringIO()
            with redirect_stderr(err):
                served = memory_index.build(os.path.join(op, "memory"), anon_dir)
            check("memory_index: a directory corpus is served as before (control)",
                  [s.slice_id for s in served.sections] == [".agent-fabric/memory/role-a/workflow/build.md"]
                  and "role-a" in served.indexes and not served.unread, (served.sections, served.unread, err.getvalue()))

            check("harvest: the pointer has no report path", harvest.drain_report_of(anon_ptr) is None,
                  harvest.drain_report_of(anon_ptr))
            check("harvest: nor a file that is no pointer", harvest.drain_report_of(anon_bad) is None)
            report = os.path.join(anon_corpus, "last-drain-report.json")
            check("harvest: a directory corpus's report is read as before (control)",
                  harvest.drain_report_of(anon_dir) == report
                  and harvest.previous_watermark(anon_dir, "host", "agent") == (77, report),
                  harvest.previous_watermark(anon_dir, "host", "agent"))

            check("fabric-query: the pointer is no corpus path", query.corpus_of_working_copy(anon_ptr) is None,
                  query.corpus_of_working_copy(anon_ptr))
            check("fabric-query: nor a file that is no pointer", query.corpus_of_working_copy(anon_bad) is None)
            check("fabric-query: a directory corpus is the checkout's as before (control)",
                  query.corpus_of_working_copy(anon_dir) == anon_corpus, query.corpus_of_working_copy(anon_dir))

            # A layout that does not load, or fails: the hook cannot ask the registry; the pointer is read without it.
            def hook_without_layout(break_it, *calls):
                err, outs = io.StringIO(), []
                held = sys.modules.get("layout")
                undo = break_it()
                try:
                    with redirect_stderr(err):
                        outs = ["\n".join(hook.project_layer(role, PID, where)) for role, where in calls]
                finally:
                    undo()
                    sys.modules["layout"] = held
                return outs, err.getvalue()

            def unload():
                sys.modules["layout"] = None  # type: ignore[assignment]  # `import layout` raises ImportError
                return lambda: None

            def fail_resolving():
                real = layout.project_memory_root
                layout.project_memory_root = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fixture"))
                return lambda: setattr(layout, "project_memory_root", real)

            for how, break_it in (("not loaded", unload), ("failing", fail_resolving)):
                (ptr_out, dir_out), err = hook_without_layout(break_it, ("role-a", anon_ptr), ("role-a", anon_dir))
                check(f"session start, layout {how}: the pointer is said, with the failure",
                      "not served here" in ptr_out and "points to the operator" in ptr_out
                      and "layout failed" in ptr_out, ptr_out)
                check(f"session start, layout {how}: a directory corpus gives the knowledge line as before (control)",
                      "Your knowledge of" in dir_out, dir_out)
                check(f"session start, layout {how}: the failure is named on stderr",
                      "agent-fabric session-start: the fabric's layout failed" in err, err)
            check("session start, layout loaded: the registry's default with a directory corpus reads it (control)",
                  "no distilled knowledge" in "\n".join(hook.project_layer("role-c", PRIV, anon_dir)))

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
