#!/usr/bin/env python3
"""runtime/claude-code/user-settings.py — the fabric's keys in a login's
Claude Code user settings, written by bootstrap.sh on every account.

    user-settings.py <settings.json> [--dry-run]
    user-settings.py --help | -h

Any other argument that begins with "-" is refused (exit 2), never taken
for the path.

User scope reaches every session of the login whatever directory it is
launched from, so this is where a setting the fabric wants on every
agent goes. Every other key is kept as read. Prints one line in the
installer's shape (`+` written, `=` already current, `!` refused) and
exits 0; 1 when the file is unreadable, 2 on a usage error.

The keys, and why each is here:

`attribution` {commit "", pr "", sessionUrl false}. Claude Code builds
an attribution reminder from this key and injects it as a system
reminder on the first turn and again after every model switch, outside
any launch prompt — a `--system-prompt-file` does not remove it (read
back on 2.1.276, docs/live-checks/2026-09-18-attribution-reminder-off.md).
With no key set the reminder asks for a `Co-Authored-By:` trailer and a
"Generated with" footer, which policies/ban_generated_by_attribution.sh
refuses after the fact. An empty string hides each (the harness's own
schema: "Empty string hides attribution"), and with both hidden the
harness sends the opposite reminder — do not add attribution lines.
`sessionUrl` false drops the `Claude-Session:` trailer a web or Remote
Control session would add. The guard stays as the fence. The deprecated
`includeCoAuthoredBy` said the same thing; the key replaces it.

`env.DISABLE_AUTOUPDATER` "1": the fleet's Claude Code version is the one
runtime/claude-code/harness.json pins, moved by `fabric-ctl … upgrade
claude` and nothing else. `autoUpdates: false` in ~/.claude.json is NOT
that switch on a native install: the harness honours it only when
`autoUpdatesProtectedForNative` is not true (2.1.282, read from its
binary), and the coordinator's account, native and protected, installed
2.1.282 on its own on 2026-09-24. DISABLE_AUTOUPDATER is checked first,
unconditionally; it stops background updates only — `claude install <v>`,
which the upgrade uses, still works (DISABLE_UPDATES would stop that too).
Every other `env` key is kept as read.

`showThinkingSummaries` true and `verbose` true (the owner, 2026-09-20):
an agent's session is read by the person operating the fleet, not only
by the agent — the thinking summaries and the full tool output are what
lets a stalled or misdirected session be seen for what it is from its
terminal, rather than reconstructed afterwards from a transcript.

`tui` "default": the session draws in the terminal's normal screen, so
the terminal keeps its scrollback and its scrollbar works. Without the
key the harness uses its full-screen renderer on the alternate screen,
which leaves nothing to scroll back through: the coordinator's account,
set by hand with `/tui default`, scrolled; every other account did not.
The person operating the fleet reads a session's history in its
terminal, for the same reason as the two keys above.

`hooks.UserPromptSubmit` freshness.py (the owner, 2026-10-07): on each
prompt, a background `git fetch` of the session's working copy when its
last fetch is over ten minutes old, and one line to the model when the
checkout lacks commits of origin's default branch, said once per change.

`hooks.SubagentStart` session-start.py (j1615, 2026-12-22): a dispatched
worker is given its working copy's AGENTS.md, which Claude Code never
loads (ADR-054 rule 11). Here, not in a project's settings: a session
reads project settings from its own root's .claude/ only, so the entry
#915 put in agent-fabric's and the workspace's reached no session rooted
in a managed project's copy (read back on 2.1.332; ADR-054, A 2026-12-22,
has the measurement). Those two
entries are removed in the same change (the committed one arrives with
the pull, the workspace's rendered copy is dropped by bootstrap's
merge): a different command string is not merged by the harness, and
both would have run.

`statusLine`: the fabric's status line (hooks/statusline.sh: harness
version, model, effort, agent@host, pull request, working copy, branch),
at user scope so it shows wherever a session starts. The workspace's
.claude/settings.json carries it too, but a session started inside a
working copy reads that project's settings, not the workspace's, and
two new agents launched in a clone had none (the owner, 2026-10-07).
The fabric's always: a status line of another command is replaced.

`permissions.allow`: `Bash(<name> *)` for every command in
runtime/claude-code/commands.json — the fabric's own commands, which
bootstrap links into ~/.local/bin (the owner, 2026-09-26: no approval
for any fabric script or executable). A narrow rule, one command name
each — never one in its `not_allowed`, a wrapper that runs another
command — because in auto mode a narrow Bash rule is resolved before the
classifier while a broad one, or one naming Monitor, is set aside; a
Monitor follows the Bash rules. Every other rule the account allows,
denies or asks is kept as read, and an `ask` rule still wins.
Each `tools_allowed` name in commands.json (the fabric-memory MCP tools)
is allowed as it is, so a session in plan or default mode does not ask
for the memory lookup it is told to make.
`permissions.ask`: `Bash(<prefix> *)` for every `also_asked` prefix in
commands.json (moli serve), added beside the account's own ask rules.

The `fabric` dispatcher (ADR-068 rule 6): never `Bash(fabric *)`, which would carry an approval for
fabric-lease and fabric-secret-run. Each form is derived from the table's `fabric` section and `not_allowed`:
`Bash(fabric <noun> *)` for a noun whose own command is allowed, with an ask rule `Bash(fabric <noun> <verb> *)`
over it for a verb whose command is not; `Bash(fabric <noun> <verb> *)` per allowed verb otherwise; the exact
rules `Bash(fabric)` and `Bash(fabric help)`. Granted only where ~/.local/bin/fabric is this checkout's
bin/fabric, like every command. Every allow or ask rule that starts `Bash(fabric ` is the writer's: one the table
no longer yields is dropped on the next run.

`permissions.deny` "RemoteTrigger" and `permissions.ask` "Artifact" (the
owner, 2026-12-07, "go on" on j1331; Claude Code 2.1.332's outward tools,
OUTWARD_TOOLS below). RemoteTrigger creates cloud scheduled agents, which
run as no Linux login, and the login is the agent. Artifact publishes a
page to claude.ai and its own description tells the model to publish
without being asked; an ask rule still wins in auto mode, so a page goes
out only when the person at the keyboard approves. Written if absent,
never duplicated, and a file lacking one is not settled; the account's
other deny and ask rules stay as read. An account's own allow rule naming
either tool is kept as read: deny and ask win over allow in Claude Code.
ListAgents is left alone (it only lists); SendMessage cannot be denied,
because a session resumes its own subagents with it.

`permissions.defaultMode` "auto" (the owner, 2026-09-26): every agent's
session starts in auto mode. Eight accounts provisioned by hand had no
mode and started in the default one, asking for what the classifier
would allow; the allow rules above assume auto.

`permissions.additionalDirectories` (the owner, 2026-12-08): `~/projects`,
`~/drain-wc` and the launcher's scratch root (`~/agent-fabric-tmp`). Only the
launch directory is a working directory, so a session that moved into a job
worktree under ~/projects, a drain checkout under ~/drain-wc, or its scratch
was asked for folder access. Each is written as its real path: Claude Code
takes a working directory as written and follows no link at it. Only a
directory that exists at write time is written, because whether the harness
tolerates a missing entry is not read back; one created later is added by the
next run. Add-only: an entry the account already has, the fabric's or its
own, stays in its order and is never duplicated, and an entry the fabric
later stops wanting stays in the file too. A value that is not a list of
strings is refused (`!`, the file left untouched), like a malformed
`hooks` value: replacing it would drop the account's own directory without
a word. `~/drain-wc` is the owner's place for drain checkouts (the
2026-12-07 drain), named here, not made by any tool.

`autoMode` (the owner, 2026-10-01): what the auto-mode classifier is told
about the fleet, from policies/auto-mode.json. A login's own wizard
(/auto-mode-setup) saw one project's transcripts and proposed a picture
true of that project alone — that project private, so confidential
material "is fine to push", on a login that also pushes to agent-fabric,
which is public. The classifier reads `autoMode` from user and managed settings
only, never a project's .claude/ (the harness's own docs), so user scope
is where the fleet's picture goes. `environment` is Claude Code's own
list (`claude auto-mode defaults`, from the pinned harness) with each
slot the policy names replaced: a "$defaults" plus the fleet's entries
would leave the built-in "Organization: None configured" beside the
fleet's own. When the defaults cannot be read, an existing `autoMode` is
kept as it is and the line says so. `allow`, `soft_deny` and `hard_deny`
are "$defaults" plus the policy's. `skillOverrides.auto-mode-setup`
"off": the wizard would write a login's own `autoMode` over the fleet's.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

# python3 -OO strips docstrings; the usage must survive it.
USAGE = (__doc__ or "user-settings.py <settings.json> [--dry-run]").strip()
ATTRIBUTION = {"commit": "", "pr": "", "sessionUrl": False}
TOP_LEVEL = {"showThinkingSummaries": True, "verbose": True, "tui": "default"}
ENV = {"DISABLE_AUTOUPDATER": "1"}
COMMANDS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commands.json")
SKILL_OVERRIDES = {"auto-mode-setup": "off"}
DEFAULTS_TIMEOUT_S = 60
# The launcher's scratch root, repeated from default_tmpdir (tools/fabric/launcher/session.py): importing that module
# loads the whole launcher package, too much for a settings writer. tests/test_user_settings_additional_dirs.py pins
# the two equal.
FABRIC_DIRS = ("projects", "drain-wc", "agent-fabric-tmp")
SLOT = re.compile(r"^\*\*(.+?)\*\*:")


FABRIC_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(FABRIC_ROOT, "tools", "fabric"))
import roots  # noqa: E402

# The `fabric` table is parsed by the package that dispatches it (ADR-068 rule 6: one owner of the table). The package
# is loaded by path, as tools/fabric/cli/fabric.py and the hooks do: it promises nothing on sys.path answers for it.
_CLI = os.path.join(FABRIC_ROOT, "tools", "fabric", "cli")
if "fabric_cli" not in sys.modules:
    _spec = importlib.util.spec_from_file_location("fabric_cli", os.path.join(_CLI, "__init__.py"),
                                                   submodule_search_locations=[_CLI])
    sys.modules["fabric_cli"] = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(sys.modules["fabric_cli"])
from fabric_cli import table  # noqa: E402

STATUS_LINE = {"type": "command",
               "command": f'bash "{os.path.join(FABRIC_ROOT, "runtime", "claude-code", "hooks", "statusline.sh")}"'}

# The fleet's pinned Python (ADR-040 rule 1, A 2026-11-11): a host's own python3 runs only python_pin.py and rule 4's
# list, which the hooks rendered here were never on. The path is literal, as the managed entry's (managed/hook_entry.py):
# a settings file outlives the environment that rendered it, so AGENT_FABRIC_PYTHON is not read into it.
PY = "/usr/local/bin/fabric-python"


def hook_command(script: str) -> str:
    """The command a user-scope hook entry runs: `script` under hooks/ on the pin. Entries are found again by the
    script's name (with_one), SubagentStart's by its path under hooks/ (SESSION_START), so a command rendered on the
    host's python3 is replaced, not kept beside it."""
    return f'{PY} "{os.path.join(FABRIC_ROOT, "runtime", "claude-code", "hooks", script)}"'


# The memory-write check (hooks/memory-write-check.py) at user scope, so
# it runs for every session of the account wherever it was started — a
# memory is the account's, not a project's — without asking each managed
# project to mirror a hook. Identified by its script name, so a moved
# checkout rewrites the path rather than adding a second entry.
MEMORY_CHECK = "memory-write-check.py"


def memory_check_hook() -> dict:
    return {"matcher": "Write|Edit", "hooks": [{
        "type": "command",
        "command": hook_command(MEMORY_CHECK),
        "timeout": 10}]}


# What each session is doing (hooks/session-state.py), at user scope for
# the same reason: every session of the account, wherever it was started,
# keeps its state where the account's control agent reads it (ADR-029
# rule 16). One entry per event, identified by the script's name, so a
# moved checkout rewrites the path rather than adding a second.
SESSION_STATE = "session-state.py"
SESSION_EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PermissionRequest", "Notification",
                  "Stop", "SessionEnd")


def session_state_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(SESSION_STATE),
        "timeout": 5}]}


def hooks_problem(hooks) -> str | None:
    """What makes an account's `hooks` value one this writer refuses, or
    None. One test for both callers: main() refuses on it before anything
    else, with_memory_check() raises on it, and the two cannot drift."""
    # A PostToolUse that is not a list is a mistake in the account's own
    # file: iterating it wrote its keys or characters back as entries.
    # Refused, the file left untouched, like an unreadable one.
    if isinstance(hooks, dict):
        for event in ("PostToolUse", "SubagentStart", "SubagentStop", *SESSION_EVENTS):
            if event in hooks and not isinstance(hooks[event], list):
                return f"hooks.{event} is not a list"
    return None


def with_memory_check(hooks: dict) -> dict:
    """`hooks` with exactly one memory-check entry, the current one; every
    other entry kept as it was."""
    hooks = dict(hooks) if isinstance(hooks, dict) else {}
    problem = hooks_problem(hooks)
    if problem:
        raise Unreadable(problem)
    post = []
    for e in hooks.get("PostToolUse") or []:
        if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
            post.append(e)                  # not ours to judge: kept as it is
            continue
        # Only the check itself is taken out of an entry: a hook of the
        # account's own that shares the entry stays; an entry left with
        # nothing is dropped.
        kept = [h for h in e["hooks"] if not (isinstance(h, dict) and MEMORY_CHECK in str(h.get("command", "")))]
        if len(kept) == len(e["hooks"]):
            post.append(e)
        elif kept:
            post.append({**e, "hooks": kept})
    hooks["PostToolUse"] = post + [memory_check_hook()]
    return hooks


def with_session_state(hooks: dict) -> dict:
    """`hooks` with exactly one session-state entry per event, the current
    one; every other entry kept as it was."""
    hooks = dict(hooks) if isinstance(hooks, dict) else {}
    problem = hooks_problem(hooks)
    if problem:
        raise Unreadable(problem)
    for event in SESSION_EVENTS:
        kept = []
        for e in hooks.get(event) or []:
            if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
                kept.append(e)
                continue
            mine = [h for h in e["hooks"] if not (isinstance(h, dict) and SESSION_STATE in str(h.get("command", "")))]
            if len(mine) == len(e["hooks"]):
                kept.append(e)
            elif mine:
                kept.append({**e, "hooks": mine})
        hooks[event] = kept + [session_state_hook()]
    return hooks


# The working copy's freshness (hooks/freshness.py), at user scope so every
# session of the account, in any working copy, fetches in the background
# and is told when its checkout lacks commits of origin's default branch
# (the owner, 2026-10-07). One UserPromptSubmit entry, by script name.
FRESHNESS = "freshness.py"


def freshness_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(FRESHNESS),
        "timeout": 15}]}


def with_freshness(hooks: dict) -> dict:
    """`hooks` with exactly one freshness entry on UserPromptSubmit, the
    current one; every other entry kept as it was."""
    hooks = dict(hooks) if isinstance(hooks, dict) else {}
    kept = []
    for e in hooks.get("UserPromptSubmit") or []:
        if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
            kept.append(e)
            continue
        mine = [h for h in e["hooks"] if not (isinstance(h, dict) and FRESHNESS in str(h.get("command", "")))]
        if len(mine) == len(e["hooks"]):
            kept.append(e)
        elif mine:
            kept.append({**e, "hooks": mine})
    hooks["UserPromptSubmit"] = kept + [freshness_hook()]
    return hooks


# A reply that states a pull request's status carries its commit counts
# (hooks/pr-counts.py), at user scope so every session of the account is
# held to it (the owner, 2026-10-08). One Stop entry, by script name.
PR_COUNTS = "pr-counts.py"


def pr_counts_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(PR_COUNTS),
        "timeout": 5}]}


# A session about to go idle without an inbox watch is sent back once to
# arm it (hooks/watch-on-stop.py, 2026-10-11). One Stop entry, by script name.
WATCH_ON_STOP = "watch-on-stop.py"


def watch_on_stop_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(WATCH_ON_STOP),
        "timeout": 5}]}


# The same question mid-turn: after any tool call, a session whose watch is down is told once per spell to arm it
# (hooks/watch-nudge.py, j1090, 2026-11-24). It refuses nothing. One PostToolUse entry for every tool, by script name.
WATCH_NUDGE = "watch-nudge.py"


def watch_nudge_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(WATCH_NUDGE),
        "timeout": 5}]}


# One ledger row per subagent run (hooks/subagent-ledger.py), at user scope
# so every dispatch of the account is counted wherever its session started:
# the subagent's transcript is the only source of its usage (review
# economics P1, 2026-10-14). One SubagentStop entry, by script name.
SUBAGENT_LEDGER = "subagent-ledger.py"


def subagent_ledger_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(SUBAGENT_LEDGER),
        "timeout": 10}]}


# A dispatched worker's AGENTS.md (hooks/session-start.py in its SubagentStart mode, ADR-054 rule 11), at user scope
# so every session of the account gives it, in whichever working copy it was started (j1615). One SubagentStart
# entry, found by the script's path under hooks/, not its bare name: session-start.py is a common name, and an
# account's own hook of that name is kept (review of #927, F2). The script is called directly, as every user-scope
# hook is, not through session-start.sh, whose export of AGENT_FABRIC_ROOT and pin check this mode does not need: it
# finds its checkout from its own path, and the pin is the path every user-scope hook already runs.
SESSION_START = "/runtime/claude-code/hooks/session-start.py"


def subagent_start_hook() -> dict:
    return {"hooks": [{
        "type": "command",
        "command": hook_command(os.path.basename(SESSION_START)),
        "timeout": 15}]}


def with_one(hooks: dict, event: str, script: str, entry: dict) -> dict:
    """`hooks` with exactly one entry for `script` on `event`, the current
    one; every other entry kept as it was."""
    hooks = dict(hooks) if isinstance(hooks, dict) else {}
    kept = []
    for e in hooks.get(event) or []:
        if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
            kept.append(e)
            continue
        mine = [h for h in e["hooks"] if not (isinstance(h, dict) and script in str(h.get("command", "")))]
        if len(mine) == len(e["hooks"]):
            kept.append(e)
        elif mine:
            kept.append({**e, "hooks": mine})
    hooks[event] = kept + [entry]
    return hooks


def with_fabric_hooks(hooks: dict) -> dict:
    hooks = with_one(with_freshness(with_session_state(with_memory_check(hooks))), "Stop", PR_COUNTS, pr_counts_hook())
    hooks = with_one(hooks, "Stop", WATCH_ON_STOP, watch_on_stop_hook())
    hooks = with_one(hooks, "PostToolUse", WATCH_NUDGE, watch_nudge_hook())
    hooks = with_one(hooks, "SubagentStart", SESSION_START, subagent_start_hook())
    return with_one(hooks, "SubagentStop", SUBAGENT_LEDGER, subagent_ledger_hook())


# The environment override is for a test, which must never write the
# checkout's own policy (re-review of #74). Otherwise the policy is
# instance data (ADR-045 §5 rule 2), read from the operator's tree
# (AGENT_FABRIC_OPERATOR, else the login's operator clone) through roots.
AUTO_MODE_POLICY = os.environ.get("AGENT_FABRIC_AUTO_MODE_POLICY") or roots.policy("auto-mode.json")


def auto_mode_defaults() -> dict | None:
    """Claude Code's built-in auto-mode lists, from the pinned harness in
    ~/.local/bin (else the one on PATH), or
    None when it cannot say (no claude, a timeout, an answer that is not
    the expected object)."""
    # ~/.local/bin first: that is the pinned harness, the one `fabric-ctl …
    # upgrade claude` installs and verifies there (tools/fabric/control/ops/),
    # and bootstrap runs from an account's control daemon too, whose PATH
    # need not carry it. PATH only when there is none there.
    native = os.path.join(local_bin(), "claude")
    claude = (os.environ.get("AGENT_FABRIC_CLAUDE") or (native if os.access(native, os.X_OK) else None)
              or shutil.which("claude"))
    if not claude:
        return None
    try:
        r = subprocess.run([claude, "auto-mode", "defaults"], capture_output=True, text=True,
                           timeout=DEFAULTS_TIMEOUT_S, stdin=subprocess.DEVNULL)
        doc = json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("environment"), list):
        return None
    return doc


class BadPolicy(Exception):
    """policies/auto-mode.json is not what the writer reads: refused."""


POLICY_KEYS = {"_comment", "environment", "allow", "soft_deny", "hard_deny"}


def read_policy() -> dict:
    """The policy, its shape checked: a misspelled key would vanish and a
    string where a list belongs would be spread into one rule per
    character, so either is refused (review of #74)."""
    try:
        with open(AUTO_MODE_POLICY, encoding="utf-8") as fh:
            policy = json.load(fh)
    except (OSError, ValueError) as exc:
        raise BadPolicy(f"{AUTO_MODE_POLICY}: {exc}") from exc
    if not isinstance(policy, dict):
        raise BadPolicy(f"{AUTO_MODE_POLICY}: not a JSON object")
    unknown = sorted(set(policy) - POLICY_KEYS)
    if unknown:
        raise BadPolicy(f"{AUTO_MODE_POLICY}: unknown key(s) {', '.join(unknown)}")
    env = policy.get("environment", {})
    if not isinstance(env, dict) or not all(isinstance(k, str) and isinstance(v, str) and v.strip()
                                            for k, v in env.items()):
        raise BadPolicy(f"{AUTO_MODE_POLICY}: environment must map each slot to its text")
    for key in ("allow", "soft_deny", "hard_deny"):
        v = policy.get(key, [])
        if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() and x != "$defaults" for x in v):
            raise BadPolicy(f"{AUTO_MODE_POLICY}: {key} must be a list of rules (the writer adds \"$defaults\")")
    return policy


def auto_mode() -> dict | None:
    """The fleet's `autoMode`, or None when Claude Code's defaults cannot be
    read: an environment composed without them would drop or contradict
    the built-in slots. Raises BadPolicy for a policy it cannot read."""
    policy = read_policy()
    defaults = auto_mode_defaults()
    if defaults is None:
        return None
    ours = {slot: f"**{slot}**: {text}" for slot, text in policy.get("environment", {}).items()}
    environment, placed = [], set()
    for entry in defaults["environment"]:
        m = SLOT.match(entry) if isinstance(entry, str) else None
        slot = m.group(1) if m else None
        if slot in ours:
            environment.append(ours[slot])
            placed.add(slot)
        else:
            environment.append(entry)
    environment += [text for slot, text in ours.items() if slot not in placed]
    out = {"environment": environment}
    for key in ("allow", "soft_deny", "hard_deny"):
        if policy.get(key):
            out[key] = ["$defaults", *policy[key]]
    return out


def local_bin() -> str:
    return os.environ.get("AGENT_FABRIC_LOCAL_BIN") or os.path.join(os.path.expanduser("~"), ".local", "bin")


def is_ours(name: str, rel: str) -> bool:
    return os.path.realpath(os.path.join(local_bin(), name)) == os.path.realpath(os.path.join(FABRIC_ROOT, rel))


FABRIC = "fabric"


def fabric_owned(rule: str) -> bool:
    """A rule of the dispatcher's namespace. `fabric-lease` and the other commands are a different word, so only
    `fabric` followed by a space or the closing parenthesis is ours."""
    return rule == f"Bash({FABRIC})" or rule.startswith(f"Bash({FABRIC} ")


def fabric_forms(doc: dict) -> tuple[list[str], list[str]]:
    """(allow, ask) for `fabric <noun> [<verb>]`, derived from the table and `not_allowed` (ADR-068 rule 6), never the
    broad `Bash(fabric *)`: the dispatcher would carry an approval for fabric-lease and fabric-secret-run. A form is
    never broader than the rule of the command it reaches. Both lists are empty unless ~/.local/bin/fabric is this
    checkout's, the link check every command's rule is under."""
    rel = doc["commands"].get(FABRIC)
    if rel is None or not is_ours(FABRIC, rel):
        return [], []
    blocked = doc.get("not_allowed", {})
    allow, ask = [f"Bash({FABRIC})", f"Bash({FABRIC} help)"], []
    for noun, entry in table.nouns_of(doc).items():
        verbs = entry.get("verbs", {})
        if entry.get("command", "") and entry["command"] not in blocked:
            allow.append(f"Bash({FABRIC} {noun} *)")
            # A narrower ask over the noun's allow: the harness decides ask rules before allow rules.
            ask += [f"Bash({FABRIC} {noun} {verb} *)" for verb, cmd in verbs.items() if cmd in blocked]
        else:
            # No own command, or one that is not_allowed: only the verbs whose own commands are allowed, each by name.
            allow += [f"Bash({FABRIC} {noun} {verb} *)" for verb, cmd in verbs.items() if cmd not in blocked]
    return allow, ask


def rules() -> tuple[list[str], list[str]]:
    """(granted, withheld). A rule is granted only for a name whose
    ~/.local/bin entry IS the fabric's script: a foreign file bootstrap
    refused to replace would otherwise run under the fabric's approval
    (review of #42, 2026-09-26)."""
    with open(COMMANDS, encoding="utf-8") as fh:
        doc = json.load(fh)
    granted, withheld = [], []
    for name, rel in doc["commands"].items():
        if name in doc.get("not_allowed", {}):
            continue
        (granted if is_ours(name, rel) else withheld).append(f"Bash({name} *)")
    granted += fabric_forms(doc)[0]
    # Not the fabric's scripts, so no link to check: an installed tool whose
    # one safe subcommand is allowed (moli fetch reads a page; moli serve
    # opens an unauthenticated CDP port and gets no rule, ADR-051).
    granted += [f"Bash({prefix} *)" for prefix in doc.get("also_allowed", {}) if prefix != "_comment"]
    # A tool that is not a Bash command is allowed by its own name (the fabric's MCP server): in plan or default
    # mode an unnamed tool asks, whatever the classifier would have said in auto.
    granted += [name for name in doc.get("tools_allowed", {}) if name != "_comment"]
    return granted, withheld


def allow_rules() -> list[str]:
    return rules()[0]


def ask_rules() -> list[str]:
    """`Bash(<prefix> *)` for every also_asked prefix: an installed tool's subcommand that must ask
    even in auto mode, where an unnamed command goes to the classifier (moli serve, ADR-051); and the `fabric`
    forms of a not_allowed verb under an allowed noun."""
    with open(COMMANDS, encoding="utf-8") as fh:
        doc = json.load(fh)
    return [f"Bash({prefix} *)" for prefix in doc.get("also_asked", {}) if prefix != "_comment"] + fabric_forms(doc)[1]


# Tools of the harness that reach outside the login, by the permission list that holds them (see the docstring). A tool
# name, not a Bash rule, so fabric_owned() never matches it: the stale-rule sweep of `Bash(fabric ...)` leaves it alone.
OUTWARD_TOOLS = {"RemoteTrigger": "deny", "Artifact": "ask"}


def tool_rules(kind: str) -> list[str]:
    return [tool for tool, k in OUTWARD_TOOLS.items() if k == kind]


def denied(doc: dict) -> list:
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    return perms.get("deny") if isinstance(perms.get("deny"), list) else []


def asked(doc: dict) -> list:
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    return perms.get("ask") if isinstance(perms.get("ask"), list) else []


class Unreadable(Exception):
    """The file exists and is not a JSON object: refused, never overwritten."""


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise Unreadable(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise Unreadable(f"{path}: not a JSON object")
    return data


def save(path: str, data: dict) -> None:
    tmp = f"{path}.agent-fabric.tmp"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def allowed(doc: dict) -> list:
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    return perms.get("allow") if isinstance(perms.get("allow"), list) else []


def extra_dirs(doc: dict) -> list:
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    return perms.get("additionalDirectories") if isinstance(perms.get("additionalDirectories"), list) else []


def wanted_dirs() -> list[str]:
    home = os.environ.get("HOME") or os.path.expanduser("~")
    real = (os.path.realpath(os.path.join(home, d)) for d in FABRIC_DIRS if os.path.isdir(os.path.join(home, d)))
    return list(dict.fromkeys(real))


def dirs_problem(doc: dict) -> str | None:
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    if "additionalDirectories" not in perms:
        return None
    value = perms["additionalDirectories"]
    if not isinstance(value, list) or not all(isinstance(d, str) for d in value):
        return "permissions.additionalDirectories is not a list of paths"
    return None


def settled(doc: dict, auto: dict | None) -> bool:
    current = doc.get("attribution") if isinstance(doc.get("attribution"), dict) else {}
    overrides = doc.get("skillOverrides") if isinstance(doc.get("skillOverrides"), dict) else {}
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    return (all(current.get(k) == v for k, v in ATTRIBUTION.items())
            and perms.get("defaultMode") == "auto"
            and all(d in extra_dirs(doc) for d in wanted_dirs())
            and all(r in allowed(doc) for r in allow_rules())
            and all(r in asked(doc) for r in ask_rules() + tool_rules("ask"))
            and all(r in denied(doc) for r in tool_rules("deny"))
            and not any(r in allowed(doc) for r in rules()[1])
            and not any(fabric_owned(r) and r not in allow_rules() for r in allowed(doc))
            and not any(fabric_owned(r) and r not in ask_rules() for r in asked(doc))
            and "includeCoAuthoredBy" not in doc
            and all(doc.get(k) == v for k, v in TOP_LEVEL.items())
            and doc.get("statusLine") == STATUS_LINE
            and doc.get("hooks") == with_fabric_hooks(doc.get("hooks"))
            and isinstance(doc.get("env"), dict) and all(doc["env"].get(k) == v for k, v in ENV.items())
            and all(overrides.get(k) == v for k, v in SKILL_OVERRIDES.items())
            and (auto is None or doc.get("autoMode") == auto))


def main(argv: list[str]) -> int:
    if any(a in ("-h", "--help") for a in argv):
        print(USAGE)
        return 0
    args = [a for a in argv if a != "--dry-run"]
    dry = "--dry-run" in argv
    # An unknown flag is refused, never taken for the path: `--help` once
    # wrote the fabric's keys to a file of that name in the caller's cwd.
    if len(args) != 1 or args[0].startswith("-"):
        refused = [a for a in args if a.startswith("-")]
        if refused:
            print(f"  !  {refused[0]}: not an option and not a path", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    path = args[0]
    try:
        doc = load(path)
    except Unreadable as exc:
        # One line in the installer's shape, so bootstrap can count the
        # account as NOT settled instead of reading an empty stdout as
        # "unchanged" — a traceback did exactly that.
        print(f"  !  {exc} — fabric user settings NOT written", file=sys.stderr)
        return 1
    # Checked here, once, before settled() and the dry run: a malformed
    # hooks value must refuse the same way whatever else is unsettled,
    # and a dry run must report what the real run would do.
    problem = hooks_problem(doc.get("hooks")) or dirs_problem(doc)
    if problem:
        print(f"  !  {path}: {problem} — fabric user settings NOT written", file=sys.stderr)
        return 1
    try:
        auto = auto_mode()
    except BadPolicy as exc:
        print(f"  !  {exc} — fabric user settings NOT written", file=sys.stderr)
        return 1
    try:
        rules(), ask_rules()
    except table.TableError as exc:
        print(f"  !  {exc} — fabric user settings NOT written", file=sys.stderr)
        return 1
    if auto is None:
        # The rest is still written; autoMode stays as it was, and says so.
        print(f"  !  {path}: Claude Code's auto-mode defaults could not be read (claude auto-mode defaults) — "
              "autoMode left as it is", file=sys.stderr)
    if settled(doc, auto):
        print(f"  =  {path} fabric user settings")
        return 0
    if dry:
        print(f"  +  {path} fabric user settings (would write)")
        return 0
    current = doc.get("attribution") if isinstance(doc.get("attribution"), dict) else {}
    doc["attribution"] = {**current, **ATTRIBUTION}
    doc.pop("includeCoAuthoredBy", None)
    doc.update(TOP_LEVEL)
    doc["statusLine"] = STATUS_LINE
    env = doc.get("env") if isinstance(doc.get("env"), dict) else {}
    doc["env"] = {**env, **ENV}
    perms = doc.get("permissions") if isinstance(doc.get("permissions"), dict) else {}
    granted, withheld = rules()
    # The `fabric` namespace is owned whole: a rule in it that the table no longer yields (a verb gone, the link check
    # failing, an older writer's broad rule) is dropped, in allow and in ask alike.
    ours_ask = ask_rules()
    perms["allow"] = ([r for r in allowed(doc) if r not in withheld and not (fabric_owned(r) and r not in granted)]
                      + [r for r in granted if r not in allowed(doc)])
    perms["ask"] = ([r for r in asked(doc) if not (fabric_owned(r) and r not in ours_ask)]
                    + [r for r in ours_ask + tool_rules("ask") if r not in asked(doc)])
    perms["deny"] = denied(doc) + [r for r in tool_rules("deny") if r not in denied(doc)]
    perms["additionalDirectories"] = extra_dirs(doc) + [d for d in wanted_dirs() if d not in extra_dirs(doc)]
    perms["defaultMode"] = "auto"
    doc["permissions"] = perms
    doc["hooks"] = with_fabric_hooks(doc.get("hooks"))
    overrides = doc.get("skillOverrides") if isinstance(doc.get("skillOverrides"), dict) else {}
    doc["skillOverrides"] = {**overrides, **SKILL_OVERRIDES}
    if auto is not None:
        doc["autoMode"] = auto
    save(path, doc)
    print(f"  +  {path} fabric user settings")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
