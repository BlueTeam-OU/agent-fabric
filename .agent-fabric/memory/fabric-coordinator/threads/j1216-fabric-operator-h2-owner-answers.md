---
role: "fabric-coordinator"
class: threads
topic: "j1216-fabric-operator-h2-owner-answers"
description: "owner 2026-12-01/02: fabric-h2's operator became a NEW agent operator-fabric-h2 (operator-<full host id>), a 2nd fabric-coordinator holder; op retired to a console human; one operator per multi-agent host (ADR-010 rule 14); done 12-02 via…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cff795aaf592afe6
---

## owner 2026-12-01/02: fabric-h2's operator became a NEW agent operator-fabric-h2 (operator-<full host id>), a 2nd fabric-coordinator holder; op retired to a console human; one operator per multi-agent host (ADR-010 rule 14); done 12-02 via #753, #757, #758

The owner's answers, 2026-12-01 (j1154 session) and 2026-12-02:
- Role: "fabric-coordinator, 2nd holder (Recommended)". Entry: a deck tab. Sign-in: "A pooled subscription (Recommended)".
- Name: operator-fabric-h2 ("operator-" + the full host id), changed from fabric-operator-h2 on 12-02.
- "create a new agent and dismiss the old op"; "you can move some part already done from old to new".
- Operator key: "ok, re-key it". Only a replaced registry `operator_key` revokes op's key, so re-key, never move (ADR-038 provenance).
- "the rule is one operator for each host ... for every host that allow more than one agent". Asked which reading: "Exactly one, own agent". Every host with more than one agent has exactly one operator, a dedicated agent `operator-<host id>`. Recorded as ADR-010 rule 14 with lint `one_operator_findings` and `OPERATOR_TRANSITION`. develop-qzapp's operator-develop-qzapp, in place of `user`, is job j1218.
- op: "keep op as console human" (the VM's install-time admin, uid 1000). Its store: "keep it archived".
- "put the new operator in a new Operators in fleet-deck": done live as workspace "Operators".

How it landed, in three phases, each leaving a way in:
- A, #753 (merged 12-02 ~03:40Z): operator-fabric-h2 = agent 01a233dd-4962-7c8d-85c6-77f216c98820, made by `new_agent.py --host fabric-h2`. It carried the key, lineage, placement, the second holder, ADR-048 A 12-02 and ADR-010 rule 14.
- B, #757 (9a1913e55): the registry's operator and ssh moved to operator-fabric-h2, and `operator_key` was re-keyed by `fabric-ctl keygen` as the new login. The owner's root script set sudoers and provisioned sshd. Read back: a request signed with its stored key verifies against its registry key only.
- C, #758 (cd773ea06): op retired. Its deck key and store repository were archived, its agent-fabric files and sudoers entry were removed by the owner's script, and ADR-069 A 12-02 extended the waiver. operator-fabric-h2's carrier was installed and started as it, and status and presence answered over InterWeave.

Lessons:
- hostexec logs in as the registry's operator, so the apply and the merge that change the operator must close together. The proof login is a plain `ssh <new>@<host> true`, with its sudoers in place first.
- Auto mode refuses a root `rm` on another host ([Destructive]); that goes to an owner script under /run/user/1000/<job>/.
- The coordinator's key on h2 is `restrict` (no pty): a password set goes through chpasswd on stdin.
- The pre-commit ADR check wants the date parenthesis exactly "(A <date>)".
- Each merge drifts fabric-h2's managed settings; re-install after the last merge a step needs.

Left open on 12-02: hostexec IdentitiesOnly (python-dev-01 j285); the ChatGPT and Claude tokens on fabric-h2 (the owner); j1226, retiring fabric-probe-h2.

Related: [[j1154-h2-sshd-owner-run]], [[fabric-h2-activation-plan]].

*References: fabric-h2-activation-plan, j1154-h2-sshd-owner-run*

*Observed 2026-12-07 (fabric-coordinator)*
