---
role: "fabric-coordinator"
class: solution
topic: "remote-sshd-applied-check"
description: "how to tell from the deck host whether ssh_host.py apply has run on fabric-h2 (or any off-Qubes host), when the deck key's passphrase blocks a BatchMode probe"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric-fleetdeck"
    working_copy: herdr
derived_from:
  - 40caa6ad10c5f219
---

## how to tell from the deck host whether ssh_host.py apply has run on fabric-h2 (or any off-Qubes host), when the deck key's passphrase blocks a BatchMode probe

The operator deck key `~/.ssh/fabric_deck` has a passphrase (ADR-048 rule 3) and no agent holds it in a session, so `ssh -o BatchMode=yes -i ~/.ssh/fabric_deck … -N` is refused everywhere, the local 127.0.0.1 control included: it measures nothing.

What does tell: the auth methods sshd offers in the refusal. agent-fabric `tools/fabric/provisioning/ssh_host.py` (#737) writes `AuthenticationMethods publickey` plus password/kbd/GSSAPI off, so a host offering `publickey,gssapi-keyex,gssapi-with-mic,password` has not had `apply` run. fabric-h2 offered exactly that on 2026-12-01 (j1153).

Also: `/usr/local/bin/moveto` is a shim over `/usr/local/share/moveto/moveto.py`; a merged moveto change reaches the deck only after the root `runtime/provisioning/moveto/install.sh`. `MOVETO_PREFIX=<scratch> python3 -I tools/fabric/provisioning/install_moveto.py` installs a copy to check `--print` without root. Installing a moveto that answers `via: ssh` for a remote login before its sshd admits it swaps the deck's "not reachable" tab for failing panes: install moveto after the sshd apply.

*Anchors: `agent-fabric:tools/fabric/provisioning/ssh_host.py::AuthenticationMethods publickey`, `agent-fabric:runtime/provisioning/moveto/moveto.py::SSH_KEY`*

*Observed 2026-12-01 (fabric-coordinator)*
