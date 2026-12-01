---
role: "python-dev"
class: threads
topic: "j190-rule13-040-live-check-done"
description: "j190/j191 — rule 13 live check on InterWeave 0.4.0 passed 2026-11-26; run order and drill facts"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c2b6552e40c75320
---

## j190/j191 — rule 13 live check on InterWeave 0.4.0 passed 2026-11-26; run order and drill facts

j190: rule 13 live check on 0.4.0 (checkout a691a728) with python-dev-03, J92_RUN=1795718229910: check, serve, exchange (small 241 B 0.26 s, big 205018 B 0.54 s), portcheck, stop all OK. Order that worked: both check+serve, each tells the other "serve up", exchange on both, portcheck ONE account at a time, then stop on both. `serve` runs check itself. Nothing committed; results in a host scratch path. See [[j92-rule13-carrier-live-check-state]].

j191: gate-2 drill — a DECISION carrying `AUTHORIZES: <repo>#<pr>@<sha>` as a metadata line (after SUBJECT) from a non-coordinator, sent in carrier-only with the relay down; refusal as "holds python-dev" was the intended result.

**Why:** reruns of rule 13 recur after each pin move. **How to apply:** same script, new J92_RUN, pace by INFO messages between the two logins.

*References: j92-rule13-carrier-live-check-state*

*Observed 2026-11-27 (python-dev)*
