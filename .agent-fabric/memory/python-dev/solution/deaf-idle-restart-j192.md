---
role: "python-dev"
class: solution
topic: "deaf-idle-restart-j192"
description: "j192 #722 deaf_alarm restart: idle from the transcript, lock-file lint, fix-the-fix review loop, arm on a direct \"arm N\""
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4386dabde71b1e44
---

## j192 #722 deaf_alarm restart: idle from the transcript, lock-file lint, fix-the-fix review loop, arm on a direct "arm N"

#722 (merged 2026-11-28): deaf.py `idle` reads the binding session's transcript (~/.claude/projects/*/<id>.jsonl): real transcripts carry stop_reason end_turn/tool_use on assistant records; a pending tool_use is judged by ids, not by the last record. Read the session id through `opsutil.binding_session` (identity.read_binding): the pre-commit refuses `binding.json` named in a module, and identity exits (SystemExit) on a refused binding, so convert it to ValueError or it stops agentd. More than one `claude` of the login => idle unknown (restart stops all).
Pre-commit also refuses `open(x + ".lock")`: use `os.open(path, O_WRONLY|O_CREAT|O_CLOEXEC, 0o600)` + flock (ADR-003 rule 1). A lint finding in the commit also fails tests/run.sh (corpus lint), which looked like unrelated suite reds.
AGENT_FABRIC_STATE_DIR is the root; the state dir is `<root>/agents/<login>`: a test that reads the wrong dir passes vacuously, assert the positive control (the alarm ledger exists).
**Why:** each review round's fix introduced the next P3 (narrowing an except moved flock out of it). **How to apply:** after narrowing a try, list what is now outside it; keep a test per failure path. A direct "arm N" from the owner in the session is the owner's word: basis `the owner's word, given in this session on <date>: "arm N"; counts`.

*Anchors: `tools/fabric/control/deaf.py::idle_of`, `tools/fabric/control/deaf_alarm.py::Restarter`*

*Observed 2026-11-28 (python-dev)*
