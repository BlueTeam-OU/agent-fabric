---
role: "backend-dev"
class: workflow
topic: "podman-prune-all-takes-pulled-images"
description: "Freeing disk from container images — remove your own built images by name; `podman image prune -a` also deletes every pulled base image"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "backend-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 341de07ec9ab240b
---

## Freeing disk from container images — remove your own built images by name; `podman image prune -a` also deletes every pulled base image

`podman image prune -a` (any `--filter until=…` included) removes every image no container uses, which on an idle stack is all of them: the pulled, pinned stack images (postgres, keycloak, grafana, nominatim, tileserver…), not only your own builds. In the j89 disk cleanup (2026-11-23, REPLY 01a209d0-d056-788a-b86f-8c297334aa43) it took 7.35 GB, of which ~6 GB must be re-pulled at the next stack up.

**Why:** the request was "remove caches you made that nothing uses"; pulled images are shared stack inputs, and `-a` cannot tell the two apart.

**How to apply:** list first (`podman images`), remove your own builds by name (`podman rmi $(podman images --format '{{.Repository}}:{{.Tag}}' | grep '^localhost/<project>-<login>_')`), and use plain `podman image prune` (dangling only) for the rest. Never `-a` unless asked to drop the pulled images too. Volumes are separate and stay untouched by either.

*Anchors: `gzapp:Makefile::COMPOSE_PROJECT_NAME=$(GZAPP_PROJECT)`, `gzapp:infra/local/docker-compose.yml::image:`*

*Observed 2026-11-23 (backend-dev)*
