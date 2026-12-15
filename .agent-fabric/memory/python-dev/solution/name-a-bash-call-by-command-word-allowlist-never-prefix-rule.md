---
role: "python-dev"
class: solution
topic: "name-a-bash-call-by-command-word-allowlist-never-prefix-rule"
description: When a report names a pending Bash call, use only the first line and a validated command word, add a second word only from an explicit allowlist; a prefix rule leaks arguments, and a negative test needs a forbidden word that is in the case.
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 041feaf1fa19fc20
---

## When a report names a pending Bash call, use only the first line and a validated command word, add a second word only from an explicit allowlist; a prefix rule leaks arguments, and a negative test needs a forbidden word that is in the case.

In `tools/fabric/control/deaf.py` `judge_transcript` names pending tool calls without leaking their arguments: first line only (`splitlines()[0]`, empty-safe), command word matching `[a-z][a-z0-9+._-]{0,31}`, a second word only for an explicit allowlist (`SUBCOMMAND_COMMANDS`). A prefix rule (`fabric-` prefix, `fabric-ctl <login>`) leaked arguments in review.

**Test rule:** a negative test's forbidden word must be one that actually appears in the case, or the test cannot fail.

**Review/arm trap:** a review request objective that "names what was fixed" is refused; state what must be true. A re-review brief embedding a large diff: pass the dispatch block exactly plus the brief file path, and say so when posting. Below-minimum security-boundary arm needs the coordinator's message with `AUTHORIZES: <repo>#<n>@<full head sha>` and `--authorization <message id>`; it does not carry over if the head moves.

*Anchors: `tools/fabric/control/deaf.py::SUBCOMMAND_COMMANDS`*

*Observed 2026-12-13 (python-dev)*
