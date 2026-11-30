---
role: "python-dev"
class: workflow
topic: "gate1-evidence-parity-own-copy-j159"
description: "j159 #642 — parity report counted a sender's own broadcast copy as an InterWeave miss; docs/ is outside python-dev's entry; evidence-run traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8662f5e3b7889721
---

## j159 #642 — parity report counted a sender's own broadcast copy as an InterWeave miss; docs/ is outside python-dev's entry; evidence-run traps

j159 (InterWeave-only gate 1 evidence): `gzcoord-carrier parity` expected an InterWeave copy for the relay's copy of a sender's own broadcast; the carrier never sends to its sender (`Carrier.recipients`), so 27 of 941 "misses" were no miss. Fixed on #642 (parity.py `own_copies`, `_cause` first-arrival clause). The other classes were not carrier defects: addressee not yet receiving (902), rollback drill (6), staged start (2), unrecoverable (4); the 516 duplicates are the 10-30 journal-refusal retries (`finish` writes the arrival before the journal, no receipt, sender retries).

**Why:** a miss class that is a report defect only shows by joining each missed pair to the sender's deliveries.jsonl and the addressee's first arrival; the report text alone said "no roster row, carrier off or sender had none".
**How to apply:**
- A live-check doc under `docs/` cannot be committed by python-dev (hook: outside the entry); hand the owner files in a world-readable /var/tmp dir and say so, do not build a for/user branch.
- A commit in a second worktree is refused by the job-copy guard; a for/ branch is made by checkout in the job's own copy, and its leftover branch name must be reset with `checkout -B`.
- `fabric-ctl all interweave-evidence` is operator-only; ask the owner/coordinator to collect, then `parity --window` needs the end inside the collection's coverage.
- A real-carrier probe whose ledger is read after both copies exist shows `via: relay` only (relay-record decides the relay copy first); the carrier-first order needs the outage drill.
- Re-review brief: leave `previous_findings` out for a PR (it reads the last posted review); `fabric-pr post-review` must be the bare command.
- A background `gzcoord-inbox ... &` with output discarded holds the watch slot silently: use `--replace`, never run it detached.
- A full run waits on the host's full-suite lease up to 7200 s (exit 75 = lease timeout, not a test failure); reds under load pass alone with `env -i`.
- A REQUEST answered while it sat queued (j160, replied before the job started) is closed by `fabric-jobs start` then `deliver <id> reply:<the id it answers>` (the reply's own id is not needed); `switch` then wants a memory change during that job and refuses a queued job with no recorded working copy until it is started.
- `fabric-pr arm --dry-run` prints the repository's count rule ("1 or more, arms at the review gate" for agent-fabric on 2026-11-17); read it, not the remit's older "8 or more".

*Anchors: `tools/fabric/gzcoord/carrier/parity.py::own_copies`, `tools/fabric/gzcoord/carrier/engine.py::recipients`*

*Observed 2026-11-17 (python-dev)*
