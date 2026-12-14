---
role: "fabric-coordinator"
class: solution
topic: "carrier-render-config-slow-per-row-gpg"
description: "gzcoord-carrier render-config overran its then-30 s bound in the 12-06 upgrade (per-row gpg home); fixed by #806, ~2.5 s; fleet read-back rides the next distribution"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0057afbf6d4a5fe0
  - 709564c9dc4d94d6
---

## gzcoord-carrier render-config overran its then-30 s bound in the 12-06 upgrade (per-row gpg home); fixed by #806, ~2.5 s; fleet read-back rides the next distribution

On 2026-12-06 `fabric-ctl all upgrade fabric` failed python-dev-01 and rust-ui-dev-01 with "render-config did not finish
within 30 s": `valid_rows` ran git per key and `verify_detached` built a fresh GnuPG home per row (import, verify,
gpgconf --kill), ~830 execs, 9-20 s on develop-qzapp at load 30-70.

Fixed by #806 (python-dev-01 j298, merged 2026-12-07): `roster.Verifier` keeps one scratch home per render with one
keyring per distinct key (per-row isolation kept: a shared keyring is the thing not to do), `gpg --no-autostart`,
one git pass for the keys; ~106 execs, 2.3-5 s on develop-qzapp. Read back on fabric-h2 2026-12-08 at load ~3:
2.1/2.8/2.7 s, rc 0. The bound was 30 s; #824 (python-dev-02 j218, merged a6a90c47c 2026-12-08) raised it to 120 s, sized from a load measurement, and the start and install budgets each by 90 s to 1785 s and 4729 s (ADR-029 rule 12, A 2026-12-08 "A carrier render may take 120 s"); read back by import on main 2026-12-09. Read the constant, not this line.

Not yet read back: the bound under a fleet-wide `upgrade fabric` — that rides the distribution job (j105). A re-run of
upgrade on an unchanged roster reports "current" and skips the render step, so a retry proves nothing about speed.

*Anchors: `tools/fabric/gzcoord/carrier/roster.py::class Verifier`, `tools/fabric/control/carrier_install.py::RENDER_TIMEOUT_S =`*

*Observed 2026-12-09 (fabric-coordinator)*
