---
role: "python-dev"
class: solution
topic: "retry-before-rollback-j165"
description: "j165 PR 715 (carrier install retry): traps for a retry that stops units and for a restart/exception inside _install after install.sh"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e23d891e5a32e1b5
---

## j165 PR 715 (carrier install retry): traps for a retry that stops units and for a restart/exception inside _install after install.sh

j165 (#715, merged 2026-11-26): `carrier_install._install` now stops and starts a silent running pair before rolling back; rollback says `carrying: false`; `_start` waits for TIME_WAIT (75 s).

- **No exception may leave `_install` after install.sh**: `finally` removes `work/previous` (the only copies of the old programs). A `_login()` KeyError moved there was review finding F5 (P2); resolve inside a try that rolls back. The class is still open (no general guard).
- **A restart that times out is `unknown`, not a program failure**: `restart_units(unknown_on_timeout=True)` raises ChannelUnknown; otherwise the retry runs `disable --now` against a hung manager and can leave units disabled (selfstart refuses disabled units).
- **The plain test `Systemd` fake records enable/disable as a restart**; new retry tests need `UnitSystemd` (own class, not a subclass of the tests' class: inheriting reruns every test under the new fake).
- **Rollback after a retry**: `enable --now` then `restart_units`; `enable --now` leaves an active unit on the replaced program.
- **Mutation survivors found by review**: a flag argument (`first, True`) on one `roll_back` call site is unpinned until a test asserts the restarts and `checks` (F6, deferred, owed on my next PR).
- **Budget test pins each term**; adding a wait to a start means editing `test_the_budget_is_the_sum_...`.
- **Project name in a comment fails the corpus lint** (the carrier program names): the suite's only real red was that.
- Owner words: coordinator's reply with `AUTHORIZES:` covers both below-min count and boundary; pass `--authorization <MESSAGE-ID>` and `--defer "<head8>:F<n>" "<why>"`.

*Anchors: `tools/fabric/control/carrier_install.py::_stop_and_start`, `tools/fabric/control/carrier_install.py::port_wait`, `tests/test_control_carrier_install.py::Retry`*

*Observed 2026-11-26 (python-dev)*
