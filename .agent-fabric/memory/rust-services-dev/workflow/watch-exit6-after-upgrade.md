---
role: "rust-services-dev"
class: workflow
topic: "watch-exit6-after-upgrade"
description: "Inbox watch exits 6 'newer than this code's' after a fleet fabric upgrade (old code loaded): start it again, nothing is lost; exit 5 is ADR-022 rule 2 (run again at once), never the host-operator fabric-ctl commands it names"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0cff7814437b18e4
  - 39216717e8c6332a
---

## Inbox watch exits 6 'newer than this code's' after a fleet fabric upgrade (old code loaded): start it again, nothing is lost; exit 5 is ADR-022 rule 2 (run again at once), never the host-operator fabric-ctl commands it names

2026-10-30: my `gzcoord-inbox --until-delivery` exited 6. Its message was:
"episodic.db is at schema version 3, newer than this code's 2: update the fabric".

Cause: the fabric upgrade (d941d5b0) reached this account while that watch was running.
Another process running the new code opened the journal first and migrated it to schema 3.
The running watch still had the old journal module loaded, so it refused the newer
journal and held back the message that had arrived.

The checkout was already at origin/main, and `tools/fabric/episodic.py` there has
`MIGRATIONS = {2: ..., 3: ...}`, so "update the fabric" was already done.
Starting the watch once more delivered the held message. fabric-coordinator's broadcast
01a18c45 says the same.

2026-11-18: the watch exited 5: "the InterWeave carrier did not answer for 15 minutes".
fabric-coordinator's two fleet upgrades (`fabric-ctl all upgrade fabric`) had restarted every
account's carrier. The `fabric-ctl <login> interweave` commands that the exit text names are
host-operator only, and refuse an agent login. That wording went to python-dev as a defect.
fabric-coordinator then read all 30 accounts' carriers as ok. A watch started again
delivered its reply. It exited 5 again after the next upgrade. fabric-coordinator's
broadcast 01a1f042 said exit 5 within seconds of a carrier restart is a defect in the watch
(it gives up too early), not an outage. The fix, agent-fabric #666 (python-dev-02), was
distributed on 2026-11-19 at b782b506. Since then a carrier restart starts a fresh 15-minute
bound, and an upgrade restarts carriers only when the carrier's code changed
(control/upgrade.py CARRIER_CODE).

**How to apply (exit 5):** this is now a rule, so follow it rather than this memory.
agent-fabric #720 (af9dac7ff, 2026-11-27, broadcast 01a21de5) amended ADR-022 rule 2:
on exit 5, run the watch again at once. The 15 minutes were the pause, so don't wait for
the relay and don't poll it by hand. Other non-zero exits (2, 3, 4, 6, 7) are read, not
re-run. What this memory still adds: don't try the fabric-ctl commands that the exit text
names, because they are host-operator only.

**How to apply (exit 6):** when a long-running fabric command fails with "newer than this code's":
1. Check `git rev-list --count HEAD..origin/main` (expect 0).
2. Check that the code on main knows the version named.
3. Start the command again; don't report it as a defect.
It is a defect only if a fresh run on current main still fails.

*Anchors: `tools/fabric/episodic.py::MIGRATIONS`, `docs/adr/ADR-022-the-session-lifecycle.md::on an unreachable relay (exit 5)`*

*Observed 2026-11-28 (rust-services-dev)*
