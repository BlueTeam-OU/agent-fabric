---
role: "python-dev"
class: solution
topic: "obs-stamp-evidence-validator-j236"
description: "j236 #818 review_mcp OBS stamp, Evidence validator; contract changed mid-build, review/post traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bd2b919892a8d8ba
---

## j236 #818 review_mcp OBS stamp, Evidence validator; contract changed mid-build, review/post traps

#818 (j236): review_mcp stamps `OBS: obs-N`, logs rows {id,tool,args,ok,bytes,resolved} via identity.append_line (no state-writers entry needed); validator tools/fabric/github/review_observations.py reads `Evidence: F<n> | obs-<n>,...` through errors.read_evidence, deliberately NOT in parse_machine_lines (advisory: a bad Evidence line must move no gate — coordinator ruling).

**Outcome:** MERGED 2026-12-07 at head 246016d0 on the owner's word given in-session (`arm --basis "the owner's word ..."`), no AUTHORIZES needed. The final full tests/run.sh was red only in tests/test_run.py (TMPDIR + "exited before TERM/INT" preconditions), passing alone; cause not found, disclosed.

**Why:** the coordinator sent contract additions (Evidence line, range-keyed rows, no-log=unknown, path coverage) minutes after the REQUEST; read the inbox before building, not after.

**How to apply:**
- json.dumps with ensure_ascii=False + identity.append_line's strict UTF-8 = lone surrogate crashes the server (review F1): log rows ASCII-escaped, catch ValueError too.
- A re-review's base must be the last posted review's head (post-review refuses otherwise); `fabric-review next --report` keeps the old base, so hand-set base_sha, or `fabric-review save` rounds then `next --pr` with `card_base` in the request.
- Do not edit the working tree while tests/run.sh runs (it reads the tree); a suite waits for the host slot (other agent's run) for many minutes.
- Under 8 work commits + security-boundary paths (errors.py, review_mcp/server.py): arm needs `AUTHORIZES: <repo>#N@<head8>` from the coordinator, `--authorization <id>`.
- Push: `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push`; commits need `Kind:` trailer (`Answers:` for review fixes).
- Bash hook rejects compound commands that mention post-review after a cd into scratch: write files with the Write tool, post as a bare command from the working copy.

*Anchors: `tools/fabric/github/review_observations.py::read_rows`, `tools/fabric/errors.py::read_evidence`, `tools/fabric/review_mcp/server.py::obs_log_path`*

*Observed 2026-12-07 (python-dev)*
