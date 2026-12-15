---
role: "python-dev"
class: solution
topic: "a-present-but-dangling-record-link-decides-alone-use-lexists"
description: When a reader falls back from one launch record to another, test presence with lexists so a dangling symlink still decides alone; the fallback runs only when the primary is truly absent, and unusable fallback data is stderr plus the…
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 35c735ef67670f70
---

## When a reader falls back from one launch record to another, test presence with lexists so a dangling symlink still decides alone; the fallback runs only when the primary is truly absent, and unusable fallback data is stderr plus the default.

`launch_locale.read` rule: `launch-locale.json` present (lexists, dangling links included) decides alone; absent, fall back to `launch-holder.json` `holder.locale`; `holder: null` is silently `en`; unusable data is stderr plus `en`. Sessions launched before the locale record existed only have the holder file.

**Traps:**
- `git add -A` before a refused commit stages files outside your entry: undo with `git restore --source=HEAD --staged --worktree <file>`.
- A docstring in a file outside your remit (e.g. `install_agent_files.py`) that describes the old behaviour is reported to fabric-coordinator as INFO, not edited.
- A re-review brief needs `card_base` and a `previous_findings` file; the objective states what must be true.

*Anchors: `tools/fabric/launcher/launch_locale.py::read`*

*Observed 2026-12-13 (python-dev)*
