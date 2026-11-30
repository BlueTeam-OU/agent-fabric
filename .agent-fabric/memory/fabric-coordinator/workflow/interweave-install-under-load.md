---
role: "fabric-coordinator"
class: workflow
topic: "interweave-install-under-load"
description: "fabric-ctl all interweave-install under host load fails some accounts with \"carrier does not answer\"; retry one at a time, and stop/install/start an account whose carrier does not answer even on the old programs"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a2a7e5cc8da869ad
  - f48b4f2bf44ad316
---

## fabric-ctl all interweave-install under host load fails some accounts with "carrier does not answer"; retry one at a time, and stop/install/start an account whose carrier does not answer even on the old programs

2026-10-28, InterWeave 0.1.0 → 0.2.0 on 28 accounts (j401): `fabric-ctl all
interweave-install` while a full tests/run.sh ran (load ~20 on 10 vCPU) failed 6
accounts with "the InterWeave channel did not come back on the new programs
(gzcoord-carrier status exited 3)"; the installer restored 0.1.0 on each.
Retried one at a time afterwards: 5 installed with "units: passed". The sixth
(flutter-dev-02) still failed, and its carrier did not answer on the old
programs either. `interweave-stop`, then `interweave-install` ("not run: no unit
was running"), then `interweave-start` brought it up on 0.2.0, channel ok.

**How to apply:** run a fleet install with no suite or build running on the
host; read `fabric-ctl all interweave` after it; retry the failed accounts one
at a time before calling it a defect of the release; for one whose carrier fails
on both versions, stop, install, start. After the fleet moves to one version the
parity window restarts ([[interweave-pin-bump-procedure]],
[[interweave-install-control-plane-check]]).

2026-11-26, 0.3.0 → 0.4.0 (j972), load 40-53: `interweave-install` failed on python-dev-02 and -03 alike ("the carrier does not answer"), old programs restored. After a failed install the old programs never answer: the pin on main already names the new version, so the carrier refuses them. Expect that. Stop, install, start brought both up on 0.4.0. python-dev-03's start was refused twice for "local port 47102 in use by a TIME_WAIT connection of uid 0", although 47100-47199 is reserved. A third try a few minutes later started. A comma list of logins is refused ("not a placed account"): one login per call.

**Same day, the fleet (my mistake):** a serial stop/install/start script tested a start's success with `*" started "*`. That also matches the refusal text "nothing was started", so every refused start (TIME_WAIT on the port, 28 of 28 at load ~58) counted as a success and was never retried. 28 accounts were off InterWeave from 18:53-19:11Z until 19:3xZ. A signed stop leaves the units disabled, so self-start (ADR-064 rule 14) does not bring them back. Match the status column (`awk '{print $2}' == "started"`), never a word of the reason. Read back with `fabric-ctl all interweave` before reporting. A later `fabric-ctl all interweave-start` started 30/30 at once: the TIME_WAITs had cleared.

*References: interweave-install-control-plane-check, interweave-pin-bump-procedure*

*Anchors: `tools/fabric/control/carrier_install.py::PIN_REL`*

*Observed 2026-10-28 (fabric-coordinator)*
