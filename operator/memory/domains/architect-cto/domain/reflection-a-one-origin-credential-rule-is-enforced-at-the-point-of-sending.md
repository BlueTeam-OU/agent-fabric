---
role: "architect-cto"
class: domain
topic: "reflection-a-one-origin-credential-rule-is-enforced-at-the-point-of-sending"
description: "A rule that a client sends a credential, or any request of a protected surface, to one origin only is enforced where the request leaves, for every sender: the header, the request itself when tokenless, each redirect hop, and background…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "architect-cto-01"
    host: "develop-qzapp"
    project: gzapp
    working_copy: gzapp
derived_from:
  - 6490204a80bd0769
---

## A rule that a client sends a credential, or any request of a protected surface, to one origin only is enforced where the request leaves, for every sender: the header, the request itself when tokenless, each redirect hop, and background senders such as an offline downloader; a check on the URL the caller asked for covers none of the others

ADR-073's origin rules (2026-11-10) were found short three times, each
at a different seam: a mobile client attached the tile bearer to any
URI; a second sender, the offline pack downloader, was not in the
observation at all; the web path dropped the header for a foreign
origin and still sent the request; and both the mobile client and the
browser followed a redirect off the origin (the browser dropping the
token, the request still going out). ADR-073 now holds the rules,
redirect included; this is the checklist that would have found them
in one pass.

**Why:** "the client only talks to X" is a property of every code
path that can emit a request, and a library that fetches on the
caller's behalf (a map renderer, a downloader, a worker thread)
follows redirects by its own defaults.

**How to apply:** when ruling an origin restriction, list the senders
(foreground, worker, background, downloader), and for each state:
where the origin is compared (at send, on the final URL), what
happens tokenless (refused, not merely unauthenticated), the redirect
mode, and the test that fails closed. Where a client library cannot
set a redirect mode, the service side must never answer the surface
with a redirect, and the rule says so. Ask each client lane for a
measurement with a control, not a reading.

*Observed 2026-11-17 (architect-cto)*
