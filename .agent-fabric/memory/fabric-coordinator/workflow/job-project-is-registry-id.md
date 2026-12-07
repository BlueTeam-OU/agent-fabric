---
role: "fabric-coordinator"
class: workflow
topic: "job-project-is-registry-id"
description: "fabric-jobs add --project takes a registry id; a project's old id (renamed_from) resolves to its current one, a GitHub repo name that is no id does not"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4fe245c05ba53e38
  - a3dc19a63d28f40b
---

## fabric-jobs add --project takes a registry id; a project's old id (renamed_from) resolves to its current one, a GitHub repo name that is no id does not

`fabric-jobs add --project` takes a project id from projects/registry.json, not a
GitHub repository name. On 2026-11-01 (j530) the deck's repo name was not its id, and a
job added with it found no working copy. Fix such a row with
`fabric-jobs project <job> <id> --working-copy <checkout>`.

Since 2026-12-04 (agent-fabric #779, j1264) the deck's id is `agent-fabric-fleetdeck`,
and `renamed_from: ["herdr"]` makes the old id resolve wherever an id is read
(workingcopy.canonical_project, ADR-002 §5 rule 10). A new row is written with
the current id. A repository name that is no project's id or old id is still
refused or unmatched.

*Anchors: `tools/fabric/workingcopy.py::def canonical_project`*

*Observed 2026-12-04 (fabric-coordinator)*
