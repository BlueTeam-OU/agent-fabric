# ADR-074 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-14 — the hypervisor account is behind the production fence

§5 rules 4 and 7. The record as accepted on 2026-12-13 fenced the
production host's key and put an act on production through the
hypervisor "under rule 4's gate", which a session had to choose to
follow. The blind review of BlueTeam-OU/agent-fabric#881 found that the
hypervisor credential stayed loaded outside the fence. gzapp's ADR-044
§2.8 says what it is: the owner's administrative account on the
provider's node. Its reach is its effective permissions on the node,
not a list of guests: as used so far it created a guest, placed
install media on the node's storage and read the node's network
configuration, and its guests hold production and the agents' host.
Rule 7 has the permissions read back before the next owner's word for
any credential of the account. So §4's "a staging session holds
nothing that reaches production" was not true. The owner chose the
fence on 2026-12-14, in the coordinator's session ("fence it as you
recommend"): the credential is unlocked only for work an owner's word
names, staging work included.

A full review of the next head found that devex-tooling has held an API
token of the same account in its own store since 2026-11-09 (it created
`fabric-h2` with it, j320), so §1's "the hypervisor layer has no holder"
was wrong and the fence could be walked past. The owner chose, on
2026-12-14 in the same session ("keep it and put it behind the fence"),
to keep the token and fence it: rule 7 puts every credential of the
account an agent holds under rule 3's custody and rules 4 and 5, and the
token leaves devex-tooling's store before the role's first launch. devex-tooling is placed on develop-qzapp, not the agents' host, so rules 4 and 5 bind the host a credential is unlocked on, and develop-qzapp's operator is the coordinator's own login; §8 lists the move as not built.

Rule 4 also names who reaches a loaded key or credential besides the
holder's session: the operator of the host it is unlocked on, who holds sudo, and the
coordinator through hostexec, and that a secret or ticket a session obtained in the window outlives the removal. Rule 1 says how a dotted project id
becomes a login, rule 8 that the hypervisor credential is outside
ADR-048 rule 8, and §6 that the operator's ADR-069 row lands with the login
(operator-fabric-h2's job j271). Citations of gzapp's records take the possessive, so they
never resolve to this repository's ADR-044.
