---
role: "fabric-coordinator"
class: rationale
topic: "city-name-withheld-only-in-gzapp"
description: "The owner, 2026-11-19: gzapp's corpus is about the app and stays city-neutral everywhere; other projects' corpora may name a city or the country (Georgia) when the memory is about a situation there; the assembler has no scope for that yet"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4dd36e5fecbe3d07
---

## The owner, 2026-11-19: gzapp's corpus is about the app and stays city-neutral everywhere; other projects' corpora may name a city or the country (Georgia) when the memory is about a situation there; the assembler has no scope for that yet

The owner's ruling on 2026-11-19, given during the gzapi.brand half of the drain of 2026-11-17 (j963): "gzapi.brand could use Kutaisi". Then: "while gzapp repo is about the app and must be valid everywhere, the others can be that have memory about specific situation in a city".

What prompted it: gzapp's `.agent-fabric/hygiene.json` lists `\bkutaisi\b` ("city name", no scope), and `load_hygiene_patterns` applies every project's list to every project's slices. So brand-comms' rationale slice on gzapi.brand decision 0003 (the site names the city only) was redacted down to "[redacted] only". That decision record names the city verbatim on gzapi.brand's main. The slice was held back from gzapi.brand's drain commit 69cc25e, and the next drain harvests it again.

The gap: `"scope": "others"` (the only scope) allows a name only in the listing project's own slices and withholds it everywhere else, which is the reverse of this ruling. Tested in scratch on 2026-11-19: moving the entry into a gzapi.brand list with scope "others" lets gzapi.brand say it but still redacts it in gzapp, agent-fabric and every other project.

**Why:** gzapp is the app, valid wherever it runs, so its knowledge must not tie it to one city. A brand, site or transit project's memory may be about a real place.

**How to apply:** the fix is a new scope, an entry that holds only in its own project's slices (e.g. `"scope": "own"`), set on gzapp's city entry, in assembler and lint alike, with an ADR-013/014 amendment. The code is python-dev's entry (tools/fabric Python). The owner extended the ruling on 2026-11-19 to gzapp's "georgia" (country name) entry: it takes the same scope. Related: [[drain-hold-is-per-bundle]], [[drain-project-half-excludes-coordinator-bundle]].

**Status 2026-11-21:** built on python-dev-02's branch `develop-qzapp/python-dev-02/feat/j173-hygiene-scope-own-an-entry-that` (their tests c20e28cc; layout.py 1f797122 and ADR-013 amendment 2026-11-21 d915ccce committed by fabric-coordinator, layout.py being never-list). They open, review and arm (REQUEST 01a1fc96). Set `"scope": "own"` on gzapp's city and country entries only after that PR is merged AND `fabric-ctl all upgrade fabric` has run: older code raises HygieneError on an unknown scope and stops every drain and lint. The gzapp change is a commit in gzapp's `.agent-fabric/hygiene.json` (j987).

**Status 2026-11-21 (later):** #672 merged, fleet upgraded to 288ccee4. The gzapp commit must move `.agent-fabric/fabric-ref` too: gzapp's ban-checks lints at the pinned fabric (45628272 then), which raises HygieneError on "own" (verified, exit 1); at 288ccee4 the CI-like lint (fabric checkout with no sibling projects) is clean. Read-back via load_hygiene_patterns: gzapp withholds both names, gzapi.brand and agent-fabric project slices do not, a domain slice (no project) keeps every entry. The edit sits uncommitted in ~/projects/gzapp-j987-hygiene-scope-own; job j1016 commits it (the job guard refused the commit from j987's session).

*References: drain-hold-is-per-bundle, drain-project-half-excludes-coordinator-bundle*

*Observed 2026-11-21 (fabric-coordinator)*
