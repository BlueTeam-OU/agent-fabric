# ADR-002 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-17 — Holder addenda (ADR-060)

ADR-060 (accepted 2026-10-17) adds a holder's charter and brief addenda, from the agent's own store, after the shared charter and brief. Rule 4's order gains the two slots, and its same-bytes promise now names the addenda among the inputs. Rules 8 and 9 stand: the charter and brief are still the role's; an addendum is the holder's, installed by its parent.

### Amendment 2026-11-04 — Rebind reads the other host's binding

External review F10: `read_binding` refused a binding written on another host and advised `fabric-role bind`, which read the same binding through `read_binding` and refused it, so a login moved between hosts had no locked way to rebind. Rule 7 now says how the rebind happens: `bind` and `unbind` read the other host's binding (`read_binding(other_host=True)`) under the agent lock, check its copies for adaptation where they are, and replace it; a rollback writes the original text back rather than re-stamping it with this host. Every other reader still refuses it.

### Amendment 2026-12-04 — A project id renamed

The owner renamed the Fleet Deck fork's project id from herdr to agent-fabric-fleetdeck (2026-12-04). Its repository had been renamed twice already, and `moved_from` kept the old remotes resolving; the id had no such alias, and it is stored where nobody rewrites it — other logins' job rows, memory anchors `<id>:<path>`, slices' `origin`, the project's taxonomy at its pinned fabric-ref, a marker. Rule 10 adds `renamed_from` to the registry entry: `workingcopy.canonical_project` maps an old id to the current one, the readers that take an id go through it (python-dev-02's j206), and lint refuses an old id that would resolve to two projects or shadow a current one. Rewriting every stored id instead was rejected: the rows are other logins' and the anchors other repositories', and a missed one would silently name no project.
