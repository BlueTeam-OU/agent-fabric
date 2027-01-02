#!/usr/bin/env python3
"""tests/run.py — every suite agent-fabric has, in one run. The port of tests/run.sh (the shell path stays a forwarder).

  tests/run.py            # all
  tests/run.py python     # only the python suites
  tests/run.py bash       # only the bash suites (launcher, guards, hooks)
  tests/run.py static     # only the static checks (tests/static.py)
  tests/run.py live       # only the engine tests that read the operator's data (tests/instance_fixtures' live readers)

Contract, frozen from run.sh:
  argv     one optional section (all, static, python, bash, live); any other is an invocation error: stderr says so,
           exit 2. CI runs one section a leg, and a misspelt one ran nothing and said "all suites passed" (review of #68).
  stdout   `== <label>` before each suite's own output, the python suites' runner under its own headers, the leak report,
           and last `tests/run.py: <n> suite(s) FAILED` when any failed, else `tests/run.py: all suites passed` (run.sh's
           two lines under the new name). Started by the forwarder tests/run.sh, which sets AGENT_FABRIC_RUNNER=tests/run.sh,
           every line this file prints under its own name says `tests/run.sh:` instead — CI and every reader of the last
           line see what they saw — and the variable does not reach the suites. With
           AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE=1 (CI's jobs, whose authority gate is ci.yml's authority step), an
           authority guard's or the signing checker's exit 4, its refusal for an unreadable operator, is one `NOT
           ENFORCED` line and not a failure; any other status of it still counts.
  exit     0 every suite passed; 1 some failed (the count is on the last line, and `FAILED_SUITES=<n>` is the python
           runner's); 2 an invocation error; 75 a wait for full-suite (a full run) or a cpu slot (any section) ended
           with it still held (fabric-lease's EX_TEMPFAIL); 128+signal when stopped by INT/TERM/HUP (130, 143, 129).

The `live` section is the operator repository's CI entry (BlueTeam-OU/blueteam-fabric, operator-checks.yml): the test files
that call tests/instance_fixtures' live(), live_json() or live_glob(), or name its OPERATOR, selected by reading each file's
syntax tree (reads_the_operator), run through the python runner. `all` does not include it: those files are in `python`
already. The selection rule lives here, in the engine, so a new way of reading the operator is added beside the readers it
names and not in another repository's grep. An empty selection is a failure, never a pass. With
AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE set the section refuses, running nothing: that variable turns every live read into a
skip, and a section made of skips would pass on nothing.

One full local run at a time per host (j298). Thirty accounts running `tests/run.sh` at once loaded a 10-core host to ~90
and turned timing-sensitive suites red that pass alone, so a red full run stopped meaning a defect. A full run (section
`all`) therefore holds `full-suite`, the fabric's host lease (ADR-010): the same file and flock fabric-lease takes,
through lease.py's own functions, so the two exclude each other. A second run waits, saying on stderr who holds it. The
lock is this process's own, not a wrapper's: a wrapper runs its command in a process group of its own, so a KILL to the
caller's group (timeout -s KILL, a harness) ended the wrapper alone and freed the lease while every suite ran on (review
of #323, F1). Held here, the lease ends with the run and nothing else, the kernel releasing it however the run ends; the
descriptor is not inherited, so no suite outlives the run holding it. Not taken: a section run (a quick check is never
blocked), CI (GITHUB_ACTIONS set: a hosted runner is not a fleet host and has no lease directory), a host with no lease
directory or an unopenable lease file (said on stderr, then the run goes on unleased), and AGENT_FABRIC_SUITE_LEASE=0 (a
person who knowingly runs anyway).

Every section, a full or a partial run, also holds one slot of `cpu` (ADR-010 amendment 2026-10-28): the host runs N
heavy builds and suites at a time, each on a thread budget of nproc // N, so a partial run no longer escapes the bound. The
slot is taken after full-suite, in that one order, so two runs never each hold one and wait on the other. It is held in this
process, as full-suite is, and not by exec-ing under a wrapper (lease.hold_and_exec): this process is the parent of many
suites and ends their trees itself, and its descriptor is not inherited, so no suite outlives the run holding the slot. The
suites receive the slot's environment (lease.cpu_child_env): AGENT_FABRIC_TEST_JOBS (set, or lowered when higher),
CARGO_BUILD_JOBS and FABRIC_CPU_SLOT, which makes a cargo shim inside a suite run directly instead of waiting on its
parent's slot. Not taken: nested in a slot (FABRIC_CPU_SLOT set), CI, AGENT_FABRIC_CPU_LEASE=0 (said on stderr),
GITHUB_ACTIONS, a host with no lease directory, and a policy or lease file that cannot be used (said on stderr, then the
run goes on without it).

A test run leaves behind nothing it did not find (the owner, 2026-09-19). The run owns its temporary directory: a fresh
one under short_dir, exported as TMPDIR so every suite — mktemp, Node's os.tmpdir(), Python's tempfile — writes there and
nowhere else. At the end every entry in it is a failure named by path (seventy such directories per run had accumulated
to 120 MB before anyone looked, ADR-021). The directory goes when the run ends, however it ends; because it is this
run's alone, a second run, a pip install or an editor writing into the account's directory at the same time is never
mistaken for a leak. tests/test_run.py proves the report fires on a planted entry.
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SECTIONS = ("all", "static", "python", "bash", "live")
RUNNER_VARIABLE = "AGENT_FABRIC_RUNNER"
# What this run calls itself; main() says "tests/run.sh" when the forwarder started it. Only that one other name is
# accepted: the value is printed, and anything else is ignored.
PROG = "tests/run.py"
# Cleanup ends the suites' processes with TERM, KILLs what is left after this long, and waits about twice as long in all.
TERM_GRACE_S = 5.0
KILL_WAIT_S = 10.0
LEASE_NAME = "full-suite"
LEASE_OFF_VARIABLE = "AGENT_FABRIC_SUITE_LEASE"
LEASE_LABEL = "tests-run"
# A run's scratch holds one suite at a time (they run in sequence), and the largest, test_bootstrap_cli, peaked at 924 MB
# alone (fabric-h2, 2026-12-04, j33): one fabric copy per account it builds, kept to its end. Twice that, for growth.
SCRATCH_FLOOR_MB = 2048
# A full run takes minutes, and a queue of them can be long; a wait that ends is exit 75, fabric-lease's for a timeout.
LEASE_WAIT_S = 7200
# The directory a watcher removes once the run is gone without cleanup (a KILL to the run's group).
WATCHER = ("import os, shutil, sys, time\n"
           "while True:\n"
           "    try:\n"
           "        os.kill(int(sys.argv[1]), 0)\n"
           "    except ProcessLookupError:\n"
           "        break\n"
           "    except PermissionError:\n"
           "        pass\n"
           "    time.sleep(0.2)\n"
           "shutil.rmtree(sys.argv[2], ignore_errors=True)\n")

# The bash-side suites and guards, in the order run.sh ran them: (label, extra environment, argv). `python3` is the
# interpreter running this file, which is the host's (CI's matrix sets it), never a pin.
PY = sys.executable
AUTHORITY_BASE = {"AGENT_FABRIC_CHARTER_BASE": "origin/main"}
AUTHORITY_GUARDS = (".agent-fabric/ authority (this branch)", "charter authority (this branch)")
SIGNING_CHECK = "signatures (this branch)"
BASH_SUITES: list[tuple[str, dict[str, str], list[str]]] = [
    (AUTHORITY_GUARDS[0], AUTHORITY_BASE, [PY, "tools/fabric/guards/agent_fabric_dir_authority.py"]),
    (AUTHORITY_GUARDS[1], AUTHORITY_BASE, [PY, "tools/fabric/guards/charter_authority.py", "{root}"]),
    ("actions pinned by SHA (this tree)", {}, [PY, "policies/check_actions_pinned_by_sha.py"]),
    ("attribution (this branch)", {"AGENT_FABRIC_ATTRIBUTION_BASE": "origin/main"}, [PY, "tools/fabric/guards/ban_generated_by_attribution.py"]),
    (SIGNING_CHECK, {"AGENT_FABRIC_SIGNATURES_BASE": "origin/main"}, [PY, "tools/fabric/guards/ban_unsigned_commits.py"]),
    ("decision-record amendments (this branch)", {"AGENT_FABRIC_ADR_BASE": "origin/main"}, [PY, "tools/fabric/adr.py", "range-check"]),
]
# After docs/split/move-plan.md step D the two authority guards read the operator repository's main, and where no
# operator is readable refuse with a status of their own, OPERATOR_UNREADABLE, every other refusal being exit 2 (ADR-045
# rule 7). A CI job whose authority gate is elsewhere (ci.yml's authority job, which alone is handed the operator and
# runs none of the branch's code) says so with this variable set to 1: there, and only there, that status from one of those two
# guards is said as NOT ENFORCED and not counted. Unset, it stays a failure: a local run must stay loud. The status is
# the guard's own word for why it refused; asking afterwards whether the operator is readable cannot tell an operator
# refusal from a diff that failed (review of #717, F7). The signing checker reads the same operator and is judged in
# that same CI step, so its OPERATOR_UNREADABLE is spared alike: no operator named and none in the engine (j1432). A
# named operator without signing.json is its exit 1, never 4: that is CI's gate refusing, not a missing operator.
GATED_ELSEWHERE_VARIABLE = "AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE"
OPERATOR_GATED = (*AUTHORITY_GUARDS, SIGNING_CHECK)
# tools/fabric/guards/common.py's OPERATOR_UNREADABLE, restated: this file imports nothing of tools/ (test_run's trees
# hold only what a case puts there); test_run pins the two equal.
OPERATOR_UNREADABLE = 4


# tools/fabric/roots.py's ENV_CHECKS_ELSEWHERE, restated for the same reason; test_run pins the two equal.
CHECKS_ELSEWHERE_VARIABLE = "AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE"
# What tests/instance_fixtures offers for reading the operator: the three readers and the root they read from.
LIVE_READERS = ("live", "live_json", "live_glob")
LIVE_MODULE = "instance_fixtures"


def reads_the_operator(src: str) -> bool:
    """Whether a test file's source reads the operator through instance_fixtures. By syntax tree and not by text: a
    comment, a string, `alive(...)` or `self.live(...)` is no read. The operator CI's own grep, this selector's forerunner,
    took a mention in a docstring for one. A file that does not parse is selected: it then runs and goes red, where dropping
    it would hide it from the only job that would have run it."""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return True
    names = (*LIVE_READERS, "OPERATOR")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in LIVE_READERS:
            return True
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == LIVE_MODULE
                and node.attr in names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module == LIVE_MODULE and any(a.name in names for a in node.names):
            return True
    return False


def live_suites(root: str = ROOT) -> list[str]:
    """The repo-relative paths of the test files under `root` that read the operator, sorted."""
    tests = os.path.join(root, "tests")
    found = []
    for name in sorted(os.listdir(tests)):
        if not (name.startswith("test_") and name.endswith(".py")):
            continue
        with open(os.path.join(tests, name), encoding="utf-8", errors="replace") as fh:
            if reads_the_operator(fh.read()):
                found.append(f"tests/{name}")
    return found


# Commands the python runner's pool runs besides tests/test_*.py, under these headers.
POOL_ENTRIES = [["corpus lint", [PY, "tools/fabric/lint.py"]], ["routing check", [PY, "tools/fabric/routing.py", "check"]]]


class Signalled(BaseException):
    """A termination signal, raised so the `finally` that removes the run's directory runs."""


def free_mb(path: str) -> int:
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize // (1024 * 1024)


def short_dir(environ: dict[str, str], free=free_mb) -> str:
    """The run's directories are made SHORT: a unix socket path is limited to 107 bytes, and the account's own TMPDIR
    (~/agent-fabric-tmp/…, /var/tmp/agent-fabric-<login>/… before 2026-10-17) plus a suite's nesting overflowed it for gpg's agent and the relay, and truncated
    paths in assertions (found by the 2026-10-11 parallel trial). The runtime directory is private to the account and
    short; /tmp is the fallback, and also where the run goes when the runtime directory has less than SCRATCH_FLOOR_MB
    free, said on stderr: it is a tmpfs logind sizes at 10% of RAM, and a small host's (768 MB on fabric-h2) is less than
    one suite needs (j33)."""
    runtime = environ.get("XDG_RUNTIME_DIR", "")
    if runtime and os.path.isdir(runtime) and os.access(runtime, os.W_OK):
        room = free(runtime)
        if room >= SCRATCH_FLOOR_MB:
            return runtime
        print(f"{PROG}: {runtime} has {room} MB free, under the {SCRATCH_FLOOR_MB} MB a run needs; scratch goes to /tmp",
              file=sys.stderr, flush=True)
    return "/tmp"


def state_root_for(scratch: str) -> str:
    return os.path.join(scratch, "state-root")


def run_environment(environ: dict[str, str], scratch: str) -> dict[str, str]:
    env = dict(environ)
    env["TMPDIR"] = scratch
    env.pop(RUNNER_VARIABLE, None)
    # A suite that block-buffers its stdout shows nothing in a CI log until it ends (the 2026-10-11 audit could not
    # time a case from one).
    env["PYTHONUNBUFFERED"] = "1"
    # The GZCoord tools speak the READER's language, so a suite that asserts their lines depends on which login runs
    # it: green on a login with no locale directory (CI's) and red on every holder's. The run pins the default locale;
    # the cases that exercise a locale build their own dictionary and pass it explicitly (tools/fabric/gzcoord/i18n.py).
    env["GZCOORD_DEFAULT_LOCALE_ONLY"] = "1"
    # Likewise the account's routing/profiles.json agent layer: a case that forgot its fixture read the running
    # login's launch_provider (j438, j523). Set on every run, slot or none, so resume.SUITE_MARKER reads no profile.
    env["AGENT_FABRIC_SUITE_RUN"] = "1"
    # Likewise the committed control_carrier (ADR-029 rule 18): with the fleet on "dual" or InterWeave alone, an in-process fabric-ctl
    # case appended its fixture replies to the running account's real control-arrivals.jsonl, the parity report's
    # source, and dialled its live agentd socket (#583 F1). The run pins the relay; the dual cases set it themselves.
    env["FABRIC_CONTROL_CARRIER"] = "relay"
    # Likewise the account's state root (runtime/identity.py state_root()): a suite that builds its environment from the
    # session's, minus every AGENT_FABRIC_* variable as test_arm_cli does, resolves it from XDG_STATE_HOME and replaced
    # the account's arming-cache/ and appended to its gh-ledger.jsonl, so sessions were given the engine's git.md and
    # the wrong thresholds (j323). Both variables, because the first is what a stripped environment still has and the
    # second what an unstripped one reads first.
    env["XDG_STATE_HOME"] = state_root_for(scratch)
    # state_root() takes the second as given and appends agent-fabric to the first: the same directory for both, or a
    # suite reading through one variable and writing through the other sees two roots (review of #891, F2).
    env["AGENT_FABRIC_STATE_DIR"] = os.path.join(state_root_for(scratch), "agent-fabric")
    # Likewise the host's managed settings (ADR-043 rule 10): where they are in force the agent files are routed from the
    # installed snapshot they name, so a suite read the host's routing, not its fixture's. The run points the managed
    # directory at an empty one in its scratch; a case that needs a managed file sets its own.
    env["AGENT_FABRIC_MANAGED_ETC"] = os.path.join(scratch, "no-managed-etc")
    # Likewise the account's commit signing: a gpg key with a timestamp that needs the network made five suites'
    # fixture commits fail offline, green in CI and red on the account that signs. Git's environment config outranks
    # every file, so the run's sandboxes never sign. Nor do they start git's automatic housekeeping: a sandbox lives
    # seconds, its gc and maintenance children were about 3,300 processes in the profiled suites (j830), and a detached
    # maintenance holding objects/maintenance.lock raced the next command in several suites. No code under test relies on it.
    env.update(GIT_CONFIG_COUNT="4", GIT_CONFIG_KEY_0="commit.gpgsign", GIT_CONFIG_VALUE_0="false",
               GIT_CONFIG_KEY_1="tag.gpgsign", GIT_CONFIG_VALUE_1="false",
               GIT_CONFIG_KEY_2="gc.auto", GIT_CONFIG_VALUE_2="0",
               GIT_CONFIG_KEY_3="maintenance.auto", GIT_CONFIG_VALUE_3="false")
    return env


def children_of(pid: int) -> list[int]:
    """Direct children, read from /proc: the tree is walked because the suites are NOT in a group of their own — a KILL
    sent to this run's group must keep reaching them."""
    found: list[int] = []
    try:
        entries = os.listdir("/proc")
    except OSError:
        return found
    for name in entries:
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", "rb") as fh:
                stat = fh.read()
        except OSError:
            continue
        # The command name may hold spaces and parentheses: the fields start after the LAST ")".
        fields = stat[stat.rfind(b")") + 2:].split()
        if len(fields) > 1 and fields[1] == str(pid).encode():
            found.append(int(name))
    return found


def descendants(pid: int) -> list[int]:
    out: list[int] = []
    for child in children_of(pid):
        out += descendants(child)
        out.append(child)
    return out


def alive(pid: int) -> bool:
    """A zombie answers kill -0 to the end, so its state is read: a reaped-by-nobody child is not alive."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            return fh.read().rsplit(b")", 1)[1].split()[0] != b"Z"
    except (OSError, IndexError):
        return False


def end_tree(root: int, sleep=time.sleep, term_grace: float = TERM_GRACE_S, kill_wait: float = KILL_WAIT_S,
             graceful: bool = False) -> None:
    """Ends `root` and everything below it, or a suite still writing would recreate the scratch directory or fail in it.
    The root is STOPPED first: a root left running starts its next child the moment one dies (a test script's next step,
    the python runner's next queued suite: 40 of 40 started after the first TERM), and that child is in no earlier
    snapshot. A stopped root starts nothing, and a KILL still ends it. Then the tree is walked again and again, not once:
    TERM until the grace is over, KILL after, until nothing alive is left below the root or the wait is over; the root is
    killed last, never before its children, or they would be reparented out of the walk.
    A root that is `graceful` (the python runner, which buffers its suites' output and ends their trees itself) is asked
    first: it gets TERM, is waited for up to `kill_wait`, and only when it is still there is it treated as above, so a stop
    loses what the running suites had printed only when the runner does not answer."""
    started = time.monotonic()
    if graceful:
        try:
            os.kill(root, signal.SIGTERM)
        except OSError:
            pass
        while alive(root) and time.monotonic() - started < kill_wait:
            sleep(0.1)
        if alive(root):
            # Said, because what follows loses the runner's buffered output without a trace: an empty stdout with the
            # right exit was undiagnosable once (j863, CI run 43417991778).
            print(f"{PROG}: the python runner was still running {kill_wait:g} s after TERM; KILLing it, the output it held is lost",
                  file=sys.stderr, flush=True)
    try:
        os.kill(root, signal.SIGSTOP)
    except OSError:
        pass
    started = time.monotonic()
    termed: set[int] = set()
    while True:
        below = [p for p in descendants(root) if alive(p)]
        if not below:
            break
        elapsed = time.monotonic() - started
        for pid in below:
            # TERM once per process: a handler that cleans up outside the scratch directory must not be interrupted by
            # the next pass's TERM; KILL goes to everything alive once the grace is over.
            if elapsed < term_grace and pid in termed:
                continue
            termed.add(pid)
            try:
                os.kill(pid, signal.SIGTERM if elapsed < term_grace else signal.SIGKILL)
            except OSError:
                pass
        if elapsed > kill_wait:
            break
        sleep(0.1)
    try:
        os.kill(root, signal.SIGKILL)
    except OSError:
        pass


def invoke(label: str | None, argv: list[str], env: dict[str, str], cwd: str, graceful: bool = False) -> int:
    """One suite in the foreground, its output inherited so it appears as it is written. A command that cannot be started
    is a failed suite said by name, never a skipped one; a suite killed by a signal is a failure (negative status)."""
    if label is not None:
        print(f"\n== {label}", flush=True)
    else:
        sys.stdout.flush()
    proc = None
    already = set(children_of(os.getpid()))
    try:
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL)
        except OSError as e:
            print(f"{PROG}: {argv[0]} could not be started: {e}", file=sys.stderr, flush=True)
            return 127
        return proc.wait()
    except BaseException:
        # subprocess.run would kill only its child, orphaning the child's own: the tree is ended while it is still a tree.
        # A second signal must not cut that short (a runner's cancel sends INT, then TERM).
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, signal.SIG_IGN)
        # The signal may land after the child exists and before `proc` holds it (a handler runs between two bytecodes):
        # the children this call added are then the suite, found by what appeared since.
        if proc is not None:
            end_tree(proc.pid, graceful=graceful)
            proc.wait()
        else:
            for pid in sorted(set(children_of(os.getpid())) - already):
                end_tree(pid)
                try:
                    os.waitpid(pid, 0)
                except ChildProcessError:
                    pass
        raise


def leak_snapshot(directory: str) -> list[str]:
    try:
        return sorted(os.listdir(directory))
    except OSError:
        return []


def leak_report(directory: str, before: list[str]) -> bool:
    """Prints every entry not in the snapshot, indented; True if there was one. Names are whole lines: an entry with a
    space or a glob character is printed as itself."""
    left = [n for n in leak_snapshot(directory) if n not in set(before)]
    if not left:
        return False
    print(f"== scratch left behind under {directory} (a suite did not clean up):")
    for name in left:
        print(f"   {name}")
    return True


class LeaseTimeout(Exception):
    pass


def take_lease(what: str, environ: dict[str, str]) -> int | None:
    """The held full-suite lease's descriptor, or None when the run takes none (see the header); LeaseTimeout when the
    wait ends with another holder still on it."""
    if what != "all" or environ.get("GITHUB_ACTIONS") or environ.get(LEASE_OFF_VARIABLE) == "0":
        return None
    fabric = os.path.join(ROOT, "tools", "fabric")
    if fabric not in sys.path:
        sys.path.insert(0, fabric)
    try:
        import lease
    except ImportError as e:
        no_lease(str(e))
        return None
    leases = environ.get("AGENT_FABRIC_LEASES") or lease.DEFAULT_LEASES
    path = os.path.join(leases, LEASE_NAME)
    if not os.path.isdir(leases):
        no_lease(f"no lease directory at {leases}")
        return None
    try:
        fd = lease.open_lease(path)
    except OSError as e:
        no_lease(f"cannot open {path}: {e.strerror}")
        return None
    # fabric-lease's own two steps: a bounded second that outlives any --who probe's shared hold, then the real wait.
    # Any ending before the descriptor is returned closes it: a signal can land after flock granted the lock.
    try:
        if not lease.lock_exclusive(fd, lease.FAIL_FAST_S):
            print(f"{PROG}: {LEASE_NAME} is held by {lease.holder(path)} — waiting up to {LEASE_WAIT_S}s",
                  file=sys.stderr, flush=True)
            if not lease.lock_exclusive(fd, LEASE_WAIT_S):
                print(f"{PROG}: {LEASE_NAME} still held by {lease.holder(path)} after {LEASE_WAIT_S}s", file=sys.stderr,
                      flush=True)
                raise LeaseTimeout
        lease.record(path, LEASE_NAME, LEASE_LABEL)
    except BaseException:
        os.close(fd)
        raise
    return fd


def no_lease(why: str) -> None:
    print(f"{PROG}: no host lease ({why}); running without it", file=sys.stderr, flush=True)


def no_cpu_slot(why: str) -> None:
    print(f"{PROG}: no cpu slot ({why}); running without it", file=sys.stderr, flush=True)


def take_cpu_slot(what: str, environ: dict[str, str]):
    """The held cpu slot (lease.CpuSlot), or None when the run takes none (see the header); LeaseTimeout when the wait
    ends with every slot held. `what` is the section, named in the holder record."""
    if environ.get("GITHUB_ACTIONS"):
        return None
    fabric = os.path.join(ROOT, "tools", "fabric")
    if fabric not in sys.path:
        sys.path.insert(0, fabric)
    try:
        import lease
    except ImportError as e:
        no_cpu_slot(str(e))
        return None
    why = lease.cpu_pass_through(environ)
    if why == "opt-out":
        print(f"{PROG}: {lease.OPT_OUT_ENV}=0 — runs without a cpu slot", file=sys.stderr, flush=True)
    if why:
        return None
    leases = environ.get("AGENT_FABRIC_LEASES") or lease.DEFAULT_LEASES
    if not os.path.isdir(leases):
        no_cpu_slot(f"no lease directory at {leases}")
        return None
    try:
        policy = lease.cpu_policy(environ.get(lease.POLICY_ENV) or None)
        return lease.acquire_cpu(leases, policy, lease.clean_label(f"tests-run {what}"), lease.cpu_wait(policy))
    except lease.Exit as e:
        # refuse() has said why on stderr (reason=...) before raising. 75 is the wait ending; any other code is a policy,
        # wait value or lease file the host cannot give, which never fails a run.
        if e.code == 75:
            raise LeaseTimeout from None
        no_cpu_slot(f"fabric-lease refused, exit {e.code}")
        return None
    except ImportError as e:
        # An installed lease.py has no roots.py to find the repository's policy with: no policy, no slot count.
        no_cpu_slot(f"no host-load policy: {e}")
        return None


def run_live(env: dict[str, str], environ: dict[str, str]) -> int:
    """The live section: 1 when it failed before or in running, else 0. No entries go to the runner: the lint and the
    routing check are the python section's and say nothing of the operator."""
    if environ.get(CHECKS_ELSEWHERE_VARIABLE):
        print(f"{PROG}: live: {CHECKS_ELSEWHERE_VARIABLE} is set, which makes every live read a skip; the section would "
              "pass on nothing and refuses", flush=True)
        return 1
    suites = live_suites()
    if not suites:
        print(f"{PROG}: live: no engine test reads the operator through tests/instance_fixtures: the selection is broken",
              flush=True)
        return 1
    print(f"{PROG}: live: {len(suites)} test file(s) read the operator's data", flush=True)
    return invoke(None, [PY, os.path.join(HERE, "run_python_suites.py"), "--suites", json.dumps(suites)], env, ROOT,
                  graceful=True) != 0


def main(argv: list[str] | None = None, environ: dict[str, str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    environ = dict(os.environ if environ is None else environ)
    global PROG
    PROG = "tests/run.sh" if environ.get(RUNNER_VARIABLE) == "tests/run.sh" else "tests/run.py"
    what = args[0] if args else "all"
    if len(args) > 1 or what not in SECTIONS:
        print(f"{PROG}: no section '{' '.join(args)}' (all, static, python, bash, live)", file=sys.stderr)
        return 2
    scratch = tempfile.mkdtemp(prefix="af-t.", dir=short_dir(environ))
    env = run_environment(environ, scratch)
    watcher = None
    held = None
    slot = None
    previous = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    failed = 0
    try:
        def stop(signum, _frame):
            raise Signalled(signum)
        for s in previous:
            signal.signal(s, stop)
        # KILL cannot be trapped, and a group KILL (timeout -s KILL, a harness killing by group) ends the suites with
        # this process but runs no cleanup. A watcher in its own session, so that group KILL misses it, removes the
        # directory once this process is gone; cleanup stops it on every other ending.
        watcher = subprocess.Popen([sys.executable, "-c", WATCHER, str(os.getpid()), scratch], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        # After the handlers and the watcher: a signal during the wait is the run's own ending, 128+N, and a group KILL
        # during it still leaves no directory (review of #323, N1).
        held = take_lease(what, environ)
        # After full-suite, always in that order (header). A signal during either wait is the run's own ending.
        slot = take_cpu_slot(what, environ)
        if slot is not None:
            import lease
            env = lease.cpu_child_env(env, slot)
        # Made before the leak snapshot, so what a suite writes into it is not an entry the scratch report names.
        os.mkdir(state_root_for(scratch))
        before = leak_snapshot(scratch)
        if what in ("all", "static"):
            failed += invoke("static (bash -n, shellcheck, ruff)", [PY, os.path.join(HERE, "static.py")], env, ROOT) != 0
        if what in ("all", "python"):
            # The lint and the routing check run in the runner's pool beside the suites (3 of 4 cores were idle while they ran
            # alone after it), in the environment and cwd the suites get, and count in its FAILED_SUITES.
            failed += invoke(None, [PY, os.path.join(HERE, "run_python_suites.py"), "--entries", json.dumps(POOL_ENTRIES)],
                             env, ROOT, graceful=True) != 0
        if what in ("all", "bash"):
            # The branch's authority, from the branch's own copy of the guards: the local check. CI's verdict is main's
            # copy, run in ci.yml's authority job, where nothing of the branch runs, since a contributor's tests and modules run
            # here first (docs/live-checks/2026-10-01-guard-shadowing.md).
            for label, extra, cmd in BASH_SUITES:
                status = invoke(label, [ROOT if a == "{root}" else a for a in cmd], {**env, **extra}, ROOT)
                if status == OPERATOR_UNREADABLE and label in OPERATOR_GATED and env.get(GATED_ELSEWHERE_VARIABLE) == "1":
                    print(f"{PROG}: {label}: NOT ENFORCED here, the operator is unreadable (exit {OPERATOR_UNREADABLE}, the "
                          f"guard's refusal above); {GATED_ELSEWHERE_VARIABLE}=1: CI's authority step, handed the operator, "
                          "is this branch's authority gate", flush=True)
                    continue
                failed += status != 0
        if what == "live":
            failed += run_live(env, environ)
        print(flush=True)
        failed += leak_report(scratch, before)
        if failed:
            print(f"{PROG}: {failed} suite(s) FAILED")
            return 1
        print(f"{PROG}: all suites passed")
        return 0
    except Signalled as s:
        return 128 + int(s.args[0])
    except LeaseTimeout:
        return 75
    finally:
        # Cleanup must not be interrupted by a second signal. Every suite's tree was ended by invoke() as the signal
        # passed through it; the watcher is the only other child, and is killed below.
        for sig in previous:
            signal.signal(sig, signal.SIG_IGN)
        shutil.rmtree(scratch, ignore_errors=True)
        if watcher is not None:
            watcher.kill()
            watcher.wait()
        # Last, once every suite is ended: the next run may start the moment they are released, the reverse of the order
        # they were taken in.
        if slot is not None:
            slot.release()
        if held is not None:
            os.close(held)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
