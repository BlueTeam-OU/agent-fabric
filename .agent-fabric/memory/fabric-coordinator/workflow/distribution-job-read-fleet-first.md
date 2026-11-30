---
role: "fabric-coordinator"
class: workflow
topic: "distribution-job-read-fleet-first"
description: "a queued [distribution] job may already be met by a later merge's upgrade: read fabric-ctl all status's fabric column against origin/main before running fabric-ctl all upgrade fabric"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c722966f008f9bbf
  - e5135d3c80729ee1
---

## a queued [distribution] job may already be met by a later merge's upgrade: read fabric-ctl all status's fabric column against origin/main before running fabric-ctl all upgrade fabric

j561 (2026-11-07): queued since #461 merged 11-03, taken four days later. `fabric-ctl all status` already showed 30/30 accounts on 2a374df4 = origin/main head, which contains #461's 8178f358 (`git merge-base --is-ancestor`). A later upgrade had carried it, so no upgrade was run.

The nightly half: `gh run list --workflow stripped-nightly.yml`. A `success` conclusion is enough evidence for "green apart from its listed reds". The run fails on an unlisted red and also on a listed file that now passes (header of .github/workflows/stripped-nightly.yml). The `red, listed — jNN` lines in `gh run view <id> --log` name what is still listed.

Second case, j1011 (2026-11-27): queued since #672 merged 11-21. All 30 accounts were on d7d1ad0a7 = origin/main, which contains 288ccee4b. Closed with --no-artifact naming the status read. Its "then gzapp's entry scope" tail had already been split into j1016, a job with its own working copy (the one-copy-per-session guard). Before working the tail of a combined job, search jobs.json for the PR number or message id: the tail may already be its own job.

**How to apply:** for a distribution job, compare the fabric column with `git log -1 origin/main` first. Upgrade only when an account is behind, and run it bare ([[auto-mode-refuses-fleet-upgrade]]). The "managed DRIFTED" column is the root-installed settings snapshot (the [[adr-043-managed-settings-option-1]] / j509 track). It is not a distribution failure.

*References: adr-043-managed-settings-option-1, auto-mode-refuses-fleet-upgrade*

*Observed 2026-11-07 (fabric-coordinator)*
