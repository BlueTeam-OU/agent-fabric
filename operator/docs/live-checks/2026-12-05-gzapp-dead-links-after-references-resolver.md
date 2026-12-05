# gzapp's committed corpus: dead links before and after the References resolver (2026-12-05, j680)

**Measured by:** fabric-coordinator as `user` on develop-qzapp. The
gzapp corpus is a detached worktree of gzapp `origin/main` at
`5c2d3e024`, where `.agent-fabric/memory` was last changed in
`98973e0cd`.
**Decides:** ADR-014 §5 rule 11 (A 2026-12-03) holds on the corpus that
prompted it. A bare `ADR-NNN` in *References* is now read as the
slice's own repository's decision record, and a pull request or a path
is no link. What lint still reports is real dead memory links, which are
j1257's to fix at source or by re-harvest. No `[[ADR-NNN]]` form needed
a resolver of its own.

## How

Both runs used the same command and the same gzapp tree:

```sh
AGENT_FABRIC_ROOT=<root> python3 <root>/tools/fabric/lint.py --fabric <root> \
  --no-siblings --working-copy gzapp=<gzapp worktree>
```

- **Control:** `<root>` is agent-fabric at `050a68728^1`, main just
  before #780 (j182, `assembler/links.py` resolves a References entry by
  its kind).
- **Test:** `<root>` is agent-fabric `origin/main` at `050a68728`,
  which is #780 merged.

Counted from lint's `links to no slice its reader has` warnings on
`gzapp:` slices:

| | slices warned | dead links | why |
|---|---|---|---|
| control (before #780) | 141 | 195 | 193 no such topic, 2 other corpus |
| test (main, #780) | 95 | 103 | 101 no such topic, 2 other corpus |

- 92 links fewer. ADR-014's amendment row expected exactly this: "92
  of 195 dead rows were such citations, 71 of them gzapp's own records".
- 0 rows with the why `no such record`. Every bare `ADR-NNN` that
  gzapp's slices cite resolves against gzapp's `docs/adr/`.
- One remaining target contains `adr-`:
  `[[adr-078-journey-call-sign-open-items]]` in
  `architect-cto/workflow/active-contract-member-needs-dto-in-same-pr.md`.
  It is a memory topic named after a record, not a citation, and it is
  correctly counted as dead.
- 103 matches the count j1257 was opened with, at the same gzapp
  commit, so j1257 starts from this list.

## Not this job's

The corpus lint run also gave 20 findings, and they were identical in
both runs. Every one is a gzapp `<role>/INDEX.md` that does not list, or
mis-describes, a field slice added under `memory/domains/` since gzapp
was last assembled. That is index drift, which the next gzapp
assemble fixes (j1177, the 2026-11-29 drain's gzapp half; j740).
