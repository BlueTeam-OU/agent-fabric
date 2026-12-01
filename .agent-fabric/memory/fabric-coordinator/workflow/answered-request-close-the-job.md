---
role: "fabric-coordinator"
class: workflow
topic: "answered-request-close-the-job"
description: "a REQUEST answered by a \"no + routes\" REPLY leaves its job active; close it the same turn"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 03230ffa06529a3f
  - 5e5c7bfda941df3f
  - e0722be8a0d09591
---

## a REQUEST answered by a "no + routes" REPLY leaves its job active; close it the same turn

j426 (REQUEST 01a17c3c, a shell into interweave-deploy) was answered on 2026-10-27 with REPLY 01a17c3d, a no with the reason and two other routes, and the requester took one of them (REPLY 01a17c40). The job stayed active anyway and opened a fresh session on 2026-10-30 that had nothing left to do.

**Why:** the acceptance allowed "or a no, with the reason", so that REPLY was the whole delivery. A reply is not a commit, though, so nothing moved the job.

**How to apply:** when a REPLY is the deliverable, run `fabric-jobs done <id> --no-artifact "<reply ids, what was decided>"` in the same turn. Before starting any job that came from a request, read its thread (`fabric-history --thread <id> --full`), because it may already have been answered.

**Second instance, 2026-11-10 (j743).** An AUTHORIZES REPLY (01a1c4a3) to python-dev's REQUEST for #547 was the whole delivery. The job was left `blocked on pr:BlueTeam-OU/agent-fabric#547` instead of being closed. When the PR merged, the blocker cleared and the job came back as active in a fresh session with nothing to do. An AUTHORIZES REPLY is delivered once it is sent: close the job then (`fabric-jobs done <id> --no-artifact "AUTHORIZES <reply id> for #N@sha"`). Never block it on the PR, which belongs to the requester.


**Third instance, 2026-11-25 (j1092).** AUTHORIZES REPLY 01a20f92 for #702@61bd112d was sent 11-24, and the job was blocked with free text ("python-dev-02 arms; done when #702 merges") instead of being closed. #702 merged 2026-11-24 22:00 (4b138571), and a fresh session was launched for it on 11-25 with nothing to do. The rule above held; it was simply not followed. Close the job in the same turn as the AUTHORIZES send.

**Fourth instance, 2026-11-25 (j1093).** REPLY 01a2118b ("no word needed, min 1") answered python-dev-04's #704 REQUEST at 07:11. The job was blocked with "done when #704 merges"; #704 merged a minute later (22ac9d2f) and a fresh session launched on it that evening. That makes four times. The fix belongs in the tool, not in more discipline: a REPLY to a request job should offer to close that job. Raise it as a fabric-jobs change rather than writing this note again.

*Anchors: `tools/fabric/jobs.py::--no-artifact`*

*Observed 2026-11-25 (fabric-coordinator)*
