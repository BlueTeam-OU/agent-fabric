#!/usr/bin/env python3
"""The operator's own policies/auto-mode.json, as it is: a fact about the
operator's data, not about the writer (tests/test_user_settings_auto_mode.py,
which runs on a fixture policy). Reads the operator tree's live file on purpose (tests/instance_fixtures.live_json), failing naming the path when absent;
so it is one of the cases a stripped run reports as the instance's own. In a run marked as having no operator by design
(ADR-045 rule 9) it is skipped instead, with the line naming the file."""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from instance_fixtures import OPERATOR, OperatorAbsent, live_json  # noqa: E402 — tests/, the script's own directory
import roots  # noqa: E402 — instance_fixtures puts tools/fabric on sys.path
# Every check here is of the operator's file: where the run has no operator by design, live_json prints the SKIP line
# naming it and the file has nothing else to run.
try:
    POLICY = live_json(roots.policy("auto-mode.json", root=OPERATOR))
except OperatorAbsent:
    POLICY = None


def main() -> int:
    if POLICY is None:
        return 0
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    print("the policy itself")
    check("every slot has text", all(isinstance(v, str) and v.strip() for v in POLICY["environment"].values()))
    # Each public repository by name, not the sentence: a new public one (fleetdeck, a fork) must not
    # break the check, and one dropped from the PUBLIC part must.
    public = POLICY["environment"]["Repository visibility"].split("INTERNAL:")[0]
    check("the public repositories are named as such",
          public.startswith("PUBLIC:") and all(f"BlueTeam-OU/{r}" in public.replace(",", " ").split()
                                               for r in ("agent-fabric", "InterWeave", "agent-fabric-fleetdeck")),
          public)
    check("lists hold prose, never \"$defaults\" (the writer adds it)",
          all("$defaults" not in POLICY[k] for k in ("allow", "soft_deny", "hard_deny")))
    # The apply writes GitHub's rulesets: the entry must keep it to the policy's keeper and to registered
    # projects, or the classifier reads it as a licence for any session and any repository.
    applies = [a for a in POLICY["allow"] if "fabric-repo-policy apply" in a]
    check("one entry allows fabric-repo-policy apply", len(applies) == 1, applies)
    check("the apply entry is bound to fabric-coordinator, registered projects, never --fleet-default",
          all("bound to fabric-coordinator" in a and "projects/registry.json" in a and "never with --fleet-default" in a
              for a in applies), applies)
    # The one adb entry (#510, the owner's word of 2026-11-08 for fabric-coordinator's phone order j648)
    # ended with that job (j664). An uninstall or a pm clear deletes a phone's state, so a new grant is the
    # owner's word for a named job, bounded to a package, the lease wrapper and one phone, and lands with
    # the test of those bounds (7f185e033 has the last one); this check fails until it does.
    adb_entries = [a for a in POLICY["allow"] if "adb " in a]
    check("no entry allows adb (the j648 grant ended)", not adb_entries, adb_entries)
    # A cache entry deletes on the agent's own judgement of "regenerable": it must stay a closed list, and
    # ~/.cache/agent-fabric holds live markers (hold/, fallback/) that pass a "nothing holds it open" test.
    cache_entries = [a for a in POLICY["allow"] if "regenerable caches" in a]
    check("one entry allows removing regenerable caches", len(cache_entries) == 1, cache_entries)
    for bound in ("only these regenerable caches of its own", "only while no running process of its own holds them open",
                  "never the profile under ~/.config", "never ~/.cache/agent-fabric"):
        check(f"the cache entry keeps its bound: {bound}", all(bound in a for a in cache_entries), cache_entries)

    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
