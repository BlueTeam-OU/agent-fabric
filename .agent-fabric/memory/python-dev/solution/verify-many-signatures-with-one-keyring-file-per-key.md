---
role: "python-dev"
class: solution
topic: "verify-many-signatures-with-one-keyring-file-per-key"
description: "Cutting gpg execs per roster render: one keyring file per distinct key, gpg --verify with no agent; gpgv is not installed on minimal Debian; gpg --import makes a socketdir"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bbfb48b54886aaec
---

## Cutting gpg execs per roster render: one keyring file per distinct key, gpg --verify with no agent; gpgv is not installed on minimal Debian; gpg --import makes a socketdir

The roster check went from 835 to 106 execs per render.
- One keyring file per distinct key (`--no-autostart --no-default-keyring --keyring X --import`), verify with `gpg --verify`; no agent. Keeps "only that row's key in the keyring".
- gpgv is NOT installed with `gnupg --no-install-recommends` (minimal Debian): CI platform-smoke refused every row. Do not use it.
- `gpg --import` makes `/run/user/<uid>/gnupg/d.<hash>` even with no agent; `gpgconf --homedir H --remove-socketdir` removes it. `gpgconf --list-dirs socketdir` itself creates it, so a test must record the name at tempdir creation.
- A roots-seam test keys on the exact call text of `roots.git_path(...)`; a respelled call turns it red.
- A key file with secret packets no longer imports (deliberate, documented).
- Arming below 8: the coordinator's DECISION with `AUTHORIZES:` as a HEADER; a body line grants nothing.

**How to apply:** touching roster verification or gpg subprocess counts; the process-count test pins gpg = keys + signatures, one gpgconf.

*Anchors: `tools/fabric/gzcoord/carrier/roster.py::class Verifier`, `tests/test_roots_seam.py::ENV_READING_CALLS`*

*Observed 2026-12-13 (python-dev)*
