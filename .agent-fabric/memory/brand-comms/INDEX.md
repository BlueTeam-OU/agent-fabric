---
role: "brand-comms"
class: index
description: "What brand-comms knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# brand-comms — knowledge index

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

- [`../blueteam-fabric/identities/roles/brand-comms/charter.md`](../blueteam-fabric/identities/roles/brand-comms/charter.md) — The company's public voice on every surface that is not the product: brand, bilingual copy, decks, the website's content, assets and what may be claimed.

## brief

- [`../blueteam-fabric/identities/roles/brand-comms/brief.md`](../blueteam-fabric/identities/roles/brand-comms/brief.md) — How brand-comms works day to day, in any project: authors every language, keeps the brand's source of authority its own, checks claims by audience, proposes and holds the gate while the owner decides.

## domain

- [`../blueteam-fabric/memory/domains/brand-comms/domain/gita-grant-programmes-2026.md`](../blueteam-fabric/memory/domains/brand-comms/domain/gita-grant-programmes-2026.md) — The three instruments a national innovation agency offers startups — staged accelerator grants, matching grants, regional grants — with the figures verified 2026-09-17 for the one this company applies to.
- [`../blueteam-fabric/memory/domains/brand-comms/domain/marp-overflow-eats-margins.md`](../blueteam-fabric/memory/domains/brand-comms/domain/marp-overflow-eats-margins.md) — A Marp slide that is too tall does not clip — vertical centring spends its margins first, so "it fits" by eye can be an overflow; measure section scrollHeight, per language
- [`../blueteam-fabric/memory/domains/brand-comms/domain/node-to-python-port-parity-traps.md`](../blueteam-fabric/memory/domains/brand-comms/domain/node-to-python-port-parity-traps.md) — Porting a Node script to Python (ADR-040 Wave 10): where the two runtimes differ silently, and how to run the old script as an oracle without touching the clone.
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## solution

- [`.agent-fabric/memory/brand-comms/solution/avatar-style-guide.md`](.agent-fabric/memory/brand-comms/solution/avatar-style-guide.md) — ADR-056 avatar generation — where the style guide is, the fixed prompt template, and what gpt-image-1 does with framing words
- [`.agent-fabric/memory/brand-comms/solution/blueteam-brand-repo.md`](.agent-fabric/memory/brand-comms/solution/blueteam-brand-repo.md) — blueteam.brand is BlueTeam OÜ's brand source of authority (created 2026-10-15); blueteam.ee copies its tokens at a pinned commit
- [`.agent-fabric/memory/brand-comms/solution/brand-comms-arms-own-prs.md`](.agent-fabric/memory/brand-comms/solution/brand-comms-arms-own-prs.md) — In blueteam.brand, blueteam.ee, gzapi.brand, gzapi.ge and gzapp.decks, brand-comms arms its own PRs at 1 work commit once the head is reviewed; boundary paths still need 8 or the owner's word.
- [`.agent-fabric/memory/brand-comms/solution/brand-tools-on-develop-qzapp.md`](.agent-fabric/memory/brand-comms/solution/brand-tools-on-develop-qzapp.md) — Where the logo, icon and font tools live on develop-qzapp (resvg, vtracer, scour, fonttools, uharfbuzz), so no throwaway venv is built.
- [`.agent-fabric/memory/brand-comms/solution/gzapp-claim-vocabulary.md`](.agent-fabric/memory/brand-comms/solution/gzapp-claim-vocabulary.md) — Before a deck or page states a Gzapp product fact about stops, restrictions, demand data or arrivals: the words architect-cto allows and forbids (2026-10-27)
- [`.agent-fabric/memory/brand-comms/solution/joined-stop-names-for-captures.md`](.agent-fabric/memory/brand-comms/solution/joined-stop-names-for-captures.md) — Before using or requesting a gzapp passenger/driver app capture that shows a Kutaisi stop name, check the name is native, not a scraped Russian romanisation; ask for a joined stop
- [`.agent-fabric/memory/brand-comms/solution/marp-hangs-on-open-stdin.md`](.agent-fabric/memory/brand-comms/solution/marp-hangs-on-open-stdin.md) — gzapp.decks builds and new-deck releases since #32 (1187f2ed): no < /dev/null, no opening hand commit; release --dry-run first

## rationale

- [`.agent-fabric/memory/brand-comms/rationale/blueteam-logo-woven-star.md`](.agent-fabric/memory/brand-comms/rationale/blueteam-logo-woven-star.md) — Owner's 2026-10-15 rulings on the new BlueTeam logo (woven star, Outfit wordmark, one blue) and how the mark was made
- [`.agent-fabric/memory/brand-comms/rationale/blueteam-positioning-human-plus-agentic.md`](.agent-fabric/memory/brand-comms/rationale/blueteam-positioning-human-plus-agentic.md) — Owner ruling on how blueteam.ee characterises BlueTeam OÜ — human consultants plus agentic efficiency; no team page yet

## workflow

- [`.agent-fabric/memory/brand-comms/workflow/agent-fabric-docs-not-brand-comms-writable.md`](.agent-fabric/memory/brand-comms/workflow/agent-fabric-docs-not-brand-comms-writable.md) — brand-comms cannot commit to agent-fabric, not even docs/ on a for/ branch; deliver copy as text to the coordinator
- [`.agent-fabric/memory/brand-comms/workflow/agent-store-written-only-by-its-tool.md`](.agent-fabric/memory/brand-comms/workflow/agent-store-written-only-by-its-tool.md) — An agent's fabric-agent-<id> repository is its secrets store — never clone, commit or push to it by hand, even for persona files
- [`.agent-fabric/memory/brand-comms/workflow/avatar-appearance-follows-surname-culture.md`](.agent-fabric/memory/brand-comms/workflow/avatar-appearance-follows-surname-culture.md) — ADR-056 avatars — the face is drawn from the surname's culture (the surnames.json `from`), not cast freely; the owner's ruling
- [`.agent-fabric/memory/brand-comms/workflow/blueteam-owner-wants-imagery-flag-curves.md`](.agent-fabric/memory/brand-comms/workflow/blueteam-owner-wants-imagery-flag-curves.md) — What the owner rejects and wants in blueteam.ee's look — never a text-only page; the flag's blue/black/white sections with curves; woven imagery
- [`.agent-fabric/memory/brand-comms/workflow/capture-handover-by-for-branch.md`](.agent-fabric/memory/brand-comms/workflow/capture-handover-by-for-branch.md) — When asking another role (flutter-dev, any capturer) for a screenshot or image for a deck, name a for/ branch in gzapp.decks as the landing place, never a design system or artifact page
- [`.agent-fabric/memory/brand-comms/workflow/consistency-check-after-freeze.md`](.agent-fabric/memory/brand-comms/workflow/consistency-check-after-freeze.md) — What a repository consistency check after a host freeze or reboot covers, per working copy, and how to keep it cheap
- [`.agent-fabric/memory/brand-comms/workflow/draining-memory-no-urls-or-host-paths.md`](.agent-fabric/memory/brand-comms/workflow/draining-memory-no-urls-or-host-paths.md) — Writing a memory that carries a roles_class — no claude.ai share URL, no host path, no [[link]] to a memory that does not drain
- [`.agent-fabric/memory/brand-comms/workflow/finding-in-one-language-check-the-other.md`](.agent-fabric/memory/brand-comms/workflow/finding-in-one-language-check-the-other.md) — When a language review finds a defect in one language, or a ruling changes one language, check the same span in every other language against the same rule before release
- [`.agent-fabric/memory/brand-comms/workflow/fleet-avatars-kept-current.md`](.agent-fabric/memory/brand-comms/workflow/fleet-avatars-kept-current.md) — Owner standing instruction 2026-10-16 — a new agent gets its avatar drawn as soon as it can be, and the fleet sheet is rebuilt after every draw
- [`.agent-fabric/memory/brand-comms/workflow/harness-neutral-strip-tokens-not-clauses.md`](.agent-fabric/memory/brand-comms/workflow/harness-neutral-strip-tokens-not-clauses.md) — When moving a fleet snippet from CLAUDE.md into AGENTS.md (ADR-054), remove only the Claude Code tokens; keep every harness-neutral clause around them.
- [`.agent-fabric/memory/brand-comms/workflow/job-end-disk-cleanup.md`](.agent-fabric/memory/brand-comms/workflow/job-end-disk-cleanup.md) — When a job ends, before fabric-jobs switch: measure and remove what only that job needed in your own account, and write what went into the job's evidence; where brand-comms' disk actually goes
- [`.agent-fabric/memory/brand-comms/workflow/live-publish-needs-owner-in-edge-hosting-session.md`](.agent-fabric/memory/brand-comms/workflow/live-publish-needs-owner-in-edge-hosting-session.md) — When asking edge-hosting to publish a site commit, expect the live upload to wait for the owner's word in edge-hosting's own session; a relayed "the owner asked" does not cover it
- [`.agent-fabric/memory/brand-comms/workflow/memory-filed-under-the-project-it-describes.md`](.agent-fabric/memory/brand-comms/workflow/memory-filed-under-the-project-it-describes.md) — Before saving a memory with a roles_class — file it in the memory directory of the project it is about, not the one the session stands in; each directory drains to its own project's corpus
- [`.agent-fabric/memory/brand-comms/workflow/memory-states-no-transient-state.md`](.agent-fabric/memory/brand-comms/workflow/memory-states-no-transient-state.md) — Writing or keeping a memory with a roles_class — no 'uncommitted', 'waits on the owner', 'open job' or open-PR work stated as done; point at the authority instead of copying its list; correct it the moment the state changes
- [`.agent-fabric/memory/brand-comms/workflow/owner-ruling-against-a-record-goes-into-a-record.md`](.agent-fabric/memory/brand-comms/workflow/owner-ruling-against-a-record-goes-into-a-record.md) — When the owner rules something an accepted brand decision record contradicts — propose the amending record in the same step, and every memory that carries the ruling quotes the record verbatim and is scoped to the surface the ruling covers
- [`.agent-fabric/memory/brand-comms/workflow/pr-paths-is-route-not-owner.md`](.agent-fabric/memory/brand-comms/workflow/pr-paths-is-route-not-owner.md) — arm.json pr_paths says a file reaches main by PR instead of direct, not which role owns it
- [`.agent-fabric/memory/brand-comms/workflow/publish-request-after-merges-settle.md`](.agent-fabric/memory/brand-comms/workflow/publish-request-after-merges-settle.md) — When asking edge-hosting to publish a site, wait until the owner's run of merges settles; if main moves after the request, send an update naming the new commit and its delta.
- [`.agent-fabric/memory/brand-comms/workflow/request-job-lands-in-senders-clone.md`](.agent-fabric/memory/brand-comms/workflow/request-job-lands-in-senders-clone.md) — Before starting a job queued from a REQUEST, check which project and working copy fabric-jobs filed it under: it follows the message's PROJECT, which names the sender's clone, not necessarily where the work is
- [`.agent-fabric/memory/brand-comms/workflow/request-job-project-is-the-senders.md`](.agent-fabric/memory/brand-comms/workflow/request-job-project-is-the-senders.md) — A REQUEST's intake job is filed under the sender's REPOSITORY, not where the work lands; re-point it before starting
- [`.agent-fabric/memory/brand-comms/workflow/third-party-names-from-their-own-pages.md`](.agent-fabric/memory/brand-comms/workflow/third-party-names-from-their-own-pages.md) — A partner's or venue's name on a brand surface — check it against the institution's own pages in each language; a name from memory can belong to a different site of the same institution

## recall

- [`../blueteam-fabric/identities/roles/brand-comms/recall.md`](../blueteam-fabric/identities/roles/brand-comms/recall.md) — Where brand-comms's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
