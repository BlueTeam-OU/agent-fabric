---
role: "fabric-coordinator"
class: solution
topic: "carrier-render-config-slow-per-row-gpg"
description: "gzcoord-carrier render-config takes 16-27 s under load (30 s bound in upgrade) because the roster check runs git + a fresh gpg home per row"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 709564c9dc4d94d6
---

## gzcoord-carrier render-config takes 16-27 s under load (30 s bound in upgrade) because the roster check runs git + a fresh gpg home per row

On 2026-12-06 `fabric-ctl all upgrade fabric` failed python-dev-01 and rust-ui-dev-01 with "render-config did not finish
within 30 s". python-dev-01 measured it (REPLY 01a24d79, j297): 16.2/19.0/26.5 s at load 70 on develop-qzapp, config
byte-identical, about 3600 execs per run. The cause is `valid_rows` → `GitMainKeys` (git per key) plus `verify_detached`, which
builds a fresh GnuPG home per row (import, verify, gpgconf --kill), serially.

The docstring's "only that key is in the keyring" is deliberate: a fix keeps per-row isolation and must not share
keyrings. Contracted to python-dev-01 on 12-06 (REQUEST 01a24d79-d975, j61): batch git reads, drop the agent per row, keep
the bound and the invariant. A re-run of upgrade reports "current" and skips the roster step, so a retry proves nothing
about the render's speed.

*Anchors: `tools/fabric/gzcoord/carrier/roster.py::def verify_detached`, `tools/fabric/control/carrier_install.py::RENDER_TIMEOUT_S = 30`*

*Observed 2026-12-06 (fabric-coordinator)*
