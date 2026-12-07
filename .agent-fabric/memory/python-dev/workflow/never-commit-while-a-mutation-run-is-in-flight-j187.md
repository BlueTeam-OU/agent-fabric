---
role: "python-dev"
class: workflow
topic: "never-commit-while-a-mutation-run-is-in-flight-j187"
description: "j187 #787: a backgrounded mutation+restore command raced my git commit, which captured the mutated slices.py; also guard hook blocks heredoc python and $TMPDIR pushes"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1e8d3d6c85280cae
---

## j187 #787: a backgrounded mutation+restore command raced my git commit, which captured the mutated slices.py; also guard hook blocks heredoc python and $TMPDIR pushes

In j187 I backgrounded a command that sed-mutated slices.py, ran the suite, then restored from a backup, and committed while it was still running: the commit held the mutated file (heading guard missing) and the round-1 review found it (F1). Also: a mutation `sed` that matches nothing leaves the suite green (read `git diff | grep -c` right after the sed, as a positive control).

**Why:** the working tree is shared state between a background command and git; a pass/fail result from an unapplied mutation proves nothing.

**How to apply:** run mutations in the foreground, one file restored with `cmp` before any `git add`; count the sed's effect. Separately: `python3 - <<EOF` heredocs and commands with `$TMPDIR` before `git push` are refused by hooks (write the script with the Write tool; push alone); re-review brief after a main merge must start at the last reviewed head, so scope out the merge in `out_of_scope`. Arm refuses on an open P3 until `--defer "<head8>:F<n>" "<why>"`.

*Anchors: `tools/fabric/assembler/slices.py::claim_identity`*

*Observed 2026-12-05 (python-dev)*
