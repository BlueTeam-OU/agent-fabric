#!/usr/bin/env python3
"""The assembler never writes a corpus where its project's tree points elsewhere (agent-fabric ADR-075 §5 rule 3): a drain
of a project whose working copy holds the pointer while the registry says the default exits before any write, and the
re-home pass refuses to write into the control plane's corpus on the same condition (report.read_rehome_report). A drain
into a project the registry keeps in the operator writes there alone, keyed and linked as before, and again identically.

Each case names its own operator in AGENT_FABRIC_OPERATOR (ADR-045 rule 3); the ids are fixtures."""
from __future__ import annotations

import json
import os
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
from assembler import core, report  # noqa: E402

ASSEMBLE = os.path.join(ROOT, "tools", "fabric", "assemble.py")
PID = "fixture-pub"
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


def tree_of(top: str) -> list[str]:
    return sorted(os.path.relpath(os.path.join(d, f), top) for d, _s, fs in os.walk(top) for f in fs)


def corpus_bytes(corpus: str, rel: str) -> bytes:
    """A corpus file as the re-run comparison sees it. The report's review_horizons.reads_state says whether the
    drain found its horizon state ("new" the first time, "ok" after), which the first run itself creates: that is
    the drain's view of local state, not the corpus, so it is left out of the byte-for-byte comparison."""
    raw = open(os.path.join(corpus, rel), "rb").read()
    if rel != "last-drain-report.json":
        return raw
    report_doc = json.loads(raw)
    report_doc.get("review_horizons", {}).pop("reads_state", None)
    return json.dumps(report_doc, sort_keys=True).encode()


def assemble(fabric: str, op: str, wc: str, claims: str, drain: str | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_FABRIC_ROOT", roots.ENV_OPERATOR)}
    # Each drain reads and writes the review-horizon state; one beside the fixture keeps the run from depending
    # on what an earlier suite left in the shared state directory.
    state = os.path.join(os.path.dirname(fabric), "state")
    env["XDG_STATE_HOME"], env["AGENT_FABRIC_STATE_DIR"] = state, os.path.join(state, "agent-fabric")
    return subprocess.run([sys.executable, ASSEMBLE, "--claims", claims, "--drain", drain or claims, "--fabric", fabric, "--operator", op,
                           "--project", PID, "--working-copy", wc, "--stamp", "2026-12-20", "--allow-missing-hygiene"],
                          capture_output=True, text=True, env=env, timeout=600)


def main() -> int:
    saved = os.environ.get(roots.ENV_OPERATOR)
    with tempfile.TemporaryDirectory() as tmp:
        fabric, op, wc = os.path.join(tmp, "fabric"), os.path.join(tmp, "operator"), os.path.join(tmp, "wc")
        os.makedirs(os.path.join(fabric, "identities"))
        os.makedirs(os.path.join(op, "memory"))
        claims = os.path.join(tmp, "claims")
        os.makedirs(claims)
        write(corpus_place.pointer_file(wc), corpus_place.pointer_line(PID) + "\n")
        # The undo guard reads the checkout's history for a project the operator holds (ADR-075 §5 rule 7): a repository
        # holding only the pointer, as a project after its move holds nothing earlier.
        git_env = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
                   "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        # No auto maintenance: a commit starts it detached, and its objects/maintenance.lock, appearing mid-drain, made
        # "writes nothing anywhere" fail on what git wrote, not the drain (platform-smoke fedora, #946, j1667).
        for argv in (["init", "-q"], ["add", "-A"], ["commit", "-q", "--no-verify", "-m", "the pointer"]):
            subprocess.run(["git", "-c", "maintenance.auto=false", "-c", "gc.auto=0", "-C", wc, *argv],
                           env=git_env, check=True, capture_output=True, timeout=60)
        write(roots.projects_registry(root=op), json.dumps({"projects": {PID: {}}}))
        try:
            print("a drain into a tree that points elsewhere")
            before = tree_of(tmp)
            proc = assemble(fabric, op, wc, claims)
            check("exits non-zero, naming the pointer", proc.returncode != 0 and "points to the operator" in proc.stderr,
                  (proc.returncode, proc.stderr[-600:]))
            check("…and writes nothing anywhere", tree_of(tmp) == before, sorted(set(tree_of(tmp)) ^ set(before)))

            print("the re-home pass")
            os.environ[roots.ENV_OPERATOR] = op
            core.layout.set_working_copy(core.layout.FABRIC_PROJECT_ID, wc)
            write(roots.projects_registry(root=op), json.dumps({"projects": {core.layout.FABRIC_PROJECT_ID: {}}}))
            previous, why = report.read_rehome_report()
            check("the control plane's corpus behind a pointer the registry does not back is a refusal, not 'no report'",
                  previous is None and bool(why) and "no place" in why, why)
            core.layout.set_working_copy(core.layout.FABRIC_PROJECT_ID, None)
            os.environ.pop(roots.ENV_OPERATOR, None)

            print("a drain into a project the registry keeps in the operator")
            write(roots.projects_registry(root=op), json.dumps({"projects": {PID: {"memory": corpus_place.operator_value(PID)}}}))
            drain = os.path.join(tmp, "drain")
            write(os.path.join(drain, "observations.jsonl"), json.dumps({"content_hash": "h1", "clone_id": "c", "host": "h"}) + "\n")
            write(os.path.join(drain, "references.json"), "{}")
            write(os.path.join(claims, "role-a.json"), json.dumps({"role": "role-a", "telemetry": {}, "claims": [
                {"class": "workflow", "topic": "how", "title": "How the fixture builds", "body": "It builds.", "evidence": ["h1"]}]}))
            wc_before = tree_of(wc)
            proc = assemble(fabric, op, wc, claims, drain)
            check("the drain runs", proc.returncode == 0, proc.stderr[-800:])
            corpus = roots.project_memory(PID, root=op)
            written = tree_of(corpus)
            check("its slices and index land in the operator's projects/<id>/memory/",
                  any(p.startswith("role-a/workflow") for p in written) and "role-a/INDEX.md" in written, written)
            check("…and nothing in the working copy, whose pointer stays", tree_of(wc) == wc_before, tree_of(wc))
            with open(os.path.join(corpus, "last-drain-report.json"), encoding="utf-8") as fh:
                files = json.load(fh).get("files") or []
            check("the report keys them by their logical name",
                  bool(files) and all(f.startswith(".agent-fabric/memory/") for f in files), files)
            with open(os.path.join(corpus, "role-a", "INDEX.md"), encoding="utf-8") as fh:
                index = fh.read()
            check("the index links them through the operator's clone",
                  f"]({core.layout.OPERATOR_LINK_PREFIX}/projects/{PID}/memory/role-a/workflow" in index, index[-600:])
            first = {p: corpus_bytes(corpus, p) for p in written}
            proc = assemble(fabric, op, wc, claims, drain)
            again = {p: corpus_bytes(corpus, p) for p in tree_of(corpus)}
            check("the same claims again leave the corpus byte-identical (merge mode)",
                  proc.returncode == 0 and again == first, sorted(p for p in set(first) | set(again) if first.get(p) != again.get(p)))
        finally:
            if saved is None:
                os.environ.pop(roots.ENV_OPERATOR, None)
            else:
                os.environ[roots.ENV_OPERATOR] = saved
    print(f"test_assemble_corpus_place: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
