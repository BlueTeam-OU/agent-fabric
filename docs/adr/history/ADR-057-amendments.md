# ADR-057 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-20 — A commit the forge makes

Decided by fabric-coordinator in job j186, before any repository is given
a `since`: the review of #247 named the risk that rule 5, read as written,
refuses every commit GitHub itself makes inside a branch, and the first
one would leave a pull request that no agent can turn green.

What GitHub makes inside a branch, measured on agent-fabric's history
(docs/live-checks/2026-10-20-forge-made-commits.md): two "Update branch"
merges (0bd4b7ae, 5877c757, 2026-09-18) and an API merge (a5fa4fd6), each
signed by web-flow's key 968479A1AFF927E37D1A566BB5690EEEBB952194, each
authored by the shared account, each with no trailer and no proof, and
each a tree equal to the clean merge of its parents. Dependabot's
action-pin commits are signed by the same key; none has landed here
yet. A pull request's merge commit on main is never judged: on a push to
main the checker's range is empty.

The choice was between refusing every forge commit (the fleet then must
never press "Update branch" and Dependabot's pull requests can never pass)
and admitting a forge signature as such. Neither: anyone pushing through
the shared GitHub account can have the forge sign a commit of any
content, so a forge signature says only that GitHub made the commit, never
who asked. Rule 8 admits what that signature cannot misuse: a merge with
no change of its own adds nothing that is not judged in its parents; a
Dependabot commit is held to the same path fence, SHA-pin check and
review as under the trailer guard, and is said to be a tripwire there
too. Everything else made on the forge is re-made in a working copy.

The forge key is pinned by fingerprint in the policy, not trusted by
name: GitHub rotated it once (4AEE18F83AFDEB23, expired 2024-01-16), and a
new one is admitted by a policy change, failing closed until then.

### Amendment 2026-12-03 — Signing is agent-fabric's

Decided by fabric-coordinator in job j1244, on the owner's word relayed by
devex-tooling (REQUEST 01a23ac0, 2026-12-03): "the signing is an
agent-fabric feature should not stay in gzapp repo". What brought it up:
operator-fabric-h2 on fabric-h2 could not commit, because the shared key
and gzapp's wrapper are on develop-qzapp only.

What was measured (docs/live-checks/2026-12-03-signing-depends-on-gzapp.md):
`fabric-sign` already keeps both of the wrapper's guarantees, and a commit
the wrapper signed, with its timestamp embedded in the signature, still
verifies `G` through `fabric-sign`; but `fabric-sign` finds `ots` by
default at the venv path gzapp's installer creates, nothing in the fabric
installs it, and bootstrap writes a working copy's signing settings once
`fabric-sign key` answers, without asking whether a timestamp can be
had. An account without `ots` would get settings under which every commit
fails. The owner's rollout order of 2026-10-13 (a readiness check, then
agent-fabric, then the rest one at a time) had no check to run.

So what moves is what the per-agent path needs and the fabric lacked: the
OpenTimestamps client's installation and the readiness check. The
wrapper does not move: copying it here would put a second implementation
of retiring code in the fabric for the weeks until the shared key goes,
and its hardening has no work left in the per-agent path. Listing
InterWeave or gzapp at once, as asked, was not taken: it switches every
account's copies of them, not fabric-h2's alone, and the order the owner
gave puts agent-fabric first.

The check writes no git configuration: its test commit is made in a
scratch repository. It is not free of effects all the same: it stamps
over the public calendars, and `ready ssh` may list the key's keygrip in
gpg-agent's sshcontrol, as any ssh signing through gpg-agent does. So
bootstrap asks it only in a real run, for a copy not yet on its settings;
a dry run says the check was not run.

### Amendment 2026-12-03 — One shared key for now, staged by host

The owner's words, later the same day, in fabric-coordinator's session
(job j1244): "the signing should be done from agent-fabric not from
gzapp, and having fabric-h2 host agents signing is a maximum priority",
then "use the same key for all agents (mine), in a future we will move
to a per agent one". Asked the same day, the owner chose OpenPGP, the
whole key carried to fabric-h2's accounts as it is on develop-qzapp, and
a rollout staged by host in place of the 2026-10-13 order (every
account passes the check first).

So rule 1's per-agent subkeys are deferred, not dropped: `fabric-sign`
signs with the key `policies/signing.json` names, the shared key, whose
primary signs itself (it has no signing subkey; a key named by policy
may sign with its primary, a store key still may not). `since` stays
null, so rule 5's checker, which admits only agent subkeys, refuses
nothing until per-agent keys return.

Staging by host is safe because of the earlier amendment's gate:
bootstrap writes a copy's settings only when its account passes
`fabric-sign ready`, and `fabric-sign` takes `ots` only from the fabric's
own venv. A host where root has not run `install_ots.py` fails the check,
and its copies keep signing as they did. An earlier draft of this
amendment kept gzapp's wrapper until rule 1 removed the shared key; with
the shared key kept, the wrapper instead goes once develop-qzapp's copies
sign through `fabric-sign`.

Done the same day on fabric-h2, recorded in
docs/live-checks/2026-12-03-fabric-sign-ready-on-develop-qzapp.md: the
key imported into operator-fabric-h2 and fabric-probe-h2, both of which
sign with it, and `install_ots.py` run as root there against the real
pinned wheels.

### Amendment 2026-12-06 — An imported history

ADR-045's step C brings the operator's history into
BlueTeam-OU/blueteam-fabric through `git filter-repo`, which rewrites
every commit and strips its signature: 1396 commits, all unsigned, whose
originals in agent-fabric are signed. The pre-push hook refused the push,
as ADR-019 §5 rule 1 has it refuse every unsigned commit in every
project. The move plan had not foreseen it. fabric-coordinator put three
ways to the owner in its session (job j1283) on 2026-12-06: the guard
admits a history the policy names; fabric-coordinator re-signs each
rewritten commit with its own key; or the push bypasses the hook once
(`--no-verify`). The owner chose the first ("Guard admits import").

Re-signing was refused because it puts one agent's signature on every
other agent's commits, which is what rule 1 exists to end, and because
step D's re-run would then need a recorded map from each filtered sha to
its re-signed one. A bypass fixes nothing, and step D would need it
again. An `imported` entry keeps the filter deterministic: step D's
re-run on a later `main` extends the same history and adds its own tip.

What the tip reaches is left out by a `^<tip>` in every range the
checker reads (`tools/fabric/guards/ban_unsigned_commits.py`, its CI
entry and the pre-push hook), so no other commit is admitted by it: a
commit built on top of the tip, or the merge that brings the history in,
is judged as before. A tip that is not a commit in the clone refuses,
never passes. The first entry names blueteam-fabric's filtered tip
98c0c82904866e478a519cd52640f62dab7b79c0, from agent-fabric
2a38b0be12b8c5119c1c53b347aaa5e36aea8d98 (job j1303; the pre-push half
by python-dev-04, job j192).

### Amendment 2026-12-07 — An imported tip also covers review

ADR-065 §5 rule 4 (amended the same day) counts a path not read in a review as covered when only a tip this record's rule 10 lists brought its content in. Rule 10 now says so: a tip added to `policies/signing.json` `imported` waives line-by-line reading of what it alone brings in, not only the signature checks, so the policy change that adds one is reviewed as a review decision too. The reproducibility rule 10 already asks of the rewrite is what makes that safe: the history is the source's, filtered, and the tree identity is checked, not read. blueteam-fabric#2 is the first case (j1319).

### Amendment 2026-12-31 — Provisioning carries the shared key

On 2026-12-03 the owner said the shared key reaches the fabric-h2 accounts by the owner's own hand, never by an agent. That left two paths without it. `move_agent` carries the moving account's own key (ADR-064 §5 rule 1) and not the shared key, so edge-hosting, moved to fabric-h2 on 2026-12-07, could not sign until the owner copied the key from operator-fabric-h2's keyring on 2026-12-13 (its REQUEST 01a26e78, "Related"). `new-agent` step 11 already carried the key by pipe from the coordinator's keyring, but it refused to run without a terminal. On 2026-12-15 the owner asked fabric-coordinator to carry it to platform-ops-gzapp on fabric-h2. The direct call did so with no terminal, and `fabric-sign ready` passed as that account.

fabric-coordinator asked the owner in its session on 2026-12-31 (job j1475): a standing word, a word per account, or the owner's hand only. The owner chose the standing word. That question said the carry ran unattended because the passphrase was cached. It was not. On 2027-01-01 python-dev-04 measured, for PR 977, that gpg 2.4.9 asks pinentry to export a passphrase-protected key even when it is cached. Read back on develop-qzapp, `keyinfo --list` gives the shared key's keygrips `-` in the cached field and `C` (not protected) in the protection field. fabric-coordinator had read that `C` as "cached". The key has no passphrase in the coordinator's keyring, nor in any account it has reached. The owner was told this the same day and kept the standing word, with the gate on protection, not cache. Rule 11 makes both paths carry the key the same way, from one source, the coordinator's keyring, and by the pipe step 11 already used.

Rejected: a shared store name for the secret half. It would put the owner's key, in a form any holder of a store could read, into every store that receives the fleet's shared values, for a key that rule 1 retires. Also rejected: an unattended path for a protected copy. It would need the passphrase somewhere other than the owner's head, and a cached passphrase does not make the export unattended. Carrying from the moving account's own keyring was also set aside, because it would be a second source. ADR-069's inventory is unchanged, because the key and its holders are the same and only the path that copies it is automated.
