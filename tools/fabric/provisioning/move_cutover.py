"""tools/fabric/provisioning/move_cutover.py — the cut-over verb of move_agent.py (j189; plan
section 3.5 steps 5-6): the source stopped, and once the placement change is merged the
target's control agent started and asked.

  1. on the source (while the registry still places the login there, or when --from names
     it; once the placement names the target --from is required, nothing else records that the
     source was stopped): the carrier's units down (while the source is still the placement,
     `fabric-ctl <login> <carrier stop op> --via hostexec` (control/carrier_install.py STOP_OP)),
     then every enabled `agent-fabric-*` user unit and every carrier unit of the account
     disabled and stopped, the control agent among them, each read back. Two daemons must never answer for one agent id; the stop
     comes first and is read back, and nothing on the target starts before it.
  2. while the placement still names the source: say so and exit 3 (waiting on a merge).
  3. once it names the target: enable and start the control agent there, start the
     carrier's units through it (START_OP), and ask `fabric-ctl <login> ping`.

Every step is idempotent, so a re-run after the merge converges; the units are reached the
way control/units.py reaches them (the operator's sudo through hostexec, the user bus named
by hand) and the result is always read back with is-active, never taken from an exit status.
"""
from __future__ import annotations

import json
import re
import subprocess

from control import units
from control.carrier_install import CARRIER_NAME, CARRIER_START_BUDGET_S, CARRIER_STOP_BUDGET_S, START_OP, STOP_OP
from provisioning.move import ACCOUNT_JOBS, JOBS_FILE, OPEN_EXIT, Env, Refused, read_json

UNIT_PATTERN = "agent-fabric-*"
UNIT_NAME = re.compile(r"agent-fabric-[A-Za-z0-9_.@-]+\.(service|timer)")
# The carrier's own units are stopped by name on the source, not through fabric-ctl: once the placement names the target
# fabric-ctl addresses the target, so a stop sent that way would stop the wrong host's carrier.
CARRIER_PATTERN = f"{CARRIER_NAME}-*"
CARRIER_UNIT = re.compile(rf"{re.escape(CARRIER_NAME)}-(daemon|client)@[A-Za-z0-9_.-]+\.service")
STEP_TIMEOUT_S = 120
PING_TRIES = 6
PING_PAUSE_S = 5


class CutOver:
    def __init__(self, env: Env, login: str, target: str, *, source: str = "", dry: bool = False):
        self.e, self.login, self.target, self.dry = env, login, target, dry
        self.source = source
        self.say = env.say

    def run_op(self, host: str, argv: list[str], timeout: float) -> tuple[int, str, str]:
        r = self.e.hx.run(host, argv, timeout=timeout)
        return r.rc, r.out, r.err

    def ctl(self, op: str, *extra: str, timeout: float = 120, via: bool = True) -> int:
        # An action op goes by hostexec (no carrier needed to stop or start one); a read such as ping goes the way every
        # other caller's does, over the carrier, which is what the cut-over must prove (fabric-ctl refuses --via on a read).
        argv = [self.e.fabric_ctl, self.login, op, *(["--via", "hostexec"] if via else []), *extra, "--timeout", str(round(timeout))]
        try:
            return subprocess.run(argv, stdin=subprocess.DEVNULL, timeout=timeout + 60, env=self.e.hx.env).returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            self.say(f"fabric-ctl {op}: {exc}")
            return 127

    def run(self) -> int:
        reg = read_json(self.e.hosts_path)
        hosts = reg.get("hosts") if isinstance(reg, dict) and isinstance(reg.get("hosts"), dict) else {}
        placed = str((reg.get("placement") or {}).get(self.login, "")) if isinstance(reg, dict) and isinstance(reg.get("placement"), dict) else ""
        if self.target not in hosts:
            raise Refused(f"the target {self.target} is not registered in runtime/hosts/registry.json")
        if not placed:
            raise Refused(f"{self.login} is placed nowhere in the registry; a cut-over needs the login placed on the source or the target")
        if placed not in (self.target, self.source) and placed not in hosts:
            raise Refused(f"{self.login} is placed on '{placed}', which is not a registered host")
        if placed == self.target and not self.source:
            # Nothing records that the source was stopped; an unchecked source must not be taken for a stopped one.
            raise Refused(f"the placement already names {self.target} and no --from was given: run this verb with --from <source> "
                          f"(it stops the source and reads it back, then starts {self.target}); better, run it before the placement change")
        old = placed if placed != self.target else self.source
        if placed and placed != self.target and self.source and self.source != placed:
            raise Refused(f"--from {self.source} is not where {self.login} is placed ({placed})")
        if old == self.target:
            raise Refused(f"the source and the target are both {old}")
        if self.target_started():
            if placed != self.target:
                raise Refused(f"the control agent of {self.login} is already started on {self.target} (enabled, or running without being enabled), but the registry places {self.login} on "
                              f"{placed}: two hosts would answer for one agent id; disable it there first "
                              f"(systemctl --user disable --now {units.UNIT} as {self.login}), or run the move again")
            # A target that has run owns its jobs: they moved on from the source's on purpose.
        else:
            self.jobs_agree(old)
        self.stop_source(old, via_ctl=(old == placed))
        if placed != self.target:
            self.say(f"waiting on the placement change: runtime/hosts/registry.json places {self.login} on {placed or '(nowhere)'}, "
                     f"not on {self.target}; merge it (the coordinator's), then run this verb again")
            return OPEN_EXIT
        self.start_target()
        return 0

    def target_started(self) -> bool:
        """Whether the target's control agent has been started for good: it is ENABLED. The move leaves it disabled (leave_dormant)
        and start_target enables it (a bootstrap run on the target does too, which the README warns of), and an enabled unit stays so
        when the daemon dies, so the answer survives a crash and does not depend on what systemd still remembers of a stopped unit.
        A daemon running but not enabled (fabric-ctl control-start) counts as started too."""
        uid = self.step(lambda: units.user_uid(self.run_op, self.target, self.login, STEP_TIMEOUT_S))
        rc, out, err = self.step(lambda: units.systemctl(self.run_op, self.target, self.login, uid, "is-enabled", STEP_TIMEOUT_S, units.UNIT))
        word = out.strip().splitlines()[-1] if out.strip() else ""
        if word in ("enabled", "enabled-runtime"):
            return True
        if word == "disabled":
            # Started by hand or by control-start (a start, not an enable): running is as good as started.
            state = self.step(lambda: units.is_active(self.run_op, self.target, self.login, uid, STEP_TIMEOUT_S))
            return state not in units.STOPPED_STATES
        raise Refused(f"whether the control agent of {self.login} is enabled on {self.target} could not be read "
                      f"(exit {rc}: {units._say(err) or units._say(out)}); the cut-over does not guess it")

    def job_table(self, host: str) -> list[tuple[str, str]]:
        r = self.e.hx.run(host, [ACCOUNT_JOBS, "list", "--json", "--all"], login=self.login, timeout=STEP_TIMEOUT_S)
        try:
            rows = json.loads(r.out) if r.ok else None
        except ValueError:
            rows = None
        if not isinstance(rows, list) or not all(isinstance(j, dict) and isinstance(j.get("id"), str) for j in rows):
            raise Refused(f"{self.login}'s job list on {host} could not be read ({r.why(False)}); the cut-over does not guess it")
        return sorted((j["id"], str(j.get("state", ""))) for j in rows)

    def jobs_agree(self, source: str) -> None:
        """The source stays live between the move and here, so its jobs may have changed since they were carried: the target must
        start from the jobs the source stops with, and an active job is stopped mid-flight (the move refuses one, too)."""
        there, here = self.job_table(source), self.job_table(self.target)
        active = [i for i, st in there if st == "active"]
        if active:
            raise Refused(f"{self.login} has an active job on {source} ({', '.join(active)}); finish, pause or deliver it first")
        if there != here:
            raise Refused(f"the jobs of {self.login} on {source} are not the ones carried to {self.target} "
                          f"({len(there)} there, {len(here)} here, or another state): they changed since the move; nothing was stopped. The target's control agent is "
                          f"disabled (read just now: the move left it dormant), so its list is the carried copy: remove {JOBS_FILE} on {self.target} as {self.login}, run the move again (it carries the list afresh), then this verb")

    # ---- the source -------------------------------------------------------------------------------------------------------
    def stop_source(self, host: str, *, via_ctl: bool) -> None:
        if self.dry:
            self.say(f"would: on {host}: " + (f"fabric-ctl {self.login} {STOP_OP} --via hostexec; then " if via_ctl else "")
                     + f"disable --now every enabled {UNIT_PATTERN} user unit and every {CARRIER_PATTERN} unit of {self.login}, and read each back")
            return
        if via_ctl:
            rc = self.ctl(STOP_OP, timeout=CARRIER_STOP_BUDGET_S)
            if rc != 0:
                raise Refused(f"fabric-ctl {self.login} {STOP_OP} --via hostexec on {host} failed (exit {rc}); the target is not started")
            self.say(f"1. {host}: the carrier's units are stopped")
        uid = self.step(lambda: units.user_uid(self.run_op, host, self.login, STEP_TIMEOUT_S))
        listing = self.step(lambda: units.systemctl(self.run_op, host, self.login, uid, "list-unit-files", STEP_TIMEOUT_S,
                                                    UNIT_PATTERN, ("--state=enabled", "--no-legend", "--plain")))
        # systemd exits 1 and prints nothing, on either stream, when no unit matches; a bus, sudo or timeout failure is also exit 1,
        # with its reason on stderr, and is never "nothing enabled".
        if listing[0] not in (0, 1) or (listing[0] == 1 and (listing[1].strip() or listing[2].strip())):
            raise Refused(f"the enabled units of {self.login} on {host} could not be listed (exit {listing[0]}: "
                          f"{units._say(listing[2]) or units._say(listing[1])})")
        names = [ln.split()[0] for ln in listing[1].splitlines() if ln.split() and UNIT_NAME.fullmatch(ln.split()[0])]
        loaded = self.step(lambda: units.systemctl(self.run_op, host, self.login, uid, "list-units", STEP_TIMEOUT_S,
                                                   CARRIER_PATTERN, ("--all", "--no-legend", "--plain")))
        if loaded[0] != 0:
            raise Refused(f"the carrier's units of {self.login} on {host} could not be listed (exit {loaded[0]})")
        names += [ln.split()[0] for ln in loaded[1].splitlines() if ln.split() and CARRIER_UNIT.fullmatch(ln.split()[0])]
        for unit in names:
            self.act("disable", host, uid, unit, ("--now",))
        # The control agent is stopped whether or not it was enabled: it is the one unit that answers for the agent id.
        for unit in sorted(set(names) | {units.UNIT}):
            state = self.step(lambda u=unit: units.is_active(self.run_op, host, self.login, uid, STEP_TIMEOUT_S, u))
            if state not in units.STOPPED_STATES:
                self.act("stop", host, uid, unit)
                state = self.step(lambda u=unit: units.is_active(self.run_op, host, self.login, uid, STEP_TIMEOUT_S, u))
            if state not in units.STOPPED_STATES:
                raise Refused(f"{unit} of {self.login} on {host} reads {state} after the stop; the target is not started")
        self.say(f"1. {host}: {len(names)} user unit(s) disabled and stopped, the control agent inactive")

    def act(self, verb: str, host: str, uid: int, unit: str, flags: tuple[str, ...] = ()) -> None:
        rc, out, err = self.step(lambda: units.systemctl(self.run_op, host, self.login, uid, verb, STEP_TIMEOUT_S, unit, flags))
        if rc != 0:
            raise Refused(f"systemctl --user {verb} {unit} as {self.login} on {host} (exit {rc}): {units._say(err) or units._say(out)}")

    def step(self, call):
        try:
            return call()
        except units.StepFailed as exc:
            raise Refused(str(exc)) from None

    # ---- the target -------------------------------------------------------------------------------------------------------
    def start_target(self) -> None:
        host = self.target
        if self.dry:
            self.say(f"would: on {host}: systemctl --user enable --now {units.UNIT} as {self.login}; fabric-ctl {self.login} {START_OP} "
                     f"--via hostexec; fabric-ctl {self.login} ping")
            return
        uid = self.step(lambda: units.user_uid(self.run_op, host, self.login, STEP_TIMEOUT_S))
        self.act("enable", host, uid, units.UNIT, ("--now",))
        # What the move left disabled (leave_dormant): the harness and the timers, started again with the control agent.
        files = self.step(lambda: units.systemctl(self.run_op, host, self.login, uid, "list-unit-files", STEP_TIMEOUT_S,
                                                  UNIT_PATTERN, ("--no-legend", "--plain")))
        if files[0] != 0:
            raise Refused(f"the unit files of {self.login} on {host} could not be listed (exit {files[0]})")
        for name in sorted({ln.split()[0] for ln in files[1].splitlines() if ln.split()}):
            if UNIT_NAME.fullmatch(name) and (name.endswith(".timer") or name == units.HARNESS_UNIT):
                self.act("enable", host, uid, name, ("--now",))
        self.e.sleep(units.SETTLE_S)
        state = self.step(lambda: units.is_active(self.run_op, host, self.login, uid, STEP_TIMEOUT_S))
        if state != "active":
            raise Refused(f"{units.UNIT} of {self.login} on {host} reads {state} after the start")
        self.say(f"2. {host}: the control agent is active")
        # The action's own budget: a render alone may take RENDER_TIMEOUT_S, and a shorter bound here reports a start that is still going as failed.
        rc = self.ctl(START_OP, timeout=CARRIER_START_BUDGET_S)
        if rc != 0:
            raise Refused(f"fabric-ctl {self.login} {START_OP} --via hostexec on {host} failed (exit {rc}): the roster row may not be merged yet")
        for _ in range(PING_TRIES):
            if self.ctl("ping", timeout=30, via=False) == 0:
                self.say(f"3. fabric-ctl {self.login} ping answers (the address is now {host}/{self.login})")
                return
            self.e.sleep(PING_PAUSE_S)
        raise Refused(f"fabric-ctl {self.login} ping did not answer in {PING_TRIES} tries; the control agent on {host} is running")
