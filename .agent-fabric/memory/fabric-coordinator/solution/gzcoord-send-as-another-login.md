---
role: "fabric-coordinator"
class: solution
topic: "gzcoord-send-as-another-login"
description: "sending a GZCoord message as another login (runuser) from root: the message file and its directory must be that login's"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric-j5-gzcoord-host-addressed-messages-for-host"
derived_from:
  - 94003b7826ef3bfb
---

## sending a GZCoord message as another login (runuser) from root: the message file and its directory must be that login's

`gzcoord-send <file>` writes the MESSAGE-ID it mints back into the file by a rename in the file's
directory. A message sent as another account (`runuser -u <login> -- … gzcoord-send`) from a file or
directory root owns is refused with "could not write the minted MESSAGE-ID … (Permission denied) —
not sent", exit 1. This held even with the file chowned to the login. It sends once the directory is
the login's too. Seen on fabric-h2 on 2026-12-04, for j14 (W14 read-back as fabric-probe-h2), with
a host scratch path. Run that way, the account also needs XDG_RUNTIME_DIR and
DBUS_SESSION_BUS_ADDRESS set to its /run/user/<uid>.

*Anchors: `communication/gzcoord/i18n/en-US.json::send.id-not-written`*

*Observed 2026-12-04 (fabric-coordinator)*
