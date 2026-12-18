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
