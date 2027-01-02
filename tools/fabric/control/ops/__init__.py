"""tools/fabric/control/ops — what a control agent can say about its own
account, as pure extractors: each takes its inputs (a home, a fetch, a
run) so a test runs them against a scratch home and a fake relay, and
each returns only fixed, whitelisted keys — never a value from a secret.
The fingerprints are the one place a secret is read: hashed in place,
twelve hex digits of its sha256, enough to tell two keys apart and
nothing else (the CEO, 2026-09-17: "the username it logs in with, or
the api key hash").

The port of runtime/control/ops.mjs and ops/*.mjs (ADR-040 Wave 8). The
replies are frozen with the wire: the same op names, the same keys in the
same order, the same statuses; a mixed fleet answers both ways. Where the
port differs, it is listed here:
  - A directory's entries are taken in sorted order where the Node took
    readdir's (memory rows, transcripts, leases, du's arguments): ties
    and rows come out the same on every run.
  - accounts: a read lock holding no positive pid is stale (the Node
    signalled pid 0, its own process group, and kept the account busy).
  - usage: no proxy, and a redirect is a failed read (urllib would carry
    the token to wherever a redirect names).
  - memory: a harvest that failed with nothing on stderr says why
    (a timeout, a missing interpreter), where the Node said "".
  - Every subprocess has a timeout, presence's pgrep included.
  - Every JSON parse refuses NaN, Infinity and a document nested past the
    stack, as JSON.parse did (a ValueError, handled where a bad document is).
  - tools reads the login's own state directory, not ctx["home"]'s: they
    are the same in production.
  - fabric-accounts login runs the harness with no timeout: a person is in it.
  - The read lock is created complete (pid written, then linked into place):
    a held lock is never empty. One naming no pid is stale after 5 s.
  - status: the sections' keys come in request order; the Node put each in
    as its section finished, so a synchronous one (session) came early.
  - disk: the two du scans run one after the other (the Node ran them
    together), so its worst case is twice the bound.
  - secrets-sync: `expect` must be a string of 12 hex digits; the Node also
    took a number or a list whose String() was one.

A section that cannot be read says so inline ({status: ...}) rather than
raising: a reply always arrives, and its gaps are named.

The extractors are synchronous; collect() runs a request's sections in
threads, as the Node ran them under one Promise.all.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Mapping

from . import util  # noqa: F401 — first: it puts tools/fabric on sys.path
from . import account_log  # noqa: F401
from .identity import identity, fabric, session, presence, replaced_harness_servers  # noqa: F401
from .usage import (clean_tiers, USAGE_URL, MESSAGES_URL, PROBE_MODEL, usage, windows_from_headers, ACCOUNTS_TIMEOUT_MS,  # noqa: F401
                    ACCOUNT_SLUG, accounts_dir, take_read_lock, account_slugs, claude_bin, parse_usage_report,
                    read_account, accounts, TOKEN_RATIOS, TOKENS_DAYS, equivalent, cache_hit, tokens)
from .daily_counts import ACTIVITY_DAYS, daily_activity  # noqa: F401 — not `activity`: that name is the ops/activity.py submodule
from .keys import KEY_NAMES, keys, STORE_ROW, store_refusal, SIGNING_ROW, signing_secret, CODEX_ROW, codex_signin, RELAY_ROW, relay_report  # noqa: F401
from .host import host, DISK_TIMEOUT_MS, DISK_MAX_BUFFER, DISK_TOP, disk  # noqa: F401
from .activity import (script_counts, langid_cmd, languages, recall_kind, recall, notes_dir, script,  # noqa: F401
                       WORKER_TYPE, worker_transcripts, source_locale, SOURCE_TAG)
from .. import space  # noqa: F401
from .. import ssh_agent  # noqa: F401
from .. import fleet_hold  # noqa: F401
from .memory import MEMORY_PART_BYTES, memory_slug, memory_dirs, resolves_to_working_copy, memory  # noqa: F401
from .account_drift import FINDINGS_MAX, drift_report, section as _drift_section  # noqa: F401
from ..opnames import OPS, PUBLIC_OPS  # noqa: F401 — the names live in a module that loads no op code
from gzcoord.carrier import CARRIER_NAME  # noqa: F401


def _harness(ctx: Mapping[str, Any]) -> Any:
    import drift
    return drift.harness(ctx.get("home"), ctx.get("root"), **_run_kw(ctx))


def _managed(ctx: Mapping[str, Any]) -> Any:
    """ADR-043 rules 1-2 on this host against this account's fabric checkout (tools/fabric/managed_settings.py):
    the checker's own dict. The install is the host's, so every account on a host answers the same file state; the
    ref is the account's own view of main."""
    import managed_settings
    import roots
    root = ctx.get("root") or roots.checkout_root(ctx.get("home") or os.path.expanduser("~"))
    return managed_settings.check(repo=root, ref="origin/main", **(ctx.get("managed_opts") or {}))


def _inbox(ctx: Mapping[str, Any]) -> Any:
    """The account's GZCoord read position against the relay's newest message (tools/fabric/drift.py; in
    carrier-only the carrier's, gzcoord/carrier/position.py). The
    daemon hands in its own relay reader, the channel of its project and its address (`inbox_opts`); a
    context without them (a `--self` status, a test) has no relay to ask and says so (in carrier-only the carrier
    answers, so a test names a scratch `mode_state_dir`): no token chain is
    read here, so no test reaches the real relay through the checkout's own settings."""
    import drift
    from gzcoord.carrier import position
    # An account in carrier-only has no relay cursor (W13): its position is the carrier's spool and outbox, whatever
    # relay reader the daemon holds, and a mode that cannot be read is unknown rather than a read of the relay.
    carrier = position.for_mode(ctx.get("mode_state_dir"), **(ctx.get("inbox_carrier_opts") or {}))
    if carrier is not None:
        return carrier
    if ctx.get("inbox_relay_unread"):
        return {"status": "unknown", "reason": ctx["inbox_relay_unread"]}
    opts = ctx.get("inbox_opts")
    if opts is None:
        return {"status": "none", "reason": "no relay reader in this context"}
    return drift.inbox(opts["api"], opts["channel"], opts["me"])


def _jobs(ctx: Mapping[str, Any]) -> Any:
    from control.jobs import jobs   # python-dev-01's port; until it lands the section says it failed
    return jobs(home=ctx.get("home"), root=ctx.get("root"), **(ctx.get("jobs_opts") or {}))


def _tools(ctx: Mapping[str, Any]) -> Any:
    from control.tools import tools
    return tools(**(ctx.get("tools_opts") or {}))


def _gateway(ctx: Mapping[str, Any]) -> Any:
    from control.gateway import gateway
    return gateway(home=ctx.get("home"), root=ctx.get("root"), **(ctx.get("gateway_opts") or {}))


def _carrier(ctx: Mapping[str, Any]) -> Any:
    from control.carrier_install import installed
    from control.transport_mode import section
    answer = installed(home=ctx.get("home"), root=ctx.get("root"), **(ctx.get("carrier_opts") or {}))
    # The account's transport mode (W5), beside what is installed: one read answers both.
    if not isinstance(answer, dict):
        return answer
    from gzcoord.carrier import position
    # Gate 2's "no stranded delivery" (D8) is read per account from here, in every mode: the outbox's age, never its content.
    return {**answer, "transport_mode": section(ctx.get("mode_state_dir")),
            "outbox": position.stranded(**(ctx.get("inbox_carrier_opts") or {}))}


def _local(ctx: Mapping[str, Any]) -> Any:
    from control.local import local
    return local(home=ctx.get("home"), root=ctx.get("root"))


def _branches(ctx: Mapping[str, Any]) -> Any:
    from control.branches_op import branches
    return branches(home=ctx.get("home"), root=ctx.get("root"))


def _switch(ctx: Mapping[str, Any]) -> Any:
    """The switch controller's move log on this account (ADR-052 rule 12; control/switch_log.py): the policy's
    mode and the log's tail. Only the coordinator's account keeps one; any other answers "none"."""
    from control import switch_log, switch_policy
    import roots
    opts = ctx.get("switch_opts") or {}
    try:
        mode = switch_policy.load(opts.get("policy") or roots.routing_policy(switch_policy.NAME))["mode"]
    except switch_policy.PolicyError:
        mode = None
    return switch_log.section(opts.get("state") or util.state_dir(), mode)


def _host(ctx: Mapping[str, Any]) -> Any:
    # The machine now, and the pressure this daemon sampled up to now (pressure.py).
    from control.pressure import memory_pressure
    return {**host(**(ctx.get("host_opts") or {})), "memory_pressure": memory_pressure(**(ctx.get("pressure_opts") or {}))}


def _keys(ctx: Mapping[str, Any]) -> Any:
    run = ctx.get("run")
    relay_row = relay_report(ctx.get("home"))
    return [*keys(ctx.get("home")), signing_secret(**({"run": run} if run else {})),
            store_refusal(ctx.get("home"), ctx.get("store_dir")), *([relay_row] if relay_row else []),
            codex_signin(ctx.get("home"), **({"runtime_root": ctx["runtime_root"]} if ctx.get("runtime_root") else {}))]


def _session(ctx: Mapping[str, Any]) -> Any:
    """session, plus how many of its sessions still run on an account the login has since been moved off
    (`on_old_sign_in`, absent where that cannot be told, and `old_sign_in_started`, their start times): a status reader sees an `assign --no-restart` not yet
    taken up; and `harness_server_replaced`, how many harness servers run an executable replaced since they started (absent when none or unknown). Additive to the frozen reply. A context that injects `run` has faked the process table, and the
    count reads the real one, so it is left out there unless the context gives its own `session_opts`."""
    from control import launched, secrets
    from gzcoord import gzmsg
    out = session(ctx.get("uid"), **_run_kw(ctx))
    opts = ctx.get("session_opts")
    if ctx.get("run") and opts is None:
        return out
    # Its own reader of /proc, not the pgrep one below, but under the same rule: the real table is not read beside a faked one.
    stale = replaced_harness_servers(ctx.get("uid"), (opts or {}).get("proc", "/proc"))
    if stale:
        out["harness_server_replaced"] = stale   # absent when none, or when /proc cannot be read: only a positive is said
    try:
        opts = dict(opts or {})
        proc = opts.pop("proc", "/proc")
        # One listing for both readers; a caller's own pids stay.
        if "pids" not in opts:
            opts["pids"] = secrets.upgrade().session_pids(
                uid=ctx.get("uid"), **({"run": opts["pgrep"]} if opts.get("pgrep") else {}))
        old = secrets.old_sign_in_pids(ctx.get("home"), **{"uid": ctx.get("uid"), **opts})
        started = sorted(t for t in (secrets.process_started(p, proc) for p in old or []) if t)
        provider = secrets.running_provider(**{"uid": ctx.get("uid"), **opts})
        who = ctx.get("who") or gzmsg.whoami()

        def provider_of(pid: int) -> str | None:
            env = secrets.session_env(pid, opts.get("env_of"))
            # A gateway session routes as plain claude on anthropic: the transport is not a provider of its own.
            return "anthropic" if env["transport"] == "gateway" else env["provider"]
        launched_out = launched.section(opts["pids"], proc, provider_of, who.get("role"), who.get("agent"),
                                        root=ctx.get("root"), **({"resolve": ctx["resolve"]} if ctx.get("resolve") else {}))
    except Exception:  # noqa: BLE001 — the additive keys never cost the frozen ones
        old, started, provider, launched_out = None, [], None, {}
    if provider:
        out["provider"] = provider   # absent with no session: the status table's "-"
    out.update(launched_out)   # model, effort, resolved, drift: each absent where it cannot be told
    if old is not None:
        out["on_old_sign_in"] = len(old)
        if started:
            out["old_sign_in_started"] = started   # when each began, so a reader can say which predate the move
    return out


def _deaf(ctx: Mapping[str, Any]) -> Any:
    """A session idle with no inbox watch while work waits (control/deaf.py, j188). The root is the checkout whose
    inbox-watch.py says what a watch is, the one the hooks ask."""
    import roots
    from control import deaf
    # As _session: a context that injects `run` has faked the process table, and this reads the real /proc, state and relay.
    if ctx.get("run") and ctx.get("deaf_opts") is None:
        return {"status": "unknown", "reason": "a context with a faked process table has no real session to read"}
    ctx = {**ctx, "deaf_opts": {**({"uid": ctx["uid"]} if ctx.get("uid") is not None else {}), **({"home": ctx["home"]} if ctx.get("home") else {}),
                                **(ctx.get("deaf_opts") or {})}}
    root = ctx.get("root") or roots.checkout_root(ctx.get("home") or os.path.expanduser("~"))
    return deaf.section({**ctx, "root": root}, presence=lambda: presence(**(ctx.get("presence_opts") or {})),
                        inbox=lambda: _inbox(ctx), jobs=lambda: _jobs(ctx))


def _run_kw(ctx: Mapping[str, Any]) -> dict:
    return {"run": ctx["run"]} if ctx.get("run") else {}


def _identity(c: Mapping[str, Any]) -> dict:
    # The daemon's context names its state directory; a caller's without one leaves no log behind (a test's home is not the login's).
    out = identity(c.get("home"), c.get("who"))
    if c.get("state"):
        try:
            account_log.observe(c["state"], c.get("home"))
        except Exception:  # noqa: BLE001 — bookkeeping beside the identity read must never cost the identity (observe raises nothing it knows of)
            pass
    return out


# Each section and how a request's context reaches it. `who` unset is
# whoami() per request, so a rebind shows.
SECTIONS: dict[str, Callable[[Mapping[str, Any]], Any]] = {
    "identity": _identity,
    "usage": lambda c: c["usage_cached"]() if c.get("usage_cached") else usage(c.get("home"), **({"fetch": c["fetch"]} if c.get("fetch") else {})),
    "keys": _keys,
    "fabric": lambda c: fabric(c.get("root"), **_run_kw(c)),
    "session": _session,
    "presence": lambda c: presence(**(c.get("presence_opts") or {})),
    "script": lambda c: script(c.get("home"), source=source_locale(c.get("who"), root=c.get("root"))),
    "recall": lambda c: recall(c.get("home")),
    "tokens": lambda c: tokens(c.get("home"), state=c.get("state") or util.state_dir(), **({"days": c["days"]} if c.get("days") else {}),
                                 **({"tiers": clean_tiers(c["tiers"])} if c.get("tiers") else {})),
    "activity": lambda c: daily_activity(c.get("home"), state=c.get("state") or util.state_dir(), ident=identity(c.get("home"), c.get("who")),
                                   **({"days": c["days"]} if c.get("days") else {})),
    "memory": lambda c: memory(c.get("home"), all=True, **({"run": c["run_bounded"]} if c.get("run_bounded") else {}),
                               **({"part_bytes": c["part_bytes"]} if c.get("part_bytes") else {})),
    "host": _host,
    # One scan per daemon however many ask at once (the daemon's disk keeper).
    "disk": lambda c: c["disk_cached"]() if c.get("disk_cached") else disk(c.get("home"), **(c.get("disk_opts") or {})),
    "local": _local,
    "branches": _branches,
    "drift": _drift_section,
    "jobs": _jobs,
    "harness": _harness,
    "managed": _managed,
    "inbox": _inbox,
    "tools": _tools,
    "gateway": _gateway,
    CARRIER_NAME: _carrier,
    "switch": _switch,
    "deaf": _deaf,
    "ssh-agent": lambda c: ssh_agent.section(c.get("home"), **(c.get("ssh_agent_opts") or {})),
    "space": lambda c: space.section(c.get("home")),
    "fleet_hold": lambda c: fleet_hold.section(c.get("hold_read")),
    "accounts": lambda c: c["accounts_cached"]() if c.get("accounts_cached") else accounts(c.get("home"), **(c.get("accounts_opts") or {})),
}


def _wants(op: str) -> list[str]:
    if op == "status":
        return ["identity", "usage", "keys", "fabric", "session", "harness", "managed", "inbox", "deaf", "space", "fleet_hold"]
    if op == "tokens":
        return ["identity", "tokens"]
    return [op]


def collect(op: str, ctx: Mapping[str, Any] | None = None) -> dict:
    """Everything, for `status`; the sections a request names, otherwise.
    An op that names no section answers {}. The reply's keys follow the
    request's order, as the Node's did when every section answered at once."""
    ctx = ctx or {}
    names = [n for n in _wants(op) if n in SECTIONS]

    def guard(name: str) -> Any:
        try:
            return SECTIONS[name](ctx)
        except Exception as e:  # noqa: BLE001 — a section that raised is said as one, never the whole reply
            return {"status": "failed", "error": str(e)[:200]}
    if not names:
        return {}
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        results = list(pool.map(guard, names))
    return dict(zip(names, results))
