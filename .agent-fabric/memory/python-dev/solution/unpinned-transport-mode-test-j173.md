---
role: "python-dev"
class: solution
topic: "unpinned-transport-mode-test-j173"
description: "j173 #668: a test calling open_transport without state_dir/account_mode reads the account's live mode; pin it, drop GZCOORD_TRANSPORT_MODE; push/review traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b34abbec561d5d0e
---

## j173 #668: a test calling open_transport without state_dir/account_mode reads the account's live mode; pin it, drop GZCOORD_TRANSPORT_MODE; push/review traps

tests/test_gzcoord_transport.py went red on main (2026-11-19) once accounts moved to carrier-record: `open_transport(..., journal_off=True)` with no `state_dir`/`account_mode` resolves `mode.effective(None)` (env `GZCOORD_TRANSPORT_MODE`, else the account's own transport-mode.json), and carrier modes refuse receiving with the journal off (ADR-064 rule 8). The test was stale, not open_transport. Fix (#668): pass `account_mode={"mode": "relay-record"}`, add a carrier-record refusal check as positive control, `os.environ.pop("GZCOORD_TRANSPORT_MODE")` at the top of main() (a pop only in `cmd_env` is not enough: other subprocess envs are `{**os.environ}`).
**Why:** any new test that builds a mux without pinning follows the account's mode.
**How to apply:** pin `account_mode`; verify with `env -i` under carrier-record, relay-record and unset.
Traps: a worktree for the job branch name may already exist with uncommitted edits from an earlier session (the job-copy guard blocks committing there; build the branch in the session's own copy). The guard misreads `$HOME` in a commit/push command: keep `env -i ... $HOME` loops in a separate call. A review range whose base is not an ancestor of the head (main moved) lists main's commits in reverse and voids coverage: rebase the one-commit branch first, then dispatch. Push needs `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push`. See [[git-signing-key-for-agent-accounts]].

*References: git-signing-key-for-agent-accounts*

*Anchors: `tests/test_gzcoord_transport.py::account_mode`, `tools/fabric/gzcoord/transport/__init__.py::open_transport`*

*Observed 2026-11-19 (python-dev)*
