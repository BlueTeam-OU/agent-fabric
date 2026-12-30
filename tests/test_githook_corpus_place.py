#!/usr/bin/env python3
"""The hooks' part of agent-fabric ADR-075 §5 rule 5 (tools/fabric/guards/corpus_guard.py): pre-commit and pre-push refuse a
slice written into a tree whose project keeps its corpus in the operator, refuse removing the pointer unless a readable
registry returns the project to the default, refuse in the operator repository a corpus its own registry does not declare;
and the operator repository's projects/<id>/memory/ is under the fabric-coordinator fence (commit_hooks.guarded_change).

Every repository, operator and registry is built here; the hooks read the operator beside the fixture engine
(roots.operator_beside), or the one AGENT_FABRIC_OPERATOR names for pre-push. **Each names the mutation it kills**:

  pointer_refuses          <- the pointer side of the either-or dropped (registry only)
  registry_refuses         <- the registry side dropped (pointer only)
  step_p_admitted          <- the corpus prefix matched without its slash, so the pointer file itself counts as a slice
  removal                  <- removal admitted with the registry unread, or refused when it says the default
  operator_orphan          <- the operator-repository rule dropped, or reading the old registry instead of the new one
  commit_hook_end_to_end   <- _check_corpus_location not wired into pre_commit's reader of the staged tree
  push_range               <- the pushed commits not walked, or only the tip judged
  pointer_removal_commit   <- pre-commit's `after` read as always true (a removal never seen), or the registry word not consulted
  pointer_removal_push     <- pre-push's `after` read as always true, or its `before` as false (the pointer side never held)
  merge_own_change         <- a merge judged against its first parent, or main's landed commits judged again on a fold
  operator_fence           <- projects/<id>/memory/ outside the operator repository's guarded set
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric", "guards"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
from git_env import git_env  # noqa: E402
import corpus_place  # noqa: E402
import roots  # noqa: E402
import corpus_guard  # noqa: E402
import commit_hooks  # noqa: E402
import githooks_prepush  # noqa: E402

PID = "fixture-pub"
OP_ID = "fixture-operator"
POINTER = corpus_place.POINTER_PATH
OPER, WC = corpus_place.OPERATOR, corpus_place.WORKING_COPY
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


def git(cwd: str, *args: str) -> str:
    return subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, text=True, env=git_env(),
                          timeout=60).stdout


def commit(cwd: str, message: str = "c") -> None:
    git(cwd, "add", "-A")
    git(cwd, "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", message)


def refuses(fn) -> str | None:
    try:
        fn()
    except (commit_hooks.Refuse, githooks_prepush.Refused) as e:
        return str(e)
    return None


class In:
    def __init__(self, cwd: str):
        self.cwd = cwd

    def __enter__(self):
        self.saved = os.getcwd()
        os.chdir(self.cwd)

    def __exit__(self, *_):
        os.chdir(self.saved)


def registry(op: str, forms: dict[str, str]) -> None:
    write(roots.projects_registry(root=op), json.dumps({"projects": {
        pid: ({"memory": corpus_place.operator_value(pid)} if form == OPER else {}) for pid, form in forms.items()}}))


def main() -> int:
    slice_add = [("A", f"{POINTER}/role-a/solution/x.md")]
    print("the predicate")
    check("pointer_refuses: a slice under a tree holding the pointer, registry unread",
          bool(corpus_guard.refusals(slice_add, True, True, None, PID)))
    check("registry_refuses: a slice where the registry keeps the corpus in the operator, no pointer yet",
          bool(corpus_guard.refusals(slice_add, False, False, OPER, PID)))
    check("a slice in a default project is admitted (control)", not corpus_guard.refusals(slice_add, False, False, WC, PID))
    step_p = [("D", f"{POINTER}/role-a/solution/x.md"), ("A", POINTER)]
    check("step_p_admitted: the commit that deletes the corpus and adds the pointer",
          not corpus_guard.refusals(step_p, False, True, OPER, PID), corpus_guard.refusals(step_p, False, True, OPER, PID))
    removal = [("D", POINTER)]
    check("removal: refused with the registry unread", bool(corpus_guard.refusals(removal, True, False, None, PID)))
    check("removal: refused while the registry keeps the operator form", bool(corpus_guard.refusals(removal, True, False, OPER, PID)))
    check("removal: admitted when the registry returns the project to the default",
          not corpus_guard.refusals(removal, True, False, WC, PID))
    orphan = [("A", f"projects/{PID}/memory/role-a/INDEX.md")]
    check("operator_orphan: a corpus the new registry does not declare", bool(corpus_guard.refusals(orphan, False, False, None, OP_ID, {PID: WC})))
    check("…admitted where it declares the operator form", not corpus_guard.refusals(orphan, False, False, None, OP_ID, {PID: OPER}))
    check("…and not judged outside the operator repository", not corpus_guard.refusals(orphan, False, False, None, PID, None))

    saved = os.environ.get(roots.ENV_OPERATOR)
    with tempfile.TemporaryDirectory() as tmp:
        engine = os.path.join(tmp, "engine")
        op = roots.operator_beside(engine)
        os.makedirs(engine)
        registry(op, {PID: WC, OP_ID: WC})
        write(os.path.join(op, ".agent-fabric-project"), OP_ID)
        git(tmp, "init", "-q", op)
        commit(op)
        wc = os.path.join(tmp, "pub")
        git(tmp, "init", "-q", "-b", "main", wc)
        write(os.path.join(wc, ".agent-fabric-project"), PID)
        write(os.path.join(wc, POINTER, "role-a", "INDEX.md"), "# index\n")
        commit(wc, "the corpus in the tree")
        try:
            print("commit_hook_end_to_end")
            with In(wc):
                write(os.path.join(wc, POINTER, "role-a", "more.md"), "more\n")
                git(wc, "add", "-A")
                check("a default project's slice commits (control)", refuses(lambda: commit_hooks._check_corpus_location(engine)) is None)
                registry(op, {PID: OPER, OP_ID: WC})
                why = refuses(lambda: commit_hooks._check_corpus_location(engine))
                check("the registry beside the hooks in the operator form refuses it", bool(why) and "ADR-075" in why, why)
                git(wc, "reset", "-q")
                os.remove(os.path.join(wc, POINTER, "role-a", "more.md"))
                git(wc, "rm", "-q", "-r", POINTER)
                write(os.path.join(wc, POINTER), corpus_place.pointer_line(PID) + "\n")
                git(wc, "add", POINTER)
                check("the step-P commit is admitted", refuses(lambda: commit_hooks._check_corpus_location(engine)) is None,
                      refuses(lambda: commit_hooks._check_corpus_location(engine)))
                commit(wc, "the pointer")
                registry(op, {PID: WC, OP_ID: WC})
                os.remove(os.path.join(wc, POINTER))
                write(os.path.join(wc, POINTER, "role-a", "x.md"), "x\n")
                git(wc, "add", "-A")
                why = refuses(lambda: commit_hooks._check_corpus_location(engine))
                check("with the pointer at HEAD a slice is refused whatever the registry says", bool(why) and "pointer" in why, why)

            print("push_range")
            os.environ[roots.ENV_OPERATOR] = op
            git(wc, "reset", "-q", "--hard")
            registry(op, {PID: OPER, OP_ID: WC})
            base = git(wc, "rev-parse", "HEAD").strip()
            git(wc, "update-ref", "refs/remotes/origin/main", base)
            write(os.path.join(wc, "README"), "r\n")
            commit(wc, "harmless")
            git(wc, "rm", "-q", POINTER)
            write(os.path.join(wc, POINTER, "role-a", "x.md"), "x\n")
            commit(wc, "a slice behind the hook's back")
            write(os.path.join(wc, "README"), "r2\n")
            commit(wc, "harmless again")
            tip = git(wc, "rev-parse", "HEAD").strip()
            with In(wc):
                why = refuses(lambda: githooks_prepush._corpus_location([f"refs/heads/main {tip} refs/heads/main {base}"]))
            check("a commit inside the pushed range is judged, not only the tip", bool(why) and "ADR-075" in why, why)
            with In(wc):
                check("a push of what the remote has is not judged again (control)",
                      refuses(lambda: githooks_prepush._corpus_location([f"refs/heads/main {base} refs/heads/main {base}"])) is None)

            print("merge_own_change")
            registry(op, {PID: WC, OP_ID: WC})
            m = os.path.join(tmp, "merge")
            git(tmp, "init", "-q", "-b", "main", m)
            write(os.path.join(m, ".agent-fabric-project"), PID)
            write(os.path.join(m, POINTER, "role-a", "INDEX.md"), "# index\n")
            commit(m, "the corpus")
            git(m, "checkout", "-q", "-b", "side")
            write(os.path.join(m, "side.txt"), "s\n")
            commit(m, "side work")
            git(m, "checkout", "-q", "main")
            write(os.path.join(m, POINTER, "role-a", "drained.md"), "d\n")
            commit(m, "a drain before the move")
            git(m, "update-ref", "refs/remotes/origin/main", "main")
            registry(op, {PID: OPER, OP_ID: WC})
            git(m, "checkout", "-q", "side")
            git(m, "-c", "commit.gpgsign=false", "merge", "-q", "--no-commit", "--no-ff", "main")
            with In(m):
                why = refuses(lambda: commit_hooks._check_corpus_location(engine))
                check("a fold of main that brings a landed drain commit is admitted", why is None, why)
                write(os.path.join(m, POINTER, "role-a", "own.md"), "o\n")
                git(m, "add", "-A")
                why = refuses(lambda: commit_hooks._check_corpus_location(engine))
                check("…and a slice the merge adds of its own is refused", bool(why) and "own.md" in why, why)
            git(m, "reset", "-q", "--hard")
            old_side = git(m, "rev-parse", "HEAD").strip()
            git(m, "-c", "commit.gpgsign=false", "merge", "-q", "--no-ff", "-m", "fold main", "main")
            tip = git(m, "rev-parse", "HEAD").strip()
            with In(m):
                why = refuses(lambda: githooks_prepush._corpus_location([f"refs/heads/side {tip} refs/heads/side {old_side}"]))
            check("a pushed fold is judged by its own change, main's landed commits not again", why is None, why)

            print("pointer_removal_commit")
            def pointer_repo(name: str) -> str:
                r = os.path.join(tmp, name)
                git(tmp, "init", "-q", "-b", "main", r)
                write(os.path.join(r, ".agent-fabric-project"), PID)
                write(os.path.join(r, POINTER), corpus_place.pointer_line(PID) + "\n")
                commit(r, "the pointer")
                return r

            for label, forms in (("registry in the operator form", {PID: OPER, OP_ID: WC}),
                                 ("project absent from the registry", {OP_ID: WC})):
                registry(op, forms)
                r = pointer_repo("rm-" + str(len(label)))
                git(r, "rm", "-q", POINTER)
                with In(r):
                    why = refuses(lambda: commit_hooks._check_corpus_location(engine))
                check(f"removing the pointer with the {label} is refused, naming the pointer",
                      bool(why) and "removes the pointer" in why, why)
            registry(op, {PID: WC, OP_ID: WC})
            r = pointer_repo("rm-default")
            git(r, "rm", "-q", POINTER)
            with In(r):
                why = refuses(lambda: commit_hooks._check_corpus_location(engine))
            check("removing the pointer with the registry at the default is admitted (control)", why is None, why)

            print("pointer_removal_push")
            for form_name, forms, want in (("operator form", {PID: OPER, OP_ID: WC}, True),
                                           ("default", {PID: WC, OP_ID: WC}, False)):
                registry(op, forms)
                r = pointer_repo(f"push-rm-{form_name[:3]}")
                base = git(r, "rev-parse", "HEAD").strip()
                git(r, "rm", "-q", POINTER)
                commit(r, "the pointer removed")
                tip = git(r, "rev-parse", "HEAD").strip()
                with In(r):
                    why = refuses(lambda: githooks_prepush._corpus_location([f"refs/heads/main {tip} refs/heads/main {base}"]))
                check(f"a pushed removal of the pointer, registry at the {form_name}: " + ("refused" if want else "admitted (control)"),
                      (bool(why) and "removes the pointer" in why) if want else why is None, why)
            registry(op, {PID: WC, OP_ID: WC})
            r = pointer_repo("push-slice")
            base = git(r, "rev-parse", "HEAD").strip()
            os.remove(os.path.join(r, POINTER))  # the file and a directory cannot share the path
            write(os.path.join(r, POINTER, "role-a", "x.md"), "x\n")
            commit(r, "a slice on a parent holding the pointer")
            tip = git(r, "rev-parse", "HEAD").strip()
            with In(r):
                why = refuses(lambda: githooks_prepush._corpus_location([f"refs/heads/main {tip} refs/heads/main {base}"]))
            check("a pushed slice on a parent holding the pointer, registry at the default, is refused by the pointer",
                  bool(why) and "pointer to the operator's corpus" in why, why)

            print("operator_fence")
            engine_link = os.path.join(tmp, "engine")
            with In(op):
                registry(op, {PID: WC, OP_ID: WC})
                write(os.path.join(op, "projects", PID, "memory", "role-a", "INDEX.md"), "# index\n")
                git(op, "add", "-A")
                what, paths = commit_hooks.guarded_change(engine_link)
                check("in the operator repository projects/<id>/memory/ is guarded",
                      any(p.startswith(f"projects/{PID}/memory/") for p in paths), (what, paths))
                write(os.path.join(op, "projects", PID, "integration", "x.json"), "{}\n")
                git(op, "add", "-A")
                what, paths = commit_hooks.guarded_change(engine_link)
                check("…and the rest of projects/ is not (control)", not any("integration" in p for p in paths), paths)
                check("…its orphan corpus refused by the staged registry", bool(refuses(lambda: commit_hooks._check_corpus_location(engine))))
            drain = os.path.join(tmp, "drain-clone")
            git(tmp, "init", "-q", drain)
            write(os.path.join(drain, ".agent-fabric-project"), OP_ID)
            write(os.path.join(drain, "projects", PID, "memory", "role-a", "INDEX.md"), "# index\n")
            git(drain, "add", "-A")
            with In(drain):
                what, paths = commit_hooks.guarded_change(engine_link)
                check("a drain's own clone of the operator repository is fenced the same",
                      any(p.startswith(f"projects/{PID}/memory/") for p in paths), (what, paths))
        finally:
            if saved is None:
                os.environ.pop(roots.ENV_OPERATOR, None)
            else:
                os.environ[roots.ENV_OPERATOR] = saved
    print(f"test_githook_corpus_place: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
