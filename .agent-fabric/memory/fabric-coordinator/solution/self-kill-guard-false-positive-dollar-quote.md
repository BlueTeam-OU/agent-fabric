---
role: "fabric-coordinator"
class: solution
topic: "self-kill-guard-false-positive-dollar-quote"
description: "self-kill guard asks for confirmation on a command with no kill at all when a double-quoted regex ends in `$\"` (read as locale quoting $\"…\") — evidence for j1160's redesign"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a0ba84212586725b
---

## self-kill guard asks for confirmation on a command with no kill at all when a double-quoted regex ends in `$"` (read as locale quoting $"…") — evidence for j1160's redesign

2026-12-03 02:12Z: ux-designer-01 was held at a PreToolUse confirmation ("This kill uses an expansion the guard does not
evaluate (locale quoting $"…")"), and deaf_alarm reported it as idle and deaf. The command had no kill: `python3 - <<'EOF'` editing
a design file, `git commit -F - <<'EOF'`, then `git push -q origin HEAD 2>&1 | grep -v -i "vulnerab\|dependabot\|^remote: *$"`.
The trigger is `$"` at the end of a double-quoted grep pattern, where `$` is a regex anchor, not bash's `$"…"`.
So the guard applies its expansion check before it has established that the command contains a kill at all.

**Why:** a confirmation prompt stops an agent until a human answers it; to the deaf alarm it looks like a deaf session.
**How to apply:** feed this case to j1160 (the self-kill guard redesign) as a test: no kill word, so no question. Until it is
fixed, an agent held this way is the owner's to release by answering Yes, after reading that the command really holds no kill.

Second case, same day, 06:08Z: architect-cto-01 was held at the same prompt, this time reading "a brace expansion {…}". The command
was a python3 heredoc that edits ADR text, then `python3 $S/plan1.py && bash tools/checks/…sh | tail`. There was no kill word
anywhere in the pane's 400 lines. Two agents were stopped in one night, so j1160 is now `blocking`.

*Anchors: `runtime/claude-code/hooks/self-kill-guard.py`*

*Observed 2026-12-03 (fabric-coordinator)*
