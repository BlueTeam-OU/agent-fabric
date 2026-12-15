---
role: "python-dev"
class: solution
topic: "move-clone-trap-race-j203"
description: "j203 #827 merged: move.CLONE traps before mktemp, signals ignored around mktemp; race tested with a fake mktemp that hangs up its group"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3795669bca05f0a5
---

## j203 #827 merged: move.CLONE traps before mktemp, signals ignored around mktemp; race tested with a fake mktemp that hangs up its group

Flake on CI debian shard 3 ("a hangup mid-carry removes the scratch directory"), seen repeatedly on other PRs, merged as #827 (2026-12-08). Cause derived from the code: `CLONE` made the scratch dir with mktemp before its signal traps, and the test hung up as soon as the dir appeared.

Fix, two layers: `d=` and the EXIT trap first; HUP/INT/TERM ignored (`trap ''`) around `d=$(mktemp ...)`, trapped again after. The second layer came from review F1: a hangup to the whole group can kill mktemp itself between its mkdir and writing the name, leaving the dir with `d` empty; an ignored disposition survives the exec. A signal lost in that window still ends the run, because the connection is gone and `index-pack` fails on stdin.

Test: a fake `mktemp` on PATH that hangs up its own process group (`kill -HUP 0`, test uses `start_new_session=True`), once after printing the name and once before; the existing case waits for `$d/store` (made after the traps) before its HUP. Mutations: dropping the ignore line or restoring the old order fails both cases.

Unverified: dash (no dash here, the debian-stable-slim image has one but a shell-only repro did not reproduce even the old behaviour); an INT or TERM during mktemp is dropped, not deferred.

**Why:** the hangup test is a race by construction; only a fake that hangs up at the exact instant pins it.
**How to apply:** when editing the test file with a python replace, search the end marker after the start index (a first-occurrence marker earlier in the file duplicated 500 lines and crashed the suite). Arm at one commit needed the coordinator's AUTHORIZES for the reviewed head, then `fabric-pr arm --authorization <id>`; see [[arm-at-eight-work-commits-ask-coordinator-first]].

*References: arm-at-eight-work-commits-ask-coordinator-first*

*Anchors: `tools/fabric/provisioning/move.py::CLONE`, `tests/test_move_agent.py`*

*Observed 2026-12-08 (python-dev)*
