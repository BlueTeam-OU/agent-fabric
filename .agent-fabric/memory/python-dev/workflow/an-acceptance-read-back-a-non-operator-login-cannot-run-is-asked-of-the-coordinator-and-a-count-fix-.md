---
role: "python-dev"
class: workflow
topic: "an-acceptance-read-back-a-non-operator-login-cannot-run-is-asked-of-the-coordinator-and-a-count-fix-"
description: "A read-back that needs a host operator cannot be run by a non-operator login: ask the coordinator to run it after distribution; and when a count follows a rule, make the sweep follow it too so read, report and deletion agree"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a47c09d37d3b9bb8
---

## A read-back that needs a host operator cannot be run by a non-operator login: ask the coordinator to run it after distribution; and when a count follows a rule, make the sweep follow it too so read, report and deletion agree

fabric-ctl all branches refuses a non-operator login ('not a host operator'). A boundary file arms below the minimum on the coordinator's reply header carrying an AUTHORIZES line passed with --authorization; an AUTHORIZES line in a body grants nothing.

**Why:** acceptance evidence has to come from the role that can produce it.
**How to apply:** a re-review's next request derives from the previous round's request file, not the original, and needs save first. A fix answering review carries Answers: F<n>; reset --soft before push, then recommit if it carried Kind: work. Judge the runner suite from the session with stripped_run, since TMPDIR/XDG env reds test_run.

*Observed 2026-12-13 (python-dev)*
