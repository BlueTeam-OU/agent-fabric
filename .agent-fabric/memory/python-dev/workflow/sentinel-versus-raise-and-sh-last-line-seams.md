---
role: "python-dev"
class: workflow
topic: "sentinel-versus-raise-and-sh-last-line-seams"
description: "Seams a blind review found in an sh boot script and a ledger floor: a sentinel reads as 'a replay', `while read` skips an unterminated last line, a symlink test needs an identical copy"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2bd91a3e43aca130
---

## Seams a blind review found in an sh boot script and a ledger floor: a sentinel reads as 'a replay', `while read` skips an unterminated last line, a symlink test needs an identical copy

- A sentinel (`floor()` returning inf) makes the caller say "a replay"; raise instead and let the caller turn the OSError into a refusal naming the file. Check which message the *caller* shows, not the one the helper builds.
- `while read ... done < file` in sh skips an unterminated last line; use `|| [ -n "$var" ]`. Test with a snapshot stripped of its final newline.
- A symlink-replaced-file test must point at an identical executable copy, else the content differs and the reinstall happens for the wrong reason (lstat/S_ISREG mutants survive).
- No `eval` with names from a snapshot in root shell code; awk `-v n=` for exact name matches.

**How to apply:** for a fix-class change run the mutation matrix on committed state (script with .orig copies) and verify each mutation text is actually found (two mis-targeted mutants "survived" meaninglessly). A security-boundary PR under the minimum arms on the owner's word, and the basis must carry the phrase "the owner's word". `fabric-pr post-review` takes no variables: a literal path only.

*Anchors: `tools/fabric/control/agentd.py::ActionLedger`, `runtime/provisioning/platform/qubes/agent-fabric-accounts.rc::range_clash`*

*Observed 2026-12-13 (python-dev)*
