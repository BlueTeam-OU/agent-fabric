---
role: "web-dev"
class: domain
topic: "fetch-redirect-error-not-manual"
description: "When a browser fetch must never follow a 3xx (a credential mint, a token exchange): use redirect \"error\", not \"manual\", and send its TypeError down the same failure path as a non-ok status"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "web-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a9a712c57c604b70
---

## When a browser fetch must never follow a 3xx (a credential mint, a token exchange): use redirect "error", not "manual", and send its TypeError down the same failure path as a non-ok status

By default `fetch` follows redirects without telling you. For a request
that carries a credential or brings one back, following a redirect sends
it to a host you never named.

- `redirect: "error"` makes fetch reject with a **TypeError**. You never
  get a Response, so an `if (!response.ok)` check never runs. The
  caller's rejection handler must treat this TypeError as a failed
  request: no token stored, the unavailable state shown, no retry loop.
  Test it by mocking fetch to reject with a TypeError, not with a 3xx
  Response.
- `redirect: "manual"` resolves with an opaque-redirect response, status
  0. A `!ok` check refuses it only because 0 happens not to be ok. A
  refusal that rests on that accident is not a rule.

**How to apply:** for each fetch that mints or exchanges a credential,
set `redirect: "error"`. grep for every call site of that fetch, not
only the one you were pointed at. Add one test that the option is sent,
and one test that the TypeError takes the failure path with exactly one
request made.

Verified on gzapi-org/gzapp origin/main, 2026-11-17:
packages/web-shared/src/map/tileToken.ts mint() (its comment records the
same reasoning for that call site). Decision: gzapp ADR-073 §5 rule 15.

Sources (GZCoord): 01a1ca95-170d-7019-9373-68581e0f29c2,
01a1caa3-747e-7a5a-b1fc-53ca937966d3.

*Observed 2026-11-17 (web-dev)*
