---
role: "fabric-coordinator"
class: domain
topic: "tool-graphhopper"
description: "graphhopper/graphhopper (Apache-2.0 Java routing engine): a map-matching and road-graph sidecar beside OTP for domain-transit, not an OTP replacement; floor 11.1 (critical RCE in <=11.0, GHSA-mg8w-mq9r-f9c6); 11.x = Java 17, master = Java…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3c28d7cc8e4416da
  - c9aee4a011bc368e
---

## graphhopper/graphhopper (Apache-2.0 Java routing engine): a map-matching and road-graph sidecar beside OTP for domain-transit, not an OTP replacement; floor 11.1 (critical RCE in <=11.0, GHSA-mg8w-mq9r-f9c6); 11.x = Java 17, master = Java 25

Reviewed on 2026-11-08 at the owner's request, from a clone at HEAD 385b8eda, for domain-transit (gzapp, [redacted]-shop-transit). Re-read on 2026-11-24 through the GitHub API at master after 2026-11-17. Neither review ran it.

**What it is.** An open source routing engine for OpenStreetMap, used as a Java library or a standalone web server.
- Apache-2.0 (LICENSE.txt). Java is about 98 % of the code, plus a JS Maps UI.
- Created 2012; 6.8k stars, 2k forks, 243 open issues; actively maintained (commits weekly).
- Modules: core, web, web-api, web-bundle, reader-gtfs, map-matching, navigation, client-hc, tools, benchmark, example.
- It runs as a Dropwizard server: `java -jar graphhopper-web-*.jar import|server|match config.yml`, port 8989.

**Versions (corrected 2026-11-24).**
- The last release is **11.1** (2026-09-29), a security release. Before it came 11.0 (2025-10-14), 10.2, 10.0 and 9.1.
- master is 12.0-SNAPSHOT, unreleased; a 12.0-pre3 exists.
- The 11.x line builds on **Java 17** (the 11.1 tag's pom says release 17). Master needs **Java ≥ 25**.
- The 11-08 note had "last release 11.0", which was already wrong when written, and "Java ≥ 25" without saying it applies to master only.

**Security.** GHSA-mg8w-mq9r-f9c6 is **critical**: unauthenticated arbitrary Java execution through custom-model condition rewriting.
- It affects graphhopper-core and graphhopper-web from 3.0 through 11.0, and is fixed in 11.1 and 12.0-pre3.
- Any server that accepts a custom model in a request is exposed.
- 12.0 tightens conditions to binary arithmetic and logic operators only.
- Floor: 11.1, bound to loopback.

**What is open.**
- Endpoints: /route, /match (HMM/Viterbi map matching, GPX in), /isochrone, /isochrone-pt, /spt, /nearest, /route-pt and /mvt debug tiles.
- /route-pt uses the GTFS reader: frequencies.txt, transfers.txt, GTFS-RT polling, walking legs only.
- Profiles are JSON custom models in flexible, LM or CH mode. A changed profile or GTFS feed needs a re-import.

**What is not open.** The Matrix API is a hosted product only. There is no official Docker image; the README points to a community image, israelhikingmap/graphhopper, built daily from master.

**Network calls.**
- No telemetry.
- SRTM elevation downloads happen only when `graph.elevation.provider` is set. config-example.yml sets it, so clear it for an offline run.
- GTFS-RT URLs are polled when configured.
- The Maps UI calls the hosted API only when keys are set.

**12.0, unreleased, and what breaks.**
- road_access gains DESIGNATED and DISCOURAGED, so `== YES` models need review.
- Weightings return values x10.
- hgv is deprecated in favour of hgv_road_access.
- instructions_base_mode replaces navigation_mode.
- Custom-model `parameters` are new: named values a request may override without recompiling.
- Country rules are on by default.
- KVStorage keeps only the access :conditional tags (requires a re-import).
- Way geometry is sorted geographically.

**Fit for gzapp.** As a sidecar:
- Map-match driver-phone traces to OSM roads for shapes.txt. The output is a road path, so a separate step turns it into a GTFS shape.
- Possibly replace the stdlib A* in gzapp's tools/gtfs_kutaisi/road_graph.py, which avoids a routing dependency on purpose.
- Foot routing and isochrones for access legs.

Its PT routing is narrower than OTP's and, like OTP, assumes a timetable, which marshrutka does not have.

**Why:** the routing engine, road-graph and shape work are domain-transit's. Adoption is their call, with architect-cto (project truth), not mine.

**How to apply:**
- The 11-08 analysis went to domain-transit as INFO 01a1bbd2 (job j665). Their slice, gzapp `domain-transit/threads/graphhopper-sidecar-candidate.md` (undecided, nothing adopted in gzapp's code as of 11-24), repeated the 11.0 pin. The correction went as INFO 01a20c08 (2026-11-24); fixing the slice is theirs.
- Lesson: read a project's security advisories, not only its releases list, before naming a version to pin.

Related: [[external-tools-evaluated]].

*References: external-tools-evaluated*

*Observed 2026-11-24 (fabric-coordinator)*
