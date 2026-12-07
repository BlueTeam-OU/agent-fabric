---
role: "python-dev"
class: solution
topic: "move-agent-j189-traps"
description: "j189 move_agent.py (edge-hosting to fabric-h2, keyring carried) — why each seam is shaped as it is"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 669f71820ab128e6
---

## j189 move_agent.py (edge-hosting to fabric-h2, keyring carried) — why each seam is shaped as it is

j189 built `tools/fabric/move_agent.py` + `provisioning/move*.py` (commits on the j187 branch, PR #787), suite `tests/test_move_agent.py`.

- **Store clone cannot use `store init` + `take-bundle`**: init with the carried key commits a second root (take-bundle then cannot fast-forward), and take-bundle refuses a store that does not exist. So the store moves as a `git bundle` of the source's own store, cloned into a scratch dir and `mv`ed into place, with `agent-fabric.trustedbase` / `firstcontact` and the remote url copied from the source (all three are the whole of a store's local git config).
- **`render-config` is valid on the OLD row** in the target's fabric clone (same agent id), so a moved finish must compare PeerId + host in `roster.json` itself (`carrier_step._roster_holds`), and `roster-admit` will refuse the id until the coordinator removes the old row (ADR-064 rule 3).
- **bootstrap.py `enable --now` starts agentd** and bootstrap is the supply tier, so dormancy is the worker undoing it (`leave_dormant`), not a bootstrap flag.
- **Probe script**: a top-level `set -f` kills the `"$HOME"/projects/*` glob (found only by running it against real repos); scope it around the unquoted ref list.
- **work-writes guard** refuses any `["state"] = ...` assignment outside tools/fabric/work/, even on a probe dict: name the key otherwise.
- **Oracle stays unchanged**: tests/test_carrier_step.py builds `w.a` as a SimpleNamespace without `moved`, so the step reads it with `getattr(..., False)`.
- Mutation run: 4 of 34 survived the first suite (store anchors, primary stub, stop read-back, PeerId match) — each needed its own negative case; two "caught" mutations were only crashes (missing log file), made real failures by reading the log safely.

- **systemd exits 1 with no output when `list-unit-files` matches nothing**; a bus/sudo failure is also exit 1 but with stderr. Treat exit 1 as empty only when BOTH streams are blank (the fake must exit 1 on an empty match, or the suite cannot see it). `as_login` merges stderr into stdout, `Hx.run` does not.
- **"Has the target started" = `is-enabled`** (disabled by leave_dormant, enabled by start_target), plus `is-active` for a hand start; `ActiveEnterTimestampMonotonic` is no evidence (the move's own bootstrap runs agentd once).
- **Dormancy must be unconditional for `--moved`**: bootstrap starts agentd, the state-backup timer and the harness; `finish` wraps steps 7-9 in try/finally `ensure_dormant`, and `leave_dormant` stops every enabled `agent-fabric-*` unit (the backup timer would push into the shared store). The cut-over re-enables timers and harness.
- **After the placement merge `fabric-ctl <login>` addresses the TARGET**: stop the source by unit name through hostexec, and refuse `--cut-over` without `--from` once placed on the target.
- **post-review base rule**: a v2 report's base must be the PR's merge-base or the last full-coverage checkpoint; a review that marks merged-in files "not read" is no checkpoint, so ask the reviewer to read every path and render with range = merge-base..HEAD. `fabric-review next` needs the request range as full ids.
- **Review loop cost**: 6 rounds; my own fix introduced the P2 in rounds 5-6 (exit-1 reading). Re-read each fix against the stream/exit contract of what it calls before pushing.
- CodeQL `clear-text-logging` follows a detail argument that holds `core.store_dir()` and names like SECRET: print the expected path instead.

**Why:** the owner moved edge-hosting to fabric-h2 on 2026-12-05 ("move means move", ADR-064 rule 1).
**How to apply:** a later host move or a change to the store/roster contract starts from these seams; see runtime/provisioning/README.md "Moving an agent".

*Anchors: `tools/fabric/provisioning/move.py::CLONE`, `tools/fabric/provisioning/carrier_step.py::_roster_holds`, `tools/fabric/provisioning/carrier_step.py::leave_dormant`*

*Observed 2026-12-05 (python-dev)*
