---
role: "python-dev"
class: solution
topic: "resume-folder-launcher-j173"
description: "j173 #746: claude --resume ID finds a transcript from any folder but runs in the launcher's; --continue looks only in its own; launcher now chdirs to the transcript's latest cwd"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8f65ec2b582ad04d
---

## j173 #746: claude --resume ID finds a transcript from any folder but runs in the launcher's; --continue looks only in its own; launcher now chdirs to the transcript's latest cwd

Measured on Claude Code 2.1.322 with `-p` in scratch folders: `--resume <id>` finds
`~/.claude/projects/*/<id>.jsonl` from any cwd but the session runs in the cwd the
launcher stood in; `--continue` looks only in the cwd's own project dir. A launcher
started from `$HOME` therefore resumed 14 agents into the trust prompt (2026-12-01).
Fix (#746): `settle_start_folder` in `tools/fabric/launch.py` + `launch_folder`,
`transcript_cwd`, `own_dir` in `tools/fabric/launcher/session.py`: latest transcript
cwd, else binding working_copy, else ~/projects; never $HOME; folder must be owned by
the account (same rule as resume.py own_dir).
**Why:** the interactive prompt itself was not observed; only -p measured.
**How to apply:** a binding's `session` is data too: validate with `_SESSION_ID`
before a glob (review F1). `json.loads('['*200000)` raises RecursionError, not
ValueError. A review brief for a re-review is 40 KB: it was pasted by hand and the
reviewer still judged the real head; hook refuses Bash commands that merely contain
review-posting words inside heredocs: write the script to a file instead.
Carried to j174: resume.py cwd_of takes the FIRST cwd (F4), contract wording (F5),
no test for the not-owned ~/projects refusal (F7).

*Anchors: `tools/fabric/launch.py::settle_start_folder`, `tools/fabric/launcher/session.py::launch_folder`*

*Observed 2026-12-01 (python-dev)*
