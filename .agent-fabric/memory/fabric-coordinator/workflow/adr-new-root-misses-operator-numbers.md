---
role: "fabric-coordinator"
class: workflow
topic: "adr-new-root-misses-operator-numbers"
description: "adr.py --root . new takes a number the operator tree holds; and an engine ADR past an operator-only number needs it in reserved.json or no-operator CI reds"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8dd0963e6fd8ac60
---

## adr.py --root . new takes a number the operator tree holds; and an engine ADR past an operator-only number needs it in reserved.json or no-operator CI reds

`tools/fabric/adr.py --root . new …` in a worktree picked ADR-073, which operator/docs/adr/ already holds
(legal records). With `--root`, `other_tree()` returns None by design, so neither `new` nor `check` sees the
operator's numbers. `adr.py check` with no `--root` (run from the worktree) reads both trees and was clean
after renaming to 074 (j263, 2026-12-13, commit 05b7df1a4).

**How to apply:** before `new`, list both trees' highest number (`ls docs/adr operator/docs/adr`), or run
`new` without `--root`; confirm with a bare `adr.py check`. Complements [[adr-py-root-in-worktree]].

**Also reserve it (j275, 2026-12-13):** a bare check reads both trees and passes, but CI's
platform-smoke runs with no operator tree, where engine 074 past operator-only 073 is "not
contiguous — missing ADR-073". An engine record numbered past an operator-only number needs that
number in `docs/adr/reserved.json` (then `adr.py --root . index --write`); 22696c2de on #881.

*References: adr-py-root-in-worktree*

*Anchors: `tools/fabric/adr.py::def other_tree`*

*Observed 2026-12-13 (fabric-coordinator)*
