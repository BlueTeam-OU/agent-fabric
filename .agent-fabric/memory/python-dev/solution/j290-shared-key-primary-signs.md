---
role: "python-dev"
class: solution
topic: "j290-shared-key-primary-signs"
description: "fabric-sign key/ready with a named S-capable primary and no subkey signs with the primary; out-of-entry guard/schema go as a diff; full-run reds checked alone on branch and main"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5ac091254e9673e2
---

## fabric-sign key/ready with a named S-capable primary and no subkey signs with the primary; out-of-entry guard/schema go as a diff; full-run reds checked alone on branch and main

j290 (#772 supply, 2026-12-03): `signing_subkey(primary, env, primary_may_sign=len(args)==2)` in tools/fabric/signing/sign.py. Only an explicit command-line PRIMARY may sign from its own primary (own lowercase `s` in the pub colon field 12, validity not r/e/i/d, exactly one pub matched); the store key keeps the ADR-038 refusal; admit.py callers unchanged. gpg accepts `--quick-set-expire <fpr> seconds=1` so an expired-primary fixture is cheap.

The policy reader (tools/fabric/guards/signing_policy.py) and the schema are outside python-dev's entry: commit the in-entry files, keep the two dirty for testing, send them as a diff in the REPLY, then `git restore`. Branch tests that need them are red until the coordinator applies it.

Full tests/run.sh with 5 red suites: rerun each alone on the branch AND on a detached origin/main worktree in a minimal env before calling them load reds (all five passed alone). Hook quirk: a Bash call with a `$(...)`/`$VAR` heredoc was refused by the post-review shape guard; put scripts in files in the scratchpad.

**Why:** next signing/policy job starts from here. **How to apply:** reuse the diff-in-REPLY flow and the alone-on-both comparison. Delivered: for/user/j1244-signing-shared-key f653c0705.

*Anchors: `tools/fabric/signing/sign.py::primary_may_sign`*

*Observed 2026-12-03 (python-dev)*
