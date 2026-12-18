---
role: "fabric-coordinator"
class: workflow
topic: "managed-settings-readback-without-root"
description: "A managed-settings live read-back needs no root: unshare -Um --map-current-user --keep-caps, tmpfs over /etc/claude-code, uid stays 1000"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fc96aacd0d0552a1
---

## A managed-settings live read-back needs no root: unshare -Um --map-current-user --keep-caps, tmpfs over /etc/claude-code, uid stays 1000

Measured 2026-12-08 on develop-qzapp (j1359): `unshare -Um --map-current-user --keep-caps sh -c 'mount -t tmpfs none /etc/claude-code; …; claude -p …'`.
- Claude Code reads the overlaid file, and the real `/etc` is untouched.
- No owner word and no root write is needed. Earlier checks asked for both: j509 used `sudo unshare -m`, and j1355 used a root drop-in.
- Files in the overlay are owned by the login, so it cannot test root-ownership guarantees.
- Recipe and results: operator/docs/live-checks/2026-12-08-channel-plugin-managed-marketplace.md.

Gotchas from the same run:
- A scratch InterWeave daemon under a long `XDG_RUNTIME_DIR` fails with "path must be shorter than SUN_LEN". Keep the real runtime dir, and point only the `XDG_CONFIG/STATE/DATA` homes at scratch.
- Copying the session token into a scratch file is refused by auto mode. Read it inside the script at run time instead.
- [[channel-live-check-2026-12-08]], [[owner-channel-plugin-user-scope-exception]].

*References: channel-live-check-2026-12-08, owner-channel-plugin-user-scope-exception*

*Anchors: `runtime/claude-code/managed/managed-settings.template.json::extraKnownMarketplaces`, `operator/docs/live-checks/2026-12-08-channel-plugin-managed-marketplace.md::unshare -Um`*

*Observed 2026-12-08 (fabric-coordinator)*
