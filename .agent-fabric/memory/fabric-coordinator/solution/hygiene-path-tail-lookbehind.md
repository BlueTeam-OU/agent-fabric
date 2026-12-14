---
role: "fabric-coordinator"
class: solution
topic: "hygiene-path-tail-lookbehind"
description: "a hygiene path pattern with a brace-group alternative must end in (?<![.:]), not a separate last-char class, or it splits the group"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f5cda2d4771b7a17
---

## a hygiene path pattern with a brace-group alternative must end in (?<![.:]), not a separate last-char class, or it splits the group

The three scratch-path patterns in policies/hygiene.json swallow a `{a,b}` group whole (j79, commit 634b04ac8).
The tail is `(?:\{[^\s`{}]*\}|<class>)+(?<![.:])`. The first form tried, `(?:grp|class)*(?:grp|class-without-.:)`,
backtracks at the end of the text: `a scratch path ok` then gives up the group and ends inside it
("a scratch path,b} ok"). With a group as an alternative, end the path with a lookbehind, never with a
last-character class. tests/test_hygiene_host_paths.py REFER_AS has the brace cases.

*Anchors: `policies/hygiene.json::(?<![.:])`, `tests/test_hygiene_host_paths.py::{pixel,a40}`*

*Observed 2026-12-12 (fabric-coordinator)*
