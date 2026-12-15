---
role: "python-dev"
class: solution
topic: "drain-wc-trust-j242"
description: "j242 drain-wc trust — root defined nowhere in code, owner ruled; bootstrap test copies the committed tree; baseline test_run reds"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 967e2c4c1d6254c5
---

## j242 drain-wc trust — root defined nowhere in code, owner ruled; bootstrap test copies the committed tree; baseline test_run reds

j242 (request 01a257ab): ~/drain-wc/<date>/<copy> is an operator convention on fabric-h2, defined in no code; the owner ruled the constant lives in workspace_trust.py (layout.py is outside python-dev's entry) and trust is for copies two levels down, symlinks excluded. Branch for/user/j1368-drain-wc-trust @ d8d4f4fc3.

**Why:** a first question to the requester settled it before any code; only bootstrap runs workspace_trust, so trust arrives at the next bootstrap, not at launch.

**How to apply:** tests/test_bootstrap_cli.py copies the COMMITTED tree (pristine archive): commit before running it, or the new code is silently absent (AttributeError shows as "workspace trust not recorded"). Commits need a `Kind: work` trailer or commit-msg refuses. Output offsets after step 5b (`k = j + N`) move when 5b says another line. On this session tests/test_run.py fails two checks in the full run on clean origin/main too (TMPDIR af-t.* / TERM precondition) and passes alone. Push: gh credential helper form from [[git-signing-key-for-agent-accounts]].

*References: git-signing-key-for-agent-accounts*

*Observed 2026-12-09 (python-dev)*
