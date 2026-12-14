---
role: "python-dev"
class: solution
topic: "an-invariant-held-at-one-spawn-or-entry-point-is-lost-at-its-siblings-and-signal-tests-must-hit-the-handler-window"
description: "When fixing process-lifetime handling (SIGINT hold across Popen, bounded run, tmpdir override marker), list sibling spawn sites; a SIGINT test must fire right after the handler is installed, and a capture_output replacement can hang when…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6fd4e16ab93a28cd
---

## When fixing process-lifetime handling (SIGINT hold across Popen, bounded run, tmpdir override marker), list sibling spawn sites; a SIGINT test must fire right after the handler is installed, and a capture_output replacement can hang when a grandchild holds the pipe.

- Fix the pattern at every spawn site (review_codex probe, tools_install.run_program, trial_merge are siblings of the ones fixed); a fix at one leaves the invariant broken at the others.
- `quiet()` pattern: install a recording SIGINT handler before Popen, raise it inside the cleanup try; skip when SIGINT was already ignored. `default_run = bounded.run_bounded` plus `stop_tree` on any BaseException, partial output kept on TimeoutExpired.
- A test sending SIGINT after Popen cannot catch a defect in the handler-install window: wrap `signal.signal` to send it right after the handler goes in.
- A subprocess.run replacement with capture_output hangs when a grandchild holds the pipe: reproduce the base with `timeout 20`, not a bare run.
- A launcher-set marker (`AGENT_FABRIC_LAUNCH_TMPDIR`) distinguishes its own default TMPDIR from an operator override: only TMPDIR == marker == default counts as not-an-override.
- Never `git checkout <file>` to undo a mutation while the real fix is uncommitted; copy the file first.

*Anchors: `tools/fabric/langid_install.py::quiet`, `tools/fabric/control/upgrade.py::default_run`*

*Observed 2026-12-13 (python-dev)*
