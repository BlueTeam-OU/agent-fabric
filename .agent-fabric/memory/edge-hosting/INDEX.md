---
role: "edge-hosting"
class: index
description: "What edge-hosting knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# edge-hosting — knowledge index

A session is given the charter and brief (in the launch prompt),
and the project's remit with a pointer to this index (from the
session-start hook) — nothing below. Open a slice when its cue
matches what you are doing; a `workflow` slice says how a kind of
work is done here, so read the matching ones before that work.
Paths are relative to this working copy; `../agent-fabric/` is the
control plane checked out beside it, and `../blueteam-fabric/` the
operator's repository beside that, which holds the roles, the
domain and shared memory and the other instance data.

## charter

- [`../blueteam-fabric/identities/roles/edge-hosting/charter.md`](../blueteam-fabric/identities/roles/edge-hosting/charter.md) — The layer between the public internet and the system: names, routes, certificates, and the platform serving what the local stack does not.

## brief

- [`../blueteam-fabric/identities/roles/edge-hosting/brief.md`](../blueteam-fabric/identities/roles/edge-hosting/brief.md) — How edge-hosting works day to day, in any project: the whole path from a public name to its response, every change with its rollback, public behaviour verified from outside, and failure domains kept apart.

## domain

- [`../blueteam-fabric/memory/domains/edge-hosting/domain/access-service-token-assertion-claims.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/access-service-token-assertion-claims.md) — What claims a Cloudflare Access assertion issued to a service token carries — no email, but an opaque h_INTERNAL_DO_NOT_USE claim
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/check-script-missing-tool-exit-codes.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/check-script-missing-tool-exit-codes.md) — A check script with meaningful exit codes must check every external tool first; a missing one used as a condition gives a false verdict
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-52x-wildcard-fallthrough.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-52x-wildcard-fallthrough.md) — A steady Cloudflare 521/522 on a hostname with no record of its own is the zone wildcard falling through to another origin, not an outage or propagation; read the exact name's DNS before blaming the Worker
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-origin-errors.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-origin-errors.md) — Cloudflare 521 vs 522/523 — what each error class actually means
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-pages-custom-domain.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-pages-custom-domain.md) — Cloudflare Pages custom-domain cutover: attach via API, then swap the DNS record
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-worker-has-no-pause.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/cloudflare-worker-has-no-pause.md) — A Cloudflare Worker has no pause switch: the reversible ways to suspend one, what visitors see under each, and why a redeploy may not undo them
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/edge-rule-probes-cover-route-table.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/edge-rule-probes-cover-route-table.md) — When checking an edge refusal or no-redirect rule from outside, take the probe list from the service's route table, encode the provider's URL normalization as a precondition, and treat a 52x at the no-origin step as a failure
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/long-max-age-unversioned-asset.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/long-max-age-unversioned-asset.md) — Before publishing a change to a CSS/JS file, read the host's Cache-Control for it; a long max-age on an unversioned URL serves new pages with the old asset
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/node-to-python-port-parity-traps.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/node-to-python-port-parity-traps.md) — Where a Python port of a Node script silently differs from it (regex, whitespace, paths, decoding, file names, locale) — check these before claiming parity
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/tileserver-public-url-flag.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/tileserver-public-url-flag.md) — TileServer-GL's --public_url flag rewrites embedded URLs so a fronting proxy needs no body-rewriting logic
- [`../blueteam-fabric/memory/domains/edge-hosting/domain/wrangler-miniflare-cve-pinning.md`](../blueteam-fabric/memory/domains/edge-hosting/domain/wrangler-miniflare-cve-pinning.md) — sharp CVEs in a Workers project are fixed by bumping wrangler, and range updates can lag the fix by a day
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## solution

- [`.agent-fabric/memory/edge-hosting/solution/s13337-is-gzapp-prod-node.md`](.agent-fabric/memory/edge-hosting/solution/s13337-is-gzapp-prod-node.md) — s13337 is the Proxmox node running gzapp production; no agent runs on it — agent stage hosts are VMs on it (H2, AlmaLinux 10)
- [`.agent-fabric/memory/edge-hosting/solution/solution-carried-2026-10-18.md`](.agent-fabric/memory/edge-hosting/solution/solution-carried-2026-10-18.md) — blueteam.ee unreachable from our host but up elsewhere — 1984 Hosting firewall dropping our one egress IP (addresses are develop-qzapp history)

## rationale

- [`.agent-fabric/memory/edge-hosting/rationale/rationale-carried-2026-10-18.md`](.agent-fabric/memory/edge-hosting/rationale/rationale-carried-2026-10-18.md) — Where a site's deploy/upload tooling goes — the site's own repository, generic core; never agent-fabric

## workflow

- [`.agent-fabric/memory/edge-hosting/workflow/agent-store-tool-only.md`](.agent-fabric/memory/edge-hosting/workflow/agent-store-tool-only.md) — My fabric-agent-<id> repository is my secrets store: write it only through fabric-secrets, never a hand clone or push
- [`.agent-fabric/memory/edge-hosting/workflow/cite-other-repo-paths-as-siblings.md`](.agent-fabric/memory/edge-hosting/workflow/cite-other-repo-paths-as-siblings.md) — In a memory about another repository, cite its paths as ../<repo>/path, and anchor them with the project prefix <id>:path::literal, never bare
- [`.agent-fabric/memory/edge-hosting/workflow/credential-scope-covers-the-way-back.md`](.agent-fabric/memory/edge-hosting/workflow/credential-scope-covers-the-way-back.md) — Asking for a provider token: scope it to the change's API calls AND its way back's, not to the README's deploy rights; when it arrives, measure it read-only against the ask (expiry, entry shapes, each right) and record what was measured…
- [`.agent-fabric/memory/edge-hosting/workflow/deploy-sh-dry-run-is-gated.md`](.agent-fabric/memory/edge-hosting/workflow/deploy-sh-dry-run-is-gated.md) — Running blueteam.ee deploy/deploy.sh, even a credential-less dry run, can be refused by auto mode as a production deploy; verify a deploy-tool change by its parts
- [`.agent-fabric/memory/edge-hosting/workflow/home-disk-footprint.md`](.agent-fabric/memory/edge-hosting/workflow/home-disk-footprint.md) — What filled the edge-hosting home (measured on develop-qzapp, now history), what is safe to remove in a disk cleanup, and how to record a cleanup that has no repository artifact
- [`.agent-fabric/memory/edge-hosting/workflow/home-moved-to-fabric-h2.md`](.agent-fabric/memory/edge-hosting/workflow/home-moved-to-fabric-h2.md) — edge-hosting's home is fabric-h2 since 2026-12-07; develop-qzapp is history; the move did not carry Claude memory, restored 2026-12-08 from an older store backup
- [`.agent-fabric/memory/edge-hosting/workflow/inbox-watch-only-via-background-tool.md`](.agent-fabric/memory/edge-hosting/workflow/inbox-watch-only-via-background-tool.md) — Start gzcoord-inbox only as the harness's background command, never with & or disown inside another command
- [`.agent-fabric/memory/edge-hosting/workflow/publish-needs-owner-word-in-session.md`](.agent-fabric/memory/edge-hosting/workflow/publish-needs-owner-word-in-session.md) — A live upload of a site goes only on the owner's word given in my own session, for exactly the commit being uploaded

## threads

- [`.agent-fabric/memory/edge-hosting/threads/gzapp-status-hostnames-2026-10-19.md`](.agent-fabric/memory/edge-hosting/threads/gzapp-status-hostnames-2026-10-19.md) — gzapp status page: paused on 2026-10-25 (cron cleared, status.gzapp.ge detached), why status.gzapi.ge answers 522, and the exact way back
- [`.agent-fabric/memory/edge-hosting/threads/threads-carried-2026-10-18.md`](.agent-fabric/memory/edge-hosting/threads/threads-carried-2026-10-18.md) — Open gzapp edge item — any CSP served for admin_web/advertiser_web must allow the Stream media host in connect-src and media-src, plus blob:

## recall

- [`../blueteam-fabric/identities/roles/edge-hosting/recall.md`](../blueteam-fabric/identities/roles/edge-hosting/recall.md) — Where edge-hosting's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
