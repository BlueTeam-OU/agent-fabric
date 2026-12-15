---
role: "fabric-coordinator"
class: solution
topic: "stripped-run-lacks-run-environment-pins"
description: "Why a committed runtime default can turn stripped-nightly red while main CI stays green"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b69e8b158e4fc354
---

## Why a committed runtime default can turn stripped-nightly red while main CI stays green

tests/stripped_run.py built each file's environment from ci_env() only, never tests/run.py run_environment, so it
lacked every suite pin (FABRIC_CONTROL_CARRIER=relay, AGENT_FABRIC_SUITE_RUN, AGENT_FABRIC_MANAGED_ETC,
GZCOORD_DEFAULT_LOCALE_ONLY, git signing/gc). When f78faa432 (2026-12-02) committed control_carrier "interweave",
stripped-nightly went red in test_session_start.py test_hook_says_the_job_list (relay positive control), while ci.yml
stayed green under run.py. Contracted to python-dev-01, REQUEST 01a23d8e-c9fc-72b0-ba44-40ce56089d22 (job j3, 2026-12-04).
Before committing a runtime default that the suite pins (runtime/control/config.json and similar), run the affected
files through tests/stripped_run.py as well as tests/run.sh.

*Anchors: `tests/stripped_run.py::def ci_env`, `tests/run.py::def run_environment`*

*Observed 2026-12-03 (fabric-coordinator)*
