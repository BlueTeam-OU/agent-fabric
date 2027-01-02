#!/usr/bin/env python3
"""tools/fabric/launch.py — launch this agent's Claude Code session through
OpenRouter (or plain claude), with the capability classes resolved from
agent-fabric's routing files (ADR-040 Wave 4; runtime/openrouter/launch is
its shim, and every caller — the README, moveto, fabric-fresh, the restart
below — keeps that path).

    runtime/openrouter/launch [claude args...]     # resolve, export, exec (broker)
    runtime/openrouter/launch --provider anthropic # the same, on plain claude
    runtime/openrouter/launch --provider gateway   # plain claude's routing, through the gateway
    runtime/openrouter/launch --print              # resolve and print; no exec

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      --print, anywhere: resolve and print, never start a session.
            --provider <p> | --provider=<p>, anywhere, p in openrouter
            (the default) | anthropic | gateway; any other value: exit 1.
            gateway routes as anthropic does (the same pins and agent
            files) and reaches the models through the gateway: see
            launcher/gateway.py, which starts it, hands the harness its
            loopback URL and a local key and no upstream credential, and
            stops it when the session ends. Both are
            the launcher's and are removed; every other argument passes
            through to claude in order, after the refusals below.
            --fresh, anywhere, is the launcher's too and removed: a plain
            launch (no resume flag, no prompt of its own, no -p or --help)
            resumes the account's last session in its own folder when that
            ended without a clean exit, a reboot, a kill or a crash; --fresh
            starts a new one instead, as a clean /exit and a marker of
            fabric-fresh's already do, and a restart's relaunch decides for
            itself (tools/fabric/last_session.py, the reading fabric-resume
            shares; ADR-009 §5 rule 4, A 2026-12-27). There is
            no help text: --help and --version pass through to claude. A
            --help (or -h) before any `--` installs no agent files: a help
            read rewrote the account's for the launcher's default provider
            and the dispatch guard then refused reviews (2026-10-02).
            A relaunch after a restart (below) re-executes the shim with
            the original arguments, its resume flags replaced, and with the
            agent layer's declared launch_provider (routing/profiles.json
            agents.<login>, read by resume.py; anthropic over a gateway
            record in launch-provider.json is gateway) in place of their
            --provider. When that moves the session to another routing
            column (gateway and anthropic are one), the original's
            --model, --fallback-model and --effort go too, said in one
            line, and the new provider's routing decides them. In the
            same column a --model or --fallback-model the provider would
            refuse is dropped too, said in one line; a valid one stays.
  stdin     never read; the session inherits it.
  env       AGENT_FABRIC_STATE_DIR (identity.py), AGENT_FABRIC_ALLOW_STALE,
            AGENT_FABRIC_PULLED, AGENT_FABRIC_RESTART_WAIT_S,
            AGENT_FABRIC_LAUNCH_TMPDIR (the TMPDIR the launcher itself assigned, which
            a restart inherits and still prunes; any other value is the account's own),
            AGENT_FABRIC_RESTARTING (set by a restart for its relaunch, 1 or
            fresh:<job>, dropped before that session starts: a refusal while
            it is set is followed by a `launch: RESTART NOT COMPLETED: …` line),
            AGENT_FABRIC_FRESH_NOTE, AGENT_FABRIC_FRESH_JOB,
            AGENT_FABRIC_GW_BIN (the gateway executable, else the pin's in
            ~/.local/bin or on PATH), AGENT_FABRIC_GW_READY_TIMEOUT_S (its
            READY wait, 30 s),
            AGENT_FABRIC_NO_OPENING, CLAUDE_CONFIG_DIR,
            CLAUDE_CODE_SUBAGENT_MODEL, CLAUDE_CODE_SUBAGENT_MODEL_FORCE,
            CLAUDE_CODE_EFFORT_LEVEL and CLAUDE_CODE_SUBAGENT_EFFORT (refused when
            set), ANTHROPIC_* and the
            broker's tuning variables (cleared on the plain-claude path, see
            BROKER_ENV), every synced secret but the harness's own
            (dropped, settle_secrets), TMPDIR,
            HOME, PATH, PWD (the launch directory, as the shell names it; the folder a
            resume or a start in $HOME was moved to, when it was).
            Written into the session's environment: the alias pins, every
            AGENT_FABRIC_LAUNCH_* stamp, AGENT_FABRIC_ROOT (the fabric
            root verified above, so a session started in another
            agent-fabric checkout does not run that checkout's code),
            CLAUDE_CODE_DISABLE_TERMINAL_TITLE, TMPDIR.
  files     reads the settings scopes, ~/.config/agent-fabric/secrets.env,
            ${CLAUDE_CONFIG_DIR:-~/.claude}/projects/*/<session>.jsonl (the
            folder a resumed session ran in), the agent's state directory (binding.json,
            model-profile.local.json, restart.json, and on a relaunch
            launch-provider.json), on a relaunch routing/profiles.json's
            agent layer (resume.py, or AGENT_FABRIC_RESUME_PROFILES); writes
            $STATE_DIR/launch-prompt.md (launch_prompt.py),
            $STATE_DIR/restart.json (back, for a fresh relaunch a refusal stopped: fresh, job, note, session; consumed by the next plain
            start, here or in fabric-resume), $STATE_DIR/launch-locale.json (launch_locale.py; for --print and
            --help too),
            ${CLAUDE_CONFIG_DIR:-$HOME}/.claude.json (onboarding, plain
            claude and the gateway path, which also approves the local key
            there; none for --help), `projects.<dir>` trust there (the three keys
            of workspace_trust) when the start folder's git top is a drain copy
            (workspace_trust.drain_copies), or its origin remote is one the
            project workingcopy.resolve names lists itself: then for that top and, for a linked worktree,
            its main checkout, only when a key changes (ADR-009 A 2026-12-19);
            on every provider, never on a help or version read, the agent files (install-agent-files.sh; none
            for --help), $STATE_DIR/launch-provider.json after they are
            installed (the provider, for a later install with none, and the
            `transport` when it is the gateway), on the gateway path
            $STATE_DIR/gateway-plan.json, gateway.json (pid, version,
            listener, plan digest; removed at the end) and gateway.log, and
            creates ~/projects, when it is absent, only when the launch is moved there (a start in $HOME,
            or a resume with no folder left to go to); a ~/projects that exists and is not this
            account's is refused, never entered, and fabric-resume never creates it,
            creates ~/agent-fabric-tmp (TMPDIR) and prunes what in it
            is older than a week. Fast-forwards the fabric
            checkout, the operator checkout and the launch working copy when
            they are behind; --print moves none of them (ADR-017 §5 rule 8): it
            still fetches all three (the operator's into its pin ref), says on
            stderr what a launch would fast-forward, keeps every refusal, skips
            the pull and its re-exec, and renders the prompt into a temporary
            directory it removes, so $STATE_DIR/launch-prompt.md and its digest
            stay as they were. --print still writes launch-locale.json and
            makes ~/agent-fabric-tmp and prunes it.
  stdout    --print's report, byte for byte the bash's (compared for every
            role and both providers on the Wave 4 branch); otherwise
            nothing of the launcher's own.
  stderr    one `launch: …` line (or a few indented ones) per refusal,
            warning or notice; a module this file loads that crashes adds
            its traceback, as the bash's heredocs did.
  exit      0 after --print; 1 for every refusal; otherwise the session's
            own status, 128+n when a signal ended it; 127 when the shim
            finds no pinned interpreter. A relaunch (after a pull, an
            upgrade, a fresh job) re-executes the shim and its status is
            that run's.

Deliberate differences from the bash, each where it could only print a
traceback or hang: a settings file that is JSON but not an object is
skipped with one line instead of a traceback (it was never refused); an
unreadable ~/.claude.json is one line before the refusal; every subprocess
is bounded (ori auth 60 s, the harness's --version 30 s, the agent-file
install 300 s; a fetch was already 20 s), and a bound that is hit reads as
that call's failure, ori's as exit 124; every git call is bounded too, at
git.py's 120 s, the fabric's `merge --ff-only` included (a fast-forward the bound
ends is said as a timeout, never as "cannot fast-forward"), and so are
the helpers (identity, routing, launch_prompt, jobs) at HELPER_TIMEOUT_S; a
closed stdout (`--print | head`) ends quietly with 141, as bash's SIGPIPE
did. The helper processes run on this interpreter (the fleet's pin),
where the bash ran whichever python3 PATH named. The session inherits
descriptors 0-2 only (close_fds): the bash passed it every descriptor
its caller left open, while a leaked pipe end would hold the caller's
pipeline open for the session's life. One caller hands one on, to this
process and never further: bin/fabric-resume's flock on
<state>/resume.lock, inherited through its exec, which this launcher
holds for its own life — its restart wait and the sessions it relaunches
through the shim keep the same descriptor — so that no second activation
starts while it runs (tools/fabric/resume.py). The harness never gets
it, so a background child of a session cannot keep it past the launcher.
Every other caller holds none (fabric-lease closes its lock's before the
command; moveto's shell, the control agent and fabric-fresh hold none). AGENT_FABRIC_RESTART_WAIT_S that
is not a number is said in one line before the resume is given up, where
the bash printed a traceback.

WHY THIS EXISTS. Launching is a decision no session can make for itself:
one launch decides the provider for EVERYTHING under it, subagents
included. Neither modelOverrides nor repo settings can do this:
modelOverrides is taken as the WHOLE MAP from the highest precedence
scope that sets it (so any scope both paths share binds both paths),
while ANTHROPIC_DEFAULT_*_MODEL are OVERRIDABLE process env — the
launcher exports them, `ori claude` carries them to every agent.

WHAT IT RESOLVES (tools/fabric/routing.py is the one implementation):
  capability class -> model     routing/capabilities.json (the provider's column)
                                <- routing/profiles.json defaults
                                <- roles.<role>        (the agent's binding)
                                <- agents.<login>      (the agent itself)
                                <- $STATE_DIR/model-profile.local.json (gitignored;
                                   bin/fabric-model writes it)
  model -> family shim          routing/shims.json
  class -> harness alias        runtime/claude-code/aliases.json
Every layer is per provider (providers.openrouter / providers.anthropic)
and speaks the CLASS — code-low, code-medium, code-high, code-plan,
code-review — and the provider's model id; the tier alias a class
rides is the adapter's (aliases.json), never a user's word. Each coding
class is exported as ANTHROPIC_DEFAULT_<ALIAS>_MODEL for the tier it
rides: on the broker <model@shim>, on plain claude the native pin (the
column's top-of-tier, or a layer's). The composite string exists only
here, in the child's environment.
Every class rides an alias: the Agent tool's `model` field accepts
only the tier aliases, so a "declared full id" in an agent file can
never be named by a dispatch (verified live 2026-09-13 — the reviewer
fell through to the opus alias and ran on GLM). The review class
rides `fable` with code-plan, and one alias carries one export, so it
is never exported: its model is written into the reviewer's agent file
for this launch's provider (install-agent-files.sh, below) and the
dispatch guard drops the dispatch's alias so the file decides. The
review gate guards that model.

WHO IS LAUNCHING. The agent is the Linux login (runtime/identity.py);
the role comes from that agent's runtime binding, written from a login
shell by bin/fabric-role (tools/fabric/role.py) — never from inside a
session. The launch DIRECTORY decides which settings scopes are fenced
and which working copy the child starts in; it never decides who the
agent is. A launch that resumes starts in the newest folder its transcript
names that is under ~/projects or in a git working copy, under no scratch
root (TMPDIR, ~/agent-fabric-tmp, the claude-<uid> caches), and this
account's; when none is left, or there is none and the launcher stands in
$HOME, in the binding's working copy, else ~/projects, the line naming a
scratch folder it skipped; with no transcript from elsewhere it stays put.
One that would start in $HOME starts in ~/projects: a folder Claude Code
has not met stops at its trust prompt (j173, ADR-009 rule 4, A 2026-12-15).

THE ROLE RIDES IN THE SYSTEM PROMPT. tools/fabric/launch_prompt.py
renders, for the bound role, the identity header, the charter, the
brief and the shared team/memory sections into $STATE_DIR/launch-
prompt.md, and every exec below passes it as --append-system-prompt-file
(read back live on both paths, print and interactive:
docs/live-checks/2026-09-15-append-system-prompt.md). The session holds
its role from its first request, through every compaction, and cannot
edit it; the old /role command asked the model to Read a charter after
the fact. The project layer (the remit, the INDEX) is NOT in that file —
it follows the cwd and reaches the session from the SessionStart hook.
The role, and the prompt's sha256, are stamped into the child's
environment (AGENT_FABRIC_LAUNCH_ROLE, _PROMPT_DIGEST) so fabric-status
can say what this session was launched as and see a rebind under it.
THE HOLDER'S ADDENDA (ADR-060). Before the render the launcher runs
addenda.py for the bound role: it reads settings/roles/<role>/ from the
account's store at its committed HEAD, verifies that the parent signed the
last commit on it, and writes launch-holder.json beside the prompt, which
launch_prompt.py takes as --holder-file. No such directory is today's
prompt, byte for byte, unless the catalogue marks the role
holders_specialize: required; anything unverifiable or invalid stops the
launch with one line naming the path and the commit. What it read is
stamped as AGENT_FABRIC_LAUNCH_STORE_SHA and _ADDENDA_COMMIT, and only then.
THE HOLDER'S LOCALE (ADR-060 rule 8). The locale the session renders and
searches in is holder.json's `locale`, "en" while the holder has no
holder.json, whatever the login is called (a suffix is no locale). It is
left in the state directory as launch-locale.json (launch_locale.py) for
the readers that never open the store (gzcoord's i18n, the activity op), and
exported with the deployment facts as
TZ and AGENT_FABRIC_SEARCH_COUNTRY: the timezone and country from
holder.json, else from the locale.json of that locale (timezone, serpapi.gl);
a login with no holder.json has neither. A country not known is dropped from the environment; a timezone not known
leaves TZ as the operator's own environment has it, since TZ is not ours to
unset; across a restart, which re-executes with the environment the first
launch left, TZ goes back to the operator's own value (stamped in
AGENT_FABRIC_OPERATOR_TZ) when the stamp in AGENT_FABRIC_LAUNCH_TZ is still
what TZ holds (holder.settle_tz). The locale's harness text, agent files and search tools are chosen
from the locale, not from the login's name; the readers of the exports never
open the store.
The launcher announces nothing: whether a session is running is the
control plane's to answer, from the process table (runtime/control/
presence.mjs, docs/adr/ADR-030-presence-replaces-hello-and-goodbye.md) — HELLO/GOODBYE are retired.

The merged REVIEW model MUST be in routing/policies/review-grade.json:
a review's failure mode is a green PR that merges, so the reviewer's
model is never a cost cut. Lint enforces this on the committed files;
the launcher enforces it again on the MERGED result, because the local
override layer is where a cheap-reviewer experiment would sneak in.
The coding classes are not gated.

REFUSES, fail-closed, before spawning anything:
  - no runtime binding for this agent      -> "fabric-role bind first"
  - pass-through args carrying --system-prompt, --system-prompt-file,
    --append-system-prompt or --append-system-prompt-file: the role's
    prompt is the launcher's, and claude refuses two of them anyway
  - routing/capabilities.json missing
  - merged review model not review-grade
  - pass-through args carrying --settings or --setting-sources
    (ori's own provider fence uses --settings; a caller's one would
    override it and the session could silently leave OpenRouter). On anthropic
    and gateway --settings is allowed, and refused when it carries a model pin
    (the same test as every settings scope)
  - any settings scope (the managed-policy file, ~/.claude/settings.json,
    ~/.claude/settings.local.json, $CLAUDE_CONFIG_DIR/settings.json, the
    launch working copy's and $PWD's .claude/settings{,.local}.json)
    carrying a model pin — env.ANTHROPIC_*, env.CLAUDE_CODE_SUBAGENT_MODEL,
    modelOverrides — or an EFFORT pin: effortLevel, maxEffortLevel,
    modelSettings, env.CLAUDE_CODE_EFFORT_LEVEL, env.CLAUDE_CODE_SUBAGENT_EFFORT; or
    CLAUDE_CODE_SUBAGENT_MODEL, CLAUDE_CODE_EFFORT_LEVEL or CLAUDE_CODE_SUBAGENT_EFFORT (set to
    anything, the empty string included) in the caller's environment
    (a settings-scope pin outranks the profile's exports; the subagent
    variable overrides every dispatch's model, and the effort variable
    outranks every agent file's effort: in every subagent at once, the subagent
    effort variable moves every subagent whose definition names none)
  - a merged model that is not a model id (a local override of null, a
    number, "" or prose)
  - a session model, the caller's --model or the resolved one, that the
    provider cannot serve: on anthropic and gateway anything but a native
    Claude id or one of claude's aliases, on openrouter a native Claude id
    (the broker spells it anthropic/claude-…); one line naming the model
    and where it came from (2026-10-26, j417)
  - ori not authenticated, or authenticated from anything but the
    environment (`ori auth --json`: authenticated AND source.kind ==
    environment, exit 0)

NEVER: CLAUDE_CODE_SUBAGENT_MODEL_FORCE. It discards every dispatch's
own model and forces the parent's; capability classes would stop
meaning anything.

CREDENTIAL: an OpenRouter API key per agent account, as
OPENROUTER_API_KEY in ~/.config/agent-fabric/secrets.env, which
`fabric-secrets sync` writes from the account's own store
(runtime/provisioning/README.md, "Secrets"; ADR-038) and no shell
sources: the launcher reads it and hands it to ori alone, and drops every
other synced secret from the session (settle_secrets) — never in the repo.

The environment is handled as the bash's shell environment was: this
process's os.environ IS what the session and every helper inherit, set and
cleared in the bash's order, so a helper sees exactly what it saw there.
"""
from __future__ import annotations

import atexit
import datetime
import importlib.util
import json
import os
import pwd
import re
import shutil
import signal
import sys
import tempfile
import time
import traceback

# The parts, a package loaded BY PATH as fabric_launcher: the launcher
# loads its siblings by path on purpose (git.py, in launcher/base.py), so a
# fixture fabric on sys.path cannot answer for its imports; and the shim
# runs it under -I, which puts no directory of its own on sys.path.
# A second launch.py in one process — a fixture's copy beside the real one —
# loads its own parts, never the first one's from sys.modules (#102's
# review): the cached package is dropped first. A launcher loaded before
# keeps the parts it already bound.
for _name in [n for n in sys.modules if n == "fabric_launcher" or n.startswith("fabric_launcher.")]:
    del sys.modules[_name]
_spec = importlib.util.spec_from_file_location(
    "fabric_launcher", os.path.join(os.path.dirname(os.path.realpath(__file__)), "launcher", "__init__.py"),
    submodule_search_locations=[os.path.join(os.path.dirname(os.path.realpath(__file__)), "launcher")])
sys.modules["fabric_launcher"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["fabric_launcher"])
# Every name the parts define, from here as before: the tests reach them as
# launch.<name>, and patch launch.reexec and launch.launch, which stay here
# with the functions that call them (restart, keep_fabric_current, main).
from fabric_launcher.base import HERE, CODE_ROOT, _load, git, roots, SELF, FETCH_TIMEOUT_S  # noqa: E402, F401
from fabric_launcher.base import ORI_AUTH_TIMEOUT_S, CLAUDE_VERSION_TIMEOUT_S  # noqa: E402, F401
from fabric_launcher.base import INSTALL_TIMEOUT_S, HELPER_TIMEOUT_S, RESTART_WAIT_S  # noqa: E402, F401
from fabric_launcher.base import OPENING, WAIT_TAIL, BROKER_ENV, SETUP_TOKEN, PROMPT_FLAGS  # noqa: E402, F401
from fabric_launcher.base import VALUE_OPTIONS, PATH_OPTIONS, Refused, die, say  # noqa: E402, F401
from fabric_launcher.base import logical_cwd, helper, stripped, env_with  # noqa: E402, F401
from fabric_launcher.argv import parse_argv, refuse_passthrough, asks_help, no_session_follows, wants_opening  # noqa: E402, F401
from fabric_launcher.argv import without_resume, resumes, absolute_path_options  # noqa: E402, F401
from fabric_launcher.argv import without_options, PROVIDER_BOUND, take_fresh  # noqa: E402, F401
from fabric_launcher.currency import git_status_ok, git_text, behind_count, pull_ff, fabric_verdict, ff_dry_run_ok  # noqa: E402, F401
from fabric_launcher.currency import keep_working_copy_current, toplevel  # noqa: E402, F401
from fabric_launcher.settings import settings_scopes, settings_pins, refuse_pins, refuse_cli_settings  # noqa: E402, F401
from fabric_launcher.routing import ResolveError, load_routing, resolve, resolve_or_die  # noqa: E402, F401
from fabric_launcher.routing import is_broker_url, drop_broker_env, set_pins, ori_auth_ok  # noqa: E402, F401
from fabric_launcher.routing import check_ori_auth, caller_value, effort_for  # noqa: E402, F401
from fabric_launcher.routing import session_effort as routed_session_effort  # noqa: E402, F401
from fabric_launcher.routing import foreign_session_model, session_source  # noqa: E402, F401
from fabric_launcher.secrets import synced_values, synced_oauth_token, settle_oauth_token  # noqa: E402, F401
from fabric_launcher.secrets import SYNCED_SECRETS, HARNESS_CREDENTIAL, HARNESS_EXPANDS  # noqa: E402, F401
from fabric_launcher.secrets import settle_secrets  # noqa: E402, F401
from fabric_launcher.session import require_files, make_tmpdir, settle_tmpdir, print_report  # noqa: E402, F401
from fabric_launcher.session import record_launch_provider, install_agent_files  # noqa: E402, F401
from fabric_launcher.session import (mark_onboarding_done, session_command, opening_prompt,  # noqa: E402, F401
                                     channel_installed, channel_source, channel_requested, CHANNEL, CHANNEL_PLUGIN, CARRIER_LABEL)
from fabric_launcher.session import trust_drain_copy, trust_project_copy  # noqa: E402, F401
from fabric_launcher.session import ignore_quit, run_session, read_restart  # noqa: E402, F401
from fabric_launcher.session import launch_folder, resume_session_id, transcript_cwd, own_dir  # noqa: E402, F401
from fabric_launcher.session import transcript_cwds, interrupted_resume  # noqa: E402, F401
from fabric_launcher.base import identity as identity_module  # noqa: E402, F401
from fabric_launcher import gateway, holder  # noqa: E402, F401


# ── the fabric itself must be current ───────────────────────────────
# A session is fixed at exec: it runs on the launcher, hooks, prompt
# sections and routing of the checkout it was launched from. "Pull, then
# relaunch" was the rule, and moveto pulls on entry — but an account
# that keeps its moveto shell open for a day relaunches from it without
# a pull, and on 2026-09-16 two accounts came back on the previous
# launcher (no GOODBYE, two HELLOs) after a DECISION told everyone to
# pull. So the launcher checks: a fetch, and a checkout behind
# origin/main is PULLED — fast-forward only; every role but the
# coordinator is read-only here, so there is nothing local to lose, and
# --ff-only refuses on its own if the checkout ever diverged — and the
# launcher re-executes itself so the session runs on what was pulled
# (the code under a running launcher must not change).
# It was a refusal naming the pull command until the CEO asked, the same
# day, why the person had to type what the launcher already knew. A fabric
# that cannot fast-forward is refused with the reason; offline (the fetch
# fails) it launches on what is checked out and says so.
# AGENT_FABRIC_ALLOW_STALE=1 overrides, loudly, for the case where the
# push itself is what a session is about to do.
# The relaunch after a pull runs the NEW code, which fetches again and re-reads the operator's pin, so its
# target can be past the one the first pass judged: on 2026-12-09 a relaunch pulled to 900903b54, then found
# itself 5 behind a7c241b83 (the pin the drain had written at 14:32), was refused "still behind after a pull"
# and left the agent with no session. A moved target is another pull; what stays refused is a pull that moved
# nothing, and a chain longer than this (a target that never settles must not loop the exec).
MAX_PULL_PASSES = 3


def pulled_passes() -> tuple[int, str]:
    """(pulls already made, the commit the last reached) from AGENT_FABRIC_PULLED, "<n>:<full sha>". A bare "1" is
    the launcher that pulled before this one existed: one pull, commit unrecorded. Anything unreadable counts
    as the bound spent, so a mangled value never grants more pulls."""
    raw = os.environ.get("AGENT_FABRIC_PULLED", "")
    if not raw:
        return 0, ""
    # fullmatch on ASCII classes, not str.isdigit(): "²" is a digit to isdigit() and a ValueError to int(), and an
    # environment variable is read here before anything can refuse it in words.
    m = re.fullmatch(r"([1-9][0-9]{0,2})(?::([0-9a-f]{40}))?", raw)
    return (int(m.group(1)), m.group(2) or "") if m else (MAX_PULL_PASSES, "")


def keep_fabric_current(fabric_root: str, orig_args: list[str], print_only: bool = False) -> None:
    """print_only (`--print`, ADR-017 §5 rule 8) judges as a launch does, refusals included, and moves nothing:
    no merge, no re-exec; what a launch would have moved is said."""
    verdict = fabric_verdict(fabric_root, merge=not print_only)
    if verdict.kind == "skip":
        return
    if verdict.kind == "offline":
        say(f"launch: could not fetch origin/main for {fabric_root} (offline?); launching on what is checked out.")
        return
    for note in verdict.notes:
        say(f"launch: {note}.")
    if verdict.kind == "pin-refused":
        # A pin somebody wrote and nobody can read is not an absent one (ADR-045 §6): the engine does not move
        # and the launch does not go on as if it knew the operator's mind.
        # A missing origin/main is a checkout to fetch, not a file to fix: the format hint would point away from it.
        hint = ("  The operator checkout has no origin/main to read the pin from: fetch it there (git fetch origin main)."
                if "origin/main is missing" in verdict.reason else
                "  The operator's engine-ref (at the repository root of its origin/main) is one line, the full 40-hex engine commit.")
        die(f"{verdict.reason}; the engine at {fabric_root} was not moved and nothing was launched.\n{hint}")
    behind = verdict.behind
    if behind <= 0:
        return
    before = git_text(fabric_root, "rev-parse", "HEAD") or ""
    goal = "origin/main" if verdict.target == "origin/main" else f"the operator's pin {verdict.target[:12]}"
    if os.environ.get("AGENT_FABRIC_ALLOW_STALE") == "1":
        say(f"launch: WARNING — agent-fabric is {behind} commit(s) behind {goal}; launching anyway (AGENT_FABRIC_ALLOW_STALE=1).")
    elif (passes := pulled_passes())[0] >= MAX_PULL_PASSES and os.environ.get("AGENT_FABRIC_PULLED") \
            and not re.fullmatch(r"[1-9][0-9]{0,2}(:[0-9a-f]{40})?", os.environ["AGENT_FABRIC_PULLED"]):
        die(f"agent-fabric at {fabric_root} is {behind} commit(s) behind {goal}, and AGENT_FABRIC_PULLED="
            f"{os.environ['AGENT_FABRIC_PULLED'][:60]!r} cannot be read as <pulls>:<commit>; not pulling.\n"
            "  Unset it (a session started by an older launcher left it) and relaunch.")
    elif passes[0] >= MAX_PULL_PASSES:
        die(f"agent-fabric at {fabric_root} is still {behind} commit(s) behind {goal} after {passes[0]} pull(s) "
            f"(the last reached {passes[1][:12] or 'an unrecorded commit'}); not relaunching again.\n"
            f"  Look at the checkout: git -C \"{fabric_root}\" status")
    elif print_only:
        # No pull is made, so git cannot decide the merge; its dry-run of the same two-tree update can. pull_blocker's
        # status-based prediction alone is wrong both ways (a file staged with exactly the incoming content is
        # "blocked" and pulls fine), so a blocked verdict refuses only when the ancestry check or git's dry run does.
        if verdict.kind == "blocked" and not (
                git_status_ok(fabric_root, "merge-base", "--is-ancestor", "HEAD", verdict.target)
                and ff_dry_run_ok(fabric_root, verdict.target)):
            die(cannot_fast_forward(fabric_root, behind, goal, verdict.reason))
        say(f"launch: agent-fabric is {behind} commit(s) behind {goal}; a launch would fast-forward it (--print moved nothing).")
    elif (pulled := (pull := pull_ff(fabric_root, verdict.target))[0]) == "timeout":
        die(f"agent-fabric at {fabric_root}: the fast-forward did not answer within {git.TIMEOUT_S:g} s; nothing was "
            "relaunched.\n"
            "  A fast-forward ended by the bound may leave .git/index.lock behind. Look:\n"
            f"    git -C \"{fabric_root}\" status\n"
            "  and relaunch once the lock is gone and the checkout answers.")
    elif pulled == "ok":
        full = git_text(fabric_root, "rev-parse", "HEAD") or ""
        if before and full == before:
            # Only a pull that moved nothing is a loop; one that moved HEAD and left a new target ahead is not.
            die(f"agent-fabric at {fabric_root} is {behind} commit(s) behind {goal}; the fast-forward left HEAD at "
                f"{full[:12]}; not relaunching.\n  Look at the checkout: git -C \"{fabric_root}\" status")
        say(f"launch: agent-fabric was {behind} commit(s) behind {goal}; pulled to {full[:12]} and relaunching on it"
            + (f" (pull {passes[0] + 1} of at most {MAX_PULL_PASSES})." if passes[0] else "."))
        reexec(env_with(AGENT_FABRIC_PULLED=f"{passes[0] + 1}:{full}"), orig_args)
    else:
        die(cannot_fast_forward(fabric_root, behind, goal, verdict.reason or pull[1]))


def cannot_fast_forward(fabric_root: str, behind: int, goal: str, reason: str) -> str:
    return (f"agent-fabric at {fabric_root} is {behind} commit(s) behind {goal} and cannot fast-forward\n"
            f"  ({reason or 'local commits or changes on this checkout'}). A session runs on the launcher,\n"
            "  hooks, prompt and routing of this checkout, so it must be current. Look:\n"
            f"    git -C \"{fabric_root}\" status\n"
            f"  and bring it to {goal}, then relaunch.")


def reexec(env: dict, args: list[str]) -> "NoReturn":  # noqa: F821
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        os.execvpe("bash", ["bash", SELF, *args], env)
    except OSError as exc:
        say(f"launch: could not re-execute {SELF}: {exc.strerror}")
        sys.exit(127)


def declared_provider_args(args: list[str]) -> list[str]:
    """The relaunch replays the original arguments, whose --provider the
    profile may have moved since; resume.py's resolution puts the agent
    layer's declaration in its place (fabric-ctl restart, an upgrade). Loaded
    by path as the parts are; anything that cannot be resolved leaves the
    arguments as they were."""
    try:
        return _load("fabric_resume", os.path.join(HERE, "resume.py")).with_declared_provider(args)
    except Exception as exc:  # noqa: BLE001 — a relaunch is never lost to a profile it cannot read
        say(f"launch: could not read the declared provider ({type(exc).__name__}); keeping the arguments' own.")
        return args


def foreign_model_options(args: list[str], provider: str, routing) -> tuple[list[str], list[str]]:
    """(args without a --model or --fallback-model `provider` would refuse, what
    was removed). One pass over the options before any `--`, each occurrence
    judged on its own value, so what is judged is what is removed and a valid
    one beside a foreign one stays. A trailing bare flag has no value to judge
    and is left to the launch's own parse. A model valid for `provider` stays:
    that is a person's choice."""
    out, dropped, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            out += args[i:]
            break
        name, eq, inline = a.partition("=")
        if name in ("--model", "--fallback-model"):
            if eq:
                value, width = inline, 1
            elif i + 1 < len(args):
                value, width = args[i + 1], 2
            else:
                out.append(a)
                break
            if foreign_session_model(routing, provider, value, "") is not None:
                dropped += args[i:i + width]
                i += width
                continue
        out.append(a)
        i += 1
    return out, dropped


def relaunch_args(args: list[str], fabric_root: str) -> list[str]:
    """The original arguments with the declared provider in place of theirs,
    and, when that moves the session to another routing column, without what
    the original launch chose for the old column's models (PROVIDER_BOUND):
    the relaunch then resolves model, shim, effort and transport for the new
    provider alone. Replaying them was the 2026-10-26 incident (j417): a
    broker launch's own --model z-ai/glm-5.2@preset/glm2claude-shim reached
    plain claude, whose launcher takes a caller's --model as given, and
    Anthropic refused every turn. Gateway and anthropic share a column, so
    a move between them keeps the arguments, except a --model or
    --fallback-model the target would refuse (j179): an account declared
    anthropic since its broker days replays one in the same column, and the
    refusal left the pane at a shell. One valid for the target stays."""
    out = declared_provider_args(args)

    def column(a: list[str]) -> str:
        p = parse_argv(a)[1]
        return "anthropic" if p == "gateway" else p
    was, now = column(args), column(out)
    if was != now:
        out, dropped = without_options(out, PROVIDER_BOUND)
        if dropped:
            say(f"launch: the restart moves this session from {was} to {now}; dropped what the original launch passed "
                f"for {was}'s models: {' '.join(dropped)}")
        return out
    try:
        routing = load_routing(f"{fabric_root}/tools/fabric/routing.py")
        out, dropped = foreign_model_options(out, parse_argv(out)[1], routing)
    except Exception as exc:  # noqa: BLE001 — the relaunch's own resolve refuses what it cannot read, in its own words
        say(f"launch: could not judge the replayed models ({type(exc).__name__}); keeping the arguments' own.")
        return out
    if dropped:
        say(f"launch: the restart keeps this session on {now}; dropped what the original launch passed that {now} "
            f"cannot run: {' '.join(dropped)}")
    return out


# Set by restart() for the launch it re-executes, and dropped before that
# launch's session starts: a refusal while it is set is a session the control
# plane stopped and the launcher did not bring back, which main() says beyond
# the refusal itself, since the pane is left at the account's shell.
RESTARTING = "AGENT_FABRIC_RESTARTING"


# jobsparts/base.py TERMINAL; a dropped job keeps the worktree it had.
FINISHED = ("done", "dropped")


def foreign_owner(wc: str, job: str, fabric_root: str) -> str | None:
    """The other unfinished job whose worktree `wc` is, "" when none, None when
    the job list cannot be read. A fresh launch for `job` goes to its dirty copy
    because that dirt is the job's work in progress (the 2026-10-27 loop: the
    refusal sent the session where the job-copy guard then refused its commit);
    a worktree another job holds has that job's dirt in it, which is not a reason
    to start there."""
    r = helper([sys.executable, f"{fabric_root}/tools/fabric/jobs.py", "list", "--all", "--json", "--stored"],
               env=env_with(AGENT_FABRIC_ROOT=fabric_root), quiet=True)
    try:
        jobs = json.loads(r.stdout) if r is not None and r.returncode == 0 else None
        if not isinstance(jobs, list):
            return None
        here = os.path.realpath(wc)
        for j in jobs:
            if j["id"] != job and j.get("state") not in FINISHED and j.get("worktree") \
                    and os.path.realpath(j["worktree"]) == here:
                return j["id"]
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    return ""


def relaunch_fresh(resume: str, nxt: list[str], base: dict, fabric_root: str, cwd: str) -> "NoReturn":  # noqa: F821
    """Re-execute the launcher for the job a "fresh:<job>:<note>" decision names, in the job's own copy. Shared by
    restart() (a session that ended its job) and fresh_written_back() (the same decision, kept across a refusal)."""
    rest = resume[len("fresh:"):]
    job = rest.split(":", 1)[0]
    note = rest.split(":", 1)[1] if ":" in rest else rest
    base["AGENT_FABRIC_FRESH_NOTE"] = note
    # "fresh" says which way a refused relaunch is mended: fabric-resume would
    # reopen the finished job's conversation, the one thing a fresh start is
    # not. The job rides the flag too: opening_prompt drops
    # AGENT_FABRIC_FRESH_JOB before the gateway's refusals, which must still
    # name it (#395 re-review F3).
    base[RESTARTING] = f"fresh:{job}"
    if job:
        base["AGENT_FABRIC_FRESH_JOB"] = job
        # The job's worktree (where its branch lives) before its working
        # copy, which a record can leave on an older checkout of the project
        # (j474: 348 commits behind). The one taken is then the place when it
        # is there, its status is readable and it is not another job's
        # worktree: uncommitted changes there are the job's own work.
        # Otherwise the old directory, and why.
        def job_field(field: str) -> str:
            r = helper([sys.executable, f"{fabric_root}/tools/fabric/jobs.py", "show", job, "--field", field],
                       env=env_with(AGENT_FABRIC_ROOT=fabric_root), quiet=True)
            return stripped(r) if r is not None and r.returncode == 0 else ""
        wc, recorded = job_field("working_copy"), job_field("worktree")
        if recorded and os.path.isdir(recorded):
            if wc and os.path.realpath(wc) != os.path.realpath(recorded):
                say(f"launch: job {job} records working copy {wc} and worktree {recorded}; taking the worktree.")
            wc = recorded
        elif recorded:
            say(f"launch: job {job}'s worktree {recorded} is not there; "
                + (f"trying its working copy {wc}." if wc else "it names no working copy."))
        if wc:
            if not os.path.isdir(wc):
                say(f"launch: job {job}'s working copy {wc} is not there; starting in {cwd}.")
            elif (dirt := git_text(wc, "status", "--porcelain")) is None:
                say(f"launch: job {job}'s working copy {wc} status could not be read; starting in {cwd}.")
            elif dirt and (owner := foreign_owner(wc, job, fabric_root)) != "":
                say(f"launch: job {job}'s working copy {wc} has uncommitted changes that are "
                    + (f"job {owner}'s worktree" if owner else "not shown to be the job's own (job list unreadable)")
                    + f"; starting in {cwd}.")
            elif wc != cwd:
                if dirt:
                    say(f"launch: starting in {wc} with {len(dirt.splitlines())} uncommitted change(s): the job's own work.")
                nxt = absolute_path_options(nxt, cwd)
                try:
                    os.chdir(wc)
                    base["PWD"] = os.path.normpath(os.path.join(cwd, wc))
                    say(f"launch: starting job {job} in {wc}.")
                except OSError:
                    pass
        else:
            say(f"launch: job {job} names no working copy; starting in {cwd}.")
    reexec(base, nxt)


# What fabric-fresh asked of a relaunch that a refusal then stopped (2026-12-09: the finished j395's relaunch was
# refused by keep_fabric_current, and the harness's stop+start ran fabric-resume, which resumes the binding's
# session whatever it was, and reopened j395 where j397 was wanted). The intent rode only the environment of
# the re-executed launcher, so the refusal lost it. It goes back to the marker fabric-fresh wrote, naming the
# session it ended, and the next plain start, fabric-resume's included, reads it (fresh_written_back).
FRESH_NOTE_AT_START = ""


def marker_text_ok(job: str, note: str) -> bool:
    from fabric_launcher.session import last_session
    return last_session.fresh_text_ok(job, note)


def keep_fresh_intent(stopped: str) -> str:
    """Write the fresh marker back for a refused "fresh[:<job>]" relaunch. Returns the line to say, "" when it is
    not kept; a marker that cannot be written leaves what the refusal already says."""
    job = stopped.partition(":")[2]
    if not marker_text_ok(job, " ".join(FRESH_NOTE_AT_START.split())):
        return ""
    try:
        session = identity_module.binding_record(identity_module.current_agent()).session
        state = identity_module.agent_state_dir()
    except (SystemExit, OSError):
        return ""
    if not isinstance(session, str) or not session:
        return ""
    marker = {"requested_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "piece": "a fresh session", "status": "done", "fresh": True, "session": session,
              "note": " ".join(FRESH_NOTE_AT_START.split())[:300]}
    if job:
        marker["job"] = job
    try:
        identity_module.atomic_write(f"{state}/restart.json", json.dumps(marker) + "\n")
    except OSError:
        return ""
    return ("The fresh start is kept in restart.json: once what the refusal names is mended, fabric-resume starts "
            + (f"job {job}" if job else "a fresh session") + " fresh instead of reopening the finished conversation.")


def fresh_written_back(state_dir: str, session: object, args: list[str], orig_args: list[str], print_only: bool,
                       fabric_root: str, cwd: str) -> None:
    """A fresh marker keep_fresh_intent wrote for this binding's session is a fresh start still owed: taken once,
    removed before the relaunch so a start that is refused again writes it back. Only a marker that names the
    session counts, so fabric-fresh's own marker (the launcher that read it is alive) is untouched, and one
    for another session is stale. An explicit resume flag, --print and a launch with its own prompt keep it: they
    ask for something else, and the marker waits for the plain start."""
    from fabric_launcher.argv import resumes
    if os.environ.get(RESTARTING) or print_only or asks_help(args) or resumes(args) or not isinstance(session, str) or not session:
        return
    marker = f"{state_dir}/restart.json"
    try:
        with open(marker, encoding="utf-8") as fh:
            m = json.load(fh)
    except (OSError, ValueError):
        return
    if not (isinstance(m, dict) and m.get("fresh") is True and m.get("session") == session):
        return
    if not wants_opening(args):
        say("launch: a fresh start is kept for this session, but this launch carries its own prompt; leaving it.")
        return
    from fabric_launcher.session import last_session
    job, note = last_session.fresh_fields(m)
    if not marker_text_ok(job, note):
        say("launch: the kept fresh start in restart.json names a job or note this launcher will not pass on; leaving it, "
            "and starting as an ordinary launch.")
        return
    try:
        os.remove(marker)
    except OSError as exc:
        say(f"launch: could not take the kept fresh start ({exc.strerror}); not starting it.")
        return
    say(f"launch: session {session} finished its job and its fresh relaunch was refused; starting "
        + (f"job {job}" if job else "a fresh session") + " fresh, not resuming it.")
    base = {k: v for k, v in os.environ.items() if k != "AGENT_FABRIC_PULLED"}
    base[RESTARTING] = "1"
    relaunch_fresh(f"fresh:{job}:{note}", relaunch_args(without_resume(orig_args), fabric_root), base, fabric_root, cwd)


def restart(state_dir: str, started: int, opening: bool, status: int, orig_args: list[str],
            fabric_root: str, cwd: str) -> None:
    marker = f"{state_dir}/restart.json"
    if not os.path.isfile(marker):
        return
    try:
        with open(marker, encoding="utf-8") as fh:
            held = json.load(fh)
    except (OSError, ValueError):
        held = None
    try:
        with open(f"{state_dir}/binding.json", encoding="utf-8") as fh:
            bound = json.load(fh).get("session")
    except (OSError, ValueError, AttributeError):
        bound = None
    if isinstance(held, dict) and "session" in held:
        # A marker that names a session is keep_fresh_intent's, never fabric-fresh's decision, so read_restart must not obey it,
        # whichever launcher's session ends (a second launcher alive on the account would otherwise start the finished job
        # in its own terminal: round 3, F8). Still bound: a launch that ran no session of its own (--version, a -p that never
        # reached SessionStart) must not end by deleting it, or fabric-resume would reopen the finished job's conversation
        # (round 1 of #967). No longer bound: the binding moved on to a session that started, the marker is stale, and it is
        # removed: nothing can take it any more.
        if not (held.get("fresh") is True and isinstance(held["session"], str) and held["session"] == bound):
            try:
                os.remove(marker)
            except OSError:
                pass
        return
    resume = read_restart(marker, started, f"{state_dir}/binding.json",
                          os.environ.get("AGENT_FABRIC_RESTART_WAIT_S") or str(RESTART_WAIT_S))
    try:
        os.remove(marker)
    except OSError:
        pass
    if resume is None:
        return
    nxt = relaunch_args(without_resume(orig_args), fabric_root)
    base = {k: v for k, v in os.environ.items() if k != "AGENT_FABRIC_PULLED"}
    base[RESTARTING] = "1"
    if resume.startswith("fresh:"):
        if not opening:
            # A marker not written by fabric-fresh's own check: never
            # relaunch a caller's prompt as if it were a new job.
            say("launch: a fresh session was asked for, but this launch carried its own prompt; not relaunching.")
            sys.exit(status)
        relaunch_fresh(resume, nxt, base, fabric_root, cwd)
    reexec(base, nxt + (["--resume", resume] if resume else ["--continue"]))


def settle_start_folder(cwd: str, home: str, args: list[str], orig_args: list[str], identity: str, config_dir: str) -> str:
    """The folder this launch starts in, entered, said on a `launch:` line (j173). Where the
    launcher was started is the pane shell's, and a shell that stands in $HOME resumed a
    session into Claude Code's trust prompt, which nobody was there to answer. Only a launch
    that is in $HOME or resumes needs the binding to decide; the rest keeps its folder."""
    if asks_help(args) or not os.path.isabs(home):
        return cwd      # no HOME: no transcript to read and no ~/projects to name; the folder stands as it is
    resuming = resumes(args)
    if not resuming and not (home and os.path.realpath(cwd) == os.path.realpath(home)):
        return cwd
    r = helper([sys.executable, identity, "--json", "--cwd", cwd], quiet=True)
    try:
        binding = f"{json.loads(r.stdout)['state_dir']}/binding.json" if r is not None and r.returncode == 0 else ""
    except (ValueError, KeyError, TypeError):
        binding = ""   # unknown: the transcript alone, then ~/projects; never a guess at $HOME
    folder, why = launch_folder(cwd, home, args, binding, config_dir)
    if os.path.realpath(folder) != os.path.realpath(cwd):
        if os.path.lexists(folder) and not own_dir(folder):
            die(f"the session would start in {folder} ({why}), which is not a directory this account owns; "
                f"it was launched from {cwd}. Claude Code would ask whether to trust it and nobody answers.")
        try:
            os.makedirs(folder, exist_ok=True)
            os.chdir(folder)
        except OSError as exc:
            die(f"cannot start the session in {folder} ({exc.strerror}); it would start in {cwd}, where Claude Code asks "
                "whether to trust it and nobody answers.")
        os.environ["PWD"] = folder
        # A path the caller wrote relative to where it stood names nothing here: made absolute, as for fresh.
        # orig_args too: a restart or a pull relaunches them, from here.
        args[:] = absolute_path_options(args, cwd)
        orig_args[:] = absolute_path_options(orig_args, cwd)
    if resuming:
        say(f"launch: resuming in {folder}" + (f" ({why})." if why else "."))
    elif why:
        say(f"launch: starting in {folder} ({why}).")
    return folder


PRINT_SCRATCH: list[str] = []


class PrintSignalled(BaseException):
    """A signal arrived while `--print` held a render. An exception and not an exit from the handler, so that a
    subprocess.run waiting on the renderer kills and reaps it: a renderer left running rewrites the directory
    this launcher has just removed."""
    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _print_render_raises(signum: int, _frame: object) -> None:
    raise PrintSignalled(signum)


def die_by_signal(signum: int) -> "NoReturn":  # noqa: F821
    """Remove the --print render, then end by the signal as main() promises (atexit does not run on a default-action
    death, so the removal is made here)."""
    for scratch in PRINT_SCRATCH:
        shutil.rmtree(scratch, ignore_errors=True)
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)
    sys.exit(128 + signum)      # unreachable unless the signal is blocked


def launch(argv: list[str]) -> int:
    orig_args = list(argv)   # for the re-exec after a pull, below
    started = int(time.time())   # a restart marker older than this is not this session's
    # A launcher from before the job rode the flag restarts into this one after
    # a pull with a bare "fresh" and the job beside it; carried onto the flag
    # here, before opening_prompt drops AGENT_FABRIC_FRESH_JOB, so a refusal
    # after it still names the job (#485 F1).
    if os.environ.get(RESTARTING) == "fresh" and os.environ.get("AGENT_FABRIC_FRESH_JOB"):
        os.environ[RESTARTING] = f"fresh:{os.environ['AGENT_FABRIC_FRESH_JOB']}"
    global FRESH_NOTE_AT_START
    FRESH_NOTE_AT_START = os.environ.get("AGENT_FABRIC_FRESH_NOTE", "")   # opening_prompt pops it
    fresh, plain = take_fresh(argv)
    print_only, provider, args = parse_argv(plain)
    if provider not in ("openrouter", "anthropic", "gateway"):
        say(f"launch: --provider must be openrouter, anthropic or gateway, not '{provider}'")
        return 1
    # The gateway path routes as plain claude does (the anthropic column's pins,
    # the same agent files); only the transport differs (launcher/gateway.py).
    routing_provider = "anthropic" if provider == "gateway" else provider

    env = os.environ
    fabric_root = roots.engine_root()
    identity = f"{fabric_root}/runtime/identity.py"
    routing_path = f"{fabric_root}/tools/fabric/routing.py"
    capabilities = f"{fabric_root}/routing/capabilities.json"
    aliases = f"{fabric_root}/runtime/claude-code/aliases.json"
    cwd = logical_cwd()
    home = env.get("HOME", "")
    # A relaunch (a restart's, fabric-fresh's) decides for itself; --fresh forbids the resume. The decision reads the record
    # before the session's own SessionStart rewrites it, and rides orig_args so a re-exec after a pull does not decide again.
    if not fresh and not env.get(RESTARTING) and os.path.isabs(home):
        try:
            last = identity_module.binding_record(identity_module.current_agent()).session
        except (SystemExit, OSError):
            last = None     # a binding that cannot be read: nothing to resume; the launch refuses on it below, in its own words
        added, line = interrupted_resume(args, last, identity_module.agent_state_dir(), home, env.get("CLAUDE_CONFIG_DIR", ""))
        if line:
            say(f"launch: {line}.")
        args += added
        orig_args += added
    cwd = settle_start_folder(cwd, home, args, orig_args, identity, env.get("CLAUDE_CONFIG_DIR", ""))
    wc = toplevel(cwd)

    keep_fabric_current(fabric_root, orig_args, print_only)
    keep_working_copy_current(wc, fabric_root, print_only=print_only)

    # ── who is launching ────────────────────────────────────────────────
    if not os.path.isfile(identity):
        die(f"{identity} is missing — the checkout this launcher is in is incomplete")
    r = helper([sys.executable, identity, "--json", "--cwd", cwd])
    try:
        context = json.loads(r.stdout) if r is not None and r.returncode == 0 else None
        agent, state_dir = context["agent"], context["state_dir"]
        role = context.get("role") or ""
    except (TypeError, ValueError, KeyError):
        die("could not resolve the agent identity.")
    local_override = f"{state_dir}/model-profile.local.json"
    try:
        bound = identity_module.binding_record(agent).session
    except (SystemExit, OSError):
        bound = None
    fresh_written_back(state_dir, bound, args, orig_args, print_only, fabric_root, cwd)

    # ── refusals ────────────────────────────────────────────────────────
    if not role:
        die(f"agent '{agent}' has no active role binding ({state_dir}/binding.json).\n"
            "  The launcher resolves the profile and the system prompt from the agent's\n"
            "  role. From a login shell run: fabric-role bind <role>; then re-run.")
    require_files(capabilities, aliases)
    if provider == "openrouter":
        if not shutil.which("ori"):
            die("the ori CLI is not on PATH.")
    elif not shutil.which("claude"):
        die("claude is not on PATH.")
    refuse_passthrough(args, provider)
    refuse_pins(settings_scopes(home, cwd), local_override)
    if provider != "openrouter":
        refuse_cli_settings(args, cwd, local_override)

    # ── resolve ─────────────────────────────────────────────────────────
    try:
        routing = load_routing(routing_path)
    except Exception:
        traceback.print_exc()
        die("could not resolve the profile (see the message above).")
    resolved = resolve_or_die(routing, aliases, local_override, role, agent, routing_provider)
    if resolved.get("review_violation"):
        die(f"merged review model '{resolved['review_violation']}' is not in routing/policies/review-grade.json.\n"
            "  A review's failure mode is a green PR that merges, so the reviewer's\n"
            "  model is policy, not a cost dial. Change the profile or extend\n"
            "  review-grade.json through fabric-coordinator (policies/AUTHORITY.md).")
    session = str(resolved["session"]["composite"])

    if routing_provider == "anthropic":
        drop_broker_env()
    # A launch started from inside a gateway session inherits its loopback base URL
    # (the session-start seal unsets the key in Bash calls, not the URL): plain
    # claude means Anthropic direct, so it goes, as the broker's does; a gateway
    # launch sets its own after its gateway is READY.
    if env.get("AGENT_FABRIC_LAUNCH_TRANSPORT") == "gateway":
        gone = [v for v in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY") if env.pop(v, None) is not None]
        if gone:
            say("launch: started from inside a gateway session — dropped what it left in this shell: " + " ".join(gone))
    settle_oauth_token(provider, home)
    settle_secrets(provider, home)
    set_pins(aliases, resolved["exports"])
    if provider == "openrouter":
        check_ori_auth()

    label = f"{role}/{agent}"
    # The session model reaches claude only as `--model`, which nothing inside
    # the session can read back — so model-audit.sh could not report it. Stamp
    # it into the child's environment, together with the profile it came from.
    # The stamp records what is ACTUALLY applied: an explicit --model on the
    # command line wins, so when the caller passes one, that value is stamped.
    # A trailing --model with no value is the caller's too: the launcher's own
    # is not appended (the same trailing-flag hole --effort had, and older).
    caller_model_value, caller_model, _ = caller_value(args, "--model")
    effective_session = caller_model_value if caller_model_value is not None else session
    # The model must be one this provider serves, whoever chose it: the resolve
    # checks the classes against the column, but a caller's --model is taken as
    # given and the session's own model was never checked here. --print refuses
    # too, as for the review grade: it reports a launch that would start.
    refusal = foreign_session_model(routing, provider, effective_session, session_source(
        caller_model_value is not None, str(resolved["session"].get("source", "")), role, agent, local_override))
    if refusal:
        die(refusal)
    # The session's own effort, beside its model: routing/effort.json names a
    # level or a class whose level to take, and the adapter has already
    # clamped it to what this model admits. The caller's own --effort wins and
    # is stamped instead, exactly as --model is — the stamp must never
    # disagree with what the child applies. Empty when the session's model
    # expresses no effort; then no flag is passed and nothing is stamped,
    # because a level the model cannot take is not a decision to record.
    routed_effort = routed_session_effort(routing, routing_provider, role, agent, local_override)
    session_effort, caller_effort = effort_for(args, routed_effort)
    # Cleared, not just left unset, when there is no level: this stamp is
    # CONDITIONAL, so a launch started from inside another fabric session
    # would otherwise inherit it (so is AGENT_FABRIC_LAUNCH_CLAUDE_VERSION,
    # cleared the same way below; the alias pins and the broker's own
    # environment are cleared above) — a child given no --effort
    # carrying its parent's `high`, which fabric-status then compares with a
    # level the child never had. Found when a relaunched session ran the suite.
    if session_effort:
        env["AGENT_FABRIC_LAUNCH_EFFORT"] = session_effort
    else:
        env.pop("AGENT_FABRIC_LAUNCH_EFFORT", None)
    env["AGENT_FABRIC_LAUNCH_SESSION_MODEL"] = effective_session
    env["AGENT_FABRIC_LAUNCH_PROFILE"] = label
    env["AGENT_FABRIC_LAUNCH_AGENT"] = agent
    # session-start.sh takes ${AGENT_FABRIC_ROOT:-its own checkout}: unset, a session
    # started in a worktree of the fabric ran that worktree's code, behind main (j474).
    env["AGENT_FABRIC_ROOT"] = fabric_root
    # The provider stamp is the routing column (every reader of it knows two);
    # the gateway is a transport beside it, stamped for fabric-status.
    env["AGENT_FABRIC_LAUNCH_PROVIDER"] = routing_provider
    if provider == "gateway":
        env["AGENT_FABRIC_LAUNCH_TRANSPORT"] = "gateway"
    else:
        env.pop("AGENT_FABRIC_LAUNCH_TRANSPORT", None)

    # The role's system prompt, rendered for THIS binding from the OS and the
    # state directory (nothing about who is passed in), written atomically so
    # a launch that dies mid-write leaves the previous prompt whole. The
    # digest is stamped so a session can say what it was launched with and
    # fabric-status can see the file change under it.
    prompt_file = f"{state_dir}/launch-prompt.md"
    # --print renders elsewhere: the file above is what a live session was launched with, and fabric-status compares its
    # digest (status.prompt_drift_line). The report still names the real path: its stdout is frozen.
    render_file = prompt_file
    if print_only:
        # A signal's default action ends the process without running atexit, so the handler removes the render and
        # then ends the process by that same signal (main() promises that ending). Installed before the directory
        # exists, so no signal finds one it cannot remove.
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
            signal.signal(sig, _print_render_raises)
        scratch = tempfile.mkdtemp(prefix="launch-print-")
        PRINT_SCRATCH.append(scratch)
        atexit.register(shutil.rmtree, scratch, True)
        render_file = f"{scratch}/launch-prompt.md"
    # The holder's addenda of the bound role (ADR-060): read and verified
    # before the render, which takes them as a file; none is today's prompt.
    # A refusal stops the launch: tamper is never read as absence.
    held = holder.read(agent, role, state_dir)
    r = helper([sys.executable, f"{fabric_root}/tools/fabric/launch_prompt.py", "--out", render_file,
                *(["--holder-file", f"{state_dir}/{holder.HOLDER_FILE}"] if held else [])], quiet=True)
    if r is None or r.returncode != 0:
        die("could not render the role's system prompt (tools/fabric/launch_prompt.py).")
    prompt_digest = stripped(r)
    # THE PROMPT IN THE LOCALE. A language-culture login whose locale carries
    # a translation of the harness's own text (identities/roles/language-
    # culture/locale/<locale>/harness.md, of runtime/claude-code/harness/en.md)
    # is launched with the WHOLE prompt replaced — the fabric's part in the
    # locale, then the harness text in the locale, in that order, rendered by
    # launch_prompt.py — instead of the fabric's part appended after the
    # harness's English (the CEO, 2026-09-17; docs/adr/ADR-027-language-and-culture-shape-the-work-the-bridge.md).
    # The harness still sends the function-calling grammar, every tool
    # schema, the listings and CLAUDE.md outside the replaceable text, so
    # nothing about how tools are called changes. The absence of that file
    # is the kill switch: append, as for every other login. On that branch
    # the build is stamped beside the capture's `build:`, so a build that
    # moved past it is visible — never a gate.
    # The locale is the holder's (ADR-060 rule 8): holder.json's, "en" while the
    # holder has none; the login's name never chooses it. The timezone becomes the session's
    # TZ, the country the search server's default; the country is set or
    # dropped, because inherited from a replaced session it would name another
    # holder's. A timezone not known leaves TZ alone: it is the operator's
    # (holder.settle_tz keeps theirs apart, for a restart).
    loc = holder.resolve_locale(state_dir, bool(held))
    holder.launch_locale.record(state_dir, loc.tag)
    holder.settle_tz(env, loc.timezone)
    for name, value in loc.exports().items():
        if name == "TZ":
            continue    # settle_tz owns it
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    locale_dir = roots.locale_dir("language-culture", loc.tag, environ=env)
    prompt_flag = "--append-system-prompt-file"
    if role == "language-culture" and os.path.isfile(f"{locale_dir}/harness.md"):
        prompt_flag = "--system-prompt-file"
        out = stripped(helper(["claude", "--version"], quiet=True, timeout=CLAUDE_VERSION_TIMEOUT_S))
        env["AGENT_FABRIC_LAUNCH_CLAUDE_VERSION"] = out.split("\n", 1)[0]
    else:
        # Its documented meaning is "the prompt is replaced", so inherited
        # from a replaced session it would say that of a child whose prompt
        # is only appended (review of #31).
        env.pop("AGENT_FABRIC_LAUNCH_CLAUDE_VERSION", None)
    env["AGENT_FABRIC_LAUNCH_ROLE"] = role
    # Stamped only when addenda were read, and dropped otherwise: inherited
    # from a replaced session they would say of this one what it never read.
    if held:
        env["AGENT_FABRIC_LAUNCH_STORE_SHA"], env["AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT"] = held
    else:
        env.pop("AGENT_FABRIC_LAUNCH_STORE_SHA", None)
        env.pop("AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT", None)
    env["AGENT_FABRIC_LAUNCH_PROMPT_DIGEST"] = prompt_digest

    # The tab title is the hook's (runtime/claude-code/hooks/tab-title.sh:
    # "<agent> <working copy>/<branch>", so a pane is told apart by who is in
    # it), and the harness's own writer must be off or it overwrites that
    # with a prompt-derived topic after every turn. The workspace settings
    # template carries the switch, but that scope applies only to a session
    # started from ~/projects — every agent starts inside its clone, whose
    # .claude/settings.json is the project's, and the switch never reached
    # the process (read on two live sessions, 2026-09-16). The launcher
    # decides the child's environment on every path, so it is exported here.
    env["CLAUDE_CODE_DISABLE_TERMINAL_TITLE"] = "1"

    # Claude Code reaps idle background shells when the machine is short of memory, and a session's inbox watch is
    # one: the reap of 2026-11-23 07:48Z ended seventeen sessions' watches, so none of them could be woken by a
    # message. The switch is read from the process environment (Claude Code 2.1.322), and the launcher composes that
    # on every path, so it is set here beside the tab-title switch rather than in a settings file a project owns.
    env["CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP"] = "1"

    # Temporary files go to a per-account directory in the account's home,
    # on the volume that holds the homes (settle_tmpdir). Not /tmp: one
    # small memory filesystem for every account, which a bare dotnet,
    # flutter or marp run filled on 2026-09-17 and stopped every session at
    # once (the CEO, seq 748). Not /var/tmp, where that decision put it: on a
    # Qubes AppVM it is the volatile root volume, 40G shared with the
    # system, and every account's build scratch filled it on 2026-10-17 and
    # took the fleet down while the home volume had 74G free (the owner, the
    # same day). The CEO's other condition, that nothing accumulates for
    # ever, is kept by pruning at each launch. A TMPDIR the account set
    # itself wins and is never pruned.
    settle_tmpdir(env)

    if print_only:
        print_report(resolved, routing, label=label, agent=agent, role=role, provider=routing_provider, session=session,
                     effective_session=effective_session, session_effort=session_effort,
                     caller_effort=caller_effort, prompt_file=prompt_file, prompt_flag=prompt_flag,
                     fabric_root=fabric_root, prompt_source=render_file)
        if provider == "gateway":
            print("  (launched through the gateway: the harness gets its loopback listener and a local key, "
                  "and no upstream credential)")
        return 0

    # The review class's model is per launch (the broker's composite, or the
    # native pin) and reaches the reviewer through its agent file, so the
    # account's agent files are installed for THIS provider now, before the
    # session that will dispatch from them exists. The dispatch guard checks
    # the file against the same resolution and denies a review when another
    # launch on this account has since rewritten it.
    if not asks_help(args):
        install_agent_files(fabric_root, routing_provider, state_dir, transport="gateway" if provider == "gateway" else "",
                            locale=loc.tag)

    login = pwd.getpwuid(os.getuid()).pw_name
    # A plain-claude session runs only on a long-lived sign-in: a template's
    # setup-token, valid a year (docs/adr/ADR-031-claude-accounts-assigned-applied-and-proved-by-signed-action.md). A login's own /login
    # is an 8-hour token with one refresh holder, and a fleet that silently fell
    # back to it ran on whichever account last signed in on that login — the
    # owner, 2026-09-25: no long-lived token, no session. Checked here, after
    # --print (a read-back needs no sign-in) and before anything starts.
    if provider == "anthropic" and not SETUP_TOKEN.fullmatch(env.get("CLAUDE_CODE_OAUTH_TOKEN", "")):
        die(f"no long-lived Claude sign-in for {login}: the login's synced record "
            f"({home}/.config/agent-fabric/secrets.env) has no CLAUDE_CODE_OAUTH_TOKEN of a setup-token's shape. "
            f"The coordinator assigns one (fabric-accounts assign {login} <account>), then "
            "fabric-secrets sync here. Nothing started.")
    # The harness's first-run wizard ignores that token: until
    # hasCompletedOnboarding is set it asks for a theme, then a login method,
    # and opens a browser for the /login refused above (web-dev-01, which never
    # signed in, 2026-09-25; read back in a pty on 2.1.282). A login that runs
    # on a template has nothing to onboard, so the flag is set here, in the
    # file the harness reads — under CLAUDE_CONFIG_DIR when that is set. Not
    # for claude's own help: no session follows, and a help read writes
    # nothing of the account's (#91's review).
    if provider == "anthropic" and not asks_help(args):
        mark_onboarding_done(f"{env.get('CLAUDE_CONFIG_DIR') or home}/.claude.json")
    if not no_session_follows(args):
        trust_drain_copy(wc, home, env)
        trust_project_copy(wc, home, env)

    # Plain claude: no broker, no shim; the exports above are the column's
    # and the profile's native pins, the review pin is served by its agent
    # file under the dispatch guard; the session model, the role's system
    # prompt and the refusals are what the launcher contributed.
    # When the caller supplied --model, the launcher's own is OMITTED rather
    # than placed first: "last wins" would be an assumption about claude's
    # argv handling, and the stamp above must not be able to disagree with
    # what the child actually applies.
    source, why = channel_source(env.get("CLAUDE_CONFIG_DIR", ""), home)
    with_channel = source != "none"
    if not asks_help(args) and not channel_requested(args):
        say(f"launch: {CARRIER_LABEL} channel {CHANNEL or '(the pin names no channel_plugin)'}: " + (f"on (source: {source})" if with_channel else
            f"off — {CHANNEL_PLUGIN} is neither enabled by the host's managed settings nor installed for this account "
            f"(source: none; managed: {why}); the inbox watch is the only inbox"))
    env["AGENT_FABRIC_LAUNCH_CHANNEL"] = ("caller" if channel_requested(args) else CHANNEL if with_channel else "off")
    env["AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE"] = "caller" if channel_requested(args) else source
    cmd = session_command(routing_provider, session, caller_model, session_effort, caller_effort, prompt_flag,
                          prompt_file, args, channel=with_channel)
    # A language-culture login whose locale the fabric authored a search for
    # (identities/roles/language-culture/locale/<locale>/locale.json, served
    # by runtime/mcp/websearch-locale) searches through that alone: the
    # harness's own WebSearch — US-only, no locale — is removed from the
    # session at exec (the CEO, 2026-09-17). install-agent-files.sh writes the
    # same as a permissions.deny in the login's user settings, the fence for
    # a session launched without this launcher.
    # Last among the options, after the caller's own: --disallowedTools is
    # variadic and swallows whatever follows it that is not an option (read
    # back 2026-09-18: it ate a positional prompt in a -p probe).
    if role == "language-culture" and os.path.isfile(f"{locale_dir}/locale.json"):
        cmd += ["--disallowedTools", "WebSearch"]
    # THE WATCH STARTS WITH THE SESSION. Only a session can start the watch, and a
    # session acts only on a turn: the start hook's "arm it now" waited for
    # whatever prompt came first, and an agent left alone after a launch or a
    # resume had no inbox (the owner, 2026-09-26). So an interactive launch the
    # caller gave no prompt of its own opens with one: arm the watch, by the
    # bare name the user settings allow, so the turn runs without asking.
    # AFTER `--`, the very last argument: an option the caller left without a
    # value (a bare --resume opening the picker) or a variadic one (--add-dir)
    # would otherwise take the prompt as its value (the review of #43; read
    # back: claude reads a prompt after `--`, a variadic option before it).
    # None in print mode (-p), for --version/--help, where the caller passed a
    # prompt of its own, or where the caller already wrote `--` (the scan
    # cannot tell what follows it). AGENT_FABRIC_NO_OPENING is for a caller
    # that drives the session itself, a probe or a script, and wants its own
    # first turn.
    # The prompt names no command. It stays in claude's argv for the whole
    # session, and a process pattern built from the watch's command
    # (`pgrep -f 'gzcoord-inbox --follow' | xargs kill`, clearing a "stale"
    # watcher) matched the session itself and killed it: architect-cto-01,
    # twice, 2026-09-29. The exact call is the session-start hook's
    # NO INBOX WATCH line, which is context, never argv, and which it gives
    # exactly when no watch runs; hooks/self-kill-guard.py refuses the kill.
    text = opening_prompt(fabric_root, resumed=resumes(args))
    opening = wants_opening(args)
    if opening:
        cmd += ["--", text]
    # Said to the session, for bin/fabric-fresh: a fresh session gets the
    # launcher's opening prompt with the note. A launch that carried its own
    # prompt (or -p) would be relaunched with that prompt again and no note,
    # so fabric-fresh refuses it rather than replay a finished job.
    env["AGENT_FABRIC_LAUNCH_OPENING"] = "1" if opening else "0"

    # The gateway is started only now, after every refusal: it needs the session
    # command's model and the pins in the environment (the plan must route what
    # the harness will send), and nothing else of the launch depends on it.
    gw = None
    if provider == "gateway" and not asks_help(args):
        gw = gateway.launch_gateway(env, fabric_root, agent, role, state_dir, session,
                                    caller_model_value if caller_model else None)
    # Every refusal is behind us: the session starts, and it, and a restart of
    # it, are no longer the relaunch that restart() asked for.
    env.pop(RESTARTING, None)
    # AGENT_FABRIC_PULLED guards the relaunches after a pull (at most MAX_PULL_PASSES) (keep_fabric_current). Past that check it has
    # done its work; left in the session's environment it spends the pull bound of every later launch from the session, and of every
    # test run in it, which then refuses a checkout that is behind instead of pulling.
    env.pop("AGENT_FABRIC_PULLED", None)
    try:
        status = run_session(cmd)
    finally:
        if gw is not None:
            gateway.stop(gw)
            gateway.forget_state(state_dir, gw.pid)
            gateway.clear_harness_env(gw, env)
    restart(state_dir, started, opening, status, orig_args, fabric_root, cwd)
    return status


def main(argv: list[str]) -> int:
    # Ctrl-C before the session starts ends the launcher as it ended the
    # bash: by the signal, with no traceback.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    # Every line is written as the bash wrote it, UTF-8 whatever the locale,
    # and a byte the prompt file holds goes out as that byte.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="surrogateescape")
    try:
        status = launch(argv)
        sys.stdout.flush()
        return status
    except PrintSignalled as sig:
        die_by_signal(sig.signum)
    except Refused as exc:
        say(f"launch: {exc}")
        stopped = os.environ.get(RESTARTING, "")
        if stopped == "fresh" or stopped.startswith("fresh:"):
            # A bare "fresh" is an older launcher's with no job beside it;
            # launch() has carried any job onto the flag.
            job = stopped.partition(":")[2]
            # fabric-fresh refuses a session the launcher did not start ("use /clear"), so the
            # route out of a bare shell is fabric-resume, then fabric-fresh inside the session it opens.
            then = (f"run fabric-resume, and inside the session it opens run fabric-fresh --job {job}, which brings job {job} fresh"
                    if job else "run fabric-resume, and inside the session it opens run /clear")
            kept = keep_fresh_intent(stopped)
            if kept:
                say("launch: RESTART NOT COMPLETED: the session that finished its job was not brought back fresh; the "
                    "refusal above stopped its relaunch, and this pane is at the account's shell. Fix what it names, "
                    f"then fabric-resume. {kept}")
            else:
                say("launch: RESTART NOT COMPLETED: the session that finished its job was not brought back fresh; the "
                    f"refusal above stopped its relaunch, and this pane is at the account's shell. Fix what it names, "
                    f"then {then}; fabric-resume alone reopens the finished job's conversation.")
        elif stopped:
            say("launch: RESTART NOT COMPLETED: the session stopped for a restart was not brought back; the refusal "
                "above stopped its relaunch, and this pane is at the account's shell. Fix what it names, then "
                "fabric-resume.")
        return 1
    except BrokenPipeError:
        # `--print | head`: the reader left; bash's echo died of SIGPIPE.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 141


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
