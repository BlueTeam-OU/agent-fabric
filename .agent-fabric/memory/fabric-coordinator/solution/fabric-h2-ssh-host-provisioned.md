---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-ssh-host-provisioned"
description: "fabric-h2's sshd is now ssh_host.py's (2026-12-06), proof seen; how the run was done"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 446cc378353fbd49
  - 6cdfb605ae1ab10b
---

## fabric-h2's sshd is now ssh_host.py's (2026-12-06), proof seen; how the run was done

On 2026-12-06 at 14:28 host time, `tools/fabric/provisioning/ssh_host.py provision` ran as root on fabric-h2 from origin/main 2a38b0be1 and kept its change (j58, requested by develop-qzapp/user, REQUEST 01a24ad3).
- Proof: the journal showed the coordinator's key accepted 16 s after the restart.
- The probe login's key was removed by sync_keys; host keys were not touched.

How it ran:
- The --operator-key and --coordinator-key .pub files were cut from the old /etc/ssh/authorized_keys/operator-fabric-h2: line 1 is the coordinator's key, line 2 the deck's.
- The run went in the background, logging to a file; I waited for its "waiting up to" line, then sent the cue REPLY.
- The task's exit status is not the outcome, because the wrapper echoes it. Read `EXIT n` in the log instead.
- Inline `$S` paths tripped the post-review guard; see [[post-review-guard-false-word-refusal]].

Since 2026-12-13 (j261, ADR-048 rule 1 A 2026-12-13): the coordinator's `from=` is a network, not one address, because
the coordinator host's DHCP lease can move and sshd then refuses it. Until python-dev-01's j322 (REQUEST 01a26f66)
merges, a re-run of ssh_host.py writes one address back: pass the address, then widen again.

*References: post-review-guard-false-word-refusal*

*Anchors: `tools/fabric/provisioning/ssh_host.py::def provision`*

*Observed 2026-12-06 (fabric-coordinator)*
