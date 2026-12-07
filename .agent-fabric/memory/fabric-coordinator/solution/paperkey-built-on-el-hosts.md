---
role: "fabric-coordinator"
class: solution
topic: "paperkey-built-on-el-hosts"
description: how paperkey reaches an AlmaLinux host (no package), and why dnf history undo cannot clean the toolchain
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3e17fddd4d0d6672
---

## how paperkey reaches an AlmaLinux host (no package), and why dnf history undo cannot clean the toolchain

AlmaLinux 10 has no paperkey package in any of these repositories: appstream, baseos, crb, epel or extras. On fabric-h2 (2026-12-04, j1166) it was built from upstream paperkey-1.6. The tarball and .sig were checked against Fedora dist-git's `sources` SHA-512, and the signature against Fedora's copy of the upstream key, primary 7D92FD313AB6F3734CC59CA1DB698D7199242560. The binary went to /usr/local/bin.

To clean up afterwards, remove the build packages by name. `dnf history undo` of the gcc/make transaction refuses with "Cannot find rpm nevra": that transaction also upgraded glibc and libgcc, and their old versions are gone from the mirrors.

`fabric-secrets store recovery-copy` runs inside a model session, because it prints only a path. `store paper` refuses there (CLAUDECODE), so the paper sheet is always the owner's to make. Runbook: runtime/hosts/README.md steps 8 and 13. Read-back: operator/docs/live-checks/2026-12-04-fabric-h2-paperkey-recovery-copy.md (PR #778, b3ba49f44). Scripting the build (no hand steps in step 8, the step 0 hint in tools/fabric/provisioning/host_steps.py naming the command) is contracted to python-dev-02, REQUEST 01a241f6 (j26, 2026-12-04); the live run on fabric-h2 stays the coordinator's. It is PR #784 (`runtime/provisioning/platform/build_paperkey.py`, run as `/usr/local/bin/fabric-python -I <checkout>/runtime/provisioning/platform/build_paperkey.py`, exit 2 off almalinux or as root). Read back 2026-12-04 at 41f3913d2 on fabric-h2 with no dnf: the idempotent path exits 0, both source checks pass at dist-git ref 68a06b07, and a zeroed fingerprint pin refuses (the control). Fedora's key expired 2022-01-31 and gpg reports the 2018 signature as EXPKEYSIG; the script accepts it only when the signature is older than every expiry. The step 8 README rewrite goes on the coordinator's own #778, after #784 merges. Related: [[fabric-h2-setup-lane]].

*References: fabric-h2-setup-lane*

*Anchors: `runtime/provisioning/platform/almalinux.sh::PLATFORM_NO_PACKAGE=(paperkey)`, `tools/fabric/secretstore/accounts.py::refused inside a model session`*

*Observed 2026-12-04 (fabric-coordinator)*
