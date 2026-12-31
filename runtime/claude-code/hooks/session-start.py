#!/usr/bin/env python3
"""runtime/claude-code/hooks/session-start.py — the SessionStart hook.

Reads the hook payload (cwd, session_id) on stdin, resolves the agent and
its context through runtime/identity.py, records the working copy,
project and session in the agent's runtime binding — never the role,
which only bin/fabric-role changes, from a login shell — and returns the
PROJECT LAYER of the session's context as hook output:

    {"hookSpecificOutput": {"hookEventName": "SessionStart",
                            "additionalContext": "agent-fabric: agent=… role=… project=… \n<the remit>\n<the INDEX pointer>"}}

The role layer (charter, brief, team and memory sections) is in the
system prompt the launcher rendered (tools/fabric/launch_prompt.py) and
never here. What goes here is what follows the working copy: the
project's remit for the role (<working copy>/.agent-fabric/roles/<role>.md
— what the function covers in THIS repository) and one line pointing at
the role's INDEX.md there. The hook runs at start, on resume and after a
compaction, so this layer is re-given each time from the cwd of the
moment — a session that moved to another working copy gets that
project's remit — and the drift line (a rebind under a running session)
is said at each of them. Read back live 2026-09-15: the JSON form is
taken (docs/live-checks/2026-09-15-append-system-prompt.md §6).

The agent name is whatever the OS says. The payload's cwd only tells us
which working copy and project the session is in; a session started in
the parent projects/ directory has neither and says so.

On SubagentStart (a payload whose hook_event_name says so) it is another
mode: it gives a dispatched worker the working copy's AGENTS.md and
nothing else, the review class nothing, and it resolves no agent, reads
and writes no binding and exports nothing (agent-fabric ADR-054 rule 11).

Never blocks a session start: any failure is one line on stderr and exit 0.
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import time

FABRIC_ROOT = os.environ.get("AGENT_FABRIC_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))


SUBAGENT_WORKTREE = re.compile(r"/\.claude/worktrees/[^/]+(/|$)")


def is_subagent(payload, cwd: str) -> bool:
    """A subagent's start, not the session's: the payload carries an
    agent_id, or the cwd is a worktree the harness made for one
    (<checkout>/.claude/worktrees/<name>/)."""
    # agent_id, not agent_type: a main session launched with --agent
    # carries agent_type too, and its start must still bind (review of #73).
    if isinstance(payload, dict) and payload.get("agent_id"):
        return True
    try:
        return bool(SUBAGENT_WORKTREE.search(os.path.realpath(cwd)))
    except (OSError, ValueError):
        return False


def export_fabric_root(env_file: str | None, root: str) -> None:
    """Make AGENT_FABRIC_ROOT real in the session's own shell: the harness
    sources $CLAUDE_ENV_FILE into every later Bash call, and without the line
    every documented `$AGENT_FABRIC_ROOT/...` command expanded to
    /communication/... in a live session (devex-tooling, 2026-09-13). Once:
    the hook also runs on resume and after a compaction, and the file
    accumulates across them; a line already there, whatever its value, is
    left as it is. Quoted for the shell that sources it (a path with spaces
    or quotes survives). Moved here from session-start.sh (j369)."""
    if not env_file:
        return
    try:
        # Bytes, as bash's grep read it: a file that is not UTF-8 is still
        # searched, so the line is never written twice.
        with open(env_file, "rb") as fh:
            if any(line.startswith(b"export AGENT_FABRIC_ROOT=") for line in fh):
                return
    except FileNotFoundError:
        pass
    except OSError:
        return
    try:
        with open(env_file, "a", encoding="utf-8") as fh:
            fh.write(f"export AGENT_FABRIC_ROOT={shlex.quote(root)}\n")
    except OSError:
        pass


def seal_session_shell() -> None:
    """Load session-seal.py from this hook's own directory and run its seal; a failure never blocks the start."""
    try:
        spec = importlib.util.spec_from_file_location(
            "fabric_session_seal", os.path.join(os.path.dirname(os.path.abspath(__file__)), "session-seal.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.seal_session_shell(os.environ.get("CLAUDE_ENV_FILE"), os.path.expanduser("~"))
    except Exception as exc:  # noqa: BLE001 - the seal is best effort here; the start is not
        print(f"session-start: shell seal skipped: {exc}", file=sys.stderr)


def read_payload() -> object:
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        return json.loads(raw) if raw.strip() else {}
    except ValueError:
        return {}


def toplevel_of(cwd: str) -> str | None:
    """The git toplevel of `cwd`, or None where git says there is none. Asked of git directly, never of identity.py:
    this is the path taken when identity.py refused or must not be loaded, and a session that started below the
    toplevel still has its AGENTS.md at the top. None, never `cwd`, outside a repository: a scratch directory, $HOME or
    an unpacked archive is no working copy, and its AGENTS.md is nobody's project rules (review of #915, F6).

    Only git's own "not a git repository" is that answer. Any other failure (no git, a timeout, a dubious-ownership
    refusal) raises, so the caller says the file was not loaded instead of passing silence off as "no instructions"
    (review of #915, F9). LC_ALL=C keeps git's message the one matched here."""
    # GIT_DIR or GIT_WORK_TREE from the session would steer the answer away from the cwd, and a GIT_DIR naming a
    # missing path reads as "not a git repository": silence for a real working copy (review of #915, round 5).
    git_env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")} | {"LC_ALL": "C"}
    try:
        p = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=GIT_RULES_CALL_S, stdin=subprocess.DEVNULL, check=False,
                           env=git_env)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"git could not name the working copy: {exc}") from exc
    if p.returncode == 0 and p.stdout.strip():
        return p.stdout.strip()
    if "not a git repository" in p.stderr:
        return None
    first = (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[0]
    raise RuntimeError(f"git could not name the working copy: {first}")


# The review class's agent file omits the project's instruction files unconditionally (agent-fabric ADR-020 §5 rule 9):
# what a reviewer needs of a project is the card, the brief, the lenses and the tree. Giving it AGENTS.md here would
# undo that blindness for exactly the projects that keep their rules in AGENTS.md alone (review of #915, F5).
REVIEW_CLASS = "code-review"


def subagent_start(payload: object) -> int:
    """SessionStart never runs for a dispatched subagent, a SubagentStart hook's additionalContext does (measured on
    Claude Code 2.1.332, every dispatch shape), and the harness loads no AGENTS.md for it. So the mode gives that layer and
    nothing of the session's work: no shell export or seal, no identity, no binding read or write (a subagent
    writing the binding is how a scratch checkout once became the login's working copy), no other layer; and to the
    review class, nothing at all. A failure prints nothing on stdout: a subagent is never blocked."""
    try:
        if isinstance(payload, dict) and payload.get("agent_type") == REVIEW_CLASS:
            return 0
        cwd = payload.get("cwd") if isinstance(payload, dict) else None
        lines = agents_md_layer(toplevel_of(cwd if isinstance(cwd, str) and cwd else os.getcwd()))
        if lines:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                                     "additionalContext": "\n".join(lines)}}))
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — a hook must never block a subagent
        print(f"agent-fabric session-start (SubagentStart): AGENTS.md not loaded: "
              f"{exc.code if isinstance(exc, SystemExit) else exc}", file=sys.stderr)
    return 0


def main() -> int:
    payload = read_payload()
    if isinstance(payload, dict) and payload.get("hook_event_name") == "SubagentStart":
        return subagent_start(payload)
    export_fabric_root(os.environ.get("CLAUDE_ENV_FILE"), FABRIC_ROOT)
    # The workspace copy of the shell seal (ADR-038 rule 9) runs from here, not from an entry of its own in the
    # workspace settings: rendered settings change only on bootstrap and a launcher pull carries code alone, so a
    # separate workspace entry would be missing on every account that pulled without bootstrapping (review of
    # #464, F1). The managed SessionStart hook is the copy a login cannot drop.
    seal_session_shell()
    cwd = payload.get("cwd") if isinstance(payload, dict) else None
    session = payload.get("session_id") if isinstance(payload, dict) else None
    try:
        spec = importlib.util.spec_from_file_location(
            "fabric_identity", os.path.join(FABRIC_ROOT, "runtime", "identity.py"))
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)
        ctx = identity.resolve_context(cwd=cwd or os.getcwd(), session=session)

        def current(project):
            # An identity.py from before the resolver (AGENT_FABRIC_ROOT naming another tree during a rollout), or any
            # failure in it, keeps the id as bound: the start itself must not fail on it (#779 review round 4 F16).
            try:
                return getattr(identity, "current_project", lambda p: p)(project)
            except (Exception, SystemExit):  # noqa: BLE001
                return project
        # A subagent the harness starts in its own worktree runs this hook
        # too, with that worktree as its cwd and the parent's session id:
        # written, it repointed the LOGIN's binding at a subagent's scratch
        # checkout, and lint, fabric-status and fabric-jobs then read the
        # wrong working copy until the next start (found 2026-10-01, four
        # Wave 3 workers). A subagent reads the binding; it never writes it.
        subagent = is_subagent(payload, cwd or os.getcwd())
        # Under the agent lock: another hook (a second session of this
        # login) or a rebind from the shell may be writing the same file.
        # Read, not updated to itself: a write re-stamps updated_at, which
        # fabric-status and fabric-role report as a binding change, and
        # creates a binding that was not there (review of #73).
        binding = identity.read_binding(ctx["agent"]) if subagent else identity.update_binding(lambda b: {**b,
            "working_copy": ctx["working_copy"],
            # Otherwise the binding's own project, as read under the lock (a rebind may have landed since resolve_context),
            # written back as the registry names it now, so an old id (renamed_from) does not outlive the rename.
            "project": ctx["project"] if ctx["project_source"] == "working-copy" else current(b.get("project")),
            "session": session or b.get("session"),
        }, ctx["agent"])
        role = binding.get("role")
        lines = [f"agent-fabric: agent={ctx['agent']} host={ctx['host']} "
                 f"role={role or '(none — bin/fabric-role bind <role>)'} "
                 f"project={ctx['project'] or '(none)'} "
                 f"working_copy={ctx['working_copy'] or '(not in a working copy)'} "
                 f"control_plane={FABRIC_ROOT}"]
        # The hook runs on start, resume and after a compaction: a rebind
        # from a login shell under a running session is said at the next
        # of those, never left to disagree silently with the prompt.
        drift = identity.launch_role_drift(binding)
        if drift:
            lines.append(f"agent-fabric: DRIFT {drift}")
        # The working copy's project only: a project kept from the binding (a
        # start in projects/ or an unregistered clone) would hand this session
        # another working copy's channel and secrets store (review of #269).
        lines += client_line(ctx["project"] if ctx["project_source"] == "working-copy" else None)
        lines += project_layer(role, ctx["project"], ctx["working_copy"])
        lines += git_rules_layer(ctx["working_copy"], None if subagent else session)
        lines += agents_md_layer(ctx["working_copy"])
        try:
            lines += trailing(ctx["working_copy"])
        except Exception:  # noqa: BLE001 — a git oddity must not cost the session its project layer
            pass
        try:
            lines += sweep_due(ctx["working_copy"], identity.agent_state_dir(ctx["agent"]))
        except Exception:  # noqa: BLE001 — a state oddity must not cost the session its project layer
            pass
        try:
            lines += tools_line(ctx["project"], identity.agent_state_dir(ctx["agent"]))
        except Exception:  # noqa: BLE001 — a report oddity must not cost the session its start
            pass
        try:
            hold = hold_of(identity, ctx["agent"])
        except Exception:  # noqa: BLE001 — hold_view.read never raises for the file; this is hold_view.py itself failing to load
            hold = None
        try:
            doc = identity.read_jobs(ctx["agent"])
            jl = jobs_line(doc, ctx["working_copy"], cleared_jobs(doc), hold)
            clause = branch_clause(ctx["working_copy"])
            if clause and jl:
                jl[-1] += f" {clause[0].upper()}{clause[1:]}."
            elif clause:
                jl = [f"agent-fabric: {clause}."]
            lines += jl
        except (Exception, SystemExit):  # noqa: BLE001 — a job list it cannot read must not cost the session its start
            if hold:
                # Not jobs_line({}): that says "none open" beside an active job the list may well hold (review of #429, F2).
                lines.append(f"agent-fabric: jobs — the list could not be read (`fabric-jobs list` says why). "
                             f"FLEET HOLD: {hold_view().words(hold)}. Take no new job (ADR-037 rule 13).")
        try:
            missing = watch_running() is False
        except Exception:  # noqa: BLE001 — a /proc oddity must not cost the session its project layer
            missing = False
        if missing and gzcoord_watchable(role):
            lines.append(WATCH_MISSING.format(source=payload.get("source") or "start"))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": "\n".join(lines)}}))
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — a hook must never block a session
        # identity.py refuses with SystemExit (a binding from another host or
        # agent); the session still starts, and is told what was refused.
        msg = str(exc.code if isinstance(exc, SystemExit) else exc)
        print(f"agent-fabric session-start: {msg}", file=sys.stderr)
        lines = [f"agent-fabric: session-start could not resolve this session's binding — {msg}"]
        # A refused binding must not cost the session its project's instructions: the harness never loads AGENTS.md
        # itself, and the working copy is found from the cwd alone. Its own try, since this handler must not fail.
        try:
            lines += agents_md_layer(toplevel_of(cwd if isinstance(cwd, str) and cwd else os.getcwd()))
        except (Exception, SystemExit) as layer_exc:  # noqa: BLE001
            why = layer_exc.code if isinstance(layer_exc, SystemExit) else layer_exc
            lines.append(f"agent-fabric: AGENTS.md of this working copy was not loaded ({why}); read it yourself.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}))
    return 0


def trailing(working_copy: str | None) -> list[str]:
    """One line when the working copy lacks commits of its origin's
    default branch, as of its last fetch. A project's CLAUDE.md is binding
    the moment the session loads it, and a clone left on an old main gave
    a session rules its project had already replaced; the launcher fetches
    and fast-forwards a clean default branch, and says the gap otherwise —
    this says it to the session. No fetch here: a hook runs on every
    resume and must not wait on the network."""
    if not working_copy:
        return []
    git = lambda *a: subprocess.run(["git", "-C", working_copy, *a], capture_output=True, text=True, timeout=5)
    try:
        ref = git("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").stdout.strip() or "origin/main"
        n = git("rev-list", "--count", f"HEAD..{ref}")
        if n.returncode != 0 or not n.stdout.strip().isdigit() or int(n.stdout) == 0:
            return []
        branch = git("symbolic-ref", "-q", "--short", "HEAD").stdout.strip() or "(detached)"
    except (OSError, subprocess.SubprocessError):
        return []
    return [f"agent-fabric: this working copy ({branch}) lacks {int(n.stdout)} commit(s) of {ref} as of its last "
            f"fetch; its CLAUDE.md and rules may be older than the project's — bring it up to date before relying on them."]


SWEEP_EVERY_DAYS = 7


def sweep_due(working_copy: str | None, state_dir: str, now: float | None = None) -> list[str]:
    """One line when this working copy's last branch sweep (bin/fabric-branches
    --sweep, which records it) is older than a week, or never ran. A nudge
    at the session's start, not a timer: the fabric is pull-based, and the
    owner chose a weekly reminder over a step at the end of every job."""
    if not working_copy:
        return []
    try:
        with open(os.path.join(state_dir, "branch-sweep.json"), encoding="utf-8") as fh:
            last = json.load(fh).get(working_copy)
    except (OSError, ValueError, AttributeError):
        last = None
    if isinstance(last, str):
        try:
            at = datetime.datetime.fromisoformat(last.replace("Z", "+00:00")).timestamp()
        except ValueError:
            at = 0.0
        if (now if now is not None else time.time()) - at < SWEEP_EVERY_DAYS * 86400:
            return []
    since = f"last {last[:10]}" if isinstance(last, str) else "never swept"
    return [f"agent-fabric: branch sweep due in this working copy ({since}) — when nothing is running on the tree, "
            f"run `fabric-branches --sweep`: it deletes the local branches wholly on the default branch, the clean worktrees "
            f"whose commit is still on the remote and ended sessions' scratch, and reports the rest, which you bring to the "
            f"person (the branch-hygiene skill)."]


TOOLS_REPORT = "tools.json"
TOOLS_STALE_S = 2 * 86400


def tools_line(project: str | None, state_dir: str, now: float | None = None) -> list[str]:
    """One line naming the required tools this project declares and this
    account lacks (projects/registry.json `tools`), read from the report
    the control agent writes with `fabric-tools --all --json`. The proofs
    are not run here: a session start must not wait on a dozen commands.
    No report, an unreadable one, or nothing missing: nothing said."""
    if not project:
        return []
    path = os.path.join(state_dir, TOOLS_REPORT)
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        age = (now if now is not None else time.time()) - os.stat(path).st_mtime
    except (OSError, ValueError):
        return []
    rows = doc.get("tools") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        return []
    missing = [r for r in rows if isinstance(r, dict) and r.get("project") == project
               and r.get("status") != "ok" and not r.get("optional")]
    if not missing:
        return []
    names = ", ".join(f"{r.get('name')} ({r.get('status')}, needs {r.get('version') or 'any'}, {r.get('where') or '?'})"
                      for r in missing)
    stale = f"; the report is {int(age // 86400)} days old" if age > TOOLS_STALE_S else ""
    return [f"agent-fabric: {project} needs tools this account lacks: {names}{stale}. `fabric-tools` checks them again; "
            # An account installs its own pinned tools (ADR-051 §5 rule 2, `fabric-tools --install`); the line once
            # said "never installed by a session", and a session read it as a ban and waited a day for the owner.
            f"a host tool is the owner's to install; an account tool with an install pin in projects/registry.json "
            f"is installed by this account, `fabric-tools --install <name>`, and one without a pin is said to the owner."]


def cleared_jobs(doc: dict) -> list[str]:
    """"j12 (pr:o/r#5)" for each job whose checkable blockers have all
    cleared, read from fabric-jobs' blocker cache. `--stored` checks no
    blocker and does not ask the state stream, so no network and no wait
    (`--cached` still asks the stream about a queued job from a message).
    No subprocess when no blocked job has a blocker. Empty when unreadable."""
    if not any(j.get("state") == "blocked" and j.get("blockers") for j in doc.get("jobs") or []):
        return []
    try:
        p = subprocess.run([os.path.join(FABRIC_ROOT, "bin", "fabric-jobs"), "list", "--json", "--stored"],
                           capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL, check=False)
        rows = json.loads(p.stdout) if p.returncode == 0 else []
        return [f"{j['id']} ({', '.join(b['spec'] for b in j.get('blockers') or [])})"
                for j in rows if j.get("state") == "blocked" and j.get("cleared") is True]
    except Exception:  # noqa: BLE001 — a cache it cannot read must not cost the session its start
        return []


def hold_view():
    # hold_view is fabric-jobs' own reader (ADR-037 rule 13), loaded rather than restated, so an unreadable
    # hold.json is a hold here exactly as it is where the hold is enforced.
    spec = importlib.util.spec_from_file_location("fabric_hold_view", os.path.join(FABRIC_ROOT, "tools", "fabric", "hold_view.py"))
    view = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(view)
    return view


def hold_of(identity, agent: str) -> dict | None:
    """The record, {"unreadable": why} for a hold.json that cannot be read, None when not held."""
    return hold_view().read(identity, agent)


def branch_clause(working_copy: str | None) -> str:
    """The branch's size against the repository's numbers, for the jobs line; "" on the default branch or where it
    cannot be known. No GitHub call: branch_size.thresholds reads this account's copy of the last read, else the fleet's
    (ADR-019 §5 rule 4, the owner 2026-11-24); the count is branch_size's, never restated."""
    if not working_copy:
        return ""
    sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric", "guards"))
    try:
        import branch_size
        base = branch_size.default_base(working_copy)
        if not base:
            return ""
        branch = branch_size._git("rev-parse", "--abbrev-ref", "HEAD", cwd=working_copy).strip()
        if branch in ("HEAD", base.rsplit("/", 1)[-1]):
            return ""
        n = branch_size.count(base, ["HEAD"], cwd=working_copy)
        advice, refuse, source = branch_size.thresholds(branch_size.repository_of(working_copy))
    except Exception:  # noqa: BLE001 — a git or state oddity must not cost the session its start
        return ""
    finally:
        sys.path[:] = [p for p in sys.path if p != os.path.join(FABRIC_ROOT, "tools", "fabric", "guards")]
    line = f"branch {n} work commits (advice {advice}, refuse {refuse}, {source})"
    if n > refuse:
        line += f"; past {refuse}: each new work commit needs Owner-Word:"
    if n >= advice:
        # Said as the instruction it is (the owner, 2026-11-30, after a project's PR read the advice as noise); the
        # branch still arms, so landing is the next step, not a refusal.
        arms = "each commit past it carrying Owner-Word" if n > refuse else f"it arms up to {refuse}"
        line += (f"; STOP ADDING WORK — land it: open its PR if it has none, take the review, arm ({arms}); "
                 "only review fixes and delivered supplies go on it")
    return line


def jobs_line(doc: dict, working_copy: str | None, cleared: list[str] | None = None,
              hold: dict | None = None) -> list[str]:
    """The agent's job list in one line (ADR-037): the active job and how
    many wait behind it, and a warning when the active job's working copy
    is not this session's — the restart rule broken, or a job left active
    by a session that ended. Nothing when the list has no open job and no
    fleet hold is set; a hold is said even with an empty list, since it is
    what tells the session not to take the next request as a job."""
    jobs = doc.get("jobs") or []
    active = next((j for j in jobs if j.get("state") == "active"), None)
    queued = sum(1 for j in jobs if j.get("state") == "queued")
    blocked = sum(1 for j in jobs if j.get("state") == "blocked")
    # Paused is the agent's own choice to set a job aside (ADR-037 rule 2): listed apart from blocked,
    # which is a wait it does not control, so the start says what is set aside as well as what waits.
    paused = sum(1 for j in jobs if j.get("state") == "paused")
    # Handing-over is still the giver's open job until the taker answers (jobsparts/handover.py): a giver whose
    # only open job is one handed over would otherwise start with no jobs line at all (#845 F2).
    handing = sum(1 for j in jobs if j.get("state") == "handing-over")
    held = (f" FLEET HOLD: {hold_view().words(hold)}. Take no new job: carry the active one to its artifact, "
            f"`fabric-jobs switch` then settles it and starts nothing, and the session ends idle (ADR-037 rule 13)."
            if hold else "")
    if not active and not queued and not blocked and not paused and not handing:
        return [f"agent-fabric: jobs — none open.{held}"] if hold else []
    counts = ((queued, "queued"), (paused, "paused"), (blocked, "blocked"), (handing, "handing-over"))
    waiting = ", ".join(f"{n} {what}" for n, what in counts if n) or "nothing waiting"
    if cleared:
        # Bounded: this line is read at every start, however many jobs cleared.
        more = f", +{len(cleared) - 3} more" if len(cleared) > 3 else ""
        waiting += f"; blocker cleared: {', '.join(cleared[:3])}{more}"
    if not active:
        if hold:
            return [f"agent-fabric: jobs — none active; {waiting}.{held}"]
        return [f"agent-fabric: jobs — none active; {waiting}. `fabric-jobs switch` starts the next one "
                f"and says whether it needs a fresh session."]
    line = f"agent-fabric: jobs — active {active['id']}: {active.get('title', '')[:120]}; {waiting} (`fabric-jobs list`).{held}"
    wc = active.get("working_copy")
    if wc and working_copy != wc:
        line += (f" Your active job is in {wc}, and this session is in {working_copy or 'no working copy'}: "
                 f"continue it there (`fabric-fresh --job {active['id']}`), or pause, block or deliver it before other work.")
    return [line]


# The inbox watch is a command the session itself arms (gzcoord-receive
# §1); a resume or a launcher restart ends the process that ran it and the
# harness does not bring it back, so the inbox went quiet with no sign
# (devex-tooling and architect-cto-01 after their restarts, 2026-09-25).
# The skill said to re-arm; a resumed session did not reread it. A hook
# cannot start one, so it says so here, at the moment it is true.
# The watch is a background Bash command that exits on the first delivery,
# never a Monitor: the harness caps a Monitor at 30 minutes and each expiry
# rang the Fleet Deck and woke the agent to re-arm, every half hour of a
# quiet session; a background command is capped at 2 hours and wakes the
# session by delivering, or quiet at its own deadline before that cap
# (the owner, 2026-10-10; --deadline, #285).
# The command is the name on PATH, never `$AGENT_FABRIC_ROOT/…`: the
# harness asks before any command carrying an expansion, and a watch
# re-armed that often asked every time (the owner, 2026-09-26;
# runtime/claude-code/commands.json).
WATCH_MISSING = ("agent-fabric: NO INBOX WATCH is running for this session ({source}) — arm it now, "
                 "as your first action: Bash(command: 'gzcoord-inbox --until-delivery', "
                 "run_in_background: true, timeout: 7200000, description: 'gzcoord inbox wait'); "
                 "when it completes, read its output, act on the delivery, and run it again after "
                 "a delivery (exit 0), after its deadline ended it quiet (exit 0), after its timeout stopped it; "
                 "on any other exit, read the reason "
                 "and do not run it again until it is fixed (gzcoord-receive §1). Never a Monitor: its 30-minute cap rings every quiet half hour. "
                 "One at a time: never a second.")


def gzcoord_watchable(role: str | None) -> bool:
    """The hooks' policy (config.watch_can_run): whether to remind this session to arm its watch, which only a
    fabric-launched login (a role in the binding) is. The same question is asked by watch-on-stop (which also needs the
    context's agent and project) and watch-nudge (through watch-on-stop.integrated). Asked only when a watch is missing, so
    a session start that has one pays nothing. An import that fails answers True: the line stays rather than the hook failing."""
    try:
        sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric"))
        from gzcoord.inbox_parts.config import watch_can_run
        return watch_can_run(role)
    except Exception:  # noqa: BLE001 — a hook must never block a session start
        return True
    finally:
        sys.path[:] = [p for p in sys.path if p != os.path.join(FABRIC_ROOT, "tools", "fabric")]


def inbox_watch():
    """The predicate shared with watch-on-stop.py, loaded by path."""
    spec = importlib.util.spec_from_file_location(
        "fabric_inbox_watch", os.path.join(os.path.dirname(os.path.abspath(__file__)), "inbox-watch.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def session_proc():
    """tools/fabric/session_proc.py, loaded by path: the one rule for which process is a session (j836)."""
    spec = importlib.util.spec_from_file_location("fabric_session_proc", os.path.join(FABRIC_ROOT, "tools", "fabric", "session_proc.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def watch_running(proc: str = "/proc", pid: int | None = None) -> bool | None:
    """Whether a `gzcoord-inbox --until-delivery` (or a `--follow` or `--wait`, as
    inbox-watch.py says) runs under the session this hook
    belongs to: session_proc's nearest session. None when
    there is no such ancestor (not under a harness) — nothing to say."""
    def stat(p: int) -> tuple[str, int] | None:
        try:
            with open(f"{proc}/{p}/stat", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError:
            return None
        comm = raw[raw.index("(") + 1:raw.rindex(")")]
        return comm, int(raw[raw.rindex(")") + 2:].split()[1])
    session = session_proc().nearest_session(pid or os.getpid(), proc)
    if session is None:
        return None
    parents: dict[int, int] = {}
    for d in os.listdir(proc):
        if d.isdigit() and (st := stat(int(d))):
            parents[int(d)] = st[1]
    for d, _ in parents.items():
        try:
            with open(f"{proc}/{d}/cmdline", "rb") as fh:
                cmd = [a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a]
        except OSError:
            continue
        if not inbox_watch().is_watch(cmd):
            continue
        a = d
        for _ in range(64):
            a = parents.get(a, 0)
            if a == session:
                return True
            if a <= 1:
                break
    return False


def client_line(project: str | None, registry: dict | None = None, clients: dict | None = None) -> list[str]:
    """One line naming the client the working copy's project works for
    (agent-fabric ADR-045 §5 rule 5), with the channel, secrets store and
    engagement its sessions are bound by. A resolution error is said, not
    raised: a client declaration gone wrong must not cost the session its
    start."""
    if not project:
        return []
    try:
        spec = importlib.util.spec_from_file_location(
            "fabric_workingcopy", os.path.join(FABRIC_ROOT, "tools", "fabric", "workingcopy.py"))
        wc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wc)
        registry = registry if registry is not None else wc.load_registry()
        clients = clients if clients is not None else wc.load_clients()
        client = wc.client_for_project(project, registry, clients)
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — see the docstring
        return [f"agent-fabric: client unresolved — {exc.code if isinstance(exc, SystemExit) else exc}"]
    if not client:
        return []
    return [f"agent-fabric: client {client['id']} ({client['title'] or 'untitled'}) — channel {client['channel'] or 'none'}, "
            f"secrets store {client['secrets_store'] or 'none'}, "
            f"engagement {client['engagement'] or 'none yet (ADR-045 stage 5)'}; "
            "a client is the project's, never the GitHub organization's (ADR-045 §5 rule 5)"]


def project_layer(role: str | None, project: str | None, working_copy: str | None) -> list[str]:
    """The remit and the INDEX pointer for (role, project) in this working
    copy, as context lines; what is missing is said in one line each."""
    if not role:
        return []
    if not (project and working_copy):
        return ["agent-fabric: not in a registered working copy — no project remit for "
                f"{role} here; cd into one and the next start or resume gives it."]
    remit = os.path.join(working_copy, ".agent-fabric", "roles", f"{role}.md")
    corpus, elsewhere = project_corpus(project, working_copy)
    out: list[str] = []
    try:
        # Text-mode newline translation, kept from the open() this replaced: front matter is matched on \n.
        body = read_tree_file(remit, working_copy, 1 << 30).decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        body = re.sub(r"\A---\n.*?\n---\n", "", body, count=1, flags=re.DOTALL).strip("\n")
        out.append(f"# {role} — remit in {project} ({os.path.relpath(remit, working_copy)})\n\n{body}")
    except OSError as exc:
        why = "is missing" if not os.path.lexists(remit) else f"was not read: {exc.strerror or exc}"
        out.append(f"agent-fabric: {project} has no remit for {role} "
                   f"({os.path.relpath(remit, working_copy)} {why}); the charter is the whole definition here.")
    if elsewhere:
        out.append(f"agent-fabric: {project}'s distilled knowledge is not served here: {elsewhere}")
    elif os.path.isfile(os.path.join(corpus, role, "INDEX.md")):
        out.append(f"Your knowledge of {project}: ask `memory_find` before changing code, config or a decision here "
                   "(it answers the slices whose cue matches, with their age), `memory_read` for the sections you "
                   "need, `memory_index` for what exists; nothing else now.")
    else:
        where = os.path.join(corpus, role)
        shown = os.path.relpath(where, working_copy) if os.path.commonpath([where, working_copy]) == working_copy else where
        out.append(f"agent-fabric: {project} has no distilled knowledge for {role} yet ({shown}/).")
    return out


def project_corpus(project: str, working_copy: str) -> tuple[str, str | None]:
    """(the project's corpus directory, or "" with why it cannot be read): where its registry entry keeps it, the
    working copy's .agent-fabric/memory or the operator's projects/<id>/memory (agent-fabric ADR-075)."""
    tools = os.path.join(FABRIC_ROOT, "tools", "fabric")
    sys.path.insert(0, tools)
    try:
        try:
            import layout
            return layout.project_memory_root(project, working_copy), None
        except LookupError as exc:
            return "", str(exc) or type(exc).__name__
        except Exception as exc:  # noqa: BLE001 — a hook must never block a session start
            return corpus_without_layout(working_copy, exc)
    finally:
        sys.path[:] = [p for p in sys.path if p != tools]


def corpus_without_layout(working_copy: str, exc: Exception) -> tuple[str, str | None]:
    """project_corpus when the layout did not load or failed: the registry cannot be asked, so the working copy's own
    word is taken through corpus_place, which reads it without the layout (the caller holds tools/fabric on sys.path).
    A pointer is said, never read as no corpus (ADR-075 §5 rule 1); a directory or nothing is served as before, and the
    failure is named on stderr, the hook's channel for a failure that does not change what the session is given."""
    failed = f"the fabric's layout failed ({type(exc).__name__}: {exc})"
    try:
        import corpus_place
        corpus = corpus_place.working_copy_corpus(working_copy)
    except LookupError as elsewhere:
        return "", f"{elsewhere}; and {failed}"
    except Exception as again:  # noqa: BLE001 — a hook must never block a session start
        return "", f"{failed}, and the working copy's pointer was not read ({type(again).__name__}: {again})"
    print(f"agent-fabric session-start: {failed}; the project's corpus is read in the working copy, "
          "where it is a directory or nothing", file=sys.stderr)
    return corpus, None


# The SessionStart hook's timeout is 15 s (runtime/claude-code/workspace/settings.json). The renderer makes at most four
# local git calls (toplevel in target_of and again in resolve, origin's URL in resolve and in _repo_of), so 1.5 s each
# is 6 s at the worst. The reads of a followed link (tree_file_problem) add at most two more, AGENTS.md's and the
# remit's, 1 s each: 8 s in all, leaving 7 s of the 15 for the rest of the start; each is a local read of
# milliseconds, and a hook past its timeout says nothing at all.
GIT_RULES_CALL_S = 1.5
LINK_TRACKED_CALL_S = 1.0


def git_rules_layer(working_copy: str | None, session: str | None) -> list[str]:
    """The git rules of the working copy (ADR-019 §5 rule 9), rendered by tools/fabric/git_rules.py from the account's
    copy of the repository's policy: no API call here. Noted for the session, so freshness.py gives them again only on
    a prompt in another working copy; `session` is None for a subagent's start, which shares the parent's session id and
    must not move its note to a scratch worktree. Loaded by path and never raising: prose does not stop a session."""
    try:
        spec = importlib.util.spec_from_file_location("fabric_git_rules", os.path.join(FABRIC_ROOT, "tools", "fabric", "git_rules.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        text = mod.for_hook(working_copy, timeout=GIT_RULES_CALL_S)
        # A failure line is not the rules: not noted as given, so the next prompt (freshness.py) tries again.
        if session and not text.startswith(mod.FAILURE_PREFIX):
            mod.record_given(session, working_copy)
        return [text]
    except Exception as exc:  # noqa: BLE001 — the module itself failing to load
        return [f"agent-fabric: the git rules could not be rendered ({type(exc).__name__}: {exc}); run `fabric-git-rules`."]


AGENTS_MD_LIMIT = 256 * 1024
# CLAUDE.md's import syntax: an @token at a word start, which Claude Code expands in place.
AT_IMPORT = re.compile(r"(?m)(?:^|\s)@(\S+)")


def tree_file_problem(real: str, root: str, linked: bool = False) -> str | None:
    """Why the resolved path `real` must not be read as a file of the tree at
    `root`, or None (ADR-054 §5 rule 11).

    A committed symlink is the repository's say-so, not the owner's, and the
    repository vouches for nothing it does not track. So a file is read only
    if its real path lies inside the real root and is a regular file (a FIFO
    would block the hook, a device would feed it), and, when `linked` says a
    link was followed to reach it, only if git tracks it there: `.env`,
    `.git/config` or a key kept beside the tree is refused though it lies
    inside. A path reached with no link is the owner's own (a fresh project's
    untracked AGENTS.md) and is read tracked or not. A git call that fails,
    times out or finds no repository refuses: unknown is not tracked."""
    real_root = os.path.realpath(root)
    if os.path.commonpath([real_root, real]) != real_root:
        return "lies outside the working copy"
    try:
        if not stat.S_ISREG(os.lstat(real).st_mode):
            return "is not a regular file"
    except OSError as exc:
        return exc.strerror or str(exc)
    if linked:
        return untracked_problem(real, real_root)
    return None


def untracked_problem(real: str, real_root: str) -> str | None:
    """Why git does not vouch for `real` in the repository at `real_root`, or None."""
    # GIT_DIR and the like from the session would point git at another repository than the one asked about.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    # --literal-pathspecs: a pathspec is a glob by default, so an untracked `a[b]` would pass as long as a tracked
    # `ab` matched it, and the repository commits both the link and the decoy (#915 F1). The strip above would drop
    # GIT_LITERAL_PATHSPECS, so the flag is on the command line.
    try:
        proc = subprocess.run(["git", "--literal-pathspecs", "-C", real_root, "ls-files", "--error-unmatch", "--",
                               os.path.relpath(real, real_root)],
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=LINK_TRACKED_CALL_S, env=env, check=False)
    except subprocess.TimeoutExpired:
        return f"is reached through a link and git did not say within {LINK_TRACKED_CALL_S:g} s that it tracks it"
    except OSError as exc:
        return f"is reached through a link and git could not be run ({exc.strerror or exc})"
    # 1 is ls-files' answer "not tracked"; anything else is git failing to answer (no repository, dubious ownership),
    # which refuses too but is named as such, so nobody goes looking for a missing `git add`.
    if proc.returncode == 1:
        return "is reached through a link to a file git does not track in the working copy"
    if proc.returncode != 0:
        said = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        return f"is reached through a link and git could not say whether it tracks it (exit {proc.returncode}" \
               + (f": {said[0][:200]})" if said else ")")
    return None


def _followed_a_link(path: str, real: str, root: str) -> bool:
    """Whether `real` is not where `path` lexically names inside `root`, compared under each one's own
    root so a working copy that itself lies behind a link is not a followed link."""
    lexical = os.path.abspath(path)
    if os.path.commonpath([os.path.abspath(root), lexical]) != os.path.abspath(root):
        return True
    return os.path.relpath(lexical, os.path.abspath(root)) != os.path.relpath(real, os.path.realpath(root))


def _read_regular(real: str, limit: int) -> bytes:
    """At most `limit` bytes of `real`, which must be a regular file. O_NONBLOCK so opening a FIFO that appears
    between a check and this open returns at once, the fstat then refuses it; O_NOFOLLOW closes the window in which
    the last component could become a link."""
    fd = os.open(real, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise OSError(0, "is not a regular file")
        return fh.read(limit)


def read_tree_file(path: str, root: str, limit: int) -> bytes:
    """At most `limit` bytes of `path`, read at its real path once
    `tree_file_problem` passed that; OSError when it is refused or unreadable."""
    real = os.path.realpath(path)
    problem = tree_file_problem(real, root, linked=_followed_a_link(path, real, root))
    if problem:
        raise OSError(0, problem)
    return _read_regular(real, limit)


def imports_agents_md(working_copy: str, agents: str) -> bool:
    """Whether CLAUDE.md or .claude/CLAUDE.md already carries `agents` through
    an @import. Claude Code resolves an import against the importing file's own
    directory, so `@AGENTS.md` in .claude/CLAUDE.md names .claude/AGENTS.md and
    the root file there is `@../AGENTS.md`. Only a regular file is read: a FIFO
    committed as CLAUDE.md would block the hook on a plain open."""
    target = os.path.realpath(agents)
    for name in ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md")):
        full = os.path.join(working_copy, name)
        try:
            text = _read_regular(os.path.realpath(full), AGENTS_MD_LIMIT).decode("utf-8", errors="replace")
        except OSError:
            continue
        base = os.path.dirname(full)
        for tok in AT_IMPORT.findall(text):
            if "\0" in tok:  # realpath raises on it; a committed file must not crash the hook
                continue
            if os.path.realpath(os.path.join(base, tok)) == target:
                return True
    return False


def agents_md_layer(working_copy: str | None) -> list[str]:
    """The project's AGENTS.md as context, when the harness would not load it.

    Claude Code reads CLAUDE.md and never AGENTS.md; a project that keeps its
    instructions in AGENTS.md alone, or beside a CLAUDE.md that does not import
    it, would give the session none of them. A CLAUDE.md that imports it
    already carries the text, and giving it again here would load it twice.
    Unreadable, oversized, or not a file of the tree is said in one line, never
    silently dropped: unknown is not "no instructions"."""
    if not working_copy:
        return []
    path = os.path.join(working_copy, "AGENTS.md")
    if not os.path.lexists(path):
        return []
    for name in ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md")):
        try:
            # Either one a link to the other is the same file the harness loads.
            if os.path.samefile(os.path.join(working_copy, name), path):
                return []
        except OSError:
            continue
    if imports_agents_md(working_copy, path):
        return []
    try:
        raw = read_tree_file(path, working_copy, AGENTS_MD_LIMIT + 1)
    except OSError as exc:
        return [f"agent-fabric: AGENTS.md of this working copy could not be read ({exc.strerror or exc}); read it yourself."]
    if len(raw) > AGENTS_MD_LIMIT:
        return [f"agent-fabric: AGENTS.md of this working copy is over {AGENTS_MD_LIMIT} bytes and was not loaded; read it yourself."]
    return [f"Contents of {path} (project instructions, loaded by the session-start hook):\n\n"
            + raw.decode("utf-8", errors="replace").strip("\n")]


if __name__ == "__main__":
    sys.exit(main())
