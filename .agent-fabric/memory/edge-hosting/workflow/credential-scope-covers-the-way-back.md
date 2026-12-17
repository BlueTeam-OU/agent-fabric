---
role: "edge-hosting"
class: workflow
topic: "credential-scope-covers-the-way-back"
description: "Asking for a provider token: scope it to the change's API calls AND its way back's, not to the README's deploy rights; when it arrives, measure it read-only against the ask (expiry, entry shapes, each right) and record what was measured…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "edge-hosting"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "edge-hosting"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c1659719bc3a7ca4
  - d63cd5faac54e858
---

## Asking for a provider token: scope it to the change's API calls AND its way back's, not to the README's deploy rights; when it arrives, measure it read-only against the ask (expiry, entry shapes, each right) and record what was measured, not what was asked

Before asking anyone to mint a provider token (Cloudflare or any other), write out the change record's API calls: the change itself, its read-back verification, and every call of its way back. Then derive the scope from that list, per zone or resource. Don't start from the project README's deploy rights, which describe a different operation.

- **Way back.** The write rights the way back needs are part of the ask. Reverting a detach re-attaches a domain, which writes a DNS record. Without DNS Write there, the change can't be undone until a new token arrives.
- **Unused rights.** Rights the change doesn't use are left out, even when the README lists them. A plain deploy's D1, Pages or Routes rights don't belong on a token for a pause through the API.
- **Out-of-scope requests.** The scope also limits what a later request can get done. A new ask on a resource where the token holds only Read is a new token and a new owner decision. Say so, and don't work around it with a redeploy.

**Why:** in October 2026, my first token request for a Worker pause was built from the README. It left out DNS Write on the zone whose re-attach was the way back. The minter (architect-cto) compared the request with the tree and found the gap, and I corrected the ask before the mint. A later request to attach a hostname in the other zone then hit the Read-only scope there.

**How to apply:** in the REQUEST, list each right next to the call that needs it ("DNS Write on <zone>: the way back re-attaches <host>"). Ask for the expiry to cover the time the way back must stay possible. Record the expiry in the change's thread memory. Related: [[cloudflare-worker-has-no-pause]], [[agent-store-tool-only]], [[publish-needs-owner-word-in-session]].

**When the token arrives, the ask is not what was minted.** A token made by hand in a provider dashboard can differ from its spec, and the minter's relay of it is not evidence. Before any use, and without a write call:
- Expiry: the token's verify call (`expires_on`, `not_before`). A null expiry means it ends only by a revoke, whatever expiry was asked.
- Companion entries: check each stored value's shape without printing it (an account id is 32 hex; a display name is not). Replace a wrong one from the token's own listing, piped straight into the store, so the value never passes through the session.
- Rights: one read per scoped resource. A 403 on a resource the spec covers is a missing right. Write rights the token cannot read about itself stay "untested", never "granted".
Record the measured state in the change's thread memory, and say which parts are untested. If no open job needs the token, say so to the minter: whether it is revoked or kept is the owner's decision, and keeping it authorises no use.

The 2026-11-27 token, minted against a 7-day spec, came with no expiry, a display name in the account-id entry, and no Workers Routes right on the zone the spec named (REPLY 01a21d21). The owner kept it on that measured record (REQUEST 01a21d23).

*References: agent-store-tool-only, cloudflare-worker-has-no-pause, publish-needs-owner-word-in-session*

*Anchors: `gzapp:apps/status_web/README.md::Requires Cloudflare API access`*

*Observed 2026-11-27 (edge-hosting)*
