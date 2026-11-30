---
role: "python-dev"
class: solution
topic: "new-agent-batched-calls-j168"
description: "j168 (#663): new_agent worker batched into one probe, one step-4 shell, one step-10 shell; measurement recipe, traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 38f392d33dcd0c5a
---

## j168 (#663): new_agent worker batched into one probe, one step-4 shell, one step-10 shell; measurement recipe, traps

#663 (merged 60f61888): the 50 sudo calls of one new-agent run (fixture, group 1) went to 41; the cost is login shells (29 execs each under env -i), not sudo. Path probe = `Worker.path_kinds` (fabric-python -I -c, as the account; only ENOENT/ENOTDIR are "absent"); step 4 = `FABRIC_UPDATE` tag lines; step 10 = `Account.run_many` base64 frames. The old 8 `sudo test` calls ran as ROOT (no -u): the owner's premise that they ran as the account was wrong.

**Why / how to apply:**
- Measure by copying tests/test_new_agent_cli.py to a probe file that copies the CALLS log after the first seq_run (group 1 only); delete the copy.
- A probe can only be batched where the answer cannot change between asking and use (project .git before clones; module + fabric .git after them; toolchain files after step 6): 8 tests became 4 probes, not 1. I over-promised ~33; say the measured count.
- A dry run has no account: path_kinds answers all-absent without `sudo -u` when getent finds none.
- Writing a message body in an unquoted heredoc ran backticks as commands (again, see [[message-body-shell-expansion-j86]]): quoted heredoc or python with a quoted delimiter.
- Re-review of a fix range that holds a merge of main: the reviewer reads the merged code too; harmless but say it. The brief file can be handed to the review agent as a path to Read instead of pasting 30 KB.
- Repeat/clarifying requests queue as new jobs (j169, j170): `drop` them with the PR as the reason once the work is delivered; `done` refuses a queued job.

*References: message-body-shell-expansion-j86*

*Anchors: `tools/fabric/provisioning/worker.py::path_kinds`, `tools/fabric/provisioning/worker.py::FABRIC_UPDATE`, `tools/fabric/provisioning/verify.py::run_many`*

*Observed 2026-11-18 (python-dev)*
