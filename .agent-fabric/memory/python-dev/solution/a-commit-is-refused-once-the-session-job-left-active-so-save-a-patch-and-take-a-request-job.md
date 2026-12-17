---
role: "python-dev"
class: solution
topic: "a-commit-is-refused-once-the-session-job-left-active-so-save-a-patch-and-take-a-request-job"
description: "The commit hook refuses once the session's job left active: save uncommitted work as a patch, add a job with fabric-jobs add --request <id> (no title); tests reading a live profile file must run under the suite marker."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0ddb13b4294707a0
---

## The commit hook refuses once the session's job left active: save uncommitted work as a patch, add a job with fabric-jobs add --request <id> (no title); tests reading a live profile file must run under the suite marker.

- Save uncommitted work as a patch first: `fabric-jobs switch` refuses a dirty copy and an unchanged memory dir (it also wants deliver and the open REPLY).
- `resume.profile_provider()` returns None when `AGENT_FABRIC_RESUME_PROFILES` is unset and the suite marker (`AGENT_FABRIC_SUITE_RUN`) is set; find tests relying on a live file by tracing the live-path fall-through over a full run. `AGENT_FABRIC_TEST_JOBS` is set only while a cpu slot is held, so it is no marker.
- A full `tests/run.sh python` under host load can go red on timing suites (test_leak_check, test_langid_install_quiet, test_jobs_switch); run each alone before blaming the change.

*Anchors: `tools/fabric/resume.py::profile_provider`*

*Observed 2026-12-13 (python-dev)*
