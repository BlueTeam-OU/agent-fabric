#!/usr/bin/env python3
"""ADR-075 §5 rule 7: the drain's undo guard reads the earlier texts of a moved slice in the project checkout's history too.

The operator's copy of a slice begins at its copy commit, so a curation made in the project before the pointer commit is
unseen there and the next harvest would write the old text back. Fixture ids only; the texts are the fixture's.

Stdlib only; runnable as `python3 test_assemble_earlier_home.py`."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
import corpus_place  # noqa: E402
import roots  # noqa: E402

ASSEMBLE = os.path.join(ROOT, "tools", "fabric", "assemble.py")
PID, OTHER = "fixture-pub", "fixture-other"
TEXT_A, TEXT_B = "The first text of the fixture section.", "The curated text of the fixture section."
GIT_ENV = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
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


def git(wc: str, *argv: str) -> None:
    subprocess.run(["git", "-C", wc, *argv], env=GIT_ENV, check=True, capture_output=True, timeout=60)


def commit(wc: str, what: str) -> None:
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--allow-empty", "--no-verify", "-m", what)


def tree_of(top: str) -> dict[str, bytes]:
    return {os.path.relpath(os.path.join(d, f), top): open(os.path.join(d, f), "rb").read()
            for d, _s, fs in os.walk(top) if ".git" not in d.split(os.sep) for f in fs}


def slice_text(section: str) -> str:
    return f"---\ntopic: how\n---\n\n## How the fixture builds\n\n{section}\n"


def project_checkout(path: str, *, pointer: str | None, history: bool = True, part: bool = False) -> str:
    """A project repo whose slice held A, was curated to B, and then became the pointer (`pointer` None: left as a corpus)."""
    os.makedirs(path)
    git(path, "init", "-q")
    rel = os.path.join(".agent-fabric", "memory", "role-a", "solution", "how.md")
    if history and part:
        # A budget part the history held and no tree holds now: its topic's history names it.
        write(os.path.join(path, rel), slice_text(TEXT_B))
        write(os.path.join(path, rel.replace("how.md", "how-2.md")), slice_text(TEXT_A))
        commit(path, "the drain")
        shutil.rmtree(os.path.join(path, ".agent-fabric", "memory"))
    elif history:
        write(os.path.join(path, rel), slice_text(TEXT_A))
        commit(path, "the drain")
        write(os.path.join(path, rel), slice_text(TEXT_B))
        commit(path, "curated by hand")
        shutil.rmtree(os.path.join(path, ".agent-fabric", "memory"))
    else:
        write(os.path.join(path, "README"), "x\n")
    if pointer:
        write(corpus_place.pointer_file(path), corpus_place.pointer_line(pointer) + "\n")
    else:
        write(os.path.join(path, rel), slice_text(TEXT_B))
    commit(path, "the pointer")
    return path


def operator_tree(op: str) -> str:
    """The operator's copy at its copy commit: the curated text B, and the registry keeping the project there."""
    write(roots.projects_registry(root=op), json.dumps({"projects": {PID: {"memory": corpus_place.operator_value(PID)}}}))
    write(os.path.join(roots.project_memory(PID, root=op), "role-a", "solution", "how.md"), slice_text(TEXT_B))
    git_init = os.path.join(op, ".git")
    if not os.path.isdir(git_init):
        git(op, "init", "-q")
    commit(op, "the copy")
    return op


def drain(tmp: str, op: str, wc: str | None, *more: str, klass: str = "solution") -> tuple[subprocess.CompletedProcess, str]:
    fabric, claims, dr = (os.path.join(tmp, n) for n in ("fabric", "claims", "drain"))
    os.makedirs(os.path.join(fabric, "identities"), exist_ok=True)
    write(os.path.join(dr, "observations.jsonl"), json.dumps({"content_hash": "h1", "clone_id": "c", "host": "h"}) + "\n")
    write(os.path.join(dr, "references.json"), "{}")
    write(os.path.join(claims, "role-a.json"), json.dumps({"role": "role-a", "telemetry": {}, "claims": [
        {"class": klass, "topic": "how", "title": "How the fixture builds", "body": TEXT_A, "evidence": ["h1"]}]}))
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_FABRIC_ROOT", roots.ENV_OPERATOR, "AGENT_FABRIC_WORKING_COPY")}
    state = os.path.join(tmp, "state")
    env["XDG_STATE_HOME"], env["AGENT_FABRIC_STATE_DIR"] = state, os.path.join(state, "agent-fabric")
    argv = [sys.executable, ASSEMBLE, "--claims", claims, "--drain", dr, "--fabric", fabric, "--operator", op, "--project", PID,
            "--stamp", "2026-12-20", "--allow-missing-hygiene", *more]
    if wc:
        argv += ["--working-copy", wc]
    proc = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=600, cwd=tmp)
    return proc, roots.project_memory(PID, root=op)


def corpus_text(corpus: str) -> str:
    return "".join(open(os.path.join(d, f), encoding="utf-8").read() for d, _s, fs in os.walk(corpus) for f in fs if f.endswith(".md"))


def refused(label: str, tmp: str, op: str, wc: str | None, reason: str) -> None:
    held = [d for d in (op, wc) if d]
    before = [tree_of(d) for d in held]
    proc, _ = drain(tmp, op, wc)
    lines = [ln for ln in proc.stderr.splitlines() if "HISTORY UNREADABLE" in ln]
    check(f"{label}: exit 1, nothing written, the project and the reason named",
          proc.returncode == 1 and len(lines) == 1 and PID in lines[0] and reason in lines[0] and [tree_of(d) for d in held] == before,
          (proc.returncode, proc.stderr[-500:]))


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        print("a claim with the text a curation in the project checkout replaced")
        op, wc = operator_tree(os.path.join(tmp, "op")), project_checkout(os.path.join(tmp, "wc"), pointer=PID)
        proc, corpus = drain(tmp, op, wc)
        report = json.load(open(os.path.join(corpus, "last-drain-report.json"), encoding="utf-8")) if proc.returncode == 0 else {}
        check("the drain runs", proc.returncode == 0, proc.stderr[-600:])
        check("the earlier text is not written", TEXT_A not in corpus_text(corpus) and TEXT_B in corpus_text(corpus), corpus_text(corpus))
        check("superseded_harvests names it", len(report.get("superseded_harvests") or []) == 1, report.get("superseded_harvests"))
        check("the checkout is as it was", not subprocess.run(["git", "-C", wc, "status", "--porcelain"], env=GIT_ENV, capture_output=True, text=True).stdout)

    with tempfile.TemporaryDirectory() as tmp:
        print("a text the checkout held in a budget part of the topic")
        op, wc = operator_tree(os.path.join(tmp, "op")), project_checkout(os.path.join(tmp, "wc"), pointer=PID, part=True)
        proc, corpus = drain(tmp, op, wc)
        check("is dropped too", proc.returncode == 0 and TEXT_A not in corpus_text(corpus), proc.stderr[-600:])

    with tempfile.TemporaryDirectory() as tmp:
        print("the control: the checkout's history absent")
        op, wc = operator_tree(os.path.join(tmp, "op")), project_checkout(os.path.join(tmp, "wc"), pointer=PID, history=False)
        # The section holds B and the claim is another agent's A: the owner is asked, and decides to supersede. The
        # decision is the control's only difference from the first case, whose history makes the same claim a drop.
        decided = write(os.path.join(tmp, "decisions.json"), json.dumps({f"role-a/solution:how#How the fixture builds": "supersede"}))
        proc, corpus = drain(tmp, op, wc, "--collision-decisions", decided)
        check("the same claim is written", proc.returncode == 0 and TEXT_A in corpus_text(corpus), proc.stderr[-600:])

    print("refusals")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        refused("no checkout named", tmp, op, None, "no project checkout is named")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        refused("a checkout holding the corpus", tmp, op, project_checkout(os.path.join(tmp, "wc"), pointer=None), "no pointer")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        refused("another project's pointer", tmp, op, project_checkout(os.path.join(tmp, "wc"), pointer=OTHER), repr(OTHER))
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        bare = project_checkout(os.path.join(tmp, "wc"), pointer=PID)
        shutil.rmtree(os.path.join(bare, ".git"))
        refused("a checkout that is no repository", tmp, op, bare, "not a git repository")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        wc = project_checkout(os.path.join(tmp, "wc"), pointer=PID)
        write(corpus_place.pointer_file(wc), "not a pointer\n")
        refused("a file there that is no pointer", tmp, op, wc, "pointer")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        full = project_checkout(os.path.join(tmp, "full"), pointer=PID)
        shallow = os.path.join(tmp, "wc")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + full, shallow], env=GIT_ENV, check=True, capture_output=True, timeout=60)
        refused("a shallow clone", tmp, op, shallow, "shallow clone")
        check("the positive control: the whole clone of it is read", drain(tmp, op, full)[0].returncode == 0)

    print("a drain with no slice of the project's corpus needs no checkout")
    with tempfile.TemporaryDirectory() as tmp:
        op = operator_tree(os.path.join(tmp, "op"))
        proc, _ = drain(tmp, op, None, klass="domain")
        check("a domain slice is written as before", proc.returncode == 0, proc.stderr[-600:])

    print("a project the registry keeps in its working copy")
    with tempfile.TemporaryDirectory() as tmp:
        wc = project_checkout(os.path.join(tmp, "wc"), pointer=None)
        git(wc, "rm", "-q", "-r", "--cached", ".agent-fabric")
        write(os.path.join(wc, ".agent-fabric", "memory", "role-a", "solution", "how.md"), slice_text(TEXT_B))
        commit(wc, "the corpus again")
        op = os.path.join(tmp, "op")
        write(roots.projects_registry(root=op), json.dumps({"projects": {PID: {}}}))
        proc, _ = drain(tmp, op, wc)
        check("is judged by its own history alone, and needs no pointer", proc.returncode == 0, proc.stderr[-600:])
        check("the earlier text is dropped as before", TEXT_A not in corpus_text(os.path.join(wc, ".agent-fabric", "memory")))
    print(f"test_assemble_earlier_home: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
