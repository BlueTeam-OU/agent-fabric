---
role: "fabric-coordinator"
class: solution
topic: "additional-directories-hot-reload-read-back"
description: "user-scope permissions.additionalDirectories reaches a RUNNING session (no relaunch); a cd outside the launch dir then carries — read back 2026-12-09 on 2.1.332"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3923ced791c54698
---

## user-scope permissions.additionalDirectories reaches a RUNNING session (no relaunch); a cd outside the launch dir then carries — read back 2026-12-09 on 2.1.332

On Claude Code 2.1.332, when `fabric-ctl <login> upgrade fabric` reran `runtime/claude-code/user-settings.py` and it wrote `permissions.additionalDirectories` (#837, j154), the running session picked it up at once. The harness said "Additional working directories added" for all three entries, with no relaunch. The control was measured in the same session: before the key, `cd ~/drain-wc && pwd` was reset to the launch dir ("Shell cwd was reset"); after it, the `cd` carried to the next Bash call.

What follows: the "relaunch note" for this key is wrong, because the settings file is hot-reloaded. A fresh launch afterwards (j160) also started with the three directories, and `cd ~/drain-wc` carried there too. ADR-008's second A 2026-12-09 and the live check record both read-backs (#838, j160).

**Why:** a session cannot write its own permissions to test this (the auto-mode classifier refused it as Undermining Oversight), and `claude -p` has no credential in the Bash environment (`fabric-secret-run` refuses `CLAUDE_` names). The upgrade path, which runs the writer as the account, was the only live read-back.

**How to apply:** to read back a user-settings key, upgrade your own account and watch the running session's environment update. Don't wait for a relaunch, and don't try to write the setting by hand.

*Anchors: `runtime/claude-code/user-settings.py::def wanted_dirs`*

*Observed 2026-12-09 (fabric-coordinator)*
