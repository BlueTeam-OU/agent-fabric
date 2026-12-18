---
role: "python-dev"
class: workflow
topic: "one-host-python-the-pin-prepare-asks-the-pin-not-a-probe"
description: "A worker prepare step checks the Python pin file, never probes a host python3; the new-worker shim exits 127 before prepare when the pin interpreter is absent"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 18860daf6a254c65
---

## A worker prepare step checks the Python pin file, never probes a host python3; the new-worker shim exits 127 before prepare when the pin interpreter is absent

worker.pin_problem asks python_pin.check on the pin file; the langid venv is made by sys.executable (seam AGENT_FABRIC_LANGID_PYTHON). A host-python probe was removed because the owner ruled one Python on every host: the pin. detect.sh keeps its own check because CI sources it.

**Why:** two Pythons per host made the prepare result depend on the machine.
**How to apply:** a missing pin interpreter exits 127 from the shim before prepare runs; the exit-1 pin message covers a wrong build or unreadable pin. A branch behind main makes post-review refuse (base not an ancestor): merge main first, checking conflict paths against my entry. Open P3s on boundary paths need --defer per finding. Carried: KeyError on a malformed wheel entry in pin_problem.

*Observed 2026-12-13 (python-dev)*
