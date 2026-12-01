---
role: "fabric-coordinator"
class: workflow
topic: "shell-reading-guard-review-rounds"
description: "a guard that reads shell text (inbox-pipe-guard, #721) took 7 review rounds; each fix of the pairing opened a new false allow or a quadratic case; what made rounds converge"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a95995509c6ac61d
---

## a guard that reads shell text (inbox-pipe-guard, #721) took 7 review rounds; each fix of the pairing opened a new false allow or a quadratic case; what made rounds converge

BlueTeam-OU/agent-fabric#721 (j1090) added runtime/claude-code/hooks/inbox-pipe-guard.py, a PreToolUse guard that reads a Bash command to find a consuming gzcoord-inbox piped or captured. It took 7 review-class rounds (F1-F11) before one came back clean. In five of them, the previous round's fix had opened something new:
- **Quadratic cost:** a per-word copy, then a per-level re-join of nested spans, each past the 5 s hook timeout, and past the timeout a hook counts as no objection.
- **False allows from early pairing:** a `)` inside quotes, a case pattern, `${…}` with a quoted `}`, `$[ … ]`, and a `<<--EOF` delimiter.
- **False denies:** distrusting the whole text over one late mark.

**Why:** a guard that pairs parentheses without parsing quotes is a heuristic. A "smarter" pairing fix trades one class of error for another.

**How to apply, for the next guard that reads shell text:**
- **Fail closed at the first untrusted offset and judge only what came before it.** That fix was the one that held.
- **Have every fix agent run a differential of old against new decisions over both test lists plus probes, and list every flip.** That is how the regressions were caught.
- **Ask for a timing case with a single long chunk and with kept nesting, not only the blanked shape.**
- **Check with bash itself (5.3, a function standing in for the drain) that a hole really captures** before pinning it.
- **Write review requests with the Write tool, not a heredoc in Bash:** post-review-shape-guard misfires on them (j1133).
- **Don't run host steps (fabric-host … git merge) from another job's session:** the job-copy guard refuses them as outside the copy.

Related: [[fold-then-ci-then-review-then-arm]], [[owner-arm-word-721]].

*References: fold-then-ci-then-review-then-arm, owner-arm-word-721*

*Anchors: `runtime/claude-code/hooks/inbox-pipe-guard.py::def _untrusted`*

*Observed 2026-11-28 (fabric-coordinator)*
