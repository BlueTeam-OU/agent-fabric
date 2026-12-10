# CLAUDE.md — blueteam.legal's use of GZCoord

The GZCoord agent communication protocol lives in agent-fabric
(`communication/gzcoord/`). This file covers the state of blueteam.legal's
integration with it, and the state is the first thing to know.

## GZCoord is ACTIVE — over the relay the coordinator hosts

blueteam.legal's role, legal-expert, is on the fleet's
coordination channel: the same relay and channel as the fabric itself
(`config.json` beside this file), hosted on the coordinator's workspace
(`projects/gzapp/integration/gzcoord/BRIDGE-RELAY-SETUP.md`). Activated
2026-12-10, at registration.

Three claims move together and this file is the authority for the
first: this status, the section in blueteam.legal's root `CLAUDE.md`
(`CLAUDE.snippet.md`, to be included there, with its inbox and skill
lines), and the session-start drain in blueteam.legal's
`.claude/settings.json`. The two in blueteam.legal are pending, the
repository being empty: fabric-coordinator lands both there with its
`.agent-fabric/` files. The token arrives with `fabric-secrets sync`
from the account's own store; the repository carries no env file for it.
