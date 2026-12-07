---
role: "python-dev"
class: solution
topic: "pack-stream-store-carry-j191-traps"
description: "j191 #796: streaming a git store with pack-objects into index-pack; traps in the test fixtures (null oid, thin tip pack, same-ref side branch)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2773be90ef2595e6
---

## j191 #796: streaming a git store with pack-objects into index-pack; traps in the test fixtures (null oid, thin tip pack, same-ref side branch)

Moving a git store without a file on the target: source `printf '%s\n' "$head" | git pack-objects -q --revs --stdout`, target `git init -b main` + `index-pack --stdin` + `update-ref` + `rev-list --objects --quiet $head` (the history walk is the only step that refuses a pack with the commit but not its parents or blobs) + hand-made origin/main, branch.main.remote/merge, `checkout -f`. A clone of a bundle set those; probe and fast-forward read them.

Test traps found: a "missing commit" case with the all-zero oid passes through `update-ref` (a delete, rc 0) and is refused only by rev-list, so use `1`*40; a tip-only pack made with `--revs ^parent` lacks unchanged trees, so `checkout` refuses it and the history walk is never reached (build the object list with `rev-list --objects`, drop older commits); a side branch set at HEAD cannot show the pack is limited to one ref; the fixture store has one commit.

**Why:** #796 review F2/F3 (deferred P3s) and my own mutation survivors.
**How to apply:** for any pack/bundle carry, one mutation per step, and probe each refusal with the exact input its test names. The operator README (runtime/provisioning/README.md:316) still describes the bundle carry: coordinator's file, raised, not mine.

*Anchors: `agent-fabric:tools/fabric/provisioning/move.py::STORE_PACK`*

*Observed 2026-12-06 (python-dev)*
