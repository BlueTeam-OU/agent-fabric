"""tools/fabric/control/launched.py — what a running session was launched with, against what routing resolves now.

The launcher execs the harness with `--model <id>` and, where its model expresses a level, `--effort <level>`
(launcher/session.py session_command); a caller's own flag replaces the launcher's, so argv is what the session runs
with. It is read from the process, never from routing files: a routing edit made after the launch must not rewrite
what the session was started with, and that gap is the drift this reports (the harness fixes both at exec, so only a
relaunch picks routing up)."""
from __future__ import annotations

from typing import Any, Callable, Sequence

import session_proc

LAUNCH_FLAGS = ("--model", "--effort")

# The routing layers' names (routing.LAYERS), as the owner's request spells them.
SOURCE = {"defaults": "defaults", "role": "roles.{role}", "agent": "agents.{agent}", "local": "local"}


def _flags(argv: Sequence[str]) -> dict[str, str | None]:
    """The launch flags the argv carries, each with its value (None where it names none); a flag absent is no key."""
    found: dict[str, str | None] = {}
    take: str | None = None
    for arg in argv[1:]:
        if take:
            if not arg.startswith("-"):
                found[take] = arg or None
            take = None
            continue
        if arg == "--":
            break
        if arg in LAUNCH_FLAGS:
            found[arg] = None
            take = arg
            continue
        flag, eq, value = arg.partition("=")
        if eq and flag in LAUNCH_FLAGS:
            found[flag] = value or None
    return found


def launched_flags(argv: Sequence[str]) -> tuple[str | None, str | None]:
    """(model, effort) the argv names, each None where it names none. The last one wins, spaced or `=`; a flag with no
    value (trailing, or followed by another option) names none, and the words after `--` are the session's prompt."""
    found = _flags(argv)
    return found.get("--model"), found.get("--effort")


def is_launch(argv: Sequence[str]) -> bool:
    """Whether the argv is a launch the launcher exec'd: it carries --model or --effort. A process kept as a session
    whose argv carries neither (a comm-`claude` `claude daemon`, a claimed spare's `claude bg-spare --bg-spare <sock>`,
    session_proc.py) tells nothing of what it runs with: it adds no effort, where a null would claim a launch that set no
    level."""
    return bool(_flags(argv))


def _source(layer: str, role: str | None, agent: str | None) -> str:
    return SOURCE.get(layer, layer).format(role=role, agent=agent)


def resolved_now(provider: str, role: str | None, agent: str | None, root: str | None = None) -> dict[str, Any]:
    """What routing resolves for this account's session on `provider` now: model (the composite the launcher passes to
    --model), effort (None where the model expresses none) and the layer the model came from. The login's own local
    layer is part of it, as for the launcher and fabric-status. A malformed layer raises ValueError, an unresolvable
    model KeyError: the caller says nothing, never a default."""
    import routing
    local = routing.load_local(agent, root=root)
    routing.normalize_layer(local, "local", root)
    now = routing.resolve_session(role, agent, local, root=root, provider=provider)
    return {"model": now.get("composite") or now["model"], "effort": routing.session_effort(provider, role, agent, local, root),
            "source": _source(now["source"], role, agent)}


# "No level" in a joined list. Outside the level vocabulary on purpose: `none` is a level a model may take (DeepSeek
# V4), so spelling no level "none" made `--effort none` and a launch with no --effort one value.
NO_LEVEL = "-"


def _join(values: list[str | None]) -> str | None:
    """One value, or the distinct ones sorted and joined with "," as `provider` does, since an account may run more
    than one session and the first would hide the rest. None only when every value is None; beside a value, a None
    is NO_LEVEL."""
    if all(v is None for v in values):
        return None
    return ",".join(sorted({NO_LEVEL if v is None else v for v in values}))


def section(pids: Sequence[int], proc: str, provider_of: Callable[[int], str | None], role: str | None, agent: str | None,
            resolve: Callable[..., dict[str, Any]] = resolved_now, root: str | None = None) -> dict[str, Any]:
    """The additive `session` keys for the running sessions `pids`: model and effort as launched, `resolved` and `drift`.
    Absent with no session. Per key, absent where it cannot be told: no readable argv, or one with neither --model nor
    --effort (no launch: a daemon, a claimed spare, is_launch), leaves model and effort out; no --model leaves model
    (and the drift that needs it) out; no `--effort` is effort None, said as null, because the launch is
    then known to have set no level. A session whose provider cannot be read has no resolved."""
    models: list[str | None] = []
    efforts: list[str | None] = []
    resolved: list[dict[str, Any]] = []
    drift: list[bool] = []
    for pid in pids:
        argv = session_proc.read_argv(pid, proc)
        launch = bool(argv) and is_launch(argv)
        model, effort = launched_flags(argv) if launch else (None, None)
        if launch:
            efforts.append(effort)
            if model:
                models.append(model)
        try:
            provider = provider_of(pid)
        except OSError:
            provider = "?"   # gone or unreadable: unknown, so no resolved
        if provider == "?":
            continue
        try:
            res = resolve(provider or "anthropic", role, agent, root)
        except (KeyError, ValueError, OSError):
            continue   # routing says nothing for this account: unknown stays unknown
        resolved.append(res)
        if launch and model:
            drift.append(model != res["model"] or effort != res["effort"])
    out: dict[str, Any] = {}
    if models:
        out["model"] = _join(models)
    if efforts:
        out["effort"] = _join(efforts)
    if resolved:
        out["resolved"] = {k: _join([r[k] for r in resolved]) for k in ("model", "effort", "source")}
    if drift:
        out["drift"] = any(drift)
    return out
