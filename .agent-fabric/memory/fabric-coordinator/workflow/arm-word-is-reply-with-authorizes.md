---
role: "fabric-coordinator"
class: workflow
topic: "arm-word-is-reply-with-authorizes"
description: "giving a contributor the arm word below the minimum — a REPLY or DECISION TO the PR's owner carrying AUTHORIZES: <owner/repo>#N@<head>, never a REQUEST"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d039bcfc2258d472
---

## giving a contributor the arm word below the minimum — a REPLY or DECISION TO the PR's owner carrying AUTHORIZES: <owner/repo>#N@<head>, never a REQUEST

`fabric-pr arm` reads an authority's word below the minimum only from a
DECISION or REPLY sent TO the PR's owner by a running holder of the arming
role, with `AUTHORIZES: BlueTeam-OU/agent-fabric#<n>@<head sha>` as a HEADER field, made by
`gzcoord-compose REPLY --authorizes <owner/repo>#<n>@<sha>`; the same line in the body is refused ("no AUTHORIZES line").
A REQUEST carrying the same words is refused as the authorization
(2026-12-08, #822: python-dev-04 had to bounce my REQUEST 01a255b2 back;
then my REPLY 01a255bc-6b80 with it in the body; 01a255bd-c0b3, composed with --authorizes, is the shape). Pin the head in the line so a moved
head lapses the word. Related: [[arming-prs]].

*References: arming-prs*

*Observed 2026-12-08 (fabric-coordinator)*
