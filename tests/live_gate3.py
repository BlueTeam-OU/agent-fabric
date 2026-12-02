#!/usr/bin/env python3
"""NOT part of the suite (the name is not test_*): gate 3's live read-back (plan §4) of the ops control_link.RELAY_ONLY_OPS names, against
python-dev-02 and python-dev-03 only (but see interweave-mode below), run as the OPERATOR (the signing key is the operator's). The relay is
not stopped or touched: control_carrier is set to "interweave" for each command by FABRIC_CONTROL_CARRIER in that command's own environment,
the config file untouched, so every op takes the carrier-alone path.

    live_gate3.py reads     the carrier read on both (the normal path, then forced through hostexec), then interweave-mode. That is a
                            signed write: it rewrites transport-mode.json's set_by and set_at even when the mode is unchanged, and a move
                            to carrier-only first reads the WHOLE fleet's modes (fabric-ctl, ctl._carrier_only_blockers), by the carrier
                            and by hostexec for an account that did not answer; one account that reports relay-record or stays silent
                            makes that step exit 2. So the write goes only to an account whose read just before it shows carrier-only;
                            for any other the step is skipped, said, and the run is red.
    live_gate3.py actions   python-dev-03 ONLY: interweave-install (units up), interweave-stop, interweave-start, each followed by a forced
                            hostexec read. Run it only after the broadcast and after python-dev-03's session is told.

Each op prints its command, time, exit and whole answer, and the run is filed as $OUT_DIR/gate3-<part>-<time>.txt (default: the current
directory; created 0600, never replaced). Exit 0 when every step exited 0 and the record was written; 1 when a step did not; 3 when the
record could not be written.

Lives in Python, not bash: a script with a loop and a case is not a forwarder (ADR-040 §5), and the allowlist only shrinks.
"""
from __future__ import annotations

import datetime
import os
import pwd
import re
import socket
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric", "gzcoord"))

from control import ctl as fabric_ctl  # noqa: E402
LOGINS = ("python-dev-02", "python-dev-03")
ACTION_LOGIN = "python-dev-03"
CARRIER_ONLY = re.compile(r'"mode": *"carrier-only"')
# A step may run as long as fabric-ctl itself waits for that op and a margin: a shorter limit would kill fabric-ctl while the account still
# works, lose the answer and send the next op into the install's lock. For an op that asks one account that is its own default --timeout
# (T); the move to carrier-only is the exception, see fleet_budget.
MARGIN_S = 120
# The fleet's pinned Python, as bin/fabric-ctl runs it, so the forced read builds the request fabric-ctl would.
PINNED_PYTHON = os.environ.get("AGENT_FABRIC_PYTHON") or "/usr/local/bin/fabric-python"


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Record:
    """What is printed and filed: every line goes to both, and a file that cannot be written is a failed run, never a silent one."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.failed_steps = 0
        self.file_error: str | None = None
        try:
            self._fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        except OSError as e:
            self._fd = -1
            self.file_error = f"{path}: {e.strerror or e}"

    def line(self, text: str = "") -> None:
        print(text, flush=True)
        if self._fd >= 0:
            try:
                os.write(self._fd, (text + "\n").encode("utf-8", "replace"))
            except OSError as e:
                self.file_error = f"{self.path}: {e.strerror or e}"
                os.close(self._fd)
                self._fd = -1

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)


def budget(login: str, op: str, *extra: str) -> float:
    """fabric-ctl's own wait for this op, from the one place that decides it (ctl.parse_args), plus the margin."""
    return float(fabric_ctl.parse_args(["--json", login, op, *extra])["timeout"]) + MARGIN_S


def fleet_budget(login: str) -> float:
    """The move to carrier-only reads the WHOLE fleet first (ctl._carrier_only_blockers): the carrier read for all, then each account the
    carrier did not reach one at a time through hostexec, up to T each, and only then the write, up to T again. So T * (placed accounts + 2)
    bounds it from above, and the margin covers the hand-offs and the carrier's own first-answer wait."""
    t = float(fabric_ctl.parse_args(["--json", login, "interweave-mode", "--mode", "carrier-only"])["timeout"])
    return t * (len(fabric_ctl.placements()) + 2) + MARGIN_S


def step(rec: Record, env: dict[str, str], label: str, argv: list[str], timeout_s: float) -> str:
    """Run one op with its own environment, write its command, time, whole answer and exit; return the answer."""
    rec.line(f"=== {label}")
    rec.line(f"--- command: {' '.join(argv)}")
    rec.line(f"--- time: {now()}")
    try:
        p = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout_s,
                           check=False)
        answer, code = p.stdout.decode("utf-8", "replace").rstrip("\n"), str(p.returncode)
        failed = p.returncode != 0
    except subprocess.TimeoutExpired as e:
        answer = (e.stdout or b"").decode("utf-8", "replace").rstrip("\n")
        code, failed = f"timeout after {round(timeout_s)} s", True
    except OSError as e:
        answer, code, failed = f"could not run: {e.strerror or e}", "not run", True
    if answer:
        rec.line(answer)
    rec.line(f"--- exit: {code}")
    rec.line()
    if failed:
        rec.failed_steps += 1
    return answer


def head_of_checkout() -> str:
    """The commit this record's code is at, so a filed record can be checked against it; said plainly when it cannot be read."""
    try:
        p = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        return f"unknown ({e})"
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else f"unknown (git exit {p.returncode})"


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in ("reads", "actions"):
        print("usage: live_gate3.py reads|actions", file=sys.stderr)
        return 2
    part = argv[0]
    if not os.access(PINNED_PYTHON, os.X_OK):
        print(f"live_gate3: no pinned Python at {PINNED_PYTHON}", file=sys.stderr)
        return 127
    env = dict(os.environ, FABRIC_CONTROL_CARRIER="interweave", AGENT_FABRIC_ROOT=os.environ.get("AGENT_FABRIC_ROOT") or ROOT)
    ctl = os.path.join(ROOT, "bin", "fabric-ctl")
    forced = [PINNED_PYTHON, "-I", os.path.join(ROOT, "tests", "live_gate3_hostexec_read.py")]
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    rec = Record(os.path.join(os.environ.get("OUT_DIR") or ".", f"gate3-{part}-{stamp}.txt"))
    if rec.file_error:
        print(f"live_gate3: the record cannot be written ({rec.file_error}); nothing was run", file=sys.stderr)
        return 3
    rec.line(f"# gate 3 read-back, part {part}, {now()}, as {pwd.getpwuid(os.geteuid()).pw_name} on {socket.gethostname().split('.')[0]}, "
             f"checkout {head_of_checkout()}")
    rec.line("# FABRIC_CONTROL_CARRIER=interweave (per command; the config file untouched)")
    if part == "reads":
        for login in LOGINS:
            step(rec, env, f"carrier read, normal path, {login}", [ctl, login, "interweave", "--json"], budget(login, "interweave"))
            step(rec, env, f"carrier read, forced through hostexec, {login}", [*forced, login], budget(login, "interweave"))
        for login in LOGINS:
            read = step(rec, env, f"interweave-mode: its own mode, read first, {login}", [ctl, login, "interweave", "--json"], budget(login, "interweave"))
            # The write only for an account that already holds carrier-only: this is the read-back of "the mode it has", never a move.
            if CARRIER_ONLY.search(read):
                step(rec, env, f"interweave-mode --mode carrier-only (rewrites set_by/set_at), {login}",
                     [ctl, login, "interweave-mode", "--mode", "carrier-only", "--json"], fleet_budget(login))
            else:
                rec.line(f"=== interweave-mode skipped for {login}: the read above does not show mode carrier-only")
                rec.line("--- exit: skipped")
                rec.line()
                rec.failed_steps += 1
    else:
        step(rec, env, f"interweave-install, units up, {ACTION_LOGIN}", [ctl, ACTION_LOGIN, "interweave-install", "--json"], budget(ACTION_LOGIN, "interweave-install"))
        step(rec, env, f"forced read after install, {ACTION_LOGIN}", [*forced, ACTION_LOGIN], budget(ACTION_LOGIN, "interweave"))
        step(rec, env, f"interweave-stop, {ACTION_LOGIN}", [ctl, ACTION_LOGIN, "interweave-stop", "--json"], budget(ACTION_LOGIN, "interweave-stop"))
        step(rec, env, f"forced read after stop, {ACTION_LOGIN}", [*forced, ACTION_LOGIN], budget(ACTION_LOGIN, "interweave"))
        step(rec, env, f"interweave-start, {ACTION_LOGIN}", [ctl, ACTION_LOGIN, "interweave-start", "--json"], budget(ACTION_LOGIN, "interweave-start"))
        step(rec, env, f"forced read after start, {ACTION_LOGIN}", [*forced, ACTION_LOGIN], budget(ACTION_LOGIN, "interweave"))
    rec.close()
    if rec.file_error:
        print(f"live_gate3: the record was not fully written ({rec.file_error})", file=sys.stderr)
        return 3
    print(f"filed: {rec.path}", file=sys.stderr)
    if rec.failed_steps:
        print(f"live_gate3: {rec.failed_steps} step(s) did not exit 0", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
