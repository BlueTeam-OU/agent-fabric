---
role: "python-dev"
class: domain
topic: "authorized-keys-line-as-sshd-reads-it"
description: "comparing authorized_keys lines by key — sshd's quote/escape/type rules, and five review rounds that each found a narrowing of the old refusal"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9ea148e6f68da90b
---

## comparing authorized_keys lines by key — sshd's quote/escape/type rules, and five review rounds that each found a narrowing of the old refusal

Comparing two authorized_keys lines (tools/fabric/provisioning/ssh_host.py `key_identity`, PR 765, j286):
- Fields split on space and tab only; a backslash is special only before a `"` (both skipped, in or out of quotes) — toggling on every quote or escaping any char hides the key and turns an old refusal into an acceptance.
- The key is field 0, or field 1 after the options field; `#` lines are no key. Scanning every adjacent pair reads key text in a comment.
- A type regex (hyphen, whitelist) is not enough: `no-pty <blob>` passes. Decode the blob, require its length-prefixed type string (and that it fits) to match the field.
- sshd maps rsa-sha2-256/512 (and -cert-v01 forms) to ssh-rsa: the identity is the blob's embedded type, so `ssh-rsa X` and `rsa-sha2-512 X` are one key. webauthn-sk-ecdsa-sha2-nistp256@openssh.com is the same kind (carried, not fixed).
- Check each new rule by `ssh-keygen -l -f` on a real file (sshkey_read), not by reasoning.
**Why:** each round's fix narrowed a refusal the previous code gave; the reviewer found it by comparing with the old rule on hostile shapes.
**How to apply:** when replacing a crude safety refusal by a parser, list what the crude rule refused and prove each case is still refused. Related: [[js-python-parity-at-boundaries]].

*References: js-python-parity-at-boundaries*

*Observed 2026-12-03 (python-dev)*
