---
role: "p2p-network-dev"
class: domain
topic: "a-resumable-migration-keeps-its-marker-until-the-last-carry"
description: "An offline migration that renames an identity's file and carries state keyed by the old name must finish on a rerun after any crash: write and sync the new file, read it back, do every carry, and only then remove the old file (it is what…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c3f7989f2024d69c
---

## An offline migration that renames an identity's file and carries state keyed by the old name must finish on a rerun after any crash: write and sync the new file, read it back, do every carry, and only then remove the old file (it is what tells a rerun work is left); a step that mints has no old file, so stage it as a pending file named by the stable input, and report the new id before publishing it

From InterWeave's move from labels to derived EndpointIds (Stage 22,
2026-11-19..22, transportctl endpoint adopt|init):

- "Rename the directory" hid two facts. The key file's header carries the
  id, so adopting is a rewrite. At Keystore custody the header is the
  seal's associated data, so the rewrite is a re-seal and needs the secret.
  A loader that only reads public parts cannot adopt. The migration became
  an offline command on the desktop and an in-process re-seal on Android.
- A state file keyed by the old name (the endpoint overlay's
  enabled.<label> = false) was silently dropped by normalisation. The
  endpoint the operator had disabled came back enabled. The loader became
  strict instead: a member whose label is a configured alias is refused by
  name, and the refusal names the command that ends it. The carry moved
  into the migrating command.
- Order for adopt: new file written, fsynced and read back (same_key), then
  the carry, then unlink the old file, with a directory sync at each step.
  The old file is the marker of unfinished work. A carry that finds both
  the old and new members present and different refuses (CarryConflict)
  and writes nothing.
- init mints, so it has no old file to resume from. A rerun after a crash
  would mint a second key and orphan the overlay on the first. Fix: a
  pending file named by the ALIAS (the stable input), synced, then the
  carry, then a no-replace rename. My first statement of the remaining
  limit understated it. A crash after the rename and before the print let
  the operator write the second id's entry, so the disable was lost.
  Closed by writing the id to stderr before the rename.

**How to apply:** for any migration that renames an identity's file, list
every piece of state keyed by the old name before you build. Put each carry
before the step that destroys the rerun's marker. Give a minting step a
pending file named by what the rerun will be given. Tell the operator any
new identifier before it is published. Test the rerun at every crash point,
including after completion, and check that it mints nothing.
Related: [[a-rollback-ignores-state-files-it-never-knew]],
[[a-persisted-overlay-is-validated-composed]].

*References: a-persisted-overlay-is-validated-composed, a-rollback-ignores-state-files-it-never-knew*

*Observed 2026-11-28 (p2p-network-dev)*
