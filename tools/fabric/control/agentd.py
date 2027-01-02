"""tools/fabric/control/agentd.py — the control agent (ADR-040 Wave 8): the
Python port of runtime/control/agentd.mjs, which step s8 deleted; the unit
runs this file under the pinned fabric-python. One process per account, run as the
login: it answers the coordinator's requests on the control channel with
what the account can say about itself (control/ops), and carries out the
signed actions (upgrade, secrets-sync, jobs-add, local-prune,
secrets-selftest, pool-add, tools-install, gateway-install, the carrier's install, restart).

  python3 tools/fabric/control/agentd.py          the daemon: block, answer, repeat
  python3 tools/fabric/control/agentd.py --once   answer what is pending, then exit
  python3 tools/fabric/control/agentd.py --self   print this account's status, no relay

THE RULES OF THE CHANNEL, THE READ AND THE FENCE (carried over from the Node's
header, deleted in step s8):

THE CHANNEL. runtime/control/config.json names it (fabric:control) and
the relay — the same one the fleet's GZCoord traffic rides. A control
channel carries JSON records, not GZCOORD/1 messages, and no session
ever drains it (inbox.py refuses a channel ending in :control). There
is no point-to-point delivery: every agent reads every record and
answers the ones addressed to it (`to` its address, a list holding it,
or "*"); the coordinator reads the replies by `in_reply_to`.

THE READ. No consumer cursor and no ack: the relay's `since_id` is an
explicit cursor, so a restart never replays history — the agent primes
from the newest record on the channel and waits after it, 55 s a poll.
A `since_id_not_found` (the relay's history was cleared) re-primes.

THE FENCE, v1. A request is answered only when its `from` is a host
operator's address, or the registry's `coordinator` address, as runtime/hosts/registry.json places it — except a
PUBLIC op (control/ops PUBLIC_OPS: `presence`, `pool-list`, `pool-claim`, `job-state` and `state`), answered for any placed
<host>/<login>, since every sender needs it and a relay-token holder
could already get it by forging an operator's `from` on an unsigned
read op (pool-claim is the one unsigned op that writes: one field, the
claimant, ADR-029 §5 rule 4) — read
again for every record, so a pull that changes the registry counts at
once, and the identity section asks whoami() per request, so a rebind
shows without a restart (review, 2026-09-17) — (a claim,
not a proof — the relay verifies no sender; it stops any other session
from asking), its op is one of the closed set, its `ts` plus `ttl_s` is
not in the past, and its id was not seen before (an LRU of 256). An
ACTION op (sign.ACTION_OPS) additionally needs `sig`, an Ed25519
signature by the operator's committed key (or, for the registry's `coordinator` entry, by its key: ADR-009 rule 10), lives at most 10 minutes,
and must be newer than the last action accepted from that operator (a
ledger in the account's fabric state), and no more than a minute in
its future. A read op takes no argument but `tokens`'s and `activity`'s `days` (a number
capped at 90), `tokens`'s `args.tiers` (the prompt-size thresholds its counts are split at, for a price table the caller holds), pool-list's `role` and pool-claim's `id`; an action takes
only its closed set (check_args in control/upgrade.py, control/secrets.py and control/restart.py,
check_job_args in control/jobs.py, check_pool_args in control/pool.py). No field of a
request ever reaches a shell; the answer carries no secret (control/ops).

Every reply arrives: a section that cannot be read says so inline.
Relay down: one line on stderr, retry every 30 s; a refused token is
re-read once from the synced file (a rotation), then reported.

THE SECOND CARRIER (ADR-029 rule 18), only when runtime/control/config.json `control_carrier` is "dual" or the second carrier alone (or
FABRIC_CONTROL_CARRIER says so): gzcoord/carrier/control_link.py holds the supervised child, the roster check of who
sent what and fabric-ctl's socket. This file adds the one decision path, handle(): a request from either carrier
goes through the same accept(), the same seen-set and the same action ledger, so one on both is answered once; and
deliver(): the reply goes by the relay (the record) and, at once, by the other carrier to the sender's PeerId. With
the key absent or "relay" none of it starts, and every line this daemon writes is what it was.
With control_carrier naming the second carrier alone it is the only one: the daemon neither reads nor posts the relay's control channel
(no prime, no poll, no reply post), so a relay that refuses every connection changes nothing it answers. It posts
nothing to the relay's control or state channel: the state stream's replacement is the public op `state` (state_record.py), answered from the newest
record sessions.StateWatcher keeps in the state dir (ADR-029 rule 16); a failure to keep it is raised, never read as an
account with no sessions. The relay's token is not needed there: the daemon starts without one, and its status `inbox` section is
{"status": "unknown"} (the relay's GZCoord position is not asked) unless GZCoord's transport mode is carrier-only. There is no gzcoord backfill timer
(W15 of the transport cutover plan took it out with the relay's record). --once reads the relay once and is refused there.

CONTRACT, frozen from agentd.mjs. Kept byte for byte: every
record posted (key order, ids, timestamps' shape), every refusal's reason
text, every stderr line, the exit codes (0; 1 the relay failed in --once or
an unforeseen error; 3 no token (relay or dual) or no host operator; 4 --once and the token
was refused), the order a request is checked in, the LRU of 256 seen ids,
the action ledger's file and shape, the 30 s retry and the 55 s poll.
The names that other modules import are as before: control_config, new_id,
operator_addresses, account_addresses, number_of.

WHERE THE PORT DIFFERS (each listed because a reader of the Node would look):
  - Threads stand where the Node had promises. An action (ACTION_OPS) and a
    disk read run in a thread beside the read loop; --once and a restart
    wait for them; so does a restart (never --once, which serves no socket) for an open
    fabric-ctl session on the carrier's socket (ctl_hold), for at most control_link.HOLD_MAX_S. The set of running ones is guarded by the leaver's lock,
    so a restart asked for while one is being started either waits for it or
    comes first, never between.
  - What a restart is: the Node watched the *.mjs and *.json files of its own
    directory. The Python daemon watches the files of the modules it has
    loaded (sys.modules, under the code root) and runtime/control/config.json:
    exactly what a pull can change under it, and nothing the Node alone
    loads. By polling (1 s) where the Node had inotify, after the same 2 s
    quiet period.
  - The ledger file: a file that holds an array is read as a ledger that
    holds nothing, as the Node read it (an array has none of the senders as
    keys), but is then written as the object it should have been; the Node
    wrote back `[]` and so never recorded the action. Its temporary file is
    removed when the write fails.
  - A timer that raises is said on stderr (`agentd: <name> failed: …`) and
    runs again; the Node's would have ended the process.
  - Exit from another thread (a restart) is os._exit after stderr is
    flushed: sys.exit would end the thread only.
  - SIGTERM is not caught, as in the Node: the process ends where it is and
    systemd's Restart= does the rest. SIGINT is an exit 130 without a
    traceback.
  - tools_opts (the `tools` op) and install_opts (the `tools-install` op) are
    two keys of the context; the Node's toolsOpts served both.
  - gateway-install (control/gateway.py, after the Node was deleted) and the
    `gateway` read are Python-only: gateway_install_opts and gateway_opts are
    their context keys.
  - the carrier's install and read (control/carrier_install.py) are Python-only likewise:
    carrier_install_opts and carrier_opts.
  - `clone` (control/clone.py) is Python-only: clone_opts is its context key.
"""
from __future__ import annotations

import contextlib
import errno
import fcntl
import math
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import Future
from typing import Any, Callable, Iterable, Iterator

# Run as a script, this directory would lead sys.path and its queue.py would
# shadow the standard library's for any module importing it (gzcoord.py).
if sys.path and os.path.realpath(sys.path[0] or ".") == os.path.dirname(os.path.realpath(__file__)):
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from control import carrier_cfg, clone as clone_mod, gateway as gateway_mod, carrier_install as carrier_mod, carrier_plugin as plugin_mod, carrier_evidence as evidence_mod, gzcoord, js, ops, pressure, sessions, tools as tools_mod, usage_resets  # noqa: E402
from control.gzcoord import FABRIC_ROOT  # noqa: E402
from gzcoord.carrier import CARRIER_LABEL, control_link  # noqa: E402
from control.carrier_install import CARRIER_NAME, INSTALL_OP, START_OP, STOP_OP  # noqa: E402
from control.jobs import job_state, jobs_add  # noqa: E402
from control import worktree as worktree_mod  # noqa: E402
from control import hold as hold_mod  # noqa: E402
from control import transport_mode as mode_mod  # noqa: E402
from control.branches_op import branches_sweep  # noqa: E402
from control.local import local_prune  # noqa: E402
from control import state_read, state_record  # noqa: E402
from control.pool import POOL_FILE, pool_add, pool_claim, pool_holder, pool_list, reconcile, role_from_stream, state_reader  # noqa: E402
from control.secrets import secrets_sync  # noqa: E402
from control.selftest import secrets_selftest  # noqa: E402
from control.sign import ACTION_OPS, ACTION_TTL_MAX_S, public_key_from, verify_request  # noqa: E402
from control.restart import restart  # noqa: E402
from control.upgrade import state_dir, upgrade  # noqa: E402
from gzcoord import gzmsg  # noqa: E402
import roots  # noqa: E402

CONFIG = os.path.join(roots.code_root(), "runtime", "control", "config.json")
CARRIER_RELAY, CARRIER_DUAL, CARRIER_SECOND_ONLY = carrier_cfg.RELAY, carrier_cfg.DUAL, carrier_cfg.SECOND_ONLY
CARRIERS = carrier_cfg.CARRIERS


def number_of(v: Any) -> float:
    """Number(v) for a JSON value."""
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    return js.number(js.string(v))


def control_config_path(env: dict[str, str] | None = None) -> str:
    """The file control_config reads when none is passed: the one place the choice is made, so a reader that must watch that
    file (the daemon's restart, a follower's re-read) cannot name another."""
    env = os.environ if env is None else env
    return env.get("FABRIC_CONTROL_CONFIG") or CONFIG


def control_config(env: dict[str, str] | None = None, file: str | None = None) -> dict:
    env = os.environ if env is None else env
    own: Any = {}
    # FABRIC_CONTROL_CONFIG names another file, as AGENT_FABRIC_HOSTS_REGISTRY
    # does the registry: a suite with a fixture registry must not take the
    # live file's pool_holder, which wins over that registry's operator.
    override = env.get("FABRIC_CONTROL_CONFIG") if file is None else None
    path = file if file is not None else control_config_path(env)
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            own = js.json_parse(fh.read())
    except (OSError, ValueError) as e:
        # The committed file missing means the defaults, as the Node had it; a
        # file someone named on purpose and that cannot be read is a mistake to
        # see, never a quiet fall back to defaults (and to a refusal that names
        # runtime/control/config.json, which was never read).
        if override:
            raise RuntimeError(f"FABRIC_CONTROL_CONFIG names {override}, which cannot be read as JSON: {e}") from e
    if own is None:
        # `null` parses: the Node reads `own.relay_url` outside its try and
        # throws. A config that says nothing at all is a defect to see.
        raise TypeError("runtime/control/config.json is null: it holds an object or nothing")
    if not isinstance(own, dict):
        own = {}   # another JSON value has no such keys, and the defaults apply as they do there

    def pick(name: str, key: str, default: str) -> Any:
        if name in env:
            return env[name]
        return own[key] if own.get(key) is not None else default
    ttl = number_of(own.get("ttl_s"))
    # pool_holder rides through because pool.pool_holder() reads it from this
    # dict, never from the file: with several hosts it is the only way the
    # pool has a holder, and a picked-keys dict that dropped it left every
    # pool op refusing (agent-fabric#564 F1). Absent unless a non-empty string.
    holder = own.get("pool_holder")
    extra = {"pool_holder": holder} if isinstance(holder, str) and holder else {}
    # The second carrier (ADR-029 rule 18) is off until named. A value that is neither word is refused, not read as
    # "relay": an operator who typed "duel" believes both carriers run, and the account would answer one.
    carrier = pick("FABRIC_CONTROL_CARRIER", "control_carrier", CARRIER_RELAY)
    if carrier not in CARRIERS:
        raise RuntimeError(f"control_carrier {carrier!r} is not one of {', '.join(map(repr, CARRIERS))} "
                           "(FABRIC_CONTROL_CARRIER or runtime/control/config.json)")
    return extra | {
        "control_carrier": carrier,
        "relay_url": pick("CLAUDE_BRIDGE_URL", "relay_url", "http://127.0.0.1:8765"),
        "channel": pick("FABRIC_CONTROL_CHANNEL", "channel", "fabric:control"),
        # Session state rides its own channel (ADR-029 rule 16), named to end
        # in :control like the control channel, so no inbox ever drains it.
        "state_channel": pick("FABRIC_STATE_CHANNEL", "state_channel", "fabric:state:control"),
        "ttl_s": (int(ttl) if ttl.is_integer() else ttl) if ttl > 0 and ttl != math.inf else (math.inf if ttl > 0 else 30),
    }


def new_id() -> str:
    return gzmsg.mint_id()


class RegistryUnreadable(Exception):
    """The hosts registry gave no answer (missing, unreadable, not JSON): the
    message says why, never what it held."""


def read_registry(registry: str | None) -> Any:
    """The parsed registry, or RegistryUnreadable. For a caller that must tell
    "nobody is placed" from "the registry could not be read" (presence, the
    fabric-ctl gate); _registry is the daemon's lenient read of the same file."""
    path = roots.hosts_registry(empty_is_set=True) if registry is None else registry
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return js.json_parse(fh.read())
    except OSError as e:
        raise RegistryUnreadable(f"the hosts registry {path} could not be read ({errno.errorcode.get(e.errno, 'OSError')})") from None
    except ValueError:
        raise RegistryUnreadable(f"the hosts registry {path} could not be read (not JSON)") from None


def _registry(registry: str | None) -> Any:
    # The daemon takes an unreadable registry for no operator and no account
    # (it then refuses every request), which is the safe side for it.
    try:
        return read_registry(registry)
    except RegistryUnreadable:
        return None


def _entries(o: Any) -> list[tuple[str, Any]]:
    """Object.entries(o): an array's elements are keyed by their index."""
    if isinstance(o, dict):
        return [(k, o[k]) for k in js.keys(o)]
    if isinstance(o, list):
        return [(str(i), v) for i, v in enumerate(o)]
    return []


def coordinator_entry(registry: str | None = None) -> tuple[str, Any] | None:
    """(address, key spec) of the registry's top-level `coordinator` (ADR-009 rule 10), or None when it names none.
    An entry that is no object, or whose address is no non-empty string, names none: the daemon never guesses an
    address, and a registry without the entry behaves as it did before it existed."""
    return _coordinator_of(_registry(registry))


def _coordinator_of(d: Any) -> tuple[str, Any] | None:
    """coordinator_entry on a registry already read: one read serves the hosts and the entry of one call."""
    c = d.get("coordinator") if isinstance(d, dict) else None
    if not isinstance(c, dict):
        return None
    address = c.get("address")
    if not isinstance(address, str) or not address:
        return None
    return address, c.get("key")


def coordinator_address(registry: str | None = None) -> str | None:
    c = coordinator_entry(registry)
    return c[0] if c else None


def operator_list(registry: str | None = None) -> list[str]:
    """Every address that may sign an action, in the registry's order (the Node's Set kept it, and the start-up line
    prints it): each host's operator, then the coordinator (ADR-009 rule 10), whose address may also be one of them.
    Whoever reads "may order an action here" reads this one set (accept, the start check, the carrier's admission,
    break-glass, fabric-ctl); what is the coordinator's alone asks coordinator_address()."""
    d = _registry(registry)
    out: dict[str, None] = {}
    for h, v in _entries(d.get("hosts") if isinstance(d, dict) else None):
        if v is None:
            return []   # `v.operator` throws on null, inside the Node's try: nobody
        op = v.get("operator") if isinstance(v, dict) else None
        out[f"{h}/{js.string(op) if op is not None else 'user'}"] = None
    c = _coordinator_of(d)
    if c is not None:
        out[c[0]] = None
    return list(out)


def operator_addresses(registry: str | None = None) -> set[str]:
    return set(operator_list(registry))


def coordinator_account_addresses(registry: str | None = None) -> set[str]:
    """Who runs the coordinator's account's work (the account switch, the Codex sign-in refresh, the pool): the registry's
    `coordinator`, and where it names none the host operators, as before ADR-009 rule 10."""
    coordinator = coordinator_address(registry)
    return {coordinator} if coordinator is not None else operator_addresses(registry)


def account_addresses(registry: str | None = None) -> set[str]:
    d = _registry(registry)
    return {f"{js.string(host)}/{login}" for login, host in _entries(d.get("placement") if isinstance(d, dict) else None)}


SEEN_MAX = 256
USAGE_CACHE_MS = 10000
# An observed account's sign-in lives 8 hours and only a read renews it,
# so the keeper reads every 4 h — twice inside the lifetime, so one failed
# read (the relay down, a harness update mid-run) is not a lapse. A request
# inside ACCOUNTS_CACHE_MS gets the last reading, not a new harness run.
ACCOUNTS_KEEPALIVE_MS = 4 * 3600 * 1000
ACTION_CLOCK_SKEW_MS = 60 * 1000
ACCOUNTS_CACHE_MS = 5 * 60 * 1000
LEDGER_LOCK_WAIT_S = 5.0
# Reads that run beside the read loop, like the actions: each can take
# minutes, and the loop must keep answering behind it. `gateway` hashes
# the installed binary and runs it, up to ten seconds; `branches` asks git of every working copy of the account
# (a status per copy and per linked worktree), up to a minute each; `worktree` runs the jobs list and up to seven git calls (worktree.BUDGET_S,
# ADR-029 rule 12), which must not hold another read of the account; `ssh-agent` asks the user manager and ssh-add, five seconds each.
BESIDE_LOOP_OPS = ["disk", "gateway", CARRIER_NAME, "branches", "drift", "worktree", "ssh-agent"]
# Beside the loop too, but only where the reader asks the op: `pool-claim` then asks its claimant's state over the carrier, whose
# answer comes in on the thread that handles requests, so the claim must not be handled there. Its race is the pool's own flock, not
# this loop's one-at-a-time. Where the relay is read, the claim stays inline as it was.
BESIDE_LOOP_WHEN_ASKING = ["pool-claim"]


def beside_loop(op: str, asking: bool) -> bool:
    """Whether an op is answered on a thread of its own; `asking` is whether this daemon's readers ask the state op."""
    return op in BESIDE_LOOP_OPS or (asking and op in BESIDE_LOOP_WHEN_ASKING)


def state_asker_of(cfg: dict, *, me: str, own_file: str, new_id: Callable[[], str], env: dict | None = None) -> Callable[[list], dict] | None:
    """The readers' ask, or None where they read the relay. A misspelt FABRIC_STATE_READ is said and ignored, never fatal: a daemon
    that dies of it answers nothing at all; the carrier alone then decides (the second carrier alone asks the op, the others read the relay)."""
    try:
        return state_read.asker(cfg, me=me, own_file=own_file, new_id=new_id, env=env)
    except RuntimeError as e:
        _stderr(f"agentd: {e}: the override is ignored")
        return state_read.asker(cfg, me=me, own_file=own_file, new_id=new_id, env={})

# One disk scan per daemon, shared by every request that arrives while it
# runs, and its answer kept a minute: any placed account may post the read
# unsigned, and fifty requests started a hundred du (review of #92, round 4).
DISK_CACHE_MS = 60000
# `drift` runs bootstrap.py --dry-run, a few seconds of the account's own children, for any operator that
# asks and without a signature (it is a read): one run per minute per daemon, however many ask.
DRIFT_CACHE_MS = 60000
RETRY_S = 30
POLL_S = 55
QUIET_S = 2          # a pull writes several files; one restart for one pull
WATCH_POLL_S = 1.0
# What is not logged: every reply on the channel (not a request), a request
# for another account (not for me) and a duplicate (seen) — fifteen daemons
# times fifteen replies per fabric-ctl would be noise. Every other refusal
# is one line, so a refused operator can be found.
QUIET = ("not a request", "not for me", "seen")


def _stderr(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _now_ms() -> float:
    return time.monotonic() * 1000


def _round(x: float) -> int:
    """Math.round: halves go up."""
    return math.floor(x + 0.5)


def _is_one(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == 1


def _code(e: BaseException) -> str:
    """The Node's `e.code ?? e.message`."""
    if isinstance(e, OSError) and e.errno:
        return errno.errorcode.get(e.errno) or str(e)
    return str(e)


class AccountsKeeper:
    """One reading at a time, shared: the keeper's timer and a request that
    arrive together wait on the same run, because two harness runs on one
    config directory race for its refresh lock. A failed run reaches every
    caller that joined it and releases the slot for the next."""

    def __init__(self, read: Callable[[], Any], now: Callable[[], float] = _now_ms, cache_ms: float = ACCOUNTS_CACHE_MS):
        self._read, self._now, self._cache_ms = read, now, cache_ms
        self._lock = threading.Lock()
        self._running: Future | None = None
        self._at, self._last = 0.0, None

    def refresh(self) -> Any:
        with self._lock:
            owner = self._running is None
            if owner:
                self._running = Future()
            fut = self._running
        if owner:
            try:
                r = self._read()
                with self._lock:
                    self._last, self._at = r, self._now()
                fut.set_result(r)
            except BaseException as e:  # noqa: BLE001 — every joined caller gets the failure, the slot is released
                fut.set_exception(e)
            finally:
                with self._lock:
                    self._running = None
        return fut.result()

    def cached(self) -> Any:
        with self._lock:
            if self._last is not None and self._now() - self._at < self._cache_ms:
                return self._last
        return self.refresh()


def accounts_keeper(read: Callable[[], Any] | None = None, now: Callable[[], float] = _now_ms,
                    cache_ms: float = ACCOUNTS_CACHE_MS) -> AccountsKeeper:
    return AccountsKeeper(read or (lambda: ops.accounts()), now, cache_ms)


def keep_accounts(keeper: AccountsKeeper, accounts_present: Callable[[], Any] = lambda: ops.account_slugs(ops.accounts_dir()),
                  record: Callable[[], Any] = usage_resets.record, say: Callable[[str], None] = _stderr) -> None:
    """One keeper tick: read every observed sign-in (which renews it) and say which did not read; then record each
    template's weekly reset in the store (usage_resets.py), which does not depend on any sign-in: the record's source
    is the templates, and a sign-in that reads no-report or is absent leaves it unchanged. The record is the tick's last
    step and never raises. On an account whose store holds no template (every account but the one that keeps the
    templates) it returns at once, before the store's lock, the network or any line; elsewhere a store failure is its
    one line and must not stop the next read."""
    if accounts_present():
        try:
            r = keeper.refresh()
        except Exception as e:  # noqa: BLE001
            say(f"agentd: accounts: {e}")
            r = None
        for a in (r.get("accounts") if isinstance(r, dict) and isinstance(r.get("accounts"), list) else []):
            if a.get("status") != "ok":
                say(f"agentd: account {a.get('slug')}: {a.get('status')}{' (' + js.string(a['error']) + ')' if js.truthy(a.get('error', js.UNDEFINED)) else ''}")
    try:
        record()
    except Exception as e:  # noqa: BLE001
        say(f"agentd: usage resets: {str(e)[:160]}")


def background_record(record: Callable[[], Any], say: Callable[[str], None] = _stderr) -> Callable[[], None]:
    """`record` on a thread of its own, one at a time. The store's git fetch and push have no timeout, so a stalled
    remote must hold this thread and not the keeper's tick: the next read renews the 8 h sign-ins (ADR-031 rule 7)
    whether or not the last record ever returned. A tick that finds the last record still running skips its own and
    says so; the next tick that finds the store free probes again. Not in the restart's
    `inflight`: a hung git must not hold a source-change restart, and the cost is the dirty store settings.py names."""
    state: dict[str, threading.Thread | None] = {"t": None}

    def run() -> None:
        try:
            record()
        except Exception as e:  # noqa: BLE001
            say(f"agentd: usage resets: {str(e)[:160]}")

    def start() -> None:
        t = state["t"]
        if t is not None and t.is_alive():
            say("agentd: usage resets: the last record is still running; this tick is not recorded")
            return
        state["t"] = threading.Thread(target=run, name="agentd-usage-resets", daemon=True)
        state["t"].start()

    def wait(timeout: float) -> None:
        t = state["t"]
        if t is not None:
            t.join(timeout)
    start.wait = wait  # type: ignore[attr-defined]  # for a test: the thread that is running, not a name looked up
    return start


def _registry_file() -> str:
    return roots.hosts_registry(empty_is_set=True)


def operator_keys(registry: str | None = None) -> dict[str, bytes]:
    """Each operator's public key (`operator_key`), read like the addresses:
    again for every record, so a rotation committed to the registry counts at
    the next pull. A host with no key, or a malformed one, has none — its
    operator can still ask what an account reports, and can order nothing."""
    out: dict[str, bytes] = {}
    d = _registry(registry)
    for h, v in _entries(d.get("hosts") if isinstance(d, dict) else None):
        if v is None:
            return out   # `v.operator_key` throws on null inside the Node's try, which keeps the keys read before it
        spec = v.get("operator_key") if isinstance(v, dict) else None
        try:
            key = public_key_from(spec) if spec is not None else None
        except Exception:  # noqa: BLE001 — openssl missing or too slow is the Node's null: the operator has no usable key
            key = None
        if key:
            op = v.get("operator") if isinstance(v, dict) else None
            out[f"{h}/{js.string(op) if op is not None else 'user'}"] = key
    # After the hosts, and not over one: an address that is both a host's operator and the coordinator verifies against the
    # host entry's key, as the registry's owner decided (j258). One sender has one key; lint (the schema and lint patch on
    # the record's PR) refuses the registry that gives such an address two different ones.
    c = _coordinator_of(d)
    if c is not None and c[0] not in out:
        try:
            key = public_key_from(c[1]) if c[1] is not None else None
        except Exception:  # noqa: BLE001 — as above: no usable key, no action
            key = None
        if key:
            out[c[0]] = key
    return out


class ActionLedger:
    """The replay defence for ACTIONS, persisted: the newest accepted action's
    timestamp per operator, in the account's fabric state. The seen-id LRU is
    in memory — a restart empties it, and 256 unsigned read requests evict
    it — so a signed action copied off the channel could be posted again
    inside its lifetime and stop a session again (review of #34). An action
    is accepted only when strictly newer than the last one from its sender."""

    def __init__(self, file: str | None = None):
        self.file = os.path.join(state_dir(), "actions-seen.json") if file is None else file

    def _read(self) -> dict:
        """Only a missing ledger is empty. One that exists and cannot be read,
        parsed or validated would otherwise look new, and a signed action
        still inside its TTL, gone from the in-memory seen set, would be
        accepted a second time: it is an error, and every action is refused
        until an operator repairs or removes the file."""
        try:
            with open(self.file, encoding="utf-8") as fh:
                d = js.json_parse(fh.read())
        except FileNotFoundError:
            return {}
        except NotADirectoryError:
            return {}   # a file where the state directory goes: no ledger can exist, and the write names the error
        except (OSError, ValueError) as e:   # UnicodeDecodeError is a ValueError
            raise OSError(errno.EIO, f"the action ledger cannot be read ({self.file}): {type(e).__name__}") from None
        if not isinstance(d, dict) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in d.values()):
            raise OSError(errno.EIO, f"the action ledger is not a map of finite timestamps ({self.file})")
        return d

    def floor(self, sender: str) -> float:
        """accept()'s lock-free check. Raises OSError, naming the file, when the ledger is damaged: accept() turns
        that into the refusal, so the operator is told which file to repair rather than that a request was a replay."""
        n = number_of(self._read().get(sender, js.UNDEFINED))
        return n if n == n and n else 0.0

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        """Every read-modify-write of the ledger runs under this. Two writers
        share the file as the same account — agentd and `fabric-op` (the
        break-glass path, which has no relay) — and the rename alone does not
        stop one from writing back a floor it read before the other raised
        it: that lowers the floor, and the request the other accepted is a
        replay again. flock on the directory, not on a lock file, so the state
        directory holds nothing more than it did; the kernel drops the lock
        with the holder, so a killed writer leaves no stale owner. A holder
        that does not let go within LOCK_WAIT_S is an error the caller says."""
        directory = os.path.dirname(self.file)
        os.makedirs(directory, exist_ok=True)
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            deadline = time.monotonic() + LEDGER_LOCK_WAIT_S
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise OSError(errno.ETIMEDOUT, f"the action ledger is locked by another writer ({directory})") from None
                    time.sleep(0.02)
            yield
        finally:
            os.close(fd)

    def _put(self, d: dict, sender: str, ts: float) -> None:
        d[sender] = int(ts) if float(ts).is_integer() else ts
        tmp = f"{self.file}.{os.getpid()}.tmp"
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(js.stringify(d) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.rename(tmp, self.file)
            # The acceptance must survive a crash before the action runs: the renamed entry is durable only once its directory is.
            dfd = os.open(os.path.dirname(self.file), os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def record(self, sender: str, ts: float) -> None:
        with self._locked():
            d = self._read()
            n = number_of(d.get(sender, js.UNDEFINED))
            if (n if n == n and n else 0.0) >= ts:
                return
            self._put(d, sender, ts)

    def claim(self, sender: str, ts: float) -> bool:
        """record() that says whether `ts` was strictly newer than the floor
        at the moment of writing. accept() checked the floor earlier, without
        the lock; this is the check that holds when the same request reaches
        agentd and `fabric-op`, or `fabric-op` twice, at once: one claims, the
        others are replays."""
        with self._locked():
            d = self._read()
            n = number_of(d.get(sender, js.UNDEFINED))
            if (n if n == n and n else 0.0) >= ts:
                return False
            self._put(d, sender, ts)
            return True


def action_ledger(file: str | None = None) -> ActionLedger:
    return ActionLedger(file)


def claimed(ledger: ActionLedger, request: dict, ts: float, say: Callable[[str], None] = _stderr) -> bool:
    """Record the action in the ledger before it runs; False, said, when it must not run. A claim lost here was
    taken between accept()'s floor check and now, by `fabric-op` or by another copy of this request."""
    try:
        if not ledger.claim(request["from"], ts):
            say(f"agentd: {request['op']} for {request['from']} refused: not newer than the last action accepted (a replay)")
            return False
    except Exception as e:  # noqa: BLE001
        say(f"agentd: {request['op']} for {request['from']} refused: the action ledger could not be written ({_code(e)})")
        return False
    return True


def _shown(v: Any, n: int | None = None) -> str:
    """A field of an unverified record as the log names it. Only a scalar is formatted: js.string
    recurses into arrays, so a nested one raised RecursionError here, before any sender or
    signature check, and the poll loop took that for the relay failing (external review S02)."""
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    text = js.string(v)
    return text if n is None else js.slice(text, n)


def _scalar_or_nan(v: Any) -> Any:
    """A composite is no timestamp and no number: NaN, which the callers already refuse or default."""
    return math.nan if isinstance(v, (list, dict)) else v


def accept(rec: dict, *, me: dict, operators: set, accounts: set | None = None, keys: dict | Callable[[], dict] | None = None, ttl_s: float,
           seen: set, now: float | None = None, action_floor: Callable[[str], float] = lambda _from: 0,
           bounded_reads: frozenset = frozenset()) -> dict:
    """Is this record a request this agent answers? The reason when not, for
    the log; never an error, never a reply. `bounded_reads` names reads that take an action's ttl cap and refusal of a
    future `ts` (the one read fabric-op admits, ADR-064 rule 14); the signature and the ledger floor stay the actions'."""
    accounts = set() if accounts is None else accounts
    # `keys` is a mapping or a function giving one: parsing a key starts
    # openssl, which only an action's signature check needs.
    keys = {} if keys is None else keys
    now = time.time() * 1000 if now is None else now
    content = rec.get("content", js.UNDEFINED)
    if isinstance(content, (list, dict)):
        return {"ok": False, "why": "not json"}
    try:
        r = js.json_parse(js.string(content))
    except ValueError:
        return {"ok": False, "why": "not json"}
    if not isinstance(r, dict) or r.get("kind") != "request":
        return {"ok": False, "why": "not a request"}
    if not _is_one(r.get("v")):
        return {"ok": False, "why": f"v {_shown(r.get('v', js.UNDEFINED), 40)}"}
    rid = r.get("id")
    if not isinstance(rid, str) or not rid:
        return {"ok": False, "why": "no id"}
    if rid in seen:
        return {"ok": False, "why": "seen"}
    to = r.get("to") if isinstance(r.get("to"), list) else [r.get("to", js.UNDEFINED)]
    if "*" not in to and me["address"] not in to:
        return {"ok": False, "why": "not for me"}
    op = r.get("op", js.UNDEFINED)
    if not (isinstance(op, str) and op in ops.OPS):
        return {"ok": False, "why": f"op {_shown(op, 20)}"}
    public = op in ops.PUBLIC_OPS
    sender = r.get("from")
    if not (isinstance(sender, str) and (sender in operators or (public and sender in accounts))):
        return {"ok": False, "why": f"from {_shown(r.get('from', js.UNDEFINED), 40)} is not an operator"
                                    f"{' or a placed account' if public else ''}"}
    action = op in ACTION_OPS
    short = js.slice(js.string(sender), 40)
    # An action is ordered, not asked: only a signature by the operator's
    # own key (control/sign.py) proves the operator sent it.
    if action and not verify_request(r, (keys() if callable(keys) else keys).get(sender)):
        return {"ok": False, "why": f"{op}: not signed by {short}'s key"}
    from control.sessions import date_parse
    ts = date_parse(_shown(_scalar_or_nan(r.get("ts", js.UNDEFINED))))
    n = number_of(_scalar_or_nan(r.get("ttl_s", js.UNDEFINED)))
    bounded = action or op in bounded_reads
    ttl = min(n, ACTION_TTL_MAX_S if bounded else 3600) if n > 0 else ttl_s
    if not math.isfinite(ts) or ts + ttl * 1000 < now:
        return {"ok": False, "why": "expired"}
    # An action dated in the future would raise the ledger's floor past
    # every honest action that follows until the clock caught up — one
    # request signed on a fast clock locks the operator out (review of #34).
    if bounded and ts - now > ACTION_CLOCK_SKEW_MS:
        return {"ok": False, "why": f"{op}: dated {_round((ts - now) / 1000)} s in the future (the operator's clock?)"}
    if action:
        try:
            floor = action_floor(sender)
        except OSError as e:
            return {"ok": False, "why": f"{op}: refused: {e}"}
        if not ts > floor:
            return {"ok": False, "why": f"{op}: not newer than the last action accepted from {short} (a replay)"}
    return {"ok": True, "request": r, "ts": ts}


class Seen(dict):
    """The LRU of ids already answered, oldest first: a Map's order, the one
    remember() evicts by."""

    def add(self, k: str) -> None:
        self.setdefault(k, None)

    def discard(self, k: str) -> None:
        self.pop(k, None)


def remember(seen: Any, rid: str) -> None:
    seen.add(rid)
    if len(seen) > SEEN_MAX:
        seen.discard(next(iter(seen)))


def loaded_sources() -> list[str]:
    """The files a pull can change under this process: the modules it has
    imported from the code root, and the control plane's configuration."""
    root = roots.code_root()
    # What control_config() reads is what a change must restart on.
    files = {control_config_path()}
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if isinstance(f, str) and f.endswith(".py") and os.path.realpath(f).startswith(root + os.sep):
            files.add(f)
    return sorted(files)


class SourceWatcher:
    """A pull that changes the daemon's own code must reach the daemon: a
    loaded module never reloads, so the process ends itself (after a quiet
    period, a pull writes several files) and the unit's Restart= starts the
    next one on the new tree. What is watched is what the daemon imports,
    never a file's content: a change to files it does not load must not
    restart it (review of #91). A file that appears, disappears or changes
    is a change."""

    def __init__(self, on_change: Callable[[], None], files: Callable[[], Iterable[str]] = loaded_sources,
                 poll_s: float = WATCH_POLL_S, quiet_s: float = QUIET_S, new_is_change: bool = False):
        self.on_change, self.files, self.poll_s, self.quiet_s = on_change, files, poll_s, quiet_s
        # A fixed directory's new file is a pull; the loaded modules grow by themselves.
        self.new_is_change = new_is_change
        self._stop = threading.Event()
        self._known = self._snapshot()
        self._changed_at: float | None = None
        self._thread = threading.Thread(target=self._run, name="agentd-source-watch", daemon=True)

    def _snapshot(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for f in self.files():
            try:
                st = os.stat(f)
                out[f] = (st.st_mtime_ns, st.st_size, st.st_ino)
            except OSError:
                out[f] = None
        return out

    def start(self) -> "SourceWatcher":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(self.poll_s):
            now = self._snapshot()
            if any((f in self._known or self.new_is_change) and self._known.get(f) != v for f, v in now.items()) or any(f not in now for f in self._known):
                self._changed_at = time.monotonic()
            self._known = {**now}
            if self._changed_at is not None and time.monotonic() - self._changed_at >= self.quiet_s:
                self._changed_at = None
                self.on_change()


def watch_source(on_change: Callable[[], None], files: Callable[[], Iterable[str]] = loaded_sources, **kw: Any) -> SourceWatcher:
    return SourceWatcher(on_change, files, **kw).start()


# Run before every os._exit: the second carrier's child holds the profile's lease and store lock, and a daemon that
# exits without ending it leaves the next one's child refused (exit 4) until systemd's cgroup kill reaches it.
EXIT_HOOKS: list[Callable[[], None]] = []


def run_exit_hooks() -> None:
    for hook in list(EXIT_HOOKS):
        try:
            hook()
        except Exception as e:  # noqa: BLE001 — leaving is not stopped by a hook
            _stderr(f"agentd: exit hook failed: {e}")


class Leaver:
    """Leaving for new code waits for every running action: the source watch
    fired the moment an `upgrade fabric` pulled this daemon's own code, and
    exiting then killed the process before it posted the reply the operator
    was waiting for. request() asks to leave; settle() is called as each
    action finishes, and leaves once none is left. A disk read runs there
    too (BESIDE_LOOP_OPS), so a restart also waits for a scan in flight, and
    a fabric-ctl session open on the socket holds a token (ctl_hold), which
    is not a thread: only a daemon that serves the socket, never --once, has one.
    The invariant is enforced twice, not only stated: ctl_hold_for refuses under --once
    and join_inflight refuses a member that is no thread (a test pins each).
    `lock` guards `inflight` for everyone who changes it."""

    def __init__(self, inflight: set, exit: Callable[[int], None] | None = None,  # noqa: A002 — the Node's word
                 log: Callable[[str], None] = _stderr):
        self.inflight, self._log = inflight, log
        self._exit = exit or self._leave
        self.why: str | None = None
        self.lock = threading.RLock()

    @staticmethod
    def _leave(code: int) -> None:
        run_exit_hooks()
        sys.stderr.flush()
        os._exit(code)

    def settle(self) -> bool:
        with self.lock:
            if self.why is None or self.inflight:
                return False
            self._log(f"agentd: {self.why}; exiting for systemd to restart on the new code")
            self._exit(0)
            return True

    def request(self, reason: str) -> bool:
        with self.lock:
            self.why = self.why if self.why is not None else reason
            return self.settle()

    @property
    def pending(self) -> str | None:
        return self.why


def join_inflight(inflight: Iterable[object]) -> None:
    """Wait for every running action or disk read (--once, before it exits). A member that is no thread is a
    ctl_hold token: leaving while a session is held is the defect that token exists to prevent, so it is
    refused loudly, never skipped. Raised, not asserted: `python -O` strips an assert."""
    members = list(inflight)
    # Every thread is joined before the refusal: a raise at the first token would leave the others, daemon threads,
    # to die mid-action with the process.
    for t in members:
        if isinstance(t, threading.Thread):
            t.join()
    for t in members:
        if not isinstance(t, threading.Thread):
            raise TypeError(f"inflight holds a {type(t).__name__}, not a thread: a ctl session is held under --once")


def ctl_hold(leave: Leaver, inflight: set) -> Callable[[], None] | None:
    """A fabric-ctl session on the socket is in flight for the leaver, as an action is: the operator's own
    `upgrade fabric` moves this daemon's code while its command still waits for the others' replies, and
    leaving then closes the only carrier-alone path they come by. release() leaves, if asked to, once none is left.
    Not a thread, unlike the other members: join_inflight() joins them and raises on this token, so a
    --once run, which joins and serves no socket, must never hold one (ctl_hold_for refuses it). A session that opens once a leave is pending holds nothing, so sessions that follow one
    another (presence checks, the queue's holder asks) cannot keep the daemon on old code past one session's cap.
    None says nothing was held, so the caller can say so."""
    token = object()
    with leave.lock:
        if leave.pending is not None:
            return None
        inflight.add(token)

    def release() -> None:
        with leave.lock:
            if token in inflight:
                inflight.discard(token)
                leave.settle()
    return release


def ctl_hold_for(leave: Leaver, inflight: set, once: bool) -> Callable[[], None] | None:
    """ctl_hold, refused under --once: a one-shot serves no socket, and joins its inflight set, which a token is not in."""
    if once:
        raise RuntimeError("a ctl token is no thread: --once joins its inflight set and must never hold a session")
    return ctl_hold(leave, inflight)


def leaver(inflight: set, exit: Callable[[int], None] | None = None, log: Callable[[str], None] = _stderr) -> Leaver:  # noqa: A002
    return Leaver(inflight, exit, log)


def state_poster(call: Callable[..., Any], cfg: dict, address: str, file: str | None = None) -> Callable[[dict], Any]:
    """How a state record leaves: kept in `file` (the `state` op answers from it, state_record.py) in every carrier mode,
    then on the state channel, never the control channel, whose replies would push it out of a reader's window (ADR-029
    rule 16). With the second carrier alone nothing is posted: the relay stores the history the readers no longer read. The record is
    kept before it is posted, so a failed post is retried with the file already telling the truth."""
    def post(content: dict) -> Any:
        if file is not None:
            try:
                state_record.store(file, content)
            except (OSError, TypeError, ValueError) as e:
                if cfg.get("control_carrier") == CARRIER_SECOND_ONLY:
                    raise   # the record is all there is to read: a failure to keep it is the tick's to say
                _stderr(f"agentd: the state record could not be kept ({type(e).__name__}); it is posted anyway, the relay being the reader")
        if cfg.get("control_carrier") == CARRIER_SECOND_ONLY:
            return None
        return call("/api/send", method="POST",
                    body=js.stringify({"channel": cfg["state_channel"], "sender": address, "content": js.stringify(content)}))
    return post


def up_record(address: str) -> dict:
    """The record agentd posts once when it comes up (protocol.py)."""
    return {"v": 1, "kind": "up", "from": address, "ts": js.iso_now()}


def _only(ctx: dict, key: str, *names: str) -> dict:
    """The options of one op out of a context's bag: the Node spread the same
    bag into all three pool ops, which each took what they know."""
    return {k: v for k, v in (ctx.get(key) or {}).items() if k in names}


def answer(request: dict, ctx: dict) -> dict:
    """A reply is one record; a `memory` reply is several: the first carries
    the bundles' reports and sizes, then one record per part
    ({part, parts, slug, chunk}) — the relay's message limit is 128 KiB and a
    drain is bigger. The coordinator reassembles by slug and part and
    verifies the sha256 the first record names. `_followups` rides on the
    first record in memory and is the caller's to strip."""
    op = request.get("op")
    me = ctx["me"]["address"]
    days = number_of(request.get("days", js.UNDEFINED))
    home, root = ctx.get("home"), ctx.get("root")
    pool_file = lambda: os.path.join(state_dir(), POOL_FILE)  # noqa: E731 — the Node's poolFile()
    if op == "ping":
        data: dict = {}
    elif op == "upgrade":
        data = {"upgrade": upgrade(request, me=me, **(ctx.get("upgrade_opts") or {}))}
    elif op == "secrets-sync":
        data = {"secrets-sync": secrets_sync(request, me=me, **(ctx.get("secrets_opts") or {}))}
    elif op == "restart":
        data = {"restart": restart(request, me=me, **(ctx.get("restart_opts") or {}))}
    elif op == "jobs-add":
        data = {"jobs-add": jobs_add(request, home=home, root=root, **(ctx.get("jobs_opts") or {}))}
    elif op == "job-state":
        data = {"job-state": job_state(request, home=home, root=root, **(ctx.get("jobs_opts") or {}))}
    elif op == "worktree":
        data = {"worktree": worktree_mod.worktree(request, home=home, root=root, **(ctx.get("worktree_opts") or {}))}
    elif op in ("hold", "unhold"):
        data = {op: getattr(hold_mod, op)(request, **(ctx.get("hold_opts") or {}))}
    elif op == "pool-add":
        data = {"pool-add": pool_add(request, me=me, holder=pool_holder(control_config()), file=pool_file(), **_only(ctx, "pool_opts", "known", "now"))}
    elif op == "pool-list":
        data = {"pool-list": pool_list(request, me=me, holder=pool_holder(control_config()), file=pool_file())}
    elif op == "pool-claim":
        data = {"pool-claim": pool_claim(request, me=me, holder=pool_holder(control_config()), file=pool_file(),
                                         **_only(ctx, "pool_opts", "role_of", "now"))}
    elif op == "tools-install":
        verdict = tools_mod.tools_install(request, home=home, root=root, **(ctx.get("install_opts") or {}))
        data = {"tools-install": verdict}
        # An installed tool is present now; the report would say 'missing' until the hourly run. In the
        # background: the proofs take up to 15 s each and the reply must not wait on them. `refresh_again`,
        # because a run already in flight began before the install and its answer is stale on arrival.
        if verdict.get("status") == "installed" and ctx.get("tools_refresh"):
            threading.Thread(target=ctx["tools_refresh"], name="tools report after install", daemon=True).start()
    elif op == "clone":
        data = {"clone": clone_mod.clone(request, home=home, root=root, **(ctx.get("clone_opts") or {}))}
    elif op == "gateway-install":
        data = {"gateway-install": gateway_mod.gateway_install(request, home=home, root=root, **(ctx.get("gateway_install_opts") or {}))}
    elif op == INSTALL_OP:
        data = {INSTALL_OP: carrier_mod.carrier_install(request, home=home, root=root, **(ctx.get("carrier_install_opts") or {}))}
    elif op == plugin_mod.PLUGIN_OP:
        data = {plugin_mod.PLUGIN_OP: plugin_mod.plugin_install(request, home=home, root=root, **(ctx.get("carrier_plugin_opts") or {}))}
    elif op == START_OP:
        data = {START_OP: carrier_mod.carrier_start(request, home=home, root=root, **(ctx.get("carrier_unit_opts") or {}))}
    elif op == STOP_OP:
        data = {STOP_OP: carrier_mod.carrier_stop(request, home=home, root=root, **(ctx.get("carrier_unit_opts") or {}))}
    elif op == mode_mod.MODE_OP:
        data = {mode_mod.MODE_OP: mode_mod.set_mode(request, **(ctx.get("mode_opts") or {}))}
    elif op == evidence_mod.EVIDENCE_OP:
        data = {evidence_mod.EVIDENCE_OP: evidence_mod.carrier_evidence(request, **(ctx.get("carrier_evidence_opts") or {}))}
    elif op == "local-prune":
        data = {"local-prune": local_prune(request, home=home, root=root)}
    elif op == "branches-sweep":
        data = {"branches-sweep": branches_sweep(request, home=home, root=root, **(ctx.get("branches_opts") or {}))}
    elif op == state_record.STATE_OP:
        data = {state_record.STATE_OP: state_record.state(request, me=me, file=os.path.join(state_dir(), state_record.RECORD_FILE))}
    elif op == "secrets-selftest":
        data = {"secrets-selftest": secrets_selftest(request, home=home, root=root, **(ctx.get("selftest_opts") or {}))}
    else:
        asked = {**ctx, "days": min(days, 90)} if math.isfinite(days) and days > 0 else ctx
        if op == "tokens" and isinstance(request.get("args"), dict):
            asked = {**asked, "tiers": request["args"].get("tiers")}
        data = ops.collect(op, asked)

    def head() -> dict:
        return {"v": 1, "kind": "reply", "id": new_id(), "in_reply_to": request.get("id"), "from": me, "op": op,
                "ts": js.iso_now(), "ok": True}
    started = ctx["started"]
    meta = {"agentd": {"pid": os.getpid(), "started": started,
                       "uptime_s": _round((time.time() * 1000 - sessions.date_parse(started)) / 1000)}}
    memory = data.get("memory") if isinstance(data, dict) else None
    bundles = memory.get("bundles") if isinstance(memory, dict) else None
    if op != "memory" or not js.truthy(bundles):
        return {**head(), "data": {**data, **meta}}
    parts: list[dict] = []
    shown = []
    for b in bundles:
        rest = {k: v for k, v in b.items() if k != "_parts"}
        chunks = b.get("_parts") or []
        for i, chunk in enumerate(chunks):
            parts.append({"slug": b.get("slug"), "part": i + 1, "parts": len(chunks), "chunk": chunk})
        shown.append(rest)
    first = {**head(), "data": {"memory": {**memory, "bundles": shown}, **meta, "parts": len(parts)}}
    return {**first, "_followups": [{**head(), "data": {"part": p}} for p in parts]}


class Ticker:
    """A timer that never keeps the process up: `fn` after `first_s`, then
    every `every_s`. One that raises is said and runs again."""

    def __init__(self, name: str, fn: Callable[[], Any], every_s: float, first_s: float = 0.0, log: Callable[[str], None] = _stderr):
        self.name, self.fn, self.every_s, self.first_s, self.log = name, fn, every_s, first_s, log
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f"agentd-{name}", daemon=True)

    def start(self) -> "Ticker":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        wait = self.first_s
        while not self._stop.wait(wait):
            try:
                self.fn()
            except Exception as e:  # noqa: BLE001 — a timer's failure is said; the next tick runs
                self.log(f"agentd: {self.name} failed: {e}")
            wait = self.every_s


def start_tools_report(keeper: tools_mod.ToolsKeeper | None = None, every_ms: float = tools_mod.TOOLS_INTERVAL_MS,
                       first_s: float = 0.0, binding_file: str | None = None, watch_every_ms: float = tools_mod.BINDING_POLL_MS,
                       stat: Callable[[str], float] = lambda f: os.stat(f).st_mtime * 1000) -> tools_mod.ToolsKeeper:
    """After `first_s` (the account's stagger), then every `every_ms`, and when the binding file changes
    (tools.mjs startToolsReport). `fabric-tools --all` keeps the tools of
    the account's bound role only, and a rebind (fabric-role bind, then a
    relaunch) does not restart the daemon: the next session would start on
    the previous role's report for up to an hour. The binding file's mtime
    is the signal; an unreadable one is no change."""
    keeper = keeper or tools_mod.ToolsKeeper()
    Ticker("tools report", keeper.refresh, every_ms / 1000, first_s=first_s).start()
    if binding_file:
        def mtime() -> float | None:
            try:
                return stat(binding_file)
            except OSError:
                return None
        seen = [mtime()]

        def watch() -> None:
            now = mtime()
            if now is not None and now != seen[0]:
                seen[0] = now
                keeper.refresh_again()
        Ticker("tools binding watch", watch, watch_every_ms / 1000, first_s=watch_every_ms / 1000).start()
    return keeper


JOBS_SWEEP_EVERY_S = 3600
# One gh lookup per distinct pull request, each bounded to 30 s by the sweep; a list of a few hundred delivered jobs
# names a few dozen, so ten minutes is a sweep that hung, not one still working.
JOBS_SWEEP_TIMEOUT_S = 600


def jobs_sweep(run: Callable[..., Any] = subprocess.run, log: Callable[[str], None] = _stderr) -> None:
    """`fabric-jobs sweep` on this account's list (ADR-037 rule 12): a supplier's job delivered into a caller's pull
    request closes when that merges, though the supplier's session may never start again to look. Run as a child, so a
    hung lookup is ended by its timeout and never holds the daemon. Only what closed is said; a job that stays is the
    normal case of a hand-over still waiting, and an hourly line per such job would be noise."""
    try:
        p = run([os.path.join(FABRIC_ROOT, "bin", "fabric-jobs"), "sweep"], capture_output=True, text=True,
                timeout=JOBS_SWEEP_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired:
        log(f"agentd: jobs sweep: ended after {JOBS_SWEEP_TIMEOUT_S} s; the list is unchanged past what it had closed")
        return
    if p.returncode != 0:
        tail = (p.stderr or p.stdout or "").strip().splitlines()[-1:] or ["no output"]
        log(f"agentd: jobs sweep: exit {p.returncode}: {tail[0]}")
        return
    # A line is "<id>  <title>: closed (<evidence>)", and a title may hold a colon of its own: the id alone is said.
    closed = [line.split()[0] for line in (p.stdout or "").splitlines() if ": closed (" in line]
    if closed:
        log(f"agentd: jobs sweep: closed {len(closed)} delivered job(s) whose evidence landed: {', '.join(closed)}")


# The parent's relay of sealed handoffs (ADR-076 rule 3): `fabric-secrets store relay` on this account, every five minutes.
# Run on every account: one with no child says so and exits 0. A handoff waits one cycle for the relay, one push and one
# sync, so a longer period is latency nobody asked for and a shorter one is a fetch of every granter's mirror for nothing.
STORE_RELAY_EVERY_S = 300
# A refresh of each granter's mirror and of each recipient's, each a verified fetch: past four minutes the cycle hung.
STORE_RELAY_TIMEOUT_S = 240
_store_relay_said: list[str] = [""]


def store_relay(run: Callable[..., Any] = subprocess.run, log: Callable[[str], None] = _stderr,
                said: list[str] = _store_relay_said) -> None:
    """One relay cycle as a child, so that a hung fetch is ended by its timeout and never holds the daemon. Exit 0 is said
    nowhere; exit 1 with lines on stdout is a handoff refused or waiting or a grant open past its expiry, and its lines are
    said once per change, not every five minutes (the report file, `fabric-secrets status` and `fabric-ctl keys` carry
    them for as long as they hold); any other exit, and exit 1 with nothing on stdout (a StoreError's reason is on
    stderr), is a failure, said with its last line every time."""
    try:
        p = run([os.path.join(FABRIC_ROOT, "bin", "fabric-secrets"), "store", "relay"], capture_output=True, text=True,
                timeout=STORE_RELAY_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired:
        log(f"agentd: store relay: ended after {STORE_RELAY_TIMEOUT_S} s; the handoffs stay where they were")
        return
    if p.returncode == 0:
        said[0] = ""
        return
    text = (p.stdout or "").strip()
    if p.returncode == 1 and text:
        if text != said[0]:
            said[0] = text
            log("agentd: store relay: " + "; ".join(text.splitlines()))
        return
    tail = (p.stderr or p.stdout or "").strip().splitlines()[-1:] or ["no output"]
    log(f"agentd: store relay: exit {p.returncode}: {tail[0]}")


# The holder reads its claimants' state records for the pool's own end (ADR-037 rule 14, R2c and R2d). A record is posted at
# least every ten minutes, so a quarter of an hour sees each claimant's newest; the reopening waits a day on top of it.
POOL_CLAIMS_EVERY_S = 900
# What a reply's parts may spend being sent again: inside fabric-ctl's wait for a memory read (120 s by default; ctl.py), and
# never past the request's own ts + ttl_s, which ctl's --timeout never exceeds (ctl.py: ttl = max(cfg ttl, ceil(timeout))).
PARTS_BOUND_S = 100.0


def parts_bound_s(request: dict, now_ms: float | None = None) -> float:
    """The seconds a memory reply's parts may take in all, retries included: PARTS_BOUND_S, less than the request has left.
    Never under one send's own wait, so a request that expired while it was answered still has its parts tried once."""
    now = time.time() * 1000 if now_ms is None else now_ms
    ts = sessions.date_parse(request.get("ts")) if isinstance(request.get("ts"), str) else math.nan
    ttl = number_of(_scalar_or_nan(request.get("ttl_s", js.UNDEFINED)))   # as accept() reads it: a list is no ttl
    if not math.isnan(ts) and math.isfinite(ttl) and ttl > 0:
        return max(control_link.SEND_WAIT_S, min(PARTS_BOUND_S, (ts + ttl * 1000 - now) / 1000))
    return PARTS_BOUND_S


def pool_claims_tick(*, me: str, holder: Callable[[], str | None], file: Callable[[], str], state_of, log: Callable[[str], None] = _stderr) -> None:
    """Close the claims whose job ended and reopen the ones nobody holds, when this account holds the pool. Only a change is said."""
    if holder() != me:
        return
    answer = reconcile(me=me, holder=holder(), file=file(), state_of=state_of)
    if answer.get("status") != "ok":
        log(f"agentd: pool claims: {answer.get('reason')}")
    elif answer["closed"] or answer["reopened"]:
        log(f"agentd: pool claims: closed {', '.join(answer['closed']) or 'none'}; reopened {', '.join(answer['reopened']) or 'none'}")


def _status_of(first: dict, op: str) -> str:
    section = (first.get("data") or {}).get(op)
    status = section.get("status") if isinstance(section, dict) else None
    return "?" if status is None else js.string(status)


def main(argv: list[str] | None = None, *, stop: threading.Event | None = None) -> int:
    """`stop` ends the read loop at its next turn: the daemon never sets it; a test that runs this in a thread does."""
    argv = sys.argv[1:] if argv is None else argv
    once = "--once" in argv
    self_only = "--self" in argv
    who = gzcoord.whoami()
    me = gzcoord.identity(who)
    cfg = control_config()
    started = js.iso_now()
    usage_lock = threading.Lock()
    usage_state: dict[str, Any] = {"at": None, "last": None}

    def usage_cached() -> Any:
        with usage_lock:
            if usage_state["at"] is None or _now_ms() - usage_state["at"] > USAGE_CACHE_MS:
                usage_state["last"] = ops.usage()
                usage_state["at"] = _now_ms()
            return usage_state["last"]
    keeper = accounts_keeper()
    disk_keeper = accounts_keeper(lambda: ops.disk(), cache_ms=DISK_CACHE_MS)
    drift_keeper = accounts_keeper(lambda: ops.drift_report(), cache_ms=DRIFT_CACHE_MS)
    # no `who`: identity() resolves it per request
    ctx: dict[str, Any] = {"me": me, "started": started, "usage_cached": usage_cached, "state": state_dir(),
                           "accounts_cached": keeper.cached, "disk_cached": disk_keeper.cached,
                           "drift_cached": drift_keeper.cached}
    if self_only:
        r = answer({"id": "self", "op": "status"}, ctx)
        r.pop("_followups", None)
        print(js.stringify(r, 2))
        return 0

    root = gzcoord.inbox_root(who)
    gz = gzcoord.integration_config(who.get("project"))
    tok = gzcoord.token(root, gz if gz.get("configured") else None)
    if tok is None:
        tok = gzcoord.synced_token()
    alone = cfg["control_carrier"] == CARRIER_SECOND_ONLY
    # The relay's token is for the relay: with the second carrier alone the control plane never presents it (the backfill
    # below has its own line when it finds none), so an account without one starts.
    if not tok and not alone:
        _stderr("agentd: no CLAUDE_BRIDGE_AUTH_TOKEN (fabric-secrets sync) — nothing to read with")
        return 3
    if alone and once:
        # --once is one read of the relay's control channel (the launcher's and the tests' way to answer what is waiting):
        # with the second carrier alone there is none to read, and answering nothing with exit 0 would read as "nothing was asked".
        _stderr(f"agentd: --once reads the relay's control channel, and control_carrier is {CARRIER_SECOND_ONLY}: there is nothing to read")
        return 2
    if not operator_addresses():
        _stderr("agentd: no host operator in runtime/hosts/registry.json — nothing could ever be answered; not starting")
        return 3
    seen = Seen()
    ledger = action_ledger()
    inflight: set = set()   # actions and disk reads (threads; --once and a restart wait for them) and ctl-session tokens (a restart only)
    leave = leaver(inflight)
    token_lock = threading.Lock()
    token_box = [tok]

    def call(path_and_query: str, **init: Any) -> Any:
        try:
            return gzcoord.api(token_box[0], path_and_query, relay_url=cfg["relay_url"], **init)
        except gzcoord.ApiError as e:
            fresh = gzcoord.synced_token() if e.status in (401, 403) else None
            with token_lock:
                if fresh and fresh != token_box[0]:
                    token_box[0] = fresh
                    _stderr("agentd: token refused; retrying with the synced value")
                    retry = True
                else:
                    retry = False
            if not retry:
                raise
        return gzcoord.api(token_box[0], path_and_query, relay_url=cfg["relay_url"], **init)

    def post(content: dict) -> Any:
        return call("/api/send", method="POST",
                    body=js.stringify({"channel": cfg["channel"], "sender": me["address"], "content": js.stringify(content)}))
    # A claimant's role is what its own control agent last said: asked of it under the second carrier, read from the state channel else.
    state_asker = state_asker_of(cfg, me=me["address"], own_file=os.path.join(state_dir(), state_record.RECORD_FILE), new_id=new_id)
    ctx["pool_opts"] = {"role_of": role_from_stream(call=call, cfg=cfg, ask=state_asker)}
    # The account's GZCoord inbox is the project's channel on the relay this daemon already reaches
    # (status says its read position: tools/fabric/drift.py); a project with none says so.
    # `call` reaches the control relay; the project's channel may sit on another one, reached with the same token.
    inbox_api = call if gz.get("relay_url") in (None, cfg["relay_url"]) else (
        lambda path, **init: gzcoord.api(token_box[0], path, relay_url=gz["relay_url"], **init))
    ctx["inbox_opts"] = {"api": inbox_api, "me": me["address"], "channel": gz.get("channel") if gz.get("configured") else None}
    if alone:
        # The control answer must not depend on the relay: the GZCoord position of an account not in carrier-only is the
        # relay's, and this daemon neither reads nor needs it (ops._inbox says it unread).
        ctx["inbox_relay_unread"] = f"control_carrier is {CARRIER_SECOND_ONLY}: this daemon does not read the relay, so the relay's GZCoord position is not asked"

    state = {"last": None, "down": False}

    def prime() -> None:
        page = call("/api/messages?" + js.search_params({"channel": cfg["channel"], "limit": "1"}))
        rows = page.get("messages") if isinstance(page, dict) and page.get("messages") is not None else page
        if isinstance(rows, list) and rows:
            state["last"] = rows[-1].get("id")
            return
        up = post(up_record(me["address"]))
        state["last"] = up.get("id")
    if alone:
        _stderr(f"agentd: {me['address']} on {CARRIER_LABEL} alone ({control_link.ENDPOINT}); the relay's control channel is not read or posted; operators: {' '.join(operator_list())}")
    else:
        _stderr(f"agentd: {me['address']} on {cfg['channel']} at {cfg['relay_url']}; operators: {' '.join(operator_list())}")
    if not once:
        watch_source(lambda: leave.request("source changed"))
        # At start too: after a reboot every observed sign-in may have lapsed.

        record_resets = background_record(usage_resets.record)

        def keep() -> None:
            keep_accounts(keeper, record=record_resets)
        Ticker("accounts keeper", keep, ACCOUNTS_KEEPALIVE_MS / 1000, first_s=30).start()
        # The tools report (tools.py): at start, so a reboot or a new registry
        # is answered within the stagger window (tools.first_run_delay_s), every hour, and when the role binding changes.
        # The proofs run in the background and never delay a reply.
        ctx["tools_refresh"] = start_tools_report(first_s=tools_mod.first_run_delay_s(me["address"]),
                                                  binding_file=who.get("binding")).refresh_again
        # The jobs sweep (ADR-037 rule 12), on the same stagger as the tools report: fifteen accounts asking GitHub at
        # one moment after a fleet restart is what the stagger exists to avoid.
        Ticker("jobs sweep", jobs_sweep, JOBS_SWEEP_EVERY_S, first_s=tools_mod.first_run_delay_s(me["address"])).start()
        Ticker("store relay", store_relay, STORE_RELAY_EVERY_S, first_s=tools_mod.first_run_delay_s(me["address"])).start()
        # Only the resident daemon samples: a --once run would add a lone
        # sample with no minute behind it.
        pressure_sampler = pressure.sampler()
        pressure_sampler.tick()
        Ticker("memory pressure", pressure_sampler.tick, pressure.SAMPLE_INTERVAL_MS / 1000, first_s=pressure.SAMPLE_INTERVAL_MS / 1000).start()
        # The account switch controller (ADR-052) runs where the templates are, the coordinator's account: the
        # host operator's until the registry names a coordinator (ADR-009 rule 10), then that address alone: a host
        # operator of its own does not hold the templates. Its own lock keeps one run at a time beside a person's
        # `fabric-accounts switch --tick`.
        if me["address"] in coordinator_account_addresses():
            from control import account_switch
            account_switch.start(Ticker, _stderr)
            # The Codex review's ChatGPT sign-in (ADR-053 rule 8) lives in this account's home: refreshed here when it
            # has under 72 h left, and the access token distributed to every placed agent.
            from control import codex_token

            def placed_agents() -> list[str]:
                from control import ctl as ctl_mod
                return [p["login"] for p in ctl_mod.placements() if p["kind"] == "agent"]
            codex_token.start(Ticker, _stderr, agents=placed_agents)
        # What the account's sessions are doing, posted when it changes
        # (sessions.py); first at start, so a restart re-says it.
        states = sessions.StateWatcher(address=me["address"], post=state_poster(call, cfg, me["address"], os.path.join(state_dir(), state_record.RECORD_FILE)),
                                       file=os.path.join(state_dir(), sessions.STATE_FILE), agent=who.get("agent"),
                                       jobs=os.path.join(state_dir(), "jobs.json"))
        # First at start, in its own thread: the Node did not await it, and a
        # relay that is down must not hold the read loop's start behind the post.
        Ticker("session state", states.tick, sessions.STATE_POLL_MS / 1000).start()
        # The pool holder's own end of a claim; the claimant's state is read (or asked) once, as a claim is checked.
        state_of = state_reader(call=call, cfg=cfg, ask=state_asker)
        Ticker("pool claims", lambda: pool_claims_tick(me=me["address"], holder=lambda: pool_holder(control_config()),
                                                       file=lambda: os.path.join(state_dir(), POOL_FILE), state_of=state_of),
               POOL_CLAIMS_EVERY_S, first_s=tools_mod.first_run_delay_s(me["address"])).start()

    # The second carrier beside the relay (ADR-029 rule 18), only when named. What deliver() posts follows control_carrier:
    # "relay" posts the relay copy only; "dual" posts the relay copy (the record) and the same reply to the sender's own
    # PeerId (--once never starts the second carrier, so there it posts the relay copy only); the second carrier alone posts
    # that carrier copy only, and the relay's control channel gets nothing.
    carrier_box: list[Any] = [None]
    inline_lock = threading.Lock()   # the ops answered inline run one at a time, as the one read loop made them

    def deliver(reply: dict, request: dict, via: str, followups: list[dict] | None = None) -> None:
        """Both carriers at once: a relay that is down or slow must not hold the other copy back, and a
        second channel that is off must not stop the relay's. A relay failure is the read loop's (raised, as
        before) for a request that came by the relay; for one that came by the second carrier there is no relay loop to
        take it, so it is said."""
        iw = carrier_box[0]
        if iw is not None:
            # Not joined: the relay loop must never wait on the other carrier (a silent child costs seconds a reply).
            # But it is in flight for the leaver, like an action: a restart after an upgrade waits for this copy,
            # which may be the only one the operator gets.
            def second() -> None:
                try:
                    if followups:
                        # One thread for the whole reply: its parts leave in order, each settled before the next is handed over.
                        iw.reply_in_order(request, [reply, *followups], parts_bound_s(request))
                    else:
                        iw.reply(request, reply)
                finally:
                    with leave.lock:
                        inflight.discard(thread)
                        leave.settle()
            thread = threading.Thread(target=second, name="control-carrier-reply", daemon=True)
            with leave.lock:
                inflight.add(thread)
            thread.start()
        if alone:
            return   # the other carrier's copy is the only one: the relay's control channel is not posted to
        for record in [reply, *(followups or [])]:
            try:
                post(record)
            except Exception as e:  # noqa: BLE001
                if via == "relay":
                    raise
                _stderr(f"agentd: relay copy of {request['op']} reply for {request['from']} not posted: {e}")

    def beside(rec: dict, ledgered: bool, via: str = "relay") -> None:
        """An action can take minutes (a session to stop, an install): run
        it beside the loop, so the daemon keeps answering — a request that
        waited behind it would expire unanswered. Its reply is posted when it
        is done; one action at a time is the action's own rule. A read that
        walks a whole home (disk) answers beside the loop too, or every
        request behind it would go unanswered and read as silent."""
        request = rec["request"]
        op, sender, rid = request["op"], request["from"], request["id"]
        tag = "" if via == "relay" else f" (via {via})"   # as handle() says it on the request's own lines
        moved = [False]

        def work() -> None:
            try:
                reply = answer(request, ctx)
                reply.pop("_followups", None)
                moved[0] = ledgered and ((reply.get("data") or {}).get("upgrade") or {}).get("restart_daemon") is True
                deliver(reply, request, via)
                _stderr(f"agentd: answered {op} for {sender} ({rid[:8]}){tag}" + (f": {_status_of(reply, op)}" if ledgered else "") + control_link.id_tail(rid))
            except Exception as e:  # noqa: BLE001 — the Node's .catch: said, the loop goes on
                _stderr(f"agentd: {op} for {sender} failed to answer{tag}: {e}")
            finally:
                with leave.lock:
                    inflight.discard(thread)
                    if not once:
                        if moved[0]:
                            leave.request("the fabric moved (upgrade fabric)")
                        else:
                            leave.settle()
        thread = threading.Thread(target=work, name=f"agentd-{op}", daemon=True)
        with leave.lock:
            inflight.add(thread)
        thread.start()

    def finish_inflight() -> None:
        join_inflight(inflight)

    def relay_arrival(rec: dict, a: dict) -> None:
        """The relay's copy of a request, in this account's arrival file beside the second carrier's copy's line (Carrier.inbound):
        control-parity reads the file for the carriers that carried each request (rule 18). A copy that accept() refused as already
        seen is the second carrier's arrival and counts, if it is addressed to this account and comes from an operator or a placed account;
        one refused for any other reason is not written. A seen copy is not judged on its op, signature or age: the request whose id it shares was."""
        iw = carrier_box[0]
        if iw is None or not (a["ok"] or a["why"] == "seen"):
            return
        # accept() returns the parsed request only when it accepted. Its seen-set test comes before every other check, so a
        # "seen" says nothing about the record's `to` or `from`: parse again and apply those two here (expiry and signature
        # stay unchecked: the copy did arrive, and the carrier's own copy of it was judged on them).
        request = a["request"] if a["ok"] else js.json_parse(js.string(rec.get("content")))
        if not a["ok"]:
            # As accept() reads it: a `to` that is no list is one address.
            to = (request.get("to") if isinstance(request.get("to"), list) else [request.get("to")]) if isinstance(request, dict) else None
            sender = request.get("from") if isinstance(request, dict) else None
            if not (to and ("*" in to or me["address"] in to)
                    and isinstance(sender, str) and sender in operator_addresses() | account_addresses()):
                return
        iw.carrier.arrivals.add("relay", request, "ok" if a["ok"] else "seen")

    decide_lock = threading.Lock()   # accept + remember: one decision for a request, whichever carrier brought it first

    def handle(rec: dict, via: str) -> None:
        """One record off a carrier: judged by accept(), the same rules on both, and answered. Raises what the relay
        loop has always taken for the relay failing; the second carrier's inbox says what it is handed."""
        tag = "" if via == "relay" else f" (via {via})"
        with decide_lock:
            try:
                a = accept(rec, me=me, operators=operator_addresses(), accounts=account_addresses(), keys=operator_keys,
                           ttl_s=cfg["ttl_s"], seen=seen, action_floor=ledger.floor)
            except Exception as e:  # noqa: BLE001 — a record the decision cannot read is that record's fault; the outer handler is for the relay and would back off 30 s
                _stderr(f"agentd: ignored a record {_shown(rec.get('id'), 40)} that could not be decided on "
                        f"({type(e).__name__}: {js.slice(str(e), 200)}){tag}")
                return
            if via == "relay":
                relay_arrival(rec, a)
            if not a["ok"]:
                if a["why"] not in QUIET:
                    _stderr(f"agentd: ignored a record {js.stringify(a['why'])}{tag}")
                return
            request = a["request"]
            remember(seen, request["id"])
        if request["op"] in ACTION_OPS:
            # Recorded before it runs, so a replay posted while it runs is refused
            # too; a ledger that cannot be written refuses the action BY NAME —
            # raised here it read as "relay unreachable" and the action vanished.
            # Under the leaver's lock from the ledger to the running set: a
            # restart asked for meanwhile comes before the record or waits
            # for the action, never between (a recorded action that never
            # ran is refused as a replay when posted again).
            with leave.lock:
                if not claimed(ledger, request, a["ts"]):
                    return
                _stderr(f"agentd: started {request['op']} for {request['from']} ({request['id'][:8]}){tag}{control_link.id_tail(request['id'])}")
                beside(a, True, via)
            return
        if beside_loop(request["op"], state_asker is not None):
            beside(a, False, via)
            return
        with inline_lock:
            reply = answer(request, ctx)
        followups = reply.pop("_followups", None) or []
        deliver(reply, request, via, followups)
        _stderr(f"agentd: answered {request['op']} for {request['from']} ({request['id'][:8]}){tag}{control_link.id_tail(request['id'])}")

    def hold_for_ctl() -> Callable[[], None] | None:
        return ctl_hold_for(leave, inflight, once)

    # `not once`: finish_inflight() joins every member of `inflight`, and a ctl session's token is not a thread.
    if carrier_cfg.uses_second_carrier(cfg) and not once:
        # An account on both splits once, at the bound the second carrier carries (rule 18): the same parts go by both.
        ctx["part_bytes"] = control_link.PART_BYTES
        ctx["carrier_evidence_opts"] = {**(ctx.get("carrier_evidence_opts") or {}), "page_bytes": control_link.PART_BYTES}
        running = control_link.start_for_agentd(
            me=me["address"], placed=lambda: operator_addresses() | account_addresses(),
            on_request=lambda request, sender: handle({"id": request.get("id"), "content": js.stringify(request)}, control_link.VIA),
            hold=hold_for_ctl, relay_off=alone, ready_wait_s=control_link.READY_WAIT_S, begin=False,
            on_started=EXIT_HOOKS.append)
        carrier_box[0] = running
        running.begin()
        EXIT_HOOKS.append(running.stop)
        if not alone:
            _stderr(f"agentd: also on {CARRIER_LABEL} ({control_link.ENDPOINT}); the relay stays the record")

    if alone:
        # Requests arrive on the carrier's own threads (on_request above); this thread only keeps the process.
        (stop or threading.Event()).wait()
        return 0
    while stop is None or not stop.is_set():
        try:
            if not state["last"]:
                prime()
            page = call("/api/wait?" + js.search_params({"channel": cfg["channel"], "since_id": state["last"],
                                                         "timeout_seconds": "3" if once else str(POLL_S), "limit": "50"}))
            if state["down"]:
                _stderr("agentd: relay is back")
                state["down"] = False
            if isinstance(page, dict) and page.get("warning") == "since_id_not_found":
                state["last"] = None
                continue
            # This daemon's own rule, stricter than the Node's `page.messages ?? []`
            # then `for…of` (which read an array page as empty and iterated a
            # string): a page that is no object, or whose messages are no array,
            # is a failed read, said as the relay's.
            if not isinstance(page, dict):
                raise TypeError("the relay's page is not an object")
            rows = [] if page.get("messages") is None else page["messages"]
            if not isinstance(rows, list):
                raise TypeError("the relay's messages are not an array")
            for rec in rows:
                state["last"] = rec.get("id")
                handle(rec, "relay")
            # An action already started has stopped a session and written a
            # marker: exiting under it would leave the launcher waiting on a
            # pending upgrade and no reply posted (review of #34).
            if once:
                finish_inflight()
                return 0
        except Exception as e:  # noqa: BLE001 — the Node's catch: a failure of the read is the relay's until shown otherwise
            if once:
                finish_inflight()   # every exit of --once, not only the clean one
            status = getattr(e, "status", None)
            if status in (401, 403):
                _stderr(f"agentd: the relay refused this token (HTTP {status}); rotated? run fabric-secrets sync")
                if once:
                    return 4
            elif not state["down"]:
                _stderr(f"agentd: relay unreachable at {cfg['relay_url']} ({e}) — retrying every {RETRY_S} s")
                state["down"] = True
            if once:
                return 1
            time.sleep(RETRY_S)
    return 0


def _entry() -> int:
    try:
        return main()
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001 — agentd.mjs's last catch: one line, exit 1
        _stderr(f"agentd: {e}")
        return 1


if __name__ == "__main__":
    code = _entry()
    run_exit_hooks()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)   # a timer or a beside-the-loop thread must not hold the exit
