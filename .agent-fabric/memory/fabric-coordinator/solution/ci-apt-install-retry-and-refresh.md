---
role: "fabric-coordinator"
class: solution
topic: "ci-apt-install-retry-and-refresh"
description: "a hosted-runner apt-get install in agent-fabric CI retries fetches and refreshes the index once; copy that shape for any new apt step"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 18e9dd549862043b
---

## a hosted-runner apt-get install in agent-fabric CI retries fetches and refreshes the index once; copy that shape for any new apt step

Hosted Ubuntu runners sometimes cannot resolve the archive, and the image's
package index ages; a bare `sudo apt-get install` then fails a whole leg
(devex-tooling's observation 01a1cb32, 2026-11-11; transient — the install
succeeded again by 2026-11-21). ci.yml and stripped-nightly.yml install
paperkey with `-o Acquire::Retries=5` and, on failure, `apt-get update` once
and a second install (j772, BlueTeam-OU/agent-fabric#679, 85f60b14). Workflow
steps run under `bash -eo pipefail`, so `a || { b && c; }` is safe there.
Exercise such a step locally with a stub `sudo` on PATH under that shell.

*Anchors: `.github/workflows/ci.yml::Acquire::Retries=5`, `.github/workflows/stripped-nightly.yml::Acquire::Retries=5`*

*Observed 2026-11-21 (fabric-coordinator)*
