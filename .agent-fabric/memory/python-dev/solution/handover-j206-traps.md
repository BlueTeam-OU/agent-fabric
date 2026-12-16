---
role: "python-dev"
class: solution
topic: "handover-j206-traps"
description: "j206 #845 transactional handover — verdict word needs lstrip, unclear must not beat expiry, shell cwd decides the commit guard, state list readers"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fe6aa183e9cb0705
---

## j206 #845 transactional handover — verdict word needs lstrip, unclear must not beat expiry, shell cwd decides the commit guard, state list readers

j206 / #845 (merged 2026-12-09): `handing-over` state, `hand`/`accept`/`decline`, settling in `list` and `switch`.

- A new job state touches the work table (held to ADR-037 rule 14 row for row by tests/test_work_table.py: the coordinator supplies the rows; tell them the exact text first), `work_writes.STATES`, `control/sessions.py`, `plan.py`, `branches.py` WANTED_STATES, `watch.py`, `status.py`, tests/test_types.py and tests/test_jobs_parts.py ORDER. `runtime/claude-code/hooks/session-start.py` also lists states and is not python-dev's: observation to the coordinator.
- The REPLY section text starts after `REPLY:\n`: strip leading whitespace before matching the verdict word (first version never matched).
- An "unclear" answer must not return before the expiry is read, or the clock is switched off and no verb can move the job (review F1, P2).
- Acceptance reads only `sender_verified = 1` rows; fixtures write them through `episodic.inbound(conn, [{"content", "sender"}])`, not the `gzcoord-in` CLI, which drops `sender`. Give each row its own `ts`: the journal order within one second is random (uuid id).
- There is no EXPIRES header in GZCoord; I had promised one in the design reply and corrected it by message.
- The Bash guard reads the shell's own cwd: a `cd` inside the command does not move it; after a tool wrote the scratchpad cwd, a lone `cd <worktree>` call was needed before `git push`/commit.
- Under the arm minimum the owner's word is the user's message in the session ("arm 845 when green"), quoted in `--basis` with "owner's word"; open P3s need `--defer "<raising head8>:F<n>" "<why>"`.

*Anchors: `tools/fabric/jobsparts/handover.py::VERDICT`, `tools/fabric/work/table.py::handing-over`*

*Observed 2026-12-09 (python-dev)*
