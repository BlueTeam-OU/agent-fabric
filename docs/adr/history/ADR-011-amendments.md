# ADR-011 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-16 — A project's CI reads the operator at a pinned operator-ref

gzapp#1329 bound a role created after ADR-045 step D (`platform-ops`) in gzapp's
taxonomy. gzapp's required ban-checks went red: its CI checks the engine out at
`fabric-ref` 265b0dcd2 (2026-12-07, before step D), whose catalogue has no such role.
Moving the pin does not help: after step D the engine holds no catalogue, and the
lint finds the operator only through `AGENT_FABRIC_OPERATOR` or the login's own clone,
neither of which a runner has. Every managed project whose CI runs the fabric's guards was pinned before step D
(blueteam.legal's pin is after it, but it runs no CI), so the next drain, whose indexes
link into the operator, would have turned each project's check red the same way.
Read-back: the lint of gzapp#1329's head against engine main with the operator
present has no platform-ops finding; what remains is index drift the 2026-12-14
drain's gzapp half re-renders.

The owner chose, 2026-12-16, between this and a lint that skips the operator-dependent
checks where no operator is present ("A"), and a fine-grained token over a GitHub App
("Fine-grained token"); the owner created the token and set it as gzapp's secret
`BLUETEAM_FABRIC_READ_TOKEN` the same day, then moved it (the owner: "organization level so only
one to manage") to an organisation secret in gzapi-org and in BlueTeam-OU, available to private
repositories, and removed gzapp's repository copy; read back by name at 13:16Z.

The same day, the blind review of the amendment found that rules 6 and 7 could not both hold for a
public project (InterWeave, agent-fabric-fleetdeck): rule 7 keeps the token from it. Rule 9 gives it the
engine's own arrangement instead (`AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE`, ADR-045).

### Amendment 2026-12-21 — A public project's own tool rules come from the operator through a deploy key

InterWeave's `scan_semantic_collisions` and `check_guards_are_wired` read their
configuration, `collisions.json` and `guards.json`, from
`projects/interweave/integration/gh/` (InterWeave#918). After ADR-045 step D
only the operator holds that directory, and rule 9 gives a public project's CI
no operator: run against the engine's `main` with no operator present, both
guards exit 2 naming the missing file (read back 2026-12-21 by
operator-fabric-h2), so InterWeave's `fabric-ref` cannot move past the last
engine commit that kept the tree. Rule 9's marker would not help: those guards
are not operator-data checks that can say "unchecked", they are the project's
own guards, and skipping them would leave them gating nothing in CI.

The owner chose, 2026-12-21, among three: an in-repository copy of the two
files under the project's `.agent-fabric/`, fenced at the keyboard only, since
InterWeave's CI runs no `.agent-fabric/` tripwire; rule 9's marker, the
guards skipped in CI; and a read of the operator through a credential, removed
before the branch's code runs, as agent-fabric's own CI does under ADR-045
rule 7. The owner took the third. Rule 7's organisation token stays private
repositories' only: a public project gets a deploy key of its own, so that
withdrawing one project's reach withdraws no other's, and its checkout is
sparse to the project's own rule files, which hold nothing private.

### Amendment 2026-12-23 — A public project's tool rules never reach a job that runs branch code

Rule 9 said the operator's checkout is removed by the step that reads it,
before any of the branch's code runs in that job. That protects the copy on
disk, not the key: a secret a job references is handed to that job's runner
for the whole job, so a later step of the same job (the branch's tools, a
dependency's build script) could still read it. devex-tooling built
InterWeave's read the stricter way (BlueTeam-OU/InterWeave#956, merged
2026-12-22): one job alone references the deploy key and runs nothing of the
branch; it hands the two files on as job outputs, never an artifact, since a
public repository's artifacts are downloadable; and because an output is
printed wherever a later job expands it, each file travels encrypted under a
second secret that unlocks the rules alone. Both secrets were set on
2026-12-22. Read back on InterWeave main, run 51174701156 at fabric-ref
1c9ee436c: `scan_semantic_collisions` and `check_guards_are_wired` ran and
passed. The owner's choice of 2026-12-21, a read through a credential the
branch's code never reaches, stands; this states how it is kept.

### Amendment 2026-12-25 — The key the rules travel under is rotated with the deploy key

InterWeave's guard jobs hold `OPERATOR_RULES_KEY` while they run the branch's
code, so the key keeps the rule files from the run's public log and not from
the fleet's own branches: a branch could copy it out, and a copy decrypts every
later run's log until the key changes. Rounds 3 and 4 of #956's review raised it
as a risk, not a finding, and devex-tooling left it to this role to decide. Rule
9 now says the owner rotates it with the deploy key, and at once when a branch
is suspected of reading it out or a login that pushes to the project is
withdrawn; §6 says the content stays off the log only until then.
