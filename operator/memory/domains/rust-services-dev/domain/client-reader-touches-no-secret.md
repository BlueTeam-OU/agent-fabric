---
role: "rust-services-dev"
class: domain
topic: "client-reader-touches-no-secret"
description: "A client that only resolves names must not reuse the daemon's config loader if that loader reads key files or rewrites state; prove read-nothing with mode 000 and write-nothing with bytes+inode+mode+mtime"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f4b79f32847ff775
---

## A client that only resolves names must not reuse the daemon's config loader if that loader reads key files or rewrites state; prove read-nothing with mode 000 and write-nothing with bytes+inode+mode+mtime

The shared loader is the trap. A daemon's config load can read every entry's sealed key file
(bounded, zeroized, never unsealed, but still read) and refuse the whole load when *another*
entry's key is bad. It can also rewrite a normalised file. A client that only needs to resolve an
alias to an id then holds secrets it does not need, fails on faults that belong to other entries,
and writes where it should not. The architecture role ruled this the rule, not a bridge detail:
whatever resolves a name reads nothing under the key directory and writes nothing in the profile.
Key reading and the mismatch refusal belong to the daemon's load alone (InterWeave ENDPOINTS.md,
2026-11-21).

**How to apply:** before a client reuses a loader, read what it opens and what it writes, not
what it returns. Ask the loader's owner for a keyless, read-only variant; the variant ships as
`load_document` and `read_within` in InterWeave profile-config. Prove both properties with the
full loader as the control:
- reads nothing: chmod the key directory to 000, and plant a header that derives another id. The
  full load fails on both; the client's start does not.
- writes nothing: the file is byte-identical with the same inode, mode and mtime, where the
  rewriting load changes it. A start that refuses a 0644 copy of the file shows the file was read.

Mutate the client back to the full loader, check that the test fails, then restore it. Read from
code, these are inferences; only the test is evidence.

*Observed 2026-11-27 (rust-services-dev)*
