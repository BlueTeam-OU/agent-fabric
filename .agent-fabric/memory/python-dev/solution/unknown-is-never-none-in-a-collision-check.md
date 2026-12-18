---
role: "python-dev"
class: solution
topic: "unknown-is-never-none-in-a-collision-check"
description: "A finding-label collision check fails closed: only Finding labels are held, a row with no string body refuses, producers must number past taken labels"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0bd7df67cdf76a84
---

## A finding-label collision check fails closed: only Finding labels are held, a row with no string body refuses, producers must number past taken labels

`label_collision_refusal` holds only `Finding:` labels, from every marked review of any account; `Judgement:` may name old labels; a row with no string body refuses (unknown, never "none"); a report raising no finding asks GitHub nothing.
- Producers must number past taken labels or the refusal blocks them (the Codex producer's label start now covers re-review; the Claude re-review brief still carries no next label: the coordinator's).
- Fixtures: a PR with no reviews must answer `[]`, not a 404 (the check fails closed on an unreadable list).
- Traps: corpus lint refuses a managed project's name in comments; my first two mutants survived until I added a non-marker review whose Finding line starts a line and a two-twins case; a gzcoord-compose skeleton's body goes under the empty REPLY: heading.
- A security-boundary file under 8 work commits arms only on the coordinator's AUTHORIZES. Full-suite reds on a loaded host that pass alone: compare with the first run before blaming the change.

*Anchors: `tools/fabric/github/post_review.py::label_collision_refusal`, `tools/fabric/review_codex.py::label_start`*

*Observed 2026-12-13 (python-dev)*
