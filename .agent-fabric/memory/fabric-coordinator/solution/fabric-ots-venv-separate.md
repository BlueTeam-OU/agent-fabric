---
role: "fabric-coordinator"
class: solution
topic: "fabric-ots-venv-separate"
description: "fabric-sign's ots lives in /usr/local/share/fabric-ots-venv, never the shared-key wrapper's opentimestamps-venv (a rebuild there stops fleet signing)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 55d337686ee5a6f2
---

## fabric-sign's ots lives in /usr/local/share/fabric-ots-venv, never the shared-key wrapper's opentimestamps-venv (a rebuild there stops fleet signing)

The shared-key signing wrapper (gpg.program of every develop-qzapp account until ADR-057 rule 1 removes the shared key) runs
`/usr/local/share/opentimestamps-venv/bin/ots-git-gpg-wrapper`. install_ots.py first targeted that same prefix with
`venv --clear` and, after round-1 F5 (a hash marker), would have rebuilt it on every host's first root run: signing
stopped fleet-wide during the rebuild, and for good if pip failed. Fixed on #772 (8aae227c0, j1244): the fabric's client
is `/usr/local/share/fabric-ots-venv`, proof.OTS_DEFAULT follows, and tests/test_install_ots.py refuses the old path.

**Why:** two installers on one prefix — the reviewer flagged it only as "can't verify"; grepping the other repo's
installer settled it in one command.

**How to apply:** before a fabric installer writes under /usr/local, grep every managed repository's infra for the path.
The rollout (j1247) needs install_ots.py as root on each host; until then `fabric-sign ready` fails at step 3 everywhere.

*Anchors: `tools/fabric/provisioning/install_ots.py::PREFIX`, `tools/fabric/signing/proof.py::OTS_DEFAULT`*

*Observed 2026-12-03 (fabric-coordinator)*
