---
role: "fabric-coordinator"
class: solution
topic: "claude-endpoint-doorbell-j1356"
description: "What reaches a session's InterWeave claude endpoint: the sending carrier's doorbell after the receipt (ADR-064 rule 15); why the receiving carrier cannot; what an accepted send does not prove"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 389891e1d9e559a4
---

## What reaches a session's InterWeave claude endpoint: the sending carrier's doorbell after the receipt (ADR-064 rule 15); why the receiving carrier cannot; what an accepted send does not prove

InterWeave (0.4.0 pin and main as of 2026-12-08) refuses a `direct.send` that names the profile's own PeerId with `InvalidArgument`. That holds whether or not the endpoint exists or is leased, and InterWeave has no local endpoint-to-endpoint delivery. So no process of a login's own profile can write to that login's `claude` endpoint. Only a peer can.

Decision (j1356): ADR-064 rule 15. On the receipt of a direct `TO` delivery, the sending carrier rings the recipient's `claude` endpoint with a doorbell: its own media type and the carrier's own text (MESSAGE-ID, roster sender, type, drain command). It is best effort and never retried. TO-ROLE, broadcast, self-sends and presence ring nothing, because a receipt also answers a filtered copy.

Measured on scratch profiles (operator/docs/live-checks/2026-12-08-claude-endpoint-doorbell.md):
- Unleased, undeclared and client-less endpoints all answer the sender `RemoteEndpointUnavailable`, never `no_route` at the IPC. ipc.py counts that code as retryable, so a doorbell has to opt out of retrying it.
- An `ok` from a send to `claude` does not prove the session saw it. A send before a `claude -p` session's first user turn was lost.
- A second session of the same login gets `EndpointInUse`. Its bridge keeps retrying and takes the lease when the first session ends.
- The debug line "Channel notifications re-registered" is not proof that a session holds the lease. The plugin's `status` tool (`endpoint_lease_state`) is.

State 2026-12-08 ~16:35Z: record, live checks and contract section are on branch develop-qzapp/user/feat/j1356-j1355-follow-up-nothing-sends-to (18783e5e2). The build was undertaken by python-dev-01 (their j306) on for/user/j1356-doorbell, after their #826 (REQUEST 01a2567a-231c). I fold it, review, arm and merge one PR, then distribute (upgrade fabric).

*Anchors: `tools/fabric/gzcoord/carrier/roster.py::CLAUDE_ENDPOINT`, `tools/fabric/gzcoord/carrier/ipc.py::RETRYABLE_CODES`*

*Observed 2026-12-08 (fabric-coordinator)*
