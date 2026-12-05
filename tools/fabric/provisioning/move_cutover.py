"""tools/fabric/provisioning/move_cutover.py — the cut-over verb of move_agent.py (j189; plan
section 3.5 steps 5-6): the source stopped, and once the placement change is merged the
target's control agent started and asked.

  1. on the source (while the registry still places the login there, or when --from names
     it): the carrier's units down (`fabric-ctl <login> <carrier stop op> --via hostexec` (control/carrier_install.py STOP_OP)),
     then every enabled `agent-fabric-*` user unit disabled and stopped, the control agent
     among them, each read back. Two daemons must never answer for one agent id; the stop
     comes first and is read back, and nothing on the target starts before it.
  2. while the placement still names the source: say so and exit 3 (waiting on a merge).
  3. once it names the target: enable and start the control agent there, start the
     carrier's units through it (START_OP), and ask `fabric-ctl <login> ping`.

Every step is idempotent, so a re-run after the merge converges; the units are reached the
way control/units.py reaches them (the operator's sudo through hostexec, the user bus named
by hand) and the result is always read back with is-active, never taken from an exit status.
"""
from __future__ import annotations

import re
import subprocess

from control import units
from control.carrier_install import START_OP, STOP_OP
from provisioning.move import OPEN_EXIT, Env, Refused, read_json

UNIT_PATTERN = "agent-fabric-*"
UNIT_NAME = re.compile(r"agent-fabric-[A-Za-z0-9_.@-]+\.(service|timer)")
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
        if placed not in (self.target, self.source) and placed not in hosts:
            raise Refused(f"{self.login} is placed on '{placed}', which is not a registered host")
        old = placed if placed != self.target else self.source
        if placed and placed != self.target and self.source and self.source != placed:
            raise Refused(f"--from {self.source} is not where {self.login} is placed ({placed})")
        if old == self.target:
            raise Refused(f"the source and the target are both {old}")
        if old:
            self.stop_source(old)
        else:
            self.say(f"the source is not re-checked: the placement names {self.target} and no --from was given "
                     "(move_agent.py <login> --to <host> --cut-over --from <source> stops and reads it again)")
        if placed != self.target:
            self.say(f"waiting on the placement change: runtime/hosts/registry.json places {self.login} on {placed or '(nowhere)'}, "
                     f"not on {self.target}; merge it (the coordinator's), then run this verb again")
            return OPEN_EXIT
        self.start_target()
        return 0

    # ---- the source -------------------------------------------------------------------------------------------------------
    def stop_source(self, host: str) -> None:
        if self.dry:
            self.say(f"would: on {host}: fabric-ctl {self.login} {STOP_OP} --via hostexec; then disable --now every enabled "
                     f"{UNIT_PATTERN} user unit of {self.login}, and read each back")
            return
        rc = self.ctl(STOP_OP)
        if rc != 0:
            raise Refused(f"fabric-ctl {self.login} {STOP_OP} --via hostexec on {host} failed (exit {rc}); the target is not started")
        self.say(f"1. {host}: the carrier's units are stopped")
        uid = self.step(lambda: units.user_uid(self.run_op, host, self.login, STEP_TIMEOUT_S))
        listing = self.step(lambda: units.systemctl(self.run_op, host, self.login, uid, "list-unit-files", STEP_TIMEOUT_S,
                                                    UNIT_PATTERN, ("--state=enabled", "--no-legend", "--plain")))
        if listing[0] != 0:
            raise Refused(f"the enabled units of {self.login} on {host} could not be listed (exit {listing[0]})")
        names = [ln.split()[0] for ln in listing[1].splitlines() if ln.split() and UNIT_NAME.fullmatch(ln.split()[0])]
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
        self.e.sleep(units.SETTLE_S)
        state = self.step(lambda: units.is_active(self.run_op, host, self.login, uid, STEP_TIMEOUT_S))
        if state != "active":
            raise Refused(f"{units.UNIT} of {self.login} on {host} reads {state} after the start")
        self.say(f"2. {host}: the control agent is active")
        rc = self.ctl(START_OP)
        if rc != 0:
            raise Refused(f"fabric-ctl {self.login} {START_OP} --via hostexec on {host} failed (exit {rc}): the roster row may not be merged yet")
        for _ in range(PING_TRIES):
            if self.ctl("ping", timeout=30, via=False) == 0:
                self.say(f"3. fabric-ctl {self.login} ping answers (the address is now {host}/{self.login})")
                return
            self.e.sleep(PING_PAUSE_S)
        raise Refused(f"fabric-ctl {self.login} ping did not answer in {PING_TRIES} tries; the control agent on {host} is running")
