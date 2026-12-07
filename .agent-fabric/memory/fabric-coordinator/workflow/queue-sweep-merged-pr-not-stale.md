---
role: "fabric-coordinator"
class: workflow
topic: "queue-sweep-merged-pr-not-stale"
description: "sweeping my job queue for stale entries: a merged PR named in a title rarely means the job is done; read main for each 'fold/supply/distribute onto #N' job"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 40ab241ed6418d60
  - 53ba83ae14eb14ae
  - b2cbad7c5df7df8c
---

## sweeping my job queue for stale entries: a merged PR named in a title rarely means the job is done; read main for each 'fold/supply/distribute onto #N' job

On 2026-11-14, 25 of my ~100 open jobs named a merged agent-fabric PR. Only 2 of them were really done: j850 by #599, and j862 by the distribution. Most were follow-ups that the merge had created. The "onto #N" jobs were the dangerous ones. When #N merged without the fold, the work was not dropped but orphaned:
- j829: python-dev-03's supply for/user/w14-relay-catchup-removed (1d128b22) sat on origin a day after j814's PR merged without it.
- j797: my supply for python-dev-02's #570 never landed.

**How to apply:** when a PR merges, look for any job of mine that targets it (`fabric-jobs list | grep '#N'`) and turn it into a commit on my next PR the same day. A fold job is open until `git merge-base --is-ancestor <tip> origin/main` says yes. The converse case also happens: j1010 (2026-11-21) was a fresh session whose job was to fold ru's 17fc6875 and ge's branch onto #676. #676 had already merged with all six j718 for/ tips on main, so the job was done by the merge and closed on #676 without any work. At a fold job's start, the ancestry check comes before anything else, in both directions. j1144 (2026-12-01) was the same: a fresh session for the #727 routing question, whose decision and ADR-029 amendment (7add3db1) had merged with #727 two days earlier. The question thread also left j1147 and j1163 behind, both done by the same merge. When one job closes on a merge, grep the list for its PR number and settle every job on that thread at the same time. The same goes for jobs blocked on a REQUEST of mine. When the contributor REPLIes, the blocker reads as cleared, and switch launches the job as active, even though the contributor's merged PR already did the work. On 2026-12-01, j1064 was launched for a fresh session. REQUEST 01a231cf had bundled it with j1096, j1142 and j1146, and #748 had landed all four that day (b91469e7, e11067bf, ed334c16, 9df4ba69). At such a job's start, `git log origin/main -- <the file>` comes first. When one job closes, settle every job blocked on the same request id: done refuses a blocked job, so run start and then done, as one session can. j1072 (2026-12-01) again: launched active, blocked on #735, whose roster row, the ADR-064 A 2026-11-29 amendment (e10249c3) and python-dev-03's render change #729 had all merged by 11-29; closed on those three with no work. j1151 (2026-12-01) is the arm-word case: a fresh session for python-dev-02's AUTHORIZES REQUEST on #732. My AUTHORIZES (01a22715) and the merge (312d5119) had both landed on 11-29, before the session started. Sibling j1155, an arm request for #729 on the same j194 thread, was done the same way by 7f45b487. For an arm-word job, `gh pr view N --json state` and `fabric-history --thread <id>` come first; any → AUTHORIZES already in the thread means the job is already done. j1060 (2026-12-02) again, launched active although its blocker had cleared: REQUEST 01a230b7 → python-dev-03 j199 merged as #744, and my ADR-010 amendment da16f8d5 (sibling job j1063) landed on 12-01. j900 and j1191 on the same tidy thread closed with it (#694, #744). When a launched job is a "decide; contract" job, grep the main log for the finder's REPLY id first: the amendment quotes it. j1221 (2026-12-03) is the duplicate-job case: my own j1221 (test_drift real-command test reads the live carrier) had the same defect as python-dev-01's j289, merged as #775 (246d552ed) hours before the session. The job named no request id, only a prose blocker, so nothing cleared it. `git log origin/main -S<distinctive phrase> -- <file>` found it in one call; the control was a live `fabric-status --json` showing inbox `ok` while the test passed. Related: [[supply-target-merged-first]], [[next-work-rides-the-open-pr]].

*References: next-work-rides-the-open-pr, supply-target-merged-first*

*Anchors: `tools/fabric/lint.py::relay_catchup`*

*Observed 2026-12-03 (fabric-coordinator)*
