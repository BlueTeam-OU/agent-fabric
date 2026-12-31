#!/usr/bin/env python3
"""tools/fabric/status.py — one call, the whole picture: who this session is,
what it is bound to, which API path it runs on, and how the capability
classes resolve there (ADR-040 Wave 2; bin/fabric-status is its shim, and
every caller — the commands.json link in ~/.local/bin, the session's own
`fabric-status`, the docs — keeps that path). Read-only; prints no
credentials (a provider variable is reported set or unset, never echoed).

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      [--json]. The bash read `${1:-}` and nothing else: the first
            argument only, `--json` selects the object, ANYTHING else
            (including -h and --help) is ignored and prints the human
            report. There is no help text, so none is frozen here.
  stdin     never read.
  env       AGENT_FABRIC_ROOT (defaults to the repository this file is in,
            and is exported to the modules it loads — identity.py takes its
            FABRIC_ROOT from it), AGENT_FABRIC_STATE_DIR (identity.py),
            AGENT_FABRIC_HOSTS_REGISTRY, AGENT_FABRIC_FALLBACK_DIR,
            AGENT_FABRIC_MANAGED_ETC (where the managed settings file is, for a
            non-root run; install_agent_files.dispatch_guard_tree),
            AGENT_FABRIC_LAUNCH_{PROVIDER,SESSION_MODEL,ROLE,PROMPT_DIGEST,
            PROFILE,EFFORT,STORE_SHA,ADDENDA_COMMIT,CHANNEL,CHANNEL_SOURCE (managed, user,
            none, or caller when the launch's own arguments named --channels)}, ANTHROPIC_BASE_URL, ANTHROPIC_DEFAULT_{HAIKU,
            SONNET,OPUS,FABLE}_MODEL (the pins), every other ANTHROPIC_*,
            OPENROUTER_API_KEY, CLAUDE_CODE_SUBAGENT_MODEL,
            CLAUDE_CODE_EFFORT_LEVEL, CLAUDE_CODE_SUBAGENT_EFFORT (reported set, never echoed),
            CLAUDE_CODE_OAUTH_TOKEN, CLAUDE_CONFIG_DIR, CLAUDE_EFFORT,
            CLAUDE_PID, MOVETO_PREFIX (hosttools.py), XDG_CONFIG_HOME (the
            control agent's unit), HOME.
  files     ~/.config/agent-fabric/secrets.env (the synced token line),
            $CLAUDE_CONFIG_DIR/.claude.json or ~/.claude.json (the sign-in
            email), the fallback markers, runtime/hosts/registry.json, the
            binding, job list and launch-prompt.md of the login, the
            working copy's and the control plane's last-drain-report.json and
            the harness's memory directory for the working copy; the control agent's installed unit
            ($XDG_CONFIG_HOME/systemd/user/agent-fabric-agentd.service); the
            managed-settings.json in /etc/claude-code (or AGENT_FABRIC_MANAGED_ETC)
            and, when it names the dispatch guard, that snapshot's routing files,
            through its tools/fabric/routing.py (ADR-043 §5 rule 10), and the
            five class files in $CLAUDE_CONFIG_DIR/agents (or ~/.claude/agents),
            their model: and effort: lines, as the dispatch guard reads them;
            outside a fabric launch, <state>/agents/<login>/launch-provider.json
            (install_agent_files.last_launch_provider: the provider those files
            were installed for, which they are judged on).
  stdout    the human report (below), or with --json one object, indent 2,
            ensure_ascii. Nothing on stderr by design; a module this file
            loads that fails writes its own traceback there. The snapshot's
            routing.py probes have their stderr discarded and a timeout.
  exit      0. A crash in a loaded module or an unreadable fallback
            directory is an uncaught exception: exit 1 and a traceback,
            as in the bash (replicated, not fixed). A closed stdout
            (`| head -1`) ends quietly with 1 where the bash printed a
            BrokenPipeError traceback; the only deliberate difference.

The human report, in order: `agent`, `role`, `launched as` (only with a
launch role stamp), one `DRIFT` line per drift, `project`, `session`,
`jobs`, a blank line, `api`, `session model`, `session effort` (only when
asked or stamped), `launch profile` (only when stamped), `pins`,
`credentials`, `claude sign-in`, a blank line, `capabilities on <provider>`
and one line per class, one `review engine <provider> <class>` line per
class an engine provider serves (the Codex engine's openai column), `routing`, `agent files` (one line per class whose
routing the guard's snapshot reads otherwise than this checkout, one per class whose agent file differs from that
snapshot's routing, or one "cannot compare" line; each says "on <provider>", the column judged; only when there is something to say), `memory` (only when there is something
to count), `obsolete` (one line per memory of this agent a drain report names as replaced, or one "unknown" line when a
report cannot be read), `moveto` (only when installed), `journal`, `python`, `agentd`
(what the account's installed control agent unit runs), `control plane`.

The --json object: agent, host, placement, role, project, working_copy,
session, binding_updated, launched_role, launch_prompt_digest, drift (a
list or null), session_effort ({asked, reported, launched} or null),
undrained_memories ({drainable, no_roles_class, oldest_ms, bound_days, since, dir} or null), obsolete_memories (a list of
{file, memory, slice, heading, report, action} or null: this agent's own memory files a committed drain report names as
replaced by a correction or taken out by a curation, and not written; "update or delete" each, and it leaves the list), jobs
({active, queued, blocked, delivered} or {error}), api ({provider, path,
base_url_host, session_model, launch_profile, pins, credentials,
claude_sign_in}), capabilities ({class: line}), engines ({"<provider> <class>":
line}, the engine providers' classes), routing_check ("clean" or
a list), agent_file_routing (present only when there is something to say: a
list of lines, one per class whose pin or effort the guard's snapshot routes
otherwise than this checkout, and one per class whose agent file says what
the snapshot does not route; each line names the provider judged), host_tools ({moveto, python, journal, agentd, claude, inbox, carrier_journal, account_switch, managed}; carrier_journal's status
none, ok, journal-refused or unknown, printed only for the last two; agentd's status
python, refused, drift, none or unknown; managed's `operator`, {status, detail}, present only after ADR-045 step D:
the snapshot's operator half against the operator repository's main, printed as one line under managed), control_plane.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
# One routing.py probe, as long as the dispatch guard allows its own (dispatch_guard.PROBE_TIMEOUT_S): a snapshot that
# does not answer in that time is a "cannot compare" line, never an agreement.
ROUTING_PROBE_TIMEOUT_S = 20
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import roots  # noqa: E402

PIN_VARS = ("ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
            "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_FABLE_MODEL")
DRIFT_ORDER = ("role", "model", "effort", "prompt", "placement", "fallback", "signin")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def api_path(environ=None):
    """(provider, path, host, base) for the process's ANTHROPIC_BASE_URL."""
    environ = os.environ if environ is None else environ
    base = environ.get("ANTHROPIC_BASE_URL", "")
    try:
        host = (urlsplit(base).hostname or "") if base else ""
    except ValueError:
        host = ""
    if host == "openrouter.ai" or host.endswith(".openrouter.ai"):
        provider, path = "openrouter", "broker (ori)"
    elif base and environ.get("AGENT_FABRIC_LAUNCH_TRANSPORT") == "gateway" and host == "127.0.0.1":
        provider, path = "anthropic", "the gateway (%s)" % base
    elif base:
        provider, path = "anthropic", "custom base URL (%s)" % host
    else:
        provider, path = "anthropic", "vanilla claude, Anthropic direct"
        # Launched by the fabric (runtime/openrouter/launch --provider anthropic):
        # the review pin and the session model are the fabric's; unlaunched, every
        # tier is the harness's own default.
        if environ.get("AGENT_FABRIC_LAUNCH_PROVIDER") == "anthropic":
            path += ", launched by the fabric"
        else:
            path += ", not launched by the fabric (harness defaults for every tier)"
    return provider, path, host, base


# A safeguard flagged a request and the harness switched this session's
# model on its own (runtime/claude-code/hooks/model-fallback-note.sh
# leaves the marker, per harness pid): the session runs on a tier it was
# not launched with, until /model. Said here as drift.
def fallback_marker(environ=None):
    environ = os.environ if environ is None else environ
    d = environ.get("AGENT_FABRIC_FALLBACK_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "agent-fabric", "fallback")
    pid = environ.get("CLAUDE_PID")
    names = [f"{pid}.json"] if pid and os.path.isfile(os.path.join(d, f"{pid}.json")) else (sorted(os.listdir(d)) if os.path.isdir(d) else [])
    for n in names:
        f = os.path.join(d, n)
        try:
            if os.lstat(f).st_uid != os.getuid():
                continue
            with open(f, encoding="utf-8") as fh:
                m = json.load(fh)
            p = int(m.get("pid") or 0)
            if p <= 0:
                continue
            os.kill(p, 0)
            return m
        except Exception:
            continue
    return None


def fallback_drift_line(fallback):
    if not fallback:
        return None
    return (f"session model fell back from {fallback.get('from_model') or '?'} to {fallback.get('to_model') or '?'} at {fallback.get('at') or '?'} "
            "after a safeguard flagged a request (sticky until /model; nothing from that exchange travels)")


# Which Claude sign-in plain claude uses: a template's setup-token when
# CLAUDE_CODE_OAUTH_TOKEN is set (it outranks /login), otherwise the login's
# own sign-in — whose ~/.claude.json keeps naming its account either way,
# so that file alone would report the wrong account for a switched login.
def synced_template_token():
    """The login's own record — the `export CLAUDE_CODE_OAUTH_TOKEN=` line
    fabric-secrets sync writes. The launcher removes the variable from a
    broker session's environment, and that session must still report the
    account the login is on (re-review of #33)."""
    env_file = os.path.join(os.path.expanduser("~"), ".config", "agent-fabric", "secrets.env")
    try:
        with open(env_file, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("export CLAUDE_CODE_OAUTH_TOKEN="):
                    v = line.split("=", 1)[1].strip()
                    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                        v = v[1:-1]
                    return v or None
    except OSError:
        pass
    return None


def fp12(v):
    return hashlib.sha256(v.encode()).hexdigest()[:12]


# What THIS session's plain claude uses is its environment; the login's
# synced record is what the next launch will use. Environment first, the
# record when the environment has none (a broker session, where the
# launcher removed it); the line names which, and the two disagreeing is
# drift — a session launched before the sync that moved the login.
def signin_drift_line(sign_env, sign_file, base):
    if (sign_env or None) != (sign_file or None) and not (not sign_env and base):
        return (f"this session runs on {'setup-token ' + fp12(sign_env) if sign_env else 'no token'}, the login's synced record "
                f"names {'setup-token ' + fp12(sign_file) if sign_file else 'none'} — the next launch uses the record")
    return None


# Chosen over reading the session's debug log: the launcher does not pass
# --debug-file (a debug log grows without bound on every session), so the
# `Channel notifications registered` line is not kept anywhere to read, and
# the bridge exposes no status this module may call. What is known is what the
# launch asked for; whether the harness registered it is said not to be known.
def channel_of(environ) -> dict | None:
    asked = environ.get("AGENT_FABRIC_LAUNCH_CHANNEL")
    if asked is None:
        return None
    # None for a session launched before the launcher exported the source: unknown, not "none".
    return {"asked": asked, "source": environ.get("AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE") or "unknown (launched before the source was recorded)",
            "registered": "unknown (not read; a live check greps the debug log for 'Channel notifications registered')"}


def claude_sign_in(sign_env, sign_file, environ=None):
    environ = os.environ if environ is None else environ
    tok, source = (sign_env, "CLAUDE_CODE_OAUTH_TOKEN in this session") if sign_env else (sign_file, "the login's synced record")
    if tok:
        return f"setup-token {fp12(tok)} ({source}; fabric-accounts templates names its account)"
    cfg = environ.get("CLAUDE_CONFIG_DIR")
    prof = os.path.join(cfg, ".claude.json") if cfg else os.path.join(os.path.expanduser("~"), ".claude.json")
    try:
        with open(prof, encoding="utf-8") as fh:
            email = (json.load(fh).get("oauthAccount") or {}).get("emailAddress")
    except (OSError, ValueError):
        email = None
    return f"own /login ({email})" if email else "own /login (none recorded)"


def undrained_memories(ctx, root):
    # --- memory: what this agent wrote that no drain has taken yet -----------
    # The drain reads ~/.claude/projects/<launch-dir-slug>/memory/ and takes a
    # file only if it carries metadata.roles_class; the project's last drain
    # report records the watermark (ms since the epoch, per agent@host). Counting
    # what is newer than it, with and without the class, is the one number
    # that says whether a drain is owed — a rule (memory/README.md, "When a
    # drain runs") that nothing else makes visible. Best effort: no working
    # copy, no report or no memory directory is "n/a", never a failure.
    try:
        if ctx["working_copy"] and ctx["project"]:
            harvest = load("fabric_harvest", os.path.join(root, "tools", "fabric", "harvest_memory.py"))
            mem_dir = harvest.default_memory_dir(ctx["working_copy"])
            # The harvester's own reading of the mark, so the count and the
            # next drain agree on where this agent's store was read up to.
            watermark_ms, _ = harvest.previous_watermark(ctx["working_copy"], ctx["host"], ctx["agent"], project=ctx["project"])
            drainable, private, oldest_ms = 0, 0, None
            if os.path.isdir(mem_dir):
                for name in os.listdir(mem_dir):
                    if not name.endswith(".md") or name == "MEMORY.md":
                        continue
                    rec = harvest.parse_memory(os.path.join(mem_dir, name))
                    if not rec or rec["mtime"] * 1000 <= watermark_ms:
                        continue
                    if rec["roles_class"]:
                        drainable += 1
                        oldest_ms = rec["mtime_ms"] if oldest_ms is None else min(oldest_ms, rec["mtime_ms"])
                    else:
                        private += 1
            return {"drainable": drainable, "no_roles_class": private, "oldest_ms": oldest_ms, "bound_days": harvest.DRAIN_BOUND_DAYS,
                    "since": "the last drain" if watermark_ms else "ever (no drain report)", "dir": mem_dir}
    except Exception:  # noqa: BLE001 — a status line, not a guard
        pass
    return None


def read_report_file(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def drain_reports(ctx, root, harvest):
    """The committed drain reports that can name this agent's memories, sorted: each project's in its corpus, wherever
    the registry keeps it (ADR-075); a corpus with no place said has none."""
    return sorted({os.path.realpath(p) for p in (harvest.drain_report_of(ctx["working_copy"], ctx["project"]),
                                                 harvest.drain_report_of(root, harvest.layout.FABRIC_PROJECT_ID)) if p})


def obsolete_memories(ctx, root, read_report=read_report_file):
    """This agent's own memory files that a committed drain report names as obsolete, or None when it cannot be said.

    A drain leaves a memory unwritten when a correction replaced its text or a curation took it out, and names it in the report's
    `obsolete_memories`; the file stays in its author's home until the author updates or deletes it. The match is the
    harvest's own content hash (name + body), so a file changed since the drain is a different text and is not listed,
    and a row names this login on this host or it is not read at all: nobody's memory but the caller's. Both reports a
    drain writes are read, the working copy's and the control plane's (a re-homed claim's row is in the drained project's report; the control plane's holds those of its own drains), because each
    holds only its last drain. Read only: this never touches the files it lists. `read_report(path)` returns a report's text
    (FileNotFoundError: none written there); `fabric-memory tidy` passes the reader of origin/main, so the one reading of
    what a report names serves both."""
    if not (ctx["working_copy"] and ctx["project"]):
        return None
    try:
        harvest = load("fabric_harvest", os.path.join(root, "tools", "fabric", "harvest_memory.py"))
        mem_dir = harvest.default_memory_dir(ctx["working_copy"])
        rows = {}
        for path in drain_reports(ctx, root, harvest):
            try:
                listed = json.loads(read_report(path)).get("obsolete_memories")
            except (FileNotFoundError, NotADirectoryError):
                continue    # no drain has written this report (or a pointer file stands where a corpus was): nothing named there
            if listed is not None and not isinstance(listed, list):
                return None   # a report that cannot be read is unknown, never "nothing obsolete"
            for row in listed or []:
                if (isinstance(row, dict) and row.get("agent") == ctx["agent"] and row.get("host") == ctx["host"]
                        and all(isinstance(row.get(k), str) and row[k] for k in ("content_hash", "slice", "heading"))):
                    rows.setdefault(row["content_hash"], (row, path))
        found = []
        for name in sorted(os.listdir(mem_dir)) if rows and os.path.isdir(mem_dir) else []:
            if not name.endswith(".md") or name == "MEMORY.md":
                continue
            try:
                rec = harvest.parse_memory(os.path.join(mem_dir, name))
            except (OSError, UnicodeDecodeError, harvest.ChangedWhileRead):
                continue
            hit = rec and rows.get(harvest.content_hash(rec["name"], rec["body"]))
            if hit:
                found.append({"file": os.path.join(mem_dir, name), "memory": rec["name"], "slice": hit[0]["slice"],
                              "heading": hit[0]["heading"], "report": hit[1], "action": "update or delete"})
        return found
    except Exception:  # noqa: BLE001 — a status line, not a guard
        return None


def oldest_note(undrained, now_ms=None):
    """', oldest D d (bound B)': how long the oldest drainable memory has waited (ADR-034 §7 step 3). Nothing when
    none waits or the report has no age (an older report): an absent age is not 0 d."""
    oldest = undrained.get("oldest_ms")
    if oldest is None or not undrained.get("drainable"):
        return ""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    return f", oldest {max(0, now_ms - oldest) // 86_400_000} d (bound {undrained['bound_days']})"


def prompt_drift_line(digest, state_dir):
    if not digest:
        return None
    prompt_path = os.path.join(state_dir, "launch-prompt.md")
    try:
        with open(prompt_path, "rb") as fh:
            actual = "sha256:" + hashlib.sha256(fh.read()).hexdigest()
        if actual != digest:
            return f"the prompt file was rewritten since launch ({prompt_path}); this session still holds the launched text"
    except OSError:
        return f"the launched prompt file is gone ({prompt_path})"
    return None


def _store_git(store, *args):
    """git's stdout in the account's store, stripped; None when git could not
    answer (unknown, which is not "unchanged"); "" when it answered nothing."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(["git", "-C", store, *args], capture_output=True, text=True, timeout=10, env=env, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _store_gone(store, rev):
    """True only when git says the path is not there (exit 1); a git that could
    not answer is not a removal."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        return subprocess.run(["git", "-C", store, "rev-parse", "-q", "--verify", rev], capture_output=True, timeout=10,
                              env=env, check=False).returncode == 1
    except (OSError, subprocess.TimeoutExpired):
        return False


def _addenda_commit_now(store, role):
    """The commit the launch would judge now, by the loader's own walk (a
    `git log -1` names another commit when a merge is the one judged); ""
    when no commit ever held the directory; None when the store could not be
    read, which is unknown and not "unchanged"."""
    import addenda
    from secretstore.core import StoreError
    try:
        changed = addenda._last_changer(store, role)
    except StoreError:
        return None
    return changed[0] if changed else ""


def holder_addenda(environ):
    """(record, drift line) for the holder addenda the launch read (ADR-060
    rule 10); (None, None) when the launch stamped none, which keeps the
    report as it was. The store may move for reasons of its own (an entry
    synced); only a change to the addenda directory is drift."""
    store_sha = environ.get("AGENT_FABRIC_LAUNCH_STORE_SHA")
    commit = environ.get("AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT")
    if not store_sha and not commit:
        return None, None
    role = environ.get("AGENT_FABRIC_LAUNCH_ROLE")
    store = environ.get("AGENT_FABRIC_SECRET_STORE") or os.path.join(
        environ.get("HOME") or os.path.expanduser("~"), ".local", "share", "agent-fabric", "secrets")
    head = _store_git(store, "rev-parse", "-q", "--verify", "HEAD")
    last = _addenda_commit_now(store, role) if role and head is not None else None
    record = {"store_sha": store_sha, "addenda_commit": commit,
              "store_moved": None if head is None else head != store_sha,
              "addenda_changed": None if last is None else last != commit}
    drift = None
    if record["addenda_changed"]:
        # The commit that removed the directory is the last one on its path, so
        # "removed" is told by the path being gone at HEAD, not by an empty answer.
        gone = _store_gone(store, f"HEAD:settings/roles/{role}")
        drift = (f"the holder addenda of {role} changed since launch (read at {(commit or '-')[:12]}, "
                 f"now {'removed at ' if gone else ''}{last[:12]}); "
                 "this session still holds the launched text — relaunch to read them")
    return record, drift


def placement_of(ctx, environ=None):
    """(placement, drift line). An unreadable or invalid registry says nothing."""
    environ = os.environ if environ is None else environ
    placement = None
    placement_drift = None
    try:
        with open(roots.hosts_registry(environ=environ), encoding="utf-8") as fh:
            reg = json.load(fh)
        placement = (reg.get("placement") or {}).get(ctx["agent"])
        if placement and placement != ctx["host"]:
            placement_drift = f"registered on {placement}, running on {ctx['host']} — update runtime/hosts/registry.json placement, or the account was moved"
        elif not placement:
            placement_drift = f"not placed in runtime/hosts/registry.json (running on {ctx['host']}); add the placement"
    except (OSError, ValueError):
        pass
    return placement, placement_drift


def jobs_summary(identity, agent):
    # The job list (ADR-037): open jobs by state, and the active one.
    try:
        _jobs = [j for j in identity.read_jobs(agent)["jobs"]
                 if isinstance(j, dict) and j.get("state") in ("queued", "active", "paused", "blocked", "handing-over", "delivered")]
    except SystemExit as exc:
        _jobs = str(exc.code)
    except OSError as exc:
        _jobs = f"{exc.strerror or exc}"
    if isinstance(_jobs, str):
        return {"error": _jobs}
    _active = next((j for j in _jobs if j["state"] == "active"), None)
    return {"active": {"id": _active.get("id"), "title": _active.get("title") or "", "working_copy": _active.get("working_copy")} if _active else None,
            **{st: sum(1 for j in _jobs if j["state"] == st) for st in ("queued", "paused", "blocked", "handing-over", "delivered")}}


def hold_of(identity, agent):
    # The fleet hold (ADR-037 rule 13): the record, {"unreadable": why} for a hold.json that cannot be read, None when not held.
    return load("fabric_hold_view", os.path.join(os.path.dirname(os.path.realpath(__file__)), "hold_view.py")).read(identity, agent)


# A session's Bash no longer holds the harness's credentials (the
# SessionStart hook unsets them, ADR-038 rule 9), so what this session
# signs in with is read where it is: the environment of the nearest
# ancestor that is the harness itself, as session_proc decides (comm `claude` other than `claude daemon`, or the version-named process). Read in this
# process, fingerprinted or reduced to "set", never printed. None outside
# a session, or where /proc is not readable: the process's own then.
def harness_environ(start_pid=None, proc="/proc"):
    pid = os.getppid() if start_pid is None else start_pid
    session = load("fabric_session_proc", os.path.join(os.path.dirname(os.path.realpath(__file__)), "session_proc.py")).nearest_session(pid, proc)
    if session is None:
        return None
    try:
        with open(f"{proc}/{session}/environ", "rb") as fh:
            pairs = [e.split(b"=", 1) for e in fh.read().split(b"\0") if b"=" in e]
    except OSError:
        return None
    return {k.decode(errors="replace"): v.decode(errors="replace") for k, v in pairs}


def session_environ(environ, find=None):
    """Where the session's credentials are: the harness's environment, but
    only inside a session's Bash. The harness marks its children with
    CLAUDECODE, and a process outside one (CI, a suite that cleared it) has
    no harness to ask: an unrelated claude up the chain is not its session."""
    if environ.get("CLAUDECODE") != "1":
        return None
    return (find or harness_environ)()


def build_report(root, environ=None, cred_environ=None):
    """(report, base): the whole picture as the --json object, and the
    ANTHROPIC_BASE_URL the human report's sign-in line is conditional on.
    cred_environ is where the session's credentials are read: the harness
    process's environment by default (harness_environ)."""
    if environ is None:
        environ = os.environ
        if cred_environ is None:
            cred_environ = session_environ(environ)
    cred_environ = environ if cred_environ is None else cred_environ
    identity = load("fabric_identity", os.path.join(root, "runtime", "identity.py"))
    routing = load("fabric_routing", os.path.join(root, "tools", "fabric", "routing.py"))
    hosttools = load("fabric_hosttools", os.path.join(root, "tools", "fabric", "hosttools.py"))

    ctx = identity.resolve_context()
    binding = ctx.binding   # the record resolve_context already read: a second raw read could disagree with it

    # --- which API path is this process on? --------------------------------
    provider, path, host, base = api_path(environ)
    stamp = environ.get("AGENT_FABRIC_LAUNCH_SESSION_MODEL")
    fallback_drift = fallback_drift_line(fallback_marker(environ))
    pins = {k: environ.get(k) for k in PIN_VARS}
    present = sorted(set(k for k in environ if k.startswith("ANTHROPIC_")
                         or k in ("CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_EFFORT_LEVEL",
                                         "CLAUDE_CODE_SUBAGENT_EFFORT"))
                     | set(k for k in cred_environ if k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                                                              "OPENROUTER_API_KEY")))
    credentials = {k: "set" for k in present if k not in pins and k != "ANTHROPIC_BASE_URL"}
    sign_env, sign_file = cred_environ.get("CLAUDE_CODE_OAUTH_TOKEN"), synced_template_token()
    signin_drift = signin_drift_line(sign_env, sign_file, base)

    # --- how the classes resolve on that provider --------------------------
    # The merge includes this login's own layer (bin/fabric-model writes it);
    # a malformed one is reported per class rather than hidden.
    classes = {}
    try:
        local = routing.load_local(ctx["agent"])
        routing.normalize_layer(local, "local")
    except ValueError as exc:
        local, local_error = {}, str(exc)
    else:
        local_error = None
    alias_env = routing.load_aliases(root)["env"]
    for klass in routing.load_capabilities(root)["classes"]:
        try:
            r = routing.resolve(klass, provider, binding.role, ctx["agent"], local, root=root)
            how = {"export": " (exported)" if pins.get(alias_env.get(r.get("alias") or "", "")) else " (not exported in this session)",
                   "file": " (the agent file)", "harness": " (the harness's tier)"}[r["via"]]
            eff = routing.effort_phrase(r.get("effort"))
            classes[klass] = r["composite"] + how + " (from %s)" % r["source"] + (" " + eff if eff else "")
        except (KeyError, ValueError) as exc:
            classes[klass] = "unresolved: %s" % exc
        if local_error:
            classes[klass] += " (local layer ignored: %s)" % local_error
    # One implementation of one decision: the launcher asks
    # `routing.py session-effort`, so this asks the same function rather than
    # walking effort.json again. The two had drifted — a session pinned to a
    # model with no effort control got no flag from the launcher and a
    # confident level from here (review of 2026-09-23, F4).
    session_effort = None
    try:
        session_effort = {"asked": routing.session_effort(provider, binding.role, ctx["agent"], local, root),
                          "reported": environ.get("CLAUDE_EFFORT"),
                          "launched": environ.get("AGENT_FABRIC_LAUNCH_EFFORT")}
    except (KeyError, ValueError):
        pass
    # --- the engine providers: routed, never launched ------------------------
    # The openai column is the Codex review engine's (agent-fabric ADR-053):
    # no session runs on it, so it is not "capabilities on <provider>", but
    # what `fabric-review --engine codex` would run is as much this login's
    # routing as the session's classes are, layers included.
    engines = {}
    for name in routing.PROVIDERS:
        ad = routing.ADAPTERS[name]
        if ad.launch or name not in (routing.load_capabilities(root).get("providers") or {}):
            continue
        for klass in routing.load_capabilities(root)["classes"]:
            if not ad.serves_class(klass):
                continue
            try:
                r = routing.resolve(klass, name, binding.role, ctx["agent"], local, root=root)
                eff = routing.effort_phrase(r.get("effort"))
                engines[f"{name} {klass}"] = r["composite"] + " (from %s)" % r["source"] + (
                    " %s (%s)" % (eff, routing.ENGINE_EFFORT_NOTE) if eff else "")
            except (KeyError, ValueError) as exc:
                engines[f"{name} {klass}"] = "unresolved: %s" % exc
    checks = routing.check(root)

    undrained = undrained_memories(ctx, root)
    obsolete = obsolete_memories(ctx, root)

    # --- drift: what this session was launched with vs. what is bound now ---
    # A rebind from a login shell, or a new default in routing/, does not
    # reach a running session (its prompt and --model are fixed at exec);
    # say so rather than let the two disagree silently (backend-dev-01's
    # session on the previous session default, 2026-09-15).
    role_drift = identity.launch_role_drift({"role": binding.role})
    model_drift = None
    launch_provider = environ.get("AGENT_FABRIC_LAUNCH_PROVIDER")
    if stamp and launch_provider in ("openrouter", "anthropic"):
        try:
            now = routing.resolve_session(binding.role, ctx["agent"], local, root=root, provider=launch_provider)
            current_session = now.get("composite") or now.get("model")
            if current_session and current_session != stamp:
                model_drift = f"launched on {stamp}, the {launch_provider} session now resolves to {current_session} — relaunch to apply"
        except (KeyError, ValueError):
            pass
    # Effort drift is gated on the launcher having actually DELIVERED a level,
    # exactly as model drift is gated on AGENT_FABRIC_LAUNCH_SESSION_MODEL.
    # Nothing sets this stamp yet: routing/effort.json records what each class
    # SHOULD get, and until the launcher pins it the asked-for level is an
    # intention, not something this session was started with — reporting the
    # gap as drift would accuse the fabric of a change it never made. It is
    # also not a one-way clamp: measured 2026-09-23, one session read `high`
    # and, untouched, `xhigh` an hour later, so the harness re-resolves effort
    # mid-session and a difference in either direction is ordinary.
    effort_drift = None
    effort_stamp = environ.get("AGENT_FABRIC_LAUNCH_EFFORT")
    if effort_stamp and session_effort and session_effort["reported"] \
            and effort_stamp != session_effort["reported"]:
        effort_drift = (f"launched at effort {effort_stamp}, the session is running at "
                        f"{session_effort['reported']} — a settings maxEffortLevel, an organisation cap or a "
                        "model that does not admit the level clamped it (CLAUDE_EFFORT is the harness's read-back)")
    digest = environ.get("AGENT_FABRIC_LAUNCH_PROMPT_DIGEST")
    prompt_drift = prompt_drift_line(digest, ctx["state_dir"])
    holder, holder_drift = holder_addenda(environ)

    # --- host tooling installed from this repository ------------------------
    # moveto is a copy under /usr/local; the source moved on and nobody re-ran
    # install.sh is invisible anywhere else (review, 2026-09-16).
    moveto = hosttools.moveto_drift(root=root)
    python = pinned_python(root)
    drift = load("fabric_drift", os.path.join(root, "tools", "fabric", "drift.py"))
    claude = claude_state(drift, root)
    managed = managed_state(root)
    inbox = inbox_state(drift, root, ctx)
    carrier_refusals = carrier_journal()
    journal = episodic_journal(root)
    agentd = agentd_implementation(root, ctx["agent"], environ)
    switch = account_switch(root, ctx["state_dir"])

    # --- placement: is this account on the host the registry says? ----------
    # The registry records where an account was provisioned; a session on
    # another host is either a moved account or a stale registry, and either
    # is said here rather than left for a message addressed to the wrong host.
    placement, placement_drift = placement_of(ctx, environ)

    jobs = jobs_summary(identity, ctx["agent"])

    # A launched session is judged on its own provider (the dispatch guard
    # does); anything else on the provider the files were installed for, not
    # the shell's ANTHROPIC_BASE_URL, which says nothing about them.
    if environ.get("AGENT_FABRIC_LAUNCH_PROVIDER"):
        files_provider = provider
    else:
        install = load("fabric_install_agent_files", os.path.join(root, "tools", "fabric", "install_agent_files.py"))
        # install_agent_files.main()'s own resolution: its env step is the launched branch above.
        files_provider = install.last_launch_provider() or "anthropic"
    file_routing = agent_file_routing_drift(root, files_provider)
    report = {
        "agent": ctx["agent"], "host": ctx["host"], "placement": placement,
        "role": binding.role, "project": ctx["project"], "working_copy": ctx["working_copy"],
        "session": binding.session, "binding_updated": binding.updated_at,
        "launched_role": environ.get("AGENT_FABRIC_LAUNCH_ROLE"),
        "launch_prompt_digest": digest,
        "drift": [d for d in (role_drift, model_drift, effort_drift, prompt_drift, holder_drift, placement_drift, fallback_drift, signin_drift) if d] or None,
        "session_effort": session_effort,
        "channel": channel_of(environ),
        "undrained_memories": undrained,
        "obsolete_memories": obsolete,
        "jobs": jobs,
        "hold": hold_of(identity, ctx["agent"]),
        "api": {"provider": provider, "path": path, "base_url_host": host or None,
                "session_model": stamp or "harness default (not visible from the environment; /status shows it)",
                "launch_profile": environ.get("AGENT_FABRIC_LAUNCH_PROFILE"),
                "pins": {k: v for k, v in pins.items() if v} or "none (harness defaults)",
                "credentials": credentials or "none visible in the environment",
                "claude_sign_in": claude_sign_in(sign_env, sign_file, environ)},
        **({"holder_addenda": holder} if holder else {}),
        "capabilities": classes,
        "engines": engines,
        "routing_check": "clean" if not checks else checks,
        **({"agent_file_routing": file_routing} if file_routing else {}),
        "host_tools": {"moveto": moveto, "python": python, "journal": journal, "agentd": agentd, "claude": claude, "inbox": inbox,
                       "carrier_journal": carrier_refusals, "account_switch": switch, "managed": managed},
        "control_plane": root,
    }
    return report, base


def agent_file_routing_drift(root, provider, etc=None, agents=None):
    """Lines about the agent files against the tree the dispatch guard reads
    (ADR-043 §5 rule 10), [] when no managed file is in force or nothing
    differs; every line names the provider it judged on; a line saying so when an answer cannot be had, never a silent
    agree. Two windows, each with its own line:
    - the checkout routes a class otherwise than the snapshot: the files carry
      the snapshot's, so the merge reaches a dispatch at the operator's
      reinstall;
    - a file says what the snapshot does not route: it was written before the
      reinstall (or by an installer older than rule 10), and the guard refuses
      that class's dispatches until fabric-model apply in the session, or the
      fleet's fabric-ctl all upgrade fabric, rewrites it.
    `agents` is the agent-file directory ($CLAUDE_CONFIG_DIR or ~/.claude,
    then agents/), read as the guard reads it: the review class's model:,
    every class's effort: where the file carries one."""
    install = load("fabric_install_agent_files", os.path.join(root, "tools", "fabric", "install_agent_files.py"))
    tree = install.dispatch_guard_tree(etc)
    if tree is None:
        return []
    same = os.path.realpath(tree) == os.path.realpath(root)
    answers = {}
    for where, name in (((tree, "snapshot"),) if same else ((None, "checkout"), (tree, "snapshot"))):
        for sub, parse in (("pins", install.parse_pins), ("efforts", install.parse_efforts)):
            try:
                r = install.routing_run(sub, provider, root, where, stderr=subprocess.DEVNULL,
                                        timeout=ROUTING_PROBE_TIMEOUT_S)
            except (OSError, subprocess.TimeoutExpired):
                r = None
            if r is None or r.returncode != 0:
                return [f"agent files  cannot compare the {name}'s {sub} on {provider} with the managed snapshot {tree}: "
                        "routing.py failed or did not answer there"]
            answers[(name, sub)] = parse(r.stdout)
    lines = []
    if not same:
        for klass in sorted({k for v in answers.values() for k in v}):
            parts = []
            for sub, label in (("pins", "pin"), ("efforts", "effort")):
                here, there = answers[("checkout", sub)].get(klass), answers[("snapshot", sub)].get(klass)
                if here != there:
                    parts.append(f"{label} {here or '-'} (checkout) vs {there or '-'} (snapshot)")
            if parts:
                lines.append(f"agent files  {klass}: {'; '.join(parts)} on {provider} — written from the snapshot {tree}, "
                             "so the checkout's routing reaches a dispatch at the operator's reinstall")
    if agents is None:
        agents = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"),
                              "agents")
    pins, efforts = answers[("snapshot", "pins")], answers[("snapshot", "efforts")]
    # Every class file the guard reads, not the snapshot's keys: a class the snapshot now routes no effort is in
    # neither map, and the guard still refuses its file's effort line (#688 round 3 F7).
    for klass in [f[:-3] for f in install.CLASS_FILES]:
        parts = []
        # As the guard compares: the review model when the snapshot pins one, an effort only where the file has a line.
        if klass == "code-review" and pins.get(klass):
            model = frontmatter_value(os.path.join(agents, f"{klass}.md"), "model")
            if model is not None and model != pins[klass]:
                parts.append(f"model {model or '-'} (file) vs {pins[klass]} (snapshot)")
        effort = frontmatter_value(os.path.join(agents, f"{klass}.md"), "effort")
        if effort and effort.split()[0] != efforts.get(klass, ""):
            parts.append(f"effort {effort.split()[0]} (file) vs {efforts.get(klass) or 'none'} (snapshot)")
        if parts:
            # Named by its effect: a reinstall since the file was written, or this account's launch on the other
            # provider, gives the same line, and the guard's denial lists the causes (#688 round 3 F9).
            lines.append(f"agent files  {klass}: {'; '.join(parts)} on {provider} — the file differs from the routing of the "
                         f"snapshot {tree}; the guard refuses its dispatches until fabric-model apply in the "
                         "session, or fabric-ctl all upgrade fabric")
    return lines


def frontmatter_value(path, key):
    """The first `key: value` line's value, "" for an empty one, None when the
    file or the line is not there."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith(f"{key}: ") or line.rstrip("\n") == f"{key}:":
                    return line[len(key) + 1:].strip()
    except OSError:
        return None
    return None


def pinned_python(root):
    """The fleet's pinned Python on this host (runtime/python.json): every
    shim runs it, so a host without it is a host where the fabric's
    commands refuse. The answer is python_pin.py's own check."""
    try:
        pp = load("fabric_python_pin", os.path.join(root, "tools", "fabric", "python_pin.py"))
        pin = pp.pin(os.path.join(root, "runtime", "python.json"))
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)}
    try:
        problem = pp.check(pin)
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": f"the pin could not be checked: {e}"}
    if problem:
        return {"status": "missing", "detail": f"{problem}; as root: /usr/bin/python3 {root}/tools/fabric/python_pin.py install"}
    return {"status": "ok", "detail": f"fabric-python {pin['python']} ({pin['release']}), as pinned"}


def agentd_implementation(root, agent, environ):
    """What this account's control agent runs, read from the unit bootstrap
    installed: there is one implementation now (ADR-040 Wave 8, s8), and the
    unit is where a stale one shows (a unit still naming the deleted Node
    agent is written over by the next bootstrap) and where the pinned
    interpreter it needs is checked."""
    try:
        au = load("fabric_agentd_unit", os.path.join(root, "tools", "fabric", "agentd_unit.py"))
        units = os.path.join(environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"),
                             "systemd", "user")
        unit = os.path.join(units, "agent-fabric-agentd.service")
        try:
            with open(unit, encoding="utf-8") as fh:
                runs = au.implementation_of(fh.read())
        except FileNotFoundError:
            return {"status": "none", "detail": f"no unit at {unit} (bootstrap installs it)"}
        if runs is None:
            return {"status": "unknown", "detail": f"{unit} runs neither agentd.py nor the deleted agentd.mjs"}
        if runs == "node":
            return {"status": "drift", "detail": "the unit still runs the deleted Node agent (agentd.mjs): "
                                                 "bootstrap writes the Python one (moveto, or fabric-ctl upgrade fabric)"}
        refused = au.python_refusal()
        if refused:
            return {"status": "refused", "detail": f"the unit runs python (agentd.py), which cannot start: {refused}"}
        return {"status": "python", "detail": "python (the unit's ExecStart)"}
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)}


def _age_words(s):
    return f"{s} s" if s < 120 else f"{round(s / 60)} min" if s < 7200 else f"{round(s / 3600)} h" if s < 172800 else f"{round(s / 86400)} days"


def claude_state(drift, root):
    """The Claude Code installed here against the pin (tools/fabric/drift.py): ok, drift, unpinned or unknown."""
    try:
        h = drift.harness(root=root)
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)}
    if h["status"] != "ok":
        return {"status": "unknown", "detail": h["error"], "pinned": h.get("pinned")}
    if h["drift"]:
        return {"status": "drift", "detail": f"installed {h['installed']}, the fleet pin is {h['pinned']} (fabric-ctl <login> upgrade claude)",
                "installed": h["installed"], "pinned": h["pinned"]}
    if h["pinned"] is None:
        return {"status": "unpinned", "detail": f"{h['installed']} (runtime/claude-code/harness.json pins none)", "installed": h["installed"], "pinned": None}
    return {"status": "ok", "detail": f"{h['installed']}, as pinned", "installed": h["installed"], "pinned": h["pinned"]}


def managed_state(root, **check_opts):
    """ADR-043 rules 1-2 on this host against the fabric's origin/main (tools/fabric/managed_settings.py): the
    checker's own state and first reason, never a guess when it cannot run."""
    try:
        ms = load("fabric_managed_settings", os.path.join(root, "tools", "fabric", "managed_settings.py"))
        c = ms.check(repo=root, ref="origin/main", **check_opts)
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)[:200]}
    snap = c["snapshot"]
    head = f"{c['state']}" + (f" (fabric-{snap[:8]})" if snap else "")
    reasons = c["reasons"]
    out = {"status": c["state"], "detail": head if c["state"] == "in force" or not reasons else f"{head}: {reasons[0]}",
           "snapshot": snap, "reasons": reasons}
    # After ADR-045 step D the snapshot's operator half is held against the operator repository's main apart;
    # the whole's first reason may be the engine's, so the operator's verdict gets its own line.
    op_state = c.get("operator_state")
    if op_state:
        op_snap, op_reasons = c.get("operator_snapshot"), c.get("operator_reasons") or []
        op_head = op_state + (f" (operator {op_snap[:8]})" if op_snap else "")
        out["operator"] = {"status": op_state, "detail": op_head if op_state == "in force" or not op_reasons
                           else f"{op_head}: {op_reasons[0]}"}
    return out


def inbox_state(drift, root, ctx, relay=None, home=None, carrier=None):
    """This account's GZCoord read position against the relay's newest message: what it has not read, and the
    age of the oldest, over a day being lag. Read with the account's synced token only (never a working copy's
    settings), the relay by its own address as the inbox does, and never an acknowledgement.

    An account in `carrier-only` has no relay cursor to lag (W13): its position is the carrier's spool and outbox
    (gzcoord/carrier/position.py), read with the relay never asked, and a mode or carrier that cannot be read is
    unknown, not a fall-back to the relay."""
    try:
        carrier = carrier_position(ctx.get("state_dir"), **(carrier or {}))
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)[:200]}
    if carrier is not None:
        return carrier
    try:
        relay = relay or load("fabric_relay", os.path.join(root, "tools", "fabric", "relay.py"))
        pairs, _none = relay.channels([ctx["project"]] if ctx.get("project") else [], os.environ)
        if not pairs:
            return {"status": "none", "detail": f"no GZCoord channel for {ctx.get('project') or 'a project'}"}
        url, channel = pairs[0]
        tok = relay.own_token(home or os.path.expanduser("~"))
        if not tok:
            return {"status": "unknown", "detail": "no relay token in this account's secrets.env (fabric-secrets sync)"}
        d = drift.inbox(lambda path: relay.call(url, tok, path), channel, f"{ctx['host']}/{ctx['agent']}")
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback; the relay's errors name no token
        return {"status": "unknown", "detail": str(e)[:200]}
    if d["status"] == "none":
        return {"status": "none", "detail": d["reason"]}
    if not d["unread"]:
        return {**d, "status": "ok", "detail": "nothing unread"}
    if d["lagging"] is None:
        return {**d, "status": "unknown", "detail": f"{d['unread']} unread, the age of the oldest could not be read"}
    cap = "+" if d["capped"] else ""
    text = f"{d['unread']}{cap} unread, the oldest {_age_words(d['lag_s'])} old (seq {d['oldest_unread_seq']}; relay newest {d['newest_seq']})"
    return {**d, "status": "lag" if d["lagging"] else "ok", "detail": text}


def carrier_journal(**opts):
    """Arrivals the second carrier's journal refused since it started, as a host_tools line: `status` none (no carrier, or
    none refused: not printed), `unknown` (a carrier there that cannot be read: printed, never taken for a zero), or
    `journal-refused` with the count and the last error. `opts` are position.journal_refusals' seams, a test's."""
    from gzcoord.carrier import CARRIER_LABEL, position
    try:
        d = position.journal_refusals(**opts)
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)[:200]}
    if d["status"] == "none":
        return {"status": "none", "detail": f"no {CARRIER_LABEL} carrier running"}
    if d["status"] != "ok":
        return {"status": "unknown", "detail": d["reason"]}
    if not d["not_journaled"]:
        return {"status": "ok", "detail": "no arrival refused by the journal", "not_journaled": 0, "last": None}
    last = d["last"]
    why = (f"; the last, {last['mid']} at {last['at']}: {last['error']}" if last
           else "; this carrier version does not report the last error")
    return {"status": "journal-refused", "not_journaled": d["not_journaled"], "last": last,
            "detail": f"{d['not_journaled']} arrival(s) not journaled since the {CARRIER_LABEL} carrier started: not receipted, "
                      f"the sender retries them{why}. Restart the carrier unit after a journal schema move"}


def carrier_position(mode_state_dir, **opts):
    """The carrier-only read as `inbox_state` shapes it, or None when the account is not in carrier-only (the relay
    reader then answers). `opts` are position.for_mode's seams, a test's."""
    from gzcoord.carrier import position
    d = position.for_mode(mode_state_dir, **opts)
    if d is None:
        return None
    if d["status"] != "ok":
        return {"status": "unknown", "detail": d["reason"]}
    return {**d, "status": "lag" if d["lagging"] else "unknown" if d["lagging"] is None and d["unread"] else "ok",
            "detail": carrier_detail(d)}


def carrier_detail(d):
    from gzcoord.carrier import CARRIER_LABEL
    spool = "nothing unseen" if not d["unread"] else (
        f"{d['unread']} unseen, the oldest {_age_words(d['lag_s'])} old" if d["lag_s"] is not None
        else f"{d['unread']} unseen, the age of the oldest could not be read")
    if not d["outstanding"]:
        box = "no delivery outstanding"
    else:
        age = f", the oldest {_age_words(d['oldest_outstanding_s'])} old" if d["oldest_outstanding_s"] is not None \
            else ", the age of the oldest could not be read"
        blocked = "".join(f"; blocked {code} x{n}" for code, n in sorted(d["blocked"].items()))
        box = f"{d['outstanding']} outstanding{age}{blocked}"
    return f"{spool}; outbox: {box} ({CARRIER_LABEL} carrier, no relay cursor)"


def episodic_journal(root):
    """This agent's episodic journal (ADR-041): where it is, how many
    episodes, the last one. Read-only (episodic.open_readonly): never created or written here; another
    agent's journal is `foreign`, and a newer one or one that cannot be read is `unknown`, each with the reason."""
    try:
        ep = load("fabric_episodic", os.path.join(root, "tools", "fabric", "episodic.py"))
        path = ep.db_path()
        if not os.path.exists(path):
            return {"status": "none", "detail": f"none yet ({path}): it starts with the first message sent or received"}
        # The one reader's door (ADR-041): read-only, the path quoted, and the owner and the schema version checked
        # BEFORE anything is counted. Another agent's journal is said as that, by its type, not as an unreadable one.
        try:
            conn = ep.open_readonly(path)
        except ep.ForeignJournal as e:
            return {"status": "foreign", "detail": str(e)}
        except ep.JournalError as e:
            return {"status": "unknown", "detail": str(e)}
        try:
            n, last = conn.execute("SELECT count(*), max(recorded_at) FROM episodes").fetchone()
        finally:
            conn.close()
        return {"status": "ok", "detail": f"{n} episode(s), last {last or '-'} (fabric-history)", "path": path}
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)}


def account_switch(root, state_dir, policy=None):
    """The switch controller's last decision and the last thing it told the owner (ADR-052 rule 12), from
    its move log (control/switch_log.py). Only the account that runs the controller keeps one, the
    coordinator's; elsewhere None and no line is printed."""
    try:
        sl = load("fabric_switch_log", os.path.join(root, "tools", "fabric", "control", "switch_log.py"))
        lines = sl.tail(state_dir, 50)
        if lines is None:
            return {"status": "unknown", "detail": f"{sl.path(state_dir)} cannot be read"}
        if not lines:
            return None
        sp = load("fabric_switch_policy", os.path.join(root, "tools", "fabric", "control", "switch_policy.py"))
        try:
            mode = sp.load(policy or roots.routing_policy(sp.NAME))["mode"]
        except sp.PolicyError as e:
            mode = f"not run ({e})"
        told = [e for e in lines if e.get("tell")]
        return {"status": "ok", "mode": mode, "detail": f"{mode}; last {sl.words(lines[-1])}",
                "told": sl.words(told[-1]) if told else None}
    except Exception as e:  # noqa: BLE001 — a status line, never a traceback
        return {"status": "unknown", "detail": str(e)[:200]}


def store_note(h):
    """The tail of the addenda line. A moved store alone says whether the
    addenda moved with it, so a holder need not diff the store by hand; when
    they did (or that is unknown) the DRIFT line / this tail stands as before."""
    moved = h["store_moved"]
    if moved is None:
        return "; the store could not be read now"
    if not moved:
        return ""
    return "; the store has moved past the launch" + (", its addenda have not" if h["addenda_changed"] is False else "")


def render(report, base):
    """The human report, as lines."""
    out = []
    p = out.append
    provider, path = report["api"]["provider"], report["api"]["path"]
    jobs, undrained, moveto = report["jobs"], report["undrained_memories"], report["host_tools"]["moveto"]
    p(f"agent        {report['agent']}@{report['host']}")
    p(f"role         {report['role'] or '(none — fabric-role bind <role>, from a login shell)'}")
    if report["launched_role"]:
        p(f"launched as  {report['launched_role']}    prompt {report['launch_prompt_digest'] or '(no digest stamped)'}")
    if report.get("holder_addenda"):
        _h = report["holder_addenda"]
        p(f"addenda      store {(_h['store_sha'] or '-')[:12]}    addenda commit {(_h['addenda_commit'] or '-')[:12]}{store_note(_h)}")
    for d in report["drift"] or []:
        p(f"DRIFT        {d}")
    p(f"project      {report['project'] or '(none)'}    working copy  {report['working_copy'] or '(none)'}")
    p(f"session      {report['session'] or '(unknown)'}    binding updated {report['binding_updated'] or '-'}")
    if "error" in jobs:
        p(f"jobs         unreadable: {jobs['error']}")
    else:
        _a = jobs["active"]
        p("jobs         " + (f"active {_a['id']} ({_a['title'][:60]})" if _a else "none active") + "; "
          + ", ".join(f"{jobs[st]} {st}" for st in ("queued", "paused", "blocked", "delivered")) + (f", {jobs['handing-over']} handing-over" if jobs.get("handing-over") else "") + "  (fabric-jobs list)")
    if report.get("hold"):
        _hv = load("fabric_hold_view", os.path.join(os.path.dirname(os.path.realpath(__file__)), "hold_view.py"))
        p(f"hold         {_hv.words(report['hold'])}    no job is started (fabric-ctl <login> unhold lifts it)")
    p("")
    p(f"api          {path}")
    p(f"session model {report['api']['session_model']}")
    if report.get("session_effort") and (report["session_effort"].get("asked")
                                        or report["session_effort"].get("launched")):
        _se = report["session_effort"]
        _rep, _stamp = _se.get("reported"), _se.get("launched")
        # "asks for" until the launcher pins one: routing/effort.json is the
        # fabric's intent, and the running level is the harness's own, so the
        # two are printed side by side without either claiming to cause the other.
        # The stamp is what this session was STARTED with, so it is the
        # headline once there is one; the resolved intent only describes what
        # a relaunch would do, and saying it first described another session.
        _head = _stamp or _se["asked"]
        _verb = "session effort %s" % _head if _stamp else "session effort %s (asked; not pinned at launch)" % _head
        p("%s%s" % (_verb, "" if not _rep else (" (running %s)" % _rep if _rep != _head else " (confirmed)")))
    if report['api']['launch_profile']:
        p(f"launch profile {report['api']['launch_profile']}")
    p(f"pins         {report['api']['pins'] if isinstance(report['api']['pins'], str) else ', '.join(f'{k}={v}' for k, v in report['api']['pins'].items())}")
    p(f"credentials  {report['api']['credentials'] if isinstance(report['api']['credentials'], str) else ', '.join(f'{k}: set' for k in report['api']['credentials'])}")
    if report.get("channel"):
        p(f"channel        {report['channel']['asked']} (launch request; source: {report['channel']['source']}); registered: {report['channel']['registered']}")
    p(f"claude sign-in {report['api']['claude_sign_in']}" + ("" if provider == "anthropic" and not base else f"  (plain claude's; this session goes to {path} and uses neither)"))
    p("")
    p(f"capabilities on {provider} (fabric-model list for every choice, per provider, with its source):")
    for k, v in report["capabilities"].items():
        p(f"  {k:12} {v}")
    for k, v in (report.get("engines") or {}).items():
        # "openai code-review": the Codex review engine's column, never a launch.
        p(f"review engine {k} {v}  (fabric-review --engine codex)")
    checks = report["routing_check"]
    p(f"routing      {checks if isinstance(checks, str) else str(len(checks)) + ' finding(s): ' + '; '.join(checks)}")
    for line in report.get("agent_file_routing") or []:
        p(line)
    if undrained:
        p(f"memory       {undrained['drainable']} drainable (roles_class set) and {undrained['no_roles_class']} private "
          f"(none) written since {undrained['since']}"
          f"{oldest_note(undrained)} — {undrained['dir']}")
    if report.get("obsolete_memories") is None and report.get("working_copy") and report.get("project"):
        p("obsolete     unknown (a drain report could not be read)")
    for row in report.get("obsolete_memories") or []:
        p(f"obsolete     {row['file']}: the text of {row['slice']}#{row['heading']}, which a correction replaced or a curation took out, and the drain "
          f"did not write — {row['action']}")
    if moveto["installed"]:
        p(f"moveto       {moveto['status']}: {moveto['detail']}" if moveto["status"] == "drift" else f"moveto       {moveto['status']}")
    journal = report["host_tools"].get("journal")
    if journal:
        p(f"journal      {journal['detail']}" if journal["status"] in ("ok", "none") else f"journal      {journal['status'].upper()}: {journal['detail']}")
    python = report["host_tools"].get("python")
    if python:
        p(f"python       {python['detail']}" if python["status"] == "ok" else f"python       {python['status'].upper()}: {python['detail']}")
    for name in ("claude", "inbox"):
        tool = report["host_tools"].get(name)
        if tool:
            p(f"{name:<12} {tool['detail']}" if tool["status"] in ("ok", "none", "unpinned") else f"{name:<12} {tool['status'].upper()}: {tool['detail']}")
    refused = report["host_tools"].get("carrier_journal")
    if refused and refused["status"] not in ("none", "ok"):      # a zero says nothing: the line is for a refusal or a carrier that cannot be read
        p(f"carrier      {refused['status'].upper().replace('-', ' ')}: {refused['detail']}")
    managed = report["host_tools"].get("managed")
    if managed:
        p(f"managed      {managed['detail']}" if managed["status"] != "unknown" else f"managed      UNKNOWN: {managed['detail']}")
        if managed.get("operator"):
            p(f"  operator   {managed['operator']['detail']}")
    agentd = report["host_tools"].get("agentd")
    if agentd:
        p(f"agentd       {agentd['detail']}" if agentd["status"] == "python"
          else f"agentd       {agentd['status'].upper()}: {agentd['detail']}")
    switch = report["host_tools"].get("account_switch")
    if switch:
        p(f"switch       {switch['detail']}" if switch["status"] == "ok" else f"switch       {switch['status'].upper()}: {switch['detail']}")
        if switch.get("told"):
            p(f"switch told  {switch['told']}  (fabric-accounts switch --log)")
    p(f"control plane {report['control_plane']}")
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    mode = argv[0] if argv else ""
    # The bash exported this before any module was loaded: identity.py reads
    # it at import for its FABRIC_ROOT.
    os.environ["AGENT_FABRIC_ROOT"] = roots.engine_root()
    report, base = build_report(ROOT)
    text = json.dumps(report, indent=2) + "\n" if mode == "--json" else "".join(line + "\n" for line in render(report, base))
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except BrokenPipeError:
        # Python's own recipe: point stdout at devnull so the interpreter's
        # flush at exit does not raise again. SIGPIPE's default is not
        # restored — it would skip every finally.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
