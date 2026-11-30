---
role: "rust-ui-dev"
class: domain
topic: "effective-state-from-the-operation"
description: "A client choosing among server-side resources (which endpoint to claim, which ssh-agent holds a key) or showing which setting is in force (a key's unlock policy) -- use the operation's own answer as the effective state, not a separate…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0103ab20a786729c
  - 8261f3b29defcf96
  - d1aa0b7ffb04d078
  - eebccf822929019e
---

## A client choosing among server-side resources (which endpoint to claim, which ssh-agent holds a key) or showing which setting is in force (a key's unlock policy) -- use the operation's own answer as the effective state, not a separate list read, the configured value or an unopened claim

Once a server persists admin changes (an endpoint disabled survives its restart), a client
that picks its resource from the authored config file picks a disabled one forever. My
first plan was to read the server's effective list; that needed an admin authority (which
can also disable and revoke) the chat client has no use for, and a list read races the
claim. What shipped: try the configured candidates in order and move on only on the
specific "disabled" refusal; any other refusal stops. The claim's answer IS the effective
state, so nothing races and no extra authority is held. Prove it end to end (disable,
restart the service, the shipped binary takes the next candidate; fails with one candidate).

Seen again (2026-10-23): a client learnt "the list is switched off by the operator" only
from a row flag or an add's refusal, and lost it when the list became empty. Remembering the
"off" across reads was rejected: nothing can correct it if the operator turns the list back on,
so a button would refuse falsely. The action opens, and its own refusal says why -- always true,
at the cost of one tap. Do not cache a negative fact the client cannot re-observe.

Seen again (2026-10-30, ssh-agent choice): a desktop keyring proxy socket lists every public
key in ~/.ssh whether or not anything holds it, so "ssh-add -l lists the fingerprint" picked
it, and 25 panes then asked for the passphrase. Holding is proven by the operation: a
signature the agent makes without prompting (`ssh-add -T` with the public half). A sign
request to such a proxy can open a desktop unlock dialog instead of failing, so the probe
runs with stdin closed and a timeout, a dialog counts as not holding, and a socket known to
be a listing proxy is never asked at all.

Seen again (2026-11-05, which unlock policy is "in force" on Android): a profile's configured
key_unlock_policy can differ from the policy the stored key record is sealed under, because the
re-seal can fail and the start goes on. Three wrong sources were each proposed and rejected:
the configured value (it says what was asked, not what holds), a cipher-free read of the
record's policy byte (an unauthenticated claim that differs after a write whose sync failed),
and the unlock's input alone (wrong after a re-seal that already wrote the new record). The
in-force state is the authenticated byte of the record on disk when the custody step ends:
the record the re-seal wrote when it wrote one, else the one this start opened. So the
operation reports it (custody `unlock_opened` returns the policy whose key opened the record),
an ambiguous failure is classed by reading the record back, not assumed (an Unsynced write
counts as written only when the record on disk is under the new policy), and every derived
diagnostic takes the in-force value, never the configured one. A cipher-free claim is fit
for showing a state, never for deciding one. Where the locked path opens nothing, the header
byte stands in, and the state is still set (a locked check that set no status left the view
with nothing to show).

*Observed 2026-11-19 (rust-ui-dev)*
