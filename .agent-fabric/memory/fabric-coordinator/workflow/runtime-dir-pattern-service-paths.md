---
role: "fabric-coordinator"
class: workflow
topic: "runtime-dir-pattern-service-paths"
description: "a hygiene pattern for /run/user/<uid>/ or $XDG_RUNTIME_DIR paths must exempt observed service sockets (keyring/.ssh vs keyring/ssh is a slice's whole point); measure every corpus via ~/drain-wc clones"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8e9a165485ddee6d
---

## a hygiene pattern for /run/user/<uid>/ or $XDG_RUNTIME_DIR paths must exempt observed service sockets (keyring/.ssh vs keyring/ssh is a slice's whole point); measure every corpus via ~/drain-wc clones

j111 (2026-12-13, commit a5c753694 on #881, reordered from 9aa49b4fa 12-13 so j143 could push): the runtime-dir pattern as the job first
stated it (exempt root and placeholders only) would have redacted
`/run/user/1000/keyring/.ssh` vs `keyring/ssh` in fleet-boot-agent-link and the FleetDeck
slice, where which socket it is IS the lesson. The pattern exempts only services observed in a
slice or doc (keyring, gcr, interweave, agent-fabric, fabric-deck, fabric-fleet), following the
/home/runner precedent (ADR-050 A 2026-12-12: no guessed lists). A `/.../` elision is exempt too.

Measuring: compare old vs new engine patterns over each corpus's origin/main via a script.
Sparse https clones fail on fabric-h2 (no credential helper for plain git). The
~/drain-wc/2026-12-07/<project> clones hold every corpus but blueteam.legal: fetch them, then read
origin/main. Result: 8 slices hit (6 fabric-coordinator from develop-qzapp/user, 2 InterWeave).
Source rewrites were requested (REQUESTs 01a26ded-6e02, -6ec8, -6fce); the pattern stays unpushed
until a drain takes them in. Related: [[hygiene-widening-needs-source-rewrite]],
[[lint-baseline-needs-same-projects]].

*References: hygiene-widening-needs-source-rewrite, lint-baseline-needs-same-projects*

*Anchors: `tools/fabric/hygiene-generic.json::a runtime-dir path`, `tests/test_hygiene_host_paths.py::keyring/.ssh`*

*Observed 2026-12-13 (fabric-coordinator)*
