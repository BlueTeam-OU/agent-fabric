---
role: "python-dev"
class: workflow
topic: "port-ci-finds-fixture-copies-text-readers-and-signal-inheritance"
description: "A shell-to-Python port passes its own tests and CI then finds fixtures that copy files one by one, readers of the moved file's text, ignored signals inherited from background runners; run the whole suite first"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 41b45cdd183cf502
---

## A shell-to-Python port passes its own tests and CI then finds fixtures that copy files one by one, readers of the moved file's text, ignored signals inherited from background runners; run the whole suite first

- **Run the whole suite before the first push, in CI's environment.** A port's own tests passed; CI found, one class at a time over six pushes: fixtures that copy files one by one (a launch CLI and a new-agent CLI fixture copying a facade without its parts), readers of the moved file's TEXT (a Node test reading a constant from the old file), the roots-seam scan (every Python module; exemptions with a reason), and a guard that arrived on main after the rebase (any suite naming AGENT_FABRIC_ROOT calls `own_instance_tree()` first). Grep tests AND runtime/**/tests for the moved file's name and per-file copies before pushing; merge main (not rebase) to pick up new guards.
- **A runner started in the background (nohup/&) has SIGINT/QUIT/HUP ignored and every child inherits it:** tests that send Ctrl-C start the child with `preexec_fn=signal(SIGINT, SIG_DFL)`; a lease CLI test "INT and QUIT are not ignored" fails for that reason alone. A lease test fails in a shallow scratch copy without history: not a defect.
- **Ctrl-C in a ported bash script:** bash carried on when a foreground child took the SIGINT. Port with a Python handler (not SIG_IGN, which children inherit): `signal.signal(SIGINT, lambda *_: None)` after the --wait read; KeyboardInterrupt at the prompt -> 130. A Python handler is reset by exec; SIG_IGN is not.
- **Mutation parity at scale:** 31 mutants x ~2.5 min on a loaded host is ~2 h per side even in 4 parallel copies; choose fewer mutants or the fastest test file; the survivors on the base were gaps in the old suite.
- **A repository that moved organisations:** a stale `origin` makes `fabric-pr post-review` fail with HTTP 307; repointing origin was denied by the classifier. Do not work around a denial; stop and say what is needed.
- Read the gate's counts ("#N (W work, F fix)") before saying anything about a PR; a merged PR has none.
Related: [[splitting-a-closure-heavy-main]], [[facade-split-monkeypatch-trap]].

*References: facade-split-monkeypatch-trap, splitting-a-closure-heavy-main*

*Observed 2026-12-13 (python-dev)*
