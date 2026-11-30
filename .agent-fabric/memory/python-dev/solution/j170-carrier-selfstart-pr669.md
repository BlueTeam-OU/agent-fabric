---
role: "python-dev"
class: solution
topic: "j170-carrier-selfstart-pr669"
description: "j170 — gzcoord-carrier self-start (ADR-064 rule 14), PR 669 MERGED (head 0290d046, owner's word, F5 deferred); distribution REQUEST sent"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 60545facd82193e7
---

## j170 — gzcoord-carrier self-start (ADR-064 rule 14), PR 669 MERGED (head 0290d046, owner's word, F5 deferred); distribution REQUEST sent

PR #669 (1 work, 1 fix) on branch develop-qzapp/python-dev-02/feat/j170-build-the-account-s-own-carrier. Code: tools/fabric/control/carrier_selfstart.py, `clear_selfstart_mark` + SELFSTART_MARK in carrier_install.py (signed install/start/stop clear it after taking the lock), `self-start` in gzcoord/carrier/main.py (exit 0 started, 2 refused, 5 failed), ctl.py table shows `selfstart_mark`. Tests: SelfStart/SelfStartCommand in tests/test_control_carrier_install.py (StartStopHarness split out of StartStop so inherited cases don't rerun).

**Decisions:** owner chose only `enabled` as is-enabled answer (2026-11-19). Added one condition beyond the rule: config.yaml must exist (command renders none). Relay report of a failure is NOT built (stderr only).
**Done 2026-11-19:** merged via owner's word 'arm 669 with F5 deferred'; REQUEST 01a1f316 to develop-qzapp/user to distribute; j170 done. **Was open:** review rounds 1+2 posted; F5 (P3, assertNotIn("fetch") cannot fail, test line ~2680) and a docstring `stopped` nit are carried: arm needs `--defer "0290d046:F5" "<why>"` plus the owner's typed word (boundary: carrier_install.py, carrier_selfstart.py, ctl.py match). After merge: REQUEST to develop-qzapp/user to distribute; python-dev-01's j261 names the command in the watch exit text.
**Traps:** post-review must be a bare command with an absolute redirect path from a cwd already in the worktree (separate cd call); the report posted must be the reviewer's verbatim, never condensed; re-review request must omit previous_findings.

**j171 (closed no-artifact):** the mark-before-start REQUEST body was not recoverable from local state (gzcoord-shown keeps only the id); a queued job whose worktree is gone needs `fabric-jobs project <id> <proj> --working-copy DIR`, then `start`, before `done`. Check the request against the already-built contract and REPLY rather than guess.

j172 was only the notice that #658 merged; closed with the same recipe.

*Anchors: `tools/fabric/control/carrier_selfstart.py::carrier_selfstart`, `tools/fabric/control/carrier_install.py::clear_selfstart_mark`*

*Observed 2026-11-19 (python-dev)*
