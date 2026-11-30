---
role: "fabric-coordinator"
class: workflow
topic: "drain-answers-with-hold-not-hand-edits"
description: "Answering a drain review — never hand-rewrite a slice or re-key last-drain-report.json; re-assemble from base with --hold and send the author a REQUEST; --hold fails a run whose bundle lacks the slice; a scratch fabric worktree outside…"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: gzapp.decks
    working_copy: gzapp.decks
derived_from:
  - 430a806aafe7338b
---

## Answering a drain review — never hand-rewrite a slice or re-key last-drain-report.json; re-assemble from base with --hold and send the author a REQUEST; --hold fails a run whose bundle lacks the slice; a scratch fabric worktree outside ~/projects loses sibling hygiene lists

Answering the review of a project drain half (gzapp.decks#42, 2026-11-19):

- A slice whose correction sits beside the stale text is the author's to fix. If the drain rewrites the heading and body and re-keys `last-drain-report.json` by hand, the review class finds three problems (round 2, F5):
  - the text matches no harvested claim key;
  - `replaced_sections` names a heading that never existed;
  - the `shapes.py` replay guard no longer drops the old text, so a re-harvest brings the old heading back.
- Removing a slice by hand leaves `files_written` stale and the memory unrecorded (F6).

**Why:** the drain curates and never authors claims. The report is the assembler's record, and a hand edit falsifies it.

**How to apply:**
- Reset `.agent-fabric/memory` to the base and re-run the half.
- Pass `--hold <json list of "role/class:topic">` only on the bundle run that contains the slice. The tool records `held_back`, recomputes `files_written` and sets back the author's watermark. A run whose bundle lacks the slice refuses: "--hold names no slice of this drain", rc 1.
- Send the author a REQUEST to correct the memory itself. Defer the open finding at arm, citing the request.
- Run the scratch fabric worktree under `~/projects`, beside the other checkouts. In the scratchpad, the assembler did not find gzapp's `hygiene.json`, `--allow-missing-hygiene` let it pass, and the city-name redaction silently vanished.

Related: [[reharvest-brings-memories-written-since]], [[unposted-review-round-resets-range]].

*References: reharvest-brings-memories-written-since, unposted-review-round-resets-range*

*Anchors: `agent-fabric:tools/fabric/assembler/intake.py::--hold names no slice of this drain`*

*Observed 2026-11-19 (fabric-coordinator)*
