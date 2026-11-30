---
role: "python-dev"
class: workflow
topic: "control-link-digest-check-j167"
description: "j167 #667 — pinned-digest check before each interweave-human spawn; shared carrier/pin.py; review/arm traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dbd08fdff5c06926
---

## j167 #667 — pinned-digest check before each interweave-human spawn; shared carrier/pin.py; review/arm traps

#667 (4 work, 1 fix) merged 2026-11-19: `carrier/pin.py` is the shared release.json reader (`PinError`); `admit.py` wraps it as `AdmitError(str(e))` so messages stay identical; `Child(check=...)` in `control_link.py` refuses a spawn (state off, one log line, backoff retry). `start_for_agentd` checks only when no argv is injected.

**Why:** an unknown digest must never read as a match; a check that raises is a refusal, not a dead supervisor thread.

**How to apply:**
- Test wiring in `start_for_agentd` with `argv=None` plus a marker-writing stand-in (review F1: a Child-only test lets the production line drop the check unseen). Stand-in needs chmod 0755.
- Suites are scripts: `python3 tests/<file>.py`; bare unittest runs 0 tests. Any agentd test that spawns the real wrapper must pin its digest in a scratch release.json (`GZCOORD_CARRIER_RELEASE`).
- `fabric-review next` needs a prior `fabric-review save`, a commit-id range and `card_base`.
- Guards: no `$HOME`/`$TMPDIR` in a chained commit; `post-review` bare, not after `cd`; push needs the gh credential-helper form.
- Arming: the dry-run count rule arms at the review gate; check it before telling a requester it is below minimum.
- `fabric-jobs done` wants `Owner/repo#N`, not `pr:N`.
- Open: live read-back (`fabric-ctl <acct> ping` answered by InterWeave) needs a host operator after the upgrade.

*Anchors: `tools/fabric/gzcoord/carrier/pin.py::verify_program`, `tools/fabric/gzcoord/carrier/control_link.py::program_check`*

*Observed 2026-11-19 (python-dev)*
