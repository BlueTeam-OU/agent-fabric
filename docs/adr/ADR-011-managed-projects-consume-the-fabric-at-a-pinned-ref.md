# ADR-011 — Managed projects consume the fabric at a pinned ref

**Date:** 2026-09-18
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #51 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** fabric-coordinator, after the CEO's challenge of 2026-09-18 ("all time the same error … did you learn?"); the pin in gzapp's CI landed there (gzapp#854, gzapp#857)
**Scope:** `<working copy>/.agent-fabric/fabric-ref` in every managed project and `.agent-fabric/operator-ref` in every private one and in a public one whose CI reads its own tool rules from the operator (rule 9); the checkout step of a project's CI that runs the fabric's guards; the order in which a drain lands (memory/README.md, "Landing a drain"); `fabric_ref_findings` in tools/fabric/lint.py
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

A managed project's CI runs this repository's guards and its corpus lint,
which reads two repositories at once: the project's `.agent-fabric/`
indexes and the fabric's domain slices. The order of a drain's landing is
forced — a project index listing a slice not yet on fabric `main` is a
finding — so the fabric commit goes first, and until the project's index
pull request merges, the project's check sees a fabric that moved under
it. Four times on 2026-09-18 a gzapp required check went red because
agent-fabric `main` moved under an unpinned checkout; the last came after
the landing order had been written down and the window called "minutes".
Sequencing shortens the window; it never closes it.

## 2. Decision

A managed project consumes the fabric **at a pinned commit**. The project
holds `.agent-fabric/fabric-ref` — one line, the full commit id the
project's indexes were assembled against — and a project whose CI runs
the fabric's guards checks out that commit, never the fabric's default
branch. A fabric change reaches the project's check only when the ref
moves, in the pull request that carries the matching indexes; a fabric
defect stops the fabric's CI rather than the project's.

Until the pin is live on a project's `main`, a fabric push that changes
what that project's index must list is held: it waits for an empty merge
queue and goes out with the index pull request in the same minute.

Since ADR-045 step D the engine holds no instance data: the role
catalogue, the domain slices a project's indexes link and the policies the
guards read live in the operator repository, which is private. A private
project whose CI runs the fabric's guards therefore also checks out the operator,
read-only, **at a second pin**: `.agent-fabric/operator-ref`, the operator
commit the project's indexes and taxonomy were checked against. It reads
it with a fine-grained token that can only read that one repository,
held as an organisation secret, and names the checkout to the
guards through `AGENT_FABRIC_OPERATOR`. Without the operator, the engine's
lint cannot tell a role it does not know from one it cannot see.

## 3. Alternatives Considered

- **Sequencing alone** — push the fabric, open and arm the project PRs
  in the same breath. Tried; a queue run landed inside the
  window anyway. It stays as the landing order, not as the protection.
- **Reverse the order** (project first). Not possible: the project's
  index would list slices not yet on fabric `main`, the same finding.

## 4. Rationale

A project must not be broken by a repository it does not control moving
on its own schedule. Pinning makes the fabric a dependency the project
upgrades deliberately, in a reviewable diff that carries both the new ref
and the indexes that match it.

## 5. Binding Rules

1. `.agent-fabric/fabric-ref`, when present, is exactly one line ending in
   a newline, a full lowercase 40-hex commit id;
   `tools/fabric/lint.py` (`fabric_ref_findings`) refuses anything else.
2. A project whose CI runs the fabric's guards checks out the commit
   `fabric-ref` names, never the fabric's default branch.
3. Landing a drain: the domain and shared slices land first, in the
   operator repository since ADR-045 step D; then, on each project's
   drain branch, `fabric-ref` is written with the engine's `origin/main`
   (`git -C agent-fabric rev-parse origin/main >
   <wc>/.agent-fabric/fabric-ref`), on a private project's also
   `operator-ref` with the operator's (rules 6, 8), and on a public one
   only when rule 9 gives it one, and the project pull requests are
   opened and armed at once.
4. The ref moves only in a project pull request that carries the indexes
   matching it.
5. While a project's CI has not pinned the ref, a fabric push that changes
   what that project's index must list waits for the project's merge queue
   to be empty and goes out with the index PR in the same minute; a queue
   holding one longer is said on the relay.
6. A private project whose CI checks out an engine commit at or after
   ADR-045 step D, pinned or not, also holds `.agent-fabric/operator-ref`, in
   rule 1's shape, naming an operator commit; the project's CI reader
   refuses another shape, and no fabric lint checks the file yet. Its CI checks the operator repository
   out at that commit, beside the engine and outside the project's tree,
   with the organisation secret `BLUETEAM_FABRIC_READ_TOKEN` (rule 7), never persisting
   the credential, and runs every fabric guard with
   `AGENT_FABRIC_OPERATOR` and `AGENT_FABRIC_OPERATOR_GIT` naming that
   checkout and `AGENT_FABRIC_OPERATOR_REF=HEAD`. The checkout leaves the
   workspace before the project's own guards run, as the engine's does.
7. The token is a fine-grained personal access token with Contents
   read-only on the operator repository alone. The owner creates it and
   holds one copy per GitHub organisation that has managed projects, as
   an organisation secret available to private repositories only, never
   to a public one, whose CI logs would publish what the guards print
   from the operator (a public project's own reach is rule 9's deploy key); a repository secret of the same name would shadow
   it, so none is kept. Where Dependabot pull requests run the fabric's
   guards, it is also a Dependabot secret. The owner rotates it before it
   expires. It never enters an agent's store, a committed file or a
   message.
8. `operator-ref` moves with `fabric-ref` under rules 3 and 4: a drain
   writes both on a private project's branch, and on a public project's
   that holds `operator-ref` under rule 9, the operator commit being the one its operator half
   landed at, and a change to a project's taxonomy that names a role the
   pinned operator does not know moves `operator-ref` in the same pull
   request.
9. A public project's CI never names the operator to the fabric's guards
   and never holds the organisation token (rule 7): it runs them with
   `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`, as the engine's own CI does
   (ADR-045), so a check that reads operator data says it is unchecked
   instead of failing; those checks of its corpus run in agent sessions,
   where the operator is present, until the operator repository's CI
   covers that corpus. Its own tool rules are the exception:
   the files of `projects/<id>/integration/gh/` its guards
   read as their configuration (InterWeave's `collisions.json` and
   `guards.json`), which describe the project's own tree. For those the
   project holds `operator-ref` (rules 1, 8) and its CI reads the
   operator through a read-only deploy key of the operator repository,
   one key per project, created and rotated by the owner. Unlike
   ADR-045 rule 7's token, the key never reaches a job that runs any of
   the branch's code: a secret a job references is handed to that job's
   runner for the whole job, so removing a checkout only removes the copy
   on disk, and a later step of the same job could still read the key.
   One job alone references it, runs nothing of the branch and installs
   nothing; it checks out the pin's one file and the operator at that
   commit, sparse to `projects/<id>/integration/gh/`, never persisting
   the credential, and hands the files the guards name to the guard jobs
   as job outputs, never as an artifact (an artifact of a public
   repository is downloadable). An output is printed wherever a later job
   expands it, so it carries only ciphertext, encrypted under a second
   secret that unlocks those files alone; the guard jobs hold that
   second key, decrypt the files outside the workspace and hand them to
   the guards through their own settings (`AGENT_FABRIC_COLLISIONS_CONFIG`,
   `AGENT_FABRIC_GUARDS_CONFIG`). The guard jobs run the branch's code,
   so the second key keeps the files from the public log, not from the
   fleet's own branches, which could copy it out, and a key copied once
   decrypts every later run's log: the owner rotates it with the deploy
   key, and at once when a branch is suspected of reading it out or a
   login that pushes to the project is withdrawn. Both secrets are the project's
   repository secrets, and Dependabot secrets too where Dependabot's
   pull requests run those guards. Nothing else of the operator leaves
   the reading job. A run without either key, a fork's pull request
   among them, fails those guards and says why; it never passes them
   unseen. InterWeave's `operator-rules` job is the reference
   (BlueTeam-OU/InterWeave#956).

## 6. Consequences

- With the pin live, a fabric push is free of the project's queue.
- A project lags the fabric by design until its next drain moves the ref;
  what the fabric's `main` says and what a project's CI checked can differ,
  and the ref says which.
- `fabric-ref` is optional: a project without it is still read at the
  fabric's head, and rule 5 applies to it.
- A private project's required check now depends on a credential the owner holds:
  an expired or missing token turns the check red with a checkout error,
  which says so, rather than letting the operator-dependent checks pass
  unseen.
- A public project's two rule-driven guards depend on two secrets the
  owner holds (rule 9), the deploy key and the key its rules travel
  under between jobs: a fork's pull request has no secrets and fails
  them, and the fleet's own branches, which carry the secrets, are the
  ones they gate. The operator commit `operator-ref` names becomes
  public in that project, and so does the ciphertext of its rule files
  in the run's log; their content does not, unless the second key is
  copied out, and then only until the owner rotates it.

## 7. Future Evolution

None stated. Each new managed project whose CI runs the fabric's guards
adopts the pin in its own repository.

## 8. Decision Status

Accepted and in force.

## References

- `memory/README.md` §The drain cycle, "Landing a drain, in this order".
- `tools/fabric/lint.py` `fabric_ref_findings`.
- gzapp#854, gzapp#857 (the project's checkout step pinned).
- ADR-004 (the order a new role lands in, which a drain follows).
- ADR-045 (engine, operator and clients; step D left the engine without instance data).

## Amendments

The body above reads current; each change's full note is in [history/ADR-011-amendments.md](history/ADR-011-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-12-16 | A project's CI reads the operator at a pinned operator-ref | Scope, §2, §5 rule 3, rules 6–9 (new), §6: past step D, a project's CI checks out the operator at `.agent-fabric/operator-ref` with a read-only token the owner holds as an organisation secret |
| 2026-12-21 | A public project's own tool rules come from the operator through a deploy key | Scope, §5 rules 3, 7–9: a public project whose guards read their configuration from `projects/<id>/integration/gh/` holds `operator-ref`; its CI reads those files alone through a per-project read-only deploy key, copied out and the checkout removed before branch code; a run without the key fails those guards |
| 2026-12-23 | A public project's tool rules never reach a job that runs branch code | §5 rule 9, §6: the deploy key is referenced by one job that runs no branch code; it hands the rule files to the guard jobs as job outputs, encrypted under a second secret those jobs hold; a run without either key fails those guards |
| 2026-12-25 | The key the rules travel under is rotated with the deploy key | §5 rule 9, §6: the guard jobs run branch code, so the rules key hides the rules from the public log only; the owner rotates it with the deploy key, and at once on a suspected copy or a withdrawn login |
