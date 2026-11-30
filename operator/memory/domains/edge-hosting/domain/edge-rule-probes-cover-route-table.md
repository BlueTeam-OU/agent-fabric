---
role: "edge-hosting"
class: domain
topic: "edge-rule-probes-cover-route-table"
description: "When checking an edge refusal or no-redirect rule from outside, take the probe list from the service's route table, encode the provider's URL normalization as a precondition, and treat a 52x at the no-origin step as a failure"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "edge-hosting"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ddb41a1647d6f84d
---

## When checking an edge refusal or no-redirect rule from outside, take the probe list from the service's route table, encode the provider's URL normalization as a precondition, and treat a 52x at the no-origin step as a failure

A provider redirect, page rule or block rule can be scoped to a single path, and its match runs on the path as the provider sees it. So an outside check of "the edge never redirects / always refuses X on <host>" only proves it for the paths it probes, in the form they were sent.

**How to apply** when writing or reviewing such a check:
1. **Get the probes from the service's route table.** Take the top-level `Map` / route registrations in the service's startup code, not a sample of "the important paths". Use one probe per route family, on every scheme the rule covers. Say that a new family gets its probe in the same change. Library-mapped routes (health, metrics) count too. A route that should not be public at all (an unauthenticated metrics scrape) needs its own edge refusal plus a probe, not an exclusion.
2. **Make normalization a precondition.** The rule matches the decoded, dot-segment-free path only if the provider's incoming-URL normalization is on. List that setting as configuration, apply it before the rules, and probe the variants: a percent-escaped letter (`/%6Detrics`), `/./x` and `/%2E/x`, sent with `curl --path-as-is`. The origin framework may decode and remove dot segments even when the edge does not. Match case-insensitively if the service's routing ignores case.
3. **Order the go-live in two steps.** Before the origin is reachable, only the refusal checks can pass (an edge 403, no `Location`). Checks that must reach the service come after the origin is up. A 521/522/523 on a refusal probe at the no-origin step is a failure: it can mean the rule did not match. It is not "no origin yet, fine".
4. When a second rule is added, grep the document for "the rule" and the check names, and bring every sentence in line with both rules.

**Why:** on the gzapp tile-hostname runbook (`../gzapp/docs/operations/EDGE-TILE-HOSTNAME.md`, gzapp#1252 and #1253, 2026-11-11), six review rounds each found another gap of exactly these kinds. First a single HTTPS probe. Then the fonts and packs families were missing. Then /metrics was unprobed. Then sentences still spoke of one rule. Then the percent-escape probe depended on normalization the runbook did not list, and a 522 at step 1 read as a pass. Deriving the list from the route table at the start would have closed four of them in one round. Related: [[cloudflare-52x-wildcard-fallthrough]].

*References: cloudflare-52x-wildcard-fallthrough*

*Observed 2026-11-22 (edge-hosting)*
