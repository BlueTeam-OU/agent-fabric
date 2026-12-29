#!/usr/bin/env python3
"""tools/fabric/bootstrap.py — make agent-fabric's workspace instructions
available to a Claude Code session launched from the parent projects/
directory, for THIS account. Ported from runtime/claude-code/bootstrap.sh
(ADR-040 §5), which is now its shim; tests/test_bootstrap_cli.py is the
parity oracle, tests/test_bootstrap_internals.py holds what it cannot see.

Writes, idempotently, and only machine-local files:
  <projects>/CLAUDE.md               3 lines; imports agent-fabric/CLAUDE.md
  <projects>/.claude/settings.json   hooks + status line pointing at agent-fabric
  (removes ~/.claude/commands/role.md if an earlier bootstrap installed it:
   /role is retired — a role is bound from the shell, fabric-role)
  ~/.claude/agents/{code-*,code-review}.md
                                     the capability-class agent files, from runtime/claude-code/agents/,
                                     via install_agent_files.py (the review pin, merged for this login)
  ~/.claude/hooks/review-bash-guard.{py,sh}
                                     the Bash fence subagent-clone-guard applies to a class
                                     dispatched without a worktree, and its shim
  ~/.claude/settings.json            the fabric's user-scope keys (runtime/claude-code/user-settings.py):
                                     attribution commit "", pr "", sessionUrl false — the harness's
                                     Co-Authored-By/Generated-with reminder off at its source —
                                     showThinkingSummaries and verbose on, tui default, the
                                     memory-write check hook (PostToolUse), env DISABLE_AUTOUPDATER,
                                     permissions (the fabric's commands allowed, auto mode), autoMode
                                     from policies/auto-mode.json and the auto-mode wizard off;
                                     every other key kept
  ~/.claude/skills/subagent-dispatch/SKILL.md
  ~/.claude/skills/fabric-decisions/SKILL.md
  ~/.claude/skills/branch-hygiene/SKILL.md
  ~/.claude/skills/agent-jobs/SKILL.md
  ~/.claude/skills/own-secrets/SKILL.md
  ~/.claude/skills/moli-web/SKILL.md
  ~/.claude/skills/gzcoord-send/SKILL.md, gzcoord-receive/SKILL.md
  ~/.claude/skills/repo-lifecycle/SKILL.md
  ~/.claude/skills/pull-requests/SKILL.md
  ~/.claude/skills/skill-creator/    the whole vendored tree (TREE_SKILLS), for the
                                     fabric-coordinator and architect-cto roles only
                                     the dispatch policy as a loadable skill, from policies/
  ~/.local/bin/<name>                every command a session runs, by name
                                     (runtime/claude-code/commands.json)
  <completions>/fabric-ctl           a link to tools/fabric/control/completion.bash, where
                                     bash-completion loads a user's own on the first <TAB>
  <working copy>/.git/config         core.hooksPath; and, where policies/signing.json names the
                                     copy's repository (agent-fabric ADR-057), gpg.format,
                                     gpg.program and gpg.ssh.program = ~/.local/bin/fabric-sign,
                                     user.signingkey (`fabric-sign key <format> [<policy key>]`), commit.gpgsign,
                                     written only when `fabric-sign ready <format> [<policy key>]` passes
                                     (a copy already on them is not asked);
                                     a notes.rewriteRef naming refs/notes/fabric-ots removed
  <units>/agent-fabric-agentd.service
                                     the control agent (runtime/control/), enabled and started
                                     in this account's user manager when one is running; its
                                     ExecStart runs the pinned Python on
                                     tools/fabric/control/agentd.py (agentd_unit.py)
  <units>/agent-fabric-state-backup.{service,timer}
                                     the login's daily working-state backup (runtime/control/;
                                     j179): the timer enabled and started in this account's
                                     user manager when one is running
  <units>/agent-fabric-tidy.{service,timer}
                                     the login's daily removal of build output no open job
                                     holds (fabric-jobs tidy; j439), the timer enabled likewise
  <units>/agent-fabric-idle-sweep.{service,timer}
                                     the login's removal, every 15 minutes, of build output
                                     nobody is using, open jobs or not (fabric-jobs tidy
                                     --idle; j250), the timer enabled likewise
  <units>/agent-fabric-harness.service
                                     the account's FleetDeck server and its session pane
                                     (FleetDeck part 2), enabled and started likewise; inactive
                                     where install_fleetdeck.py put no binary, and never
                                     restarted by bootstrap (its stop ends the session)
  <units>/gzcoord-relay.service      ONLY on the account whose workspace hosts the relay
                                     ($PROJECTS/.gzcoord/venv exists): the relay as a unit
  <units>/agent-fabric-relay-backup.{service,timer}
                                     ONLY on that same account: the relay database's copy to
                                     Proton Drive every 6 h (fabric-secrets relay backup;
                                     agent-fabric ADR-034 §7), the timer enabled likewise
  <units>/agent-fabric-drain.{service,timer}
  <units>/agent-fabric-scheduled-red.{service,timer}
  <units>/agent-fabric-deaf-alarm.{service,timer}
  <units>/agent-fabric-disk-alarm.{service,timer}
                                     ONLY on an account bound to fabric-coordinator: the weekly
                                     collection of undrained memory (fabric-drain-due; ADR-034 §7),
                                     the daily read of the stripped nightly's scheduled run
                                     (scheduled_red.py; j109) and the 5-minute look for sessions
                                     idle with no inbox watch (deaf_alarm.py; j188) and the 5-minute look for accounts whose home's disk is under 10% free (disk_alarm.py; j206), the timers enabled likewise; on any
                                     other role the fabric's own copies are disabled and removed
  ~/.cache/agent-fabric/langid/venv/ the language detector (pycld2) for the control agent's
                                     script op (runtime/langid/), best effort
  (removes ~/.config/agent-fabric/secrets-source, the fabric's own leftover; the Doppler CLI and its config stay, a project may use them:
   Doppler is retired, ADR-038)
  <state>/agents/<login>/store-trust-base.done
                                     ADR-042's migration, once: every store this account holds then
                                     (its own, its children's mirrors) trusts the head it holds
                                     (secret_store.py trust-base --store DIR)
where <units> is $XDG_CONFIG_HOME/systemd/user, else ~/.config/systemd/user,
and <completions> is two directories, linked in this order, one when they
coincide: where bash-completion looks in this environment (the first
':'-separated entry of $BASH_COMPLETION_USER_DIR, plus /completions, when that
is set, else $XDG_DATA_HOME/bash-completion/completions), then always
~/.local/share/bash-completion/completions, where a run without those
variables looks.

Nothing here names an agent: the hooks ask the OS who is running at
session start. Nothing here makes projects/ a git repository. A managed
project keeps its own CLAUDE.md and .claude/ for sessions launched inside
it. Re-running refreshes only what differs.

The projects directory defaults to the parent of this checkout — the
layout agent-fabric assumes is projects/agent-fabric beside the working
copies it manages.

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):

  argv         [--projects DIR] [--dry-run], in any order. Anything else:
               "bootstrap: unknown argument X" on stderr, nothing on
               stdout, exit 2. --projects naming no directory, or with no
               value: one line on stderr, nothing on stdout, exit 1.
  environment  HOME; CLAUDE_CONFIG_DIR (else ~/.claude for the agent
               files, the guard, the user settings and the skills; the
               trust goes to its .claude.json, else ~/.claude.json);
               XDG_CONFIG_HOME (the systemd user units); XDG_RUNTIME_DIR
               (the user manager's bus; set to /run/user/<uid> for the
               children when unset, outside a dry run);
               AGENT_FABRIC_LOCAL_BIN (else ~/.local/bin);
               BASH_COMPLETION_USER_DIR (split on ':'), XDG_DATA_HOME
               (<completions>);
               AGENT_FABRIC_DEFER_AGENTD_RESTART (non-empty: a changed
               control-agent unit is not restarted, and the line says so);
               the collation locale (LC_ALL / LC_COLLATE / LANG), which
               orders the working copies as bash's glob did. Everything
               else is passed on to the children as it is.
  stdout       the header "agent-fabric bootstrap for agent <login> —
               projects: <dir>"; one line per thing written or current:
               "  +  path" (written; "(would write)" / "(would link)" in a
               dry run), "  =  path", "  -  path (removed: …)",
               "     (kept the previous file as …)", "  *  unit: state",
               "  !  …" for what could not be done and is not counted
               (the control agent's unit written while the pinned Python
               is not executable is one: "  !  agent-fabric-agentd.service:
               cannot start — …");
               the children's own lines (install_agent_files, user-settings,
               workspace_trust, langid/install.sh, retire-doppler); then
               "bootstrap: C written, S already current[, F NOT written
               (above)]." and "Launch from <dir>: cd "<dir>" && claude
               — the session starts as <login>."
  stderr       the refusals counted as NOT written ("  !  <link> is not a
               link this fabric made …", "  !  <link>: could not link",
               "  !  runtime/claude-code/commands.json unreadable …",
               "  !  <working copy>: <why> …", "  !  agent-fabric-agentd:
               <why> — the unit left as it is"), the children's own, and the
               line a stopped run ends with ("bootstrap: …").
  exit         0 when the run reached its summary, NOT-written lines
               included; 2 a bad argument; 1 --projects names no
               directory, a file the run must write cannot be written
               (install's word: "bootstrap: install: …"), or the workspace
               settings are not a JSON object; 127 git missing, at the first
               write;
               install_agent_files' own non-zero status (nothing after the
               agent files ran); git's own status when a hooksPath cannot be
               set.
  writes       the list above, with mode 644 (the user settings and
               .claude.json keep their writers' modes); a person's version
               of a file it replaces, every time it differs from what the
               fabric last wrote there, under the first free
               <file>.before-agent-fabric[.N] with that file's own mode;
               the hash of each file written or found current in
               <state>/agents/<login>/fabric-written.json (and its .lock).
               Nothing under --dry-run but what the children's own dry runs
               leave (none).
  calls        this interpreter: runtime/identity.py,
               runtime/claude-code/user-settings.py <settings> [--dry-run],
               runtime/claude-code/retire-doppler.py [--dry-run],
               tools/fabric/install_agent_files.py
               [--dry-run]; bash runtime/langid/install.sh [--dry-run];
               bin/fabric-sign key|ready <format> [<policy key>] (key once
               per format and policy key, for every copy the signing policy
               covers; ready once per format and policy key, only in a real
               run, only for a covered copy not yet current); neither writes git configuration, and
               ready ssh may list the key's keygrip in gpg-agent's sshcontrol;
               git (through git.py): config --get / config core.hooksPath,
               config --local for the signing settings,
               rev-parse --is-inside-work-tree; systemctl --user
               daemon-reload | enable [--now] | restart | is-active; curl
               -sf -m 1 http://127.0.0.1:8765/status; ss -Hltnp 'sport =
               :8765'; pgrep -u <uid> -x claude-bridge. In-process:
               workingcopy.resolve, workspace_trust.main.
  relied on    new-agent's worker (runtime/provisioning/new-agent-worker.sh,
               step 7): exit status, the log's last lines on failure; the
               control agent's `upgrade fabric` (tools/fabric/control/upgrade.py):
               exit status, the last line on failure, and the stdout line
               "restart left to the caller"; the control agent's `clone`
               (tools/fabric/control/clone.py): exit status, the last line
               on failure, and the same "restart left to the caller" line;
               the control agent's `drift` op (tools/fabric/control/ops/account_drift.py,
               through tools/fabric/account_drift.py would_change), which runs
               `--dry-run`: exit status, the last line of stderr on failure, and
               the stdout lines "  +  <path> (would write)" and
               "  +  <path> (would link)" (_WOULD);
               moveto's enter: exit status
               only, output discarded, 30 s.

The helpers under runtime/ run on this interpreter, the fleet's pinned
Python, as ADR-040 §5 rule 4 has it for bootstrap's port: the bash ran
them on the host's python3 and stopped with 127 before step 2 without
one. Step 7's venv, the language detector's own environment, is made
with the pin too (#627); when it cannot be made that step says so and
the run carries on.

DELIBERATE DEPARTURES from the bash, each a defect the oracle pinned as the
bash behaved, fixed here with its case changed:
  1. A working copy whose .agent-fabric-project marker names no registered
     project ended the whole run at step 5, silently, exit 1 (workingcopy.py
     failed inside the pid pipeline under pipefail and set -e): every copy
     after it, the trust, the units, langid and Doppler were skipped. Now
     one line on stderr names the working copy and why, it is counted NOT
     written, and the run carries on.
  2. A relay port held by a process ss could not name (no pid in its
     answer, or no ss on the host) ended the run at step 6b, silently, exit
     1 (grep -o failed inside the holder pipeline): the pgrep fallback and
     the "pid unknown" line were never reached, the relay not even
     enabled. Now ss, then pgrep, then "unknown", as intended.
  3. User settings that are not JSON ended the run in the agent files with
     a traceback from runtime/mcp/websearch-locale/install.py (allow- and
     deny-websearch read the file first), before user-settings.py could
     refuse it. install.py now says one line and leaves the file alone
     (exit 0 for allow-websearch and remove, which have nothing to take
     out of a file the harness cannot read either; exit 3, UNUSABLE, for
     set and deny-websearch, which cannot write theirs; an unreadable
     file, mode 000 or a directory, is the same). install_agent_files
     reads 3 as "websearch-locale not configured": it says the line on
     both streams and carries on, so the run reaches user-settings.py's
     own refusal, counted NOT written, on every login. The fabric-memory
     and fabric-review installers (runtime/mcp/*/install.py) answer the same
     file the same way (exit 3, also for mode 000 or a directory), and
     mcp_entry reads it as "not configured". Any other non-zero
     status is a fault and ends the agent files step.
  4. put() re-made a .before-agent-fabric backup each time a fabric file
     carrying no "agent-fabric" marker changed (the guard, three of the
     skills), so the second change replaced the person's original with the
     fabric's own previous file. Now a person's version is kept every time
     it differs from what the fabric last wrote, never over another backup
     and never twice (tools/fabric/fabric_writes.py), as the installer
     does.
  5. The systemd units went to ~/.config/systemd/user whatever
     XDG_CONFIG_HOME said; `systemctl --user` reads $XDG_CONFIG_HOME/
     systemd/user when it is set. Now the units go there.
Unpinned, and smaller: no temporary directory (the merge is in memory);
commands.json unreadable, and workspace settings that are JSON but not an
object, are one line rather than a traceback; install_agent_files is run
by this interpreter rather than through its shim; workingcopy and
workspace_trust run in-process on this interpreter.

Left as they are (reported, not decided here): the exit is 0 when the
summary has NOT-written lines; the agent files, steps 4, 5b and 7 are not
in the counts, and step 5's lines are counted in a dry run; some refusals
go to stdout ("  !  langid", "  !  workspace trust", a relay held) and
others to stderr.
"""
from __future__ import annotations

import json
import locale
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
# The fabric is the one the shim was run from, as the bash found it from its
# own place: abspath keeps the path the shim gave, so a fabric whose tools/
# is a link elsewhere is still itself, not where the link points.
FABRIC_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
import git as gitcmd  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402
import workspace_trust  # noqa: E402
import fabric_writes  # noqa: E402
import agentd_unit  # noqa: E402
import operator_checkout  # noqa: E402
from guards import signing_policy  # noqa: E402

MARKER = b"agent-fabric"
HOOKS_REL = "policies/githooks"
UNIT = "agent-fabric-agentd"
RELAY_UNIT = "gzcoord-relay"
BACKUP_UNIT = "agent-fabric-state-backup"
RELAY_BACKUP_UNIT = "agent-fabric-relay-backup"
TIDY_UNIT = "agent-fabric-tidy"
IDLE_SWEEP_UNIT = "agent-fabric-idle-sweep"
# The timers whose work is the coordinator's: each files a job or a message only a
# coordinator acts on (the drain, a red nightly's fixes to contract, a deaf session, a full disk).
COORDINATOR_UNITS = ("agent-fabric-drain", "agent-fabric-scheduled-red", "agent-fabric-deaf-alarm", "agent-fabric-disk-alarm")
COORDINATOR_ROLE = "fabric-coordinator"
HARNESS_UNIT = "agent-fabric-harness"
RELAY_STATUS = "http://127.0.0.1:8765/status"
# The marker of ADR-042's migration on this account, under its state.
STORE_BASE_MARKER = "store-trust-base.done"
# Ownership is by the hook path SHAPE (…/runtime/claude-code/hooks/…, and
# the GZCoord inbox entry), not by the current root: an entry written by an
# earlier bootstrap from another checkout (a shared path, before an account
# got its own clone) must be replaced, not kept beside the new one. The
# inbox has two shapes: bin/gzcoord-inbox, and the Node shim path that
# earlier bootstraps wrote and the shim's own callers still carry; both stay
# owned, or an installed hook on the old path would sit beside the new one
# and drain the inbox twice.
OWNED = ("/runtime/claude-code/hooks/", "/bin/gzcoord-inbox", "/communication/gzcoord/scripts/inbox.mjs")
HOOKS_DIR = "/runtime/claude-code/hooks/"
# Events the workspace template once registered and no longer does: the fabric's hook on them is removed from a file
# an earlier bootstrap wrote. SubagentStart moved to the user settings (j1615).
RETIRED_EVENTS = ("SubagentStart",)
SKILLS = (("subagent-dispatch", "policies/subagent-dispatch/SKILL.md"),
          ("fabric-decisions", "policies/fabric-decisions/SKILL.md"),
          ("branch-hygiene", "policies/branch-hygiene/SKILL.md"),
          ("agent-jobs", "policies/agent-jobs/SKILL.md"),
          ("own-secrets", "policies/own-secrets/SKILL.md"),
          ("moli-web", "policies/moli-web/SKILL.md"),
          ("repo-lifecycle", "policies/repo-lifecycle/SKILL.md"),
          ("pull-requests", "policies/pull-requests/SKILL.md"),
          ("gzcoord-send", "communication/gzcoord/skills/gzcoord-send/SKILL.md"),
          ("gzcoord-receive", "communication/gzcoord/skills/gzcoord-receive/SKILL.md"))
# Skills that are a directory (SKILL.md beside references/, scripts/ ...) and
# belong to some roles only: (name, source directory, the roles that get the
# whole tree). An account bound to another role, or to none, gets no copy and
# loses one a bootstrap wrote before its role changed. skill-creator is
# Anthropic's, vendored unchanged; it is for writing skills, which only the
# fabric's own authors do.
TREE_SKILLS = (("skill-creator", "policies/skill-creator", ("fabric-coordinator", "architect-cto")),)


class Stop(Exception):
    """The run ends here: the message on stderr, the status as the exit."""

    def __init__(self, rc: int, message: str = "") -> None:
        super().__init__(message)
        self.rc, self.message = rc, message


def say(line: str) -> None:
    print(line, flush=True)


def warn(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def _read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def marked(path: str) -> bool:
    try:
        return MARKER in _read(path)
    except OSError:
        return False


def login() -> str:
    return pwd.getpwuid(os.geteuid()).pw_name


def run_quiet(argv: list[str]) -> int:
    """A host tool whose output nobody reads: its status, 127 when absent."""
    try:
        return subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode
    except OSError:
        return 127


def answer(argv: list[str]) -> str:
    """A host tool's stdout as a command substitution gives it (trailing
    newlines dropped), its stderr and status ignored; "" when absent."""
    try:
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    except OSError:
        return ""
    return r.stdout.decode("utf-8", "surrogateescape").rstrip("\n")


def merge_workspace_settings(template: dict, root: str, existing: object) -> dict:
    """The workspace settings: the template with the root substituted, over
    what the file already has. Only statusLine, env and hooks are taken
    from the template, so its _comment never reaches the file."""
    def sub(v: object) -> object:
        if isinstance(v, str):
            return v.replace("$AGENT_FABRIC_ROOT", root)
        if isinstance(v, list):
            return [sub(x) for x in v]
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        return v
    tpl = sub(template)
    # Merge over an existing workspace settings file: keep everything it has,
    # add or refresh only the entries agent-fabric owns (OWNED says by what).
    doc = existing or {}
    if not isinstance(doc, dict):
        raise ValueError("not a JSON object")
    doc["statusLine"] = tpl["statusLine"]
    # env: the template's keys are set, an existing file's other keys kept.
    if tpl.get("env"):
        env = doc.get("env") if isinstance(doc.get("env"), dict) else {}
        env.update(tpl["env"])
        doc["env"] = env
    hooks = doc.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("its hooks are not an object")
    for event, groups in tpl["hooks"].items():
        kept = [g for g in hooks.get(event, []) if not any(o in json.dumps(g) for o in OWNED)]
        hooks[event] = kept + groups
    # An event the template stopped registering loses the fabric's hook too: SubagentStart moved to the user settings
    # (j1615), and an entry left here would run beside that one for a session rooted at the workspace. Only the events
    # named as retired, and only a hook whose command runs a script of hooks/, hook by hook: OWNED's other substrings
    # also match a command of the account's own (~/.local/bin/gzcoord-inbox), and a group can hold the account's hook
    # beside the fabric's (review of #927, F1).
    for event in RETIRED_EVENTS:
        groups = hooks.get(event)
        if event in tpl["hooks"] or not isinstance(groups, list):
            continue
        kept = []
        for g in groups:
            if not isinstance(g, dict) or not isinstance(g.get("hooks"), list):
                kept.append(g)
                continue
            mine = [h for h in g["hooks"] if not (isinstance(h, dict) and HOOKS_DIR in str(h.get("command", "")))]
            if len(mine) == len(g["hooks"]):
                kept.append(g)
            elif mine:
                kept.append({**g, "hooks": mine})
        if kept:
            hooks[event] = kept
        else:
            del hooks[event]
    return doc


def glob_order(names: list[str]) -> list[str]:
    """bash's `"$PROJECTS"/*/` order: each name with its slash, collated by
    the locale (in C, "alpha-wt/" before "alpha/")."""
    try:
        locale.setlocale(locale.LC_COLLATE, "")
    except locale.Error:
        pass
    return sorted(names, key=lambda n: locale.strxfrm(n + "/"))


def relay_holder(uid: int) -> str:
    """The pid holding the relay's port, or "" when nothing names it."""
    # ss is not in the host contract (iproute2 is absent on a minimal image): fall back to the process name.
    m = re.search(r"pid=([0-9]*)", answer(["ss", "-Hltnp", "sport = :8765"]))
    holder = m.group(1) if m else ""
    if not holder:
        holder = answer(["pgrep", "-u", str(uid), "-x", "claude-bridge"]).split("\n", 1)[0]
    return holder


class Bootstrap:
    def __init__(self, projects: str, dry_run: bool, root: str = FABRIC_ROOT) -> None:
        self.root, self.projects, self.dry_run = root, projects, dry_run
        self.home = os.environ.get("HOME") or os.path.expanduser("~")
        self.claude_home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(self.home, ".claude")
        self.units = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(self.home, ".config"),
                                  "systemd", "user")
        self.changed = self.same = self.failed = 0
        self.git_missing_said = False

    def src(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    # --- writing ---------------------------------------------------------

    def put(self, dest: str, content: bytes) -> None:
        if os.path.isfile(dest) and _read(dest) == content:
            self.same += 1
            say(f"  =  {dest}")
            if not self.dry_run:
                fabric_writes.record(dest, content)
            return
        if self.dry_run:
            say(f"  +  {dest} (would write)")
            return
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            # A person's version is kept, every time it differs from what the
            # fabric last wrote, under a name of its own (fabric_writes says
            # why each simpler rule lost a file).
            backup = fabric_writes.keep_person_version(dest)
            if backup:
                say(f"     (kept the previous file as {backup})")
            # install(1) replaced the destination rather than writing
            # through it; a rename does the same, and never leaves a
            # half-written file for a session starting at that moment.
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix=".bootstrap-")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(content)
                os.chmod(tmp, 0o644)
                os.replace(tmp, dest)
            except BaseException:
                os.unlink(tmp)
                raise
        except OSError as e:
            raise Stop(1, f"bootstrap: install: cannot write {dest}: {e.strerror or e}") from None
        fabric_writes.record(dest, content)
        self.changed += 1
        say(f"  +  {dest}")

    def put_file(self, dest: str, rel: str) -> None:
        try:
            content = _read(self.src(rel))
        except OSError as e:
            raise Stop(1, f"bootstrap: install: cannot read {self.src(rel)}: {e.strerror or e}") from None
        self.put(dest, content)

    # --- the children ----------------------------------------------------

    def python3(self, script: str, *args: str, capture: bool = False) -> tuple[int, str]:
        """A helper under runtime/, on this interpreter, the fleet's pin."""
        try:
            r = subprocess.run([sys.executable, self.src(script), *args], check=False,
                               stdout=subprocess.PIPE if capture else None)
        except OSError:
            return 127, ""
        out = r.stdout.decode("utf-8", "surrogateescape").rstrip("\n") if capture else ""
        return r.returncode, out

    def identity(self) -> str:
        # A command substitution: whatever it printed, failed or not.
        return self.python3("runtime/identity.py", capture=True)[1]

    def git_get(self, repo: str, key: str) -> str | None:
        try:
            r = gitcmd.run(repo, "config", "--get", key, check=False)
        except gitcmd.GitError as e:
            if e.reason == "git is not installed" and not self.git_missing_said:
                warn("bootstrap: git: command not found")
                self.git_missing_said = True
            return None
        return r.stdout.strip() if r.returncode == 0 else None

    def git_set(self, repo: str, key: str, value: str) -> None:
        try:
            gitcmd.run(repo, "config", key, value)
        except gitcmd.GitError as e:
            if e.reason == "git is not installed":
                raise Stop(127, "bootstrap: git: command not found") from None
            raise Stop(e.code or 1, f"bootstrap: {repo}: {e}") from None

    def common_dir(self, path: str) -> str | None:
        """The repository a work tree belongs to: a linked worktree shares
        its main checkout's, and with it the config core.hooksPath lives in."""
        try:
            r = gitcmd.run(path, "rev-parse", "--git-common-dir", check=False)
        except gitcmd.GitError:
            return None
        if r.returncode != 0 or not r.stdout.strip():
            return None
        return os.path.realpath(os.path.join(path, r.stdout.strip()))

    def is_work_tree(self, path: str) -> bool:
        # git's own answer, not a test for a .git DIRECTORY: a linked worktree
        # carries a .git file and is a working copy like any other.
        try:
            r = gitcmd.run(path, "rev-parse", "--is-inside-work-tree", check=False)
        except gitcmd.GitError:
            return False
        return r.returncode == 0 and r.stdout.strip() == "true"

    # --- the steps -------------------------------------------------------

    def run(self) -> int:
        agent = self.identity()
        say(f"agent-fabric bootstrap for agent {agent} — projects: {self.projects}")
        # 1. The workspace CLAUDE.md: three lines, an import, no instructions of its own.
        self.put_file(os.path.join(self.projects, "CLAUDE.md"), "runtime/claude-code/workspace/CLAUDE.md")
        self.workspace_settings()
        self.retire_role_command()
        self.agent_files()
        # The Bash fence for a class dispatched without a worktree, which
        # subagent-clone-guard calls; user-scope, so a dispatch from projects/
        # (no .claude/ of its own) still finds it
        # (docs/live-checks/2026-09-13-openrouter-routing.md). The review class
        # has no Bash (ADR-065).
        # The shim and its module, a pair: the shim finds the module beside itself.
        self.put_file(os.path.join(self.claude_home, "hooks", "review-bash-guard.py"),
                      "runtime/claude-code/hooks/review-bash-guard.py")
        self.put_file(os.path.join(self.claude_home, "hooks", "review-bash-guard.sh"),
                      "runtime/claude-code/hooks/review-bash-guard.sh")
        self.link_commands()
        self.link_completion()
        self.user_settings()
        # The dispatch policy is a skill the project CLAUDE.md files tell a session
        # to load (`subagent-dispatch`); user-scope, so no project needs a copy.
        # Talking to other agents is two procedures, each a skill: composing and
        # sending a message, and receiving one (the watch, and what a delivery is).
        for name, rel in SKILLS:
            self.put_file(os.path.join(self.claude_home, "skills", name, "SKILL.md"), rel)
        role = self.role()
        self.tree_skills(role)
        self.checkout_hooks()
        trusted = self.working_copy_hooks()
        self.trust(trusted)
        self.control_agent()
        self.state_backup()
        self.tidy()
        self.idle_sweep()
        self.harness()
        self.relay()
        self.relay_backup()
        self.coordinator_timers(role)
        self.langid()
        self.retire_doppler()
        self.store_trust_base()
        # Last, so a missing or unreachable operator is the final thing said before the summary and never a line
        # between the steps above.
        self.operator_checkout()
        if self.failed:
            say(f"bootstrap: {self.changed} written, {self.same} already current, {self.failed} NOT written (above).")
        else:
            say(f"bootstrap: {self.changed} written, {self.same} already current.")
        say(f"Launch from {self.projects}: cd \"{self.projects}\" && claude   — the session starts as {agent}.")
        return 0

    def workspace_settings(self) -> None:
        # 2. The workspace settings: hooks and status line, with the root substituted.
        dest = os.path.join(self.projects, ".claude", "settings.json")
        try:
            with open(self.src("runtime/claude-code/workspace/settings.json"), encoding="utf-8") as f:
                template = json.load(f)
        except (OSError, ValueError) as e:
            raise Stop(1, f"bootstrap: the workspace settings template is unreadable: {e}") from None
        existing: object = {}
        if os.path.exists(dest):
            try:
                with open(dest, encoding="utf-8") as f:
                    existing = json.load(f)
            except ValueError:
                existing = {}
            except OSError as e:
                raise Stop(1, f"bootstrap: {dest}: {e.strerror or e}; the workspace settings are not written") from None
        try:
            doc = merge_workspace_settings(template, self.root, existing)
        except ValueError as e:
            raise Stop(1, f"bootstrap: {dest}: {e}; the workspace settings are not written") from None
        self.put(dest, (json.dumps(doc, indent=2) + "\n").encode())

    def role(self) -> str:
        """The role this account's binding holds, "" when none: the binding
        alone, as install_agent_files reads it."""
        env = {**os.environ, "AGENT_FABRIC_ROOT": self.root}
        try:
            r = subprocess.run([sys.executable, self.src("runtime/identity.py"), "--role"], env=env, check=False,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            return ""
        return r.stdout.decode("utf-8", "surrogateescape").rstrip("\n") if r.returncode == 0 else ""

    def tree_skills(self, role: str) -> None:
        for name, rel, roles in TREE_SKILLS:
            dest = os.path.join(self.claude_home, "skills", name)
            if role in roles:
                src = self.src(rel)
                for d, dirs, files in os.walk(src):
                    dirs.sort()
                    for f in sorted(files):
                        full = os.path.join(d, f)
                        self.put_file(os.path.join(dest, os.path.relpath(full, src)), os.path.relpath(full, self.root))
                continue
            if not os.path.isdir(dest):
                continue
            # Only files the fabric wrote: a skill of the same name, or a file
            # added beside ours, by a person or a plugin is not ours to delete,
            # and it keeps the directory.
            found = [os.path.join(d, f) for d, _, fs in os.walk(dest) for f in fs]
            foreign = [f for f in found if not fabric_writes.written(f)]
            if foreign:
                say(f"  =  {dest} (kept: {len(foreign)} file(s) not written by the fabric)")
            elif self.dry_run:
                say(f"  -  {dest} (would remove: role is {role or 'unbound'})")
            else:
                for f in found:
                    os.remove(f)
                for d, _, _ in sorted(os.walk(dest), reverse=True):
                    try:
                        os.rmdir(d)
                    except OSError:
                        pass
                say(f"  -  {dest} (removed: role is {role or 'unbound'})")
                self.changed += 1

    def retire_role_command(self) -> None:
        # 3. The /role command is retired (owner, 2026-09-15): a role is bound from
        #    a login shell with fabric-role and reaches the session in its
        #    system prompt at launch; nothing inside a session changes it. An
        #    earlier bootstrap installed ~/.claude/commands/role.md — remove OUR
        #    copy (it names agent-fabric, the test put() uses), never a file the
        #    human wrote; a .before-agent-fabric sibling is theirs and stays.
        retired = os.path.join(self.claude_home, "commands", "role.md")
        if not (os.path.isfile(retired) and marked(retired)):
            return
        if self.dry_run:
            say(f"  -  {retired} (would remove: /role is retired, use fabric-role)")
            return
        try:
            os.remove(retired)
        except FileNotFoundError:
            pass
        except OSError as e:
            raise Stop(1, f"bootstrap: rm: cannot remove {retired}: {e.strerror or e}") from None
        self.changed += 1
        say(f"  -  {retired} (removed: /role is retired, use fabric-role)")

    def agent_files(self) -> None:
        # The capability-class agent files, with the review pin applied for this
        # account: install_agent_files.py (bin/fabric-model re-runs it when the
        # account's local layer changes the pin).
        argv = [sys.executable, "-I", self.src("tools/fabric/install_agent_files.py")]
        if self.dry_run:
            argv.append("--dry-run")
        rc = subprocess.run(argv, check=False).returncode
        if rc != 0:
            raise Stop(rc)

    def local_bin(self) -> str:
        return os.environ.get("AGENT_FABRIC_LOCAL_BIN") or os.path.join(self.home, ".local", "bin")

    def link_commands(self) -> None:
        # Every command a session is told to run, on PATH under its own name
        # (runtime/claude-code/commands.json): a skill says `gzcoord-send <file>`,
        # never a path through `$AGENT_FABRIC_ROOT`, because the harness asks before any
        # command carrying a shell expansion (the owner, 2026-09-26). A link this
        # fabric made — to this checkout or another one's same path — is
        # refreshed; anything else at that name is the account's and is refused,
        # never replaced.
        local_bin = self.local_bin()
        # Read first, then loop: a list that cannot be read inside a process
        # substitution linked nothing and reported success (review of #42).
        try:
            with open(self.src("runtime/claude-code/commands.json"), encoding="utf-8") as f:
                spec = json.load(f)
            commands = list(spec["commands"].items())
            if not all(isinstance(v, str) for _, v in commands):
                raise ValueError("a target is not a string")
            # A command's earlier targets are links this fabric made too: an
            # account bootstrapped before a command moved keeps its old link
            # otherwise, and loses the command's allow rule (review of #106).
            raw = {k: v for k, v in (spec.get("replaces") or {}).items() if k != "_comment"}
            replaces = {k: v for k, v in raw.items() if isinstance(v, list) and all(isinstance(x, str) for x in v)}
            # A malformed entry is said, never dropped silently: its command
            # would keep its old link and lose its allow rule, unexplained.
            for k in sorted(set(raw) - set(replaces)):
                warn(f"  !  runtime/claude-code/commands.json: replaces[{k!r}] is not a list of paths — "
                     f"ignored; an old link of {k} stays")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            warn("  !  runtime/claude-code/commands.json unreadable — no command linked")
            self.failed += 1
            commands, replaces = [], {}
        for name, rel in commands:
            if name:
                self.link(os.path.join(local_bin, name), rel, replaces.get(name, []), f"{name} is not on PATH")

    def completion_dirs(self) -> list[str]:
        # bash-completion splits BASH_COMPLETION_USER_DIR on ':' and only falls
        # back to XDG_DATA_HOME when it is empty; its lazy loader tries every
        # entry, and the first is enough for us. An entry-less value (only
        # colons) counts as unset here; bash-completion itself would try
        # /completions, which is no place to link. The default is linked too
        # because bootstrap runs from a person's shell and from the control
        # agent's upgrade (no such variables): once a run from each has been
        # made, both links stay current and neither one's dry run (fabric-drift's)
        # sees the other's link as a change.
        default = os.path.join(self.home, ".local", "share", "bash-completion", "completions")
        first = next((e for e in os.environ.get("BASH_COMPLETION_USER_DIR", "").split(":") if e), None)
        if first is not None:
            seen = os.path.join(first, "completions")
        else:
            data = os.environ.get("XDG_DATA_HOME") or os.path.join(self.home, ".local", "share")
            seen = os.path.join(data, "bash-completion", "completions")
        return [seen] if seen == default else [seen, default]

    def link_completion(self) -> None:
        # fabric-ctl's tab completion (owner, 2026-10-22): a link, not a copy, so
        # a pulled checkout's new verbs complete without another bootstrap.
        # What is lost at a later place depends on what the first one came to:
        # the completion this shell loads may exist, be planned, or be missing.
        first = None
        for d in self.completion_dirs():
            at = os.path.join(d, "fabric-ctl")
            if first is None or first[1] in ("refused", "failed"):
                lost = "fabric-ctl has no tab completion"
            elif first[1] == "would-link":
                lost = f"fabric-ctl's completion would be linked at {first[0]} only"
            else:
                lost = f"fabric-ctl's completion is linked at {first[0]} only"
            outcome = self.link(at, "tools/fabric/control/completion.bash", [], lost)
            first = first or (at, outcome)

    def link(self, link: str, rel: str, earlier: list[str], lost: str) -> str:
        """Point link at the checkout's rel. A link this fabric made — to this
        checkout, another one's same path, or an earlier rel — is refreshed;
        anything else there is the account's, refused and said with what is lost.
        Returns what came of it: same, linked, would-link, refused or failed."""
        target = self.src(rel)
        current = os.readlink(link) if os.path.islink(link) else None
        if current == target:
            say(f"  =  {link}")
            self.same += 1
            return "same"
        ours = current is not None and any(current.endswith("/" + r) for r in [rel, *earlier])
        if os.path.lexists(link) and not ours:
            warn(f"  !  {link} is not a link this fabric made — left alone; {lost}")
            self.failed += 1
            return "refused"
        if self.dry_run:
            say(f"  +  {link} -> {target} (would link)")
            return "would-link"
        try:
            d = os.path.dirname(link)
            os.makedirs(d, exist_ok=True)
            tmp = os.path.join(d, f".{os.path.basename(link)}.bootstrap-link")
            if os.path.lexists(tmp):
                os.unlink(tmp)
            os.symlink(target, tmp)
            os.replace(tmp, link)
        except OSError:
            warn(f"  !  {link}: could not link")
            self.failed += 1
            return "failed"
        say(f"  +  {link} -> {target}")
        self.changed += 1
        return "linked"

    def user_settings(self) -> None:
        # Linked BEFORE the settings are written: an allow rule is granted only for
        # a name whose link is the fabric's script (user-settings.py).
        # The login's user settings carry what the fabric wants in every session
        # of the account whatever directory it launches from: the harness's
        # attribution reminder — a system reminder asking for a Co-Authored-By
        # trailer and a "Generated with" footer, sent on the first turn and after
        # every model switch, outside any launch prompt — switched off where it
        # is built (an empty attribution text hides it, and the harness then says
        # the opposite; docs/live-checks/2026-09-18-attribution-reminder-off.md;
        # the guard policies/ban_generated_by_attribution.sh stays as the fence),
        # and the thinking summaries and verbose tool output the operator reads a
        # session by. The writer's docstring has each key's reason.
        # The dry run reports the refusal the same way and goes on, so both
        # paths reach the same summary line.
        path = os.path.join(self.claude_home, "settings.json")
        if self.dry_run:
            rc, _ = self.python3("runtime/claude-code/user-settings.py", path, "--dry-run")
            if rc != 0:
                self.failed += 1
            return
        rc, out = self.python3("runtime/claude-code/user-settings.py", path, capture=True)
        if rc != 0:
            # The writer said why on stderr; an unreadable settings file is
            # the account's to fix, and the run must not report it settled.
            self.failed += 1
            return
        say(out)
        if out.startswith("  +  "):
            self.changed += 1
        else:
            self.same += 1

    def checkout_hooks(self) -> None:
        # 4. The agent-fabric checkout this runs from enforces its own git
        #    discipline at commit time (policies/githooks/commit-msg). A repo
        #    config, so it is per checkout and never committed.
        if self.git_get(self.root, "core.hooksPath") != HOOKS_REL:
            if not self.dry_run:
                self.git_set(self.root, "core.hooksPath", HOOKS_REL)
            say(f"  +  {self.root}: core.hooksPath = {HOOKS_REL}")
        else:
            say(f"  =  {self.root}: core.hooksPath = {HOOKS_REL}")

    def repoint(self, wc: str, pid: str, registry: dict) -> None:
        # 5a. A repository that moved (projects/registry.json `moved_from`, the
        #     names it had) is fetched and read through GitHub's redirect, but an
        #     API write through the old name fails with HTTP 307 (2026-10-09:
        #     four repositories went from gzapi-org to BlueTeam-OU). An origin
        #     naming a moved_from remote takes the project's current remote of
        #     the same scheme, so every account's clone follows on its upgrade
        #     and no session has to rewrite a remote itself.
        entry = (registry.get("projects") or {}).get(pid) or {}
        moved = {workingcopy.canonical_remote(u) for u in entry.get("moved_from") or []}
        origin = self.git_get(wc, "remote.origin.url")
        if not origin or workingcopy.canonical_remote(origin) not in moved - {None}:
            return
        scheme = (workingcopy.parse_remote(origin) or {}).get("scheme")
        current = [u for u in entry.get("remotes") or []
                   if workingcopy.canonical_remote(u) not in moved]
        # Same scheme or none: an ssh clone set to https (or back) would start
        # asking for credentials it never needed.
        target = next((u for u in current if (workingcopy.parse_remote(u) or {}).get("scheme") == scheme), None)
        if not target:
            warn(f"  !  {wc} ({pid}): origin {origin} names a moved repository, and the registry lists no "
                 f"current {scheme} remote for it; left as it is")
            self.failed += 1
            return
        if not self.dry_run:
            try:
                self.git_set(wc, "remote.origin.url", target)
            except Stop as e:
                # One copy that cannot be re-pointed (an origin with two url values,
                # a locked config) is that copy's failure; the run goes on.
                warn(f"  !  {wc} ({pid}): origin not re-pointed ({e.message}); left as it is")
                self.failed += 1
                return
        say(f"  +  {wc} ({pid}): origin {origin} -> {target} (moved)")
        self.changed += 1

    # --- signing (agent-fabric ADR-057 §5 rules 2-4) ----------------------

    def signing_policy(self) -> dict | None:
        """policies/signing.json, read once; None (said once, counted NOT
        written) when it cannot be read: no working copy is then touched."""
        if not hasattr(self, "_signing_policy"):
            try:
                self._signing_policy = signing_policy.load(roots.policy("signing.json"))
            except signing_policy.PolicyError as e:
                warn(f"  !  {e}; no working copy's signing settings written")
                self.failed += 1
                self._signing_policy = None
        return self._signing_policy

    def signing_key(self, fmt: str, primary: str | None = None) -> tuple[str | None, str]:
        """(user.signingkey's value, "") from `fabric-sign key <fmt> [PRIMARY]`, or
        (None, why). Once per format and primary a run: it is the account's one key
        for that policy entry."""
        cache = self.__dict__.setdefault("_signing_keys", {})
        if (fmt, primary) not in cache:
            try:
                r = subprocess.run([self.src("bin/fabric-sign"), "key", fmt, *([primary] if primary else [])], capture_output=True, check=False,
                                   timeout=120, stdin=subprocess.DEVNULL)
                out = r.stdout.decode("utf-8", "replace").strip()
                tail = (r.stderr.decode("utf-8", "replace").strip().splitlines() or [f"exit {r.returncode}"])[-1]
                if r.returncode != 0 or len(out.splitlines()) != 1:
                    cache[(fmt, primary)] = (None, tail if r.returncode != 0 else f"it printed {len(out.splitlines())} lines, not one")
                else:
                    cache[(fmt, primary)] = (out, "")
            except (OSError, subprocess.SubprocessError) as e:
                cache[(fmt, primary)] = (None, f"{type(e).__name__}: {e}")
        return cache[(fmt, primary)]

    def signing_ready(self, fmt: str, primary: str | None = None) -> str | None:
        """None when `fabric-sign ready <fmt> [PRIMARY]` passes, else why not (its
        stderr line, naming the step). Once per format and primary a run, as the key;
        never asked in a dry run (signing() says so)."""
        cache = self.__dict__.setdefault("_signing_ready", {})
        if (fmt, primary) not in cache:
            try:
                r = subprocess.run([self.src("bin/fabric-sign"), "ready", fmt, *([primary] if primary else [])], capture_output=True, check=False,
                                   timeout=300, stdin=subprocess.DEVNULL)
                tail = (r.stderr.decode("utf-8", "replace").strip().splitlines() or [f"exit {r.returncode}"])[-1]
                cache[(fmt, primary)] = None if r.returncode == 0 else tail
            except (OSError, subprocess.SubprocessError) as e:
                cache[(fmt, primary)] = f"{type(e).__name__}: {e}"
        return cache[(fmt, primary)]

    def local_config(self, repo: str, key: str) -> str | None:
        try:
            r = gitcmd.run(repo, "config", "--local", "--get", key, check=False)
        except gitcmd.GitError:
            return None
        return r.stdout.strip() if r.returncode == 0 else None

    def signing(self, wc: str, pid: str, registry: dict) -> None:
        # 5c. A working copy of a repository policies/signing.json names
        #     signs with the key the policy entry names, else this
        #     account's own key, in the format the policy
        #     gives it, through fabric-sign (ADR-057 §5 rules 2-3: no other
        #     place sets the format). A repo config, as the hooks path; one
        #     the policy does not name keeps whatever it has. Never
        #     notes.rewriteRef for the proofs (rule 4): an amended commit is
        #     signed anew, and a carried-over note would be another
        #     signature's proof, so a value pointing there is removed.
        policy = self.signing_policy()
        if policy is None:
            return
        remotes = ((registry.get("projects") or {}).get(pid) or {}).get("remotes") or []
        slug = next((s for s in (signing_policy.slug_of(u, workingcopy.parse_remote) for u in remotes) if s), None)
        covered, entry = signing_policy.entry_for(policy, slug, registry, workingcopy.parse_remote)
        if covered is None:
            return
        fmt = entry["format"]
        program = os.path.join(self.local_bin(), "fabric-sign")
        target = os.path.realpath(self.src("bin/fabric-sign"))
        if not self.dry_run and not (os.path.islink(program) and os.path.realpath(program) == target):
            warn(f"  !  {wc} ({pid}): {program} is not this fabric's fabric-sign; its signing settings left as they are")
            self.failed += 1
            return
        value, why = self.signing_key(fmt, entry.get("key"))
        if value is None:
            # Never a half config: without the key nothing is written, and
            # the copy signs as it did (a commit refused for a key that
            # cannot sign would stop the account's work).
            warn(f"  !  {wc} ({pid}): fabric-sign key {fmt} gave no key ({why}); its signing settings left as they are")
            self.failed += 1
            return
        want = {"gpg.format": fmt, "gpg.program": program, "gpg.ssh.program": program,
                "user.signingkey": value, "commit.gpgsign": "true"}
        have = {k: self.local_config(wc, k) for k in want}
        rewrite = gitcmd.run(wc, "config", "--local", "--get-all", "notes.rewriteRef", check=False).stdout.split()
        stale_rewrite = signing_policy.NOTES_REF in rewrite
        if have == want and not stale_rewrite:
            say(f"  =  {wc} ({pid}): signing ({fmt})")
            self.same += 1
            return
        unchecked = ""
        if have != want and self.dry_run:
            # The check stamps over the public calendars (up to a minute) and
            # ready ssh may write gpg-agent's sshcontrol; a dry run writes
            # nothing and fabric-drift bounds it at 60 s, so it says the
            # write it would plan and that the check is left to a real run.
            unchecked = " (readiness not checked in a dry run)"
        elif have != want:
            # Settings under which every commit fails (no ots, a key gpg-agent
            # will not use) are worse than none: a copy that signs as it did
            # keeps working, and the next bootstrap tries again. A copy
            # already on these settings is not asked: the check calls the
            # public calendars, and bootstrap runs often.
            not_ready = self.signing_ready(fmt, entry.get("key"))
            if not_ready is not None:
                warn(f"  !  {wc} ({pid}): this account cannot sign yet ({not_ready}); its signing settings left as they are")
                self.failed += 1
                return
        if not self.dry_run:
            done: list[str] = []
            try:
                for k, v in want.items():
                    if have[k] != v:
                        self.git_set(wc, k, v)
                        done.append(k)
                if stale_rewrite:
                    gitcmd.run(wc, "config", "--local", "--fixed-value", "--unset-all", "notes.rewriteRef",
                               signing_policy.NOTES_REF)
            except (Stop, gitcmd.GitError) as e:
                # Put back what this run changed: a copy half moved to the
                # new key would sign with one setting from each.
                for k in done:
                    if have[k] is None:
                        gitcmd.run(wc, "config", "--local", "--unset-all", k, check=False)
                    else:
                        gitcmd.run(wc, "config", "--local", k, have[k], check=False)
                warn(f"  !  {wc} ({pid}): signing settings not written ({getattr(e, 'message', None) or e}); "
                     "left as they were")
                self.failed += 1
                return
        shown = value if len(value) <= 48 else value[:44] + "..."
        say(f"  +  {wc} ({pid}): signing = {fmt}, {shown}, through {program}"
            + (" (notes.rewriteRef for the proofs removed)" if stale_rewrite else "") + unchecked)
        self.changed += 1

    def working_copy_hooks(self) -> list[str]:
        # 5. The same hooks in every registered working copy beside this checkout:
        #    they carry the attribution ban and the .agent-fabric/ fence (only a
        #    session holding fabric-coordinator commits under .agent-fabric/, and
        #    the commit records the role). A repo config per working copy, never
        #    committed; a directory that is not a registered project is left alone.
        hooks_abs = os.path.join(self.root, HOOKS_REL)
        own_common = self.common_dir(self.root)
        trusted = [self.projects, self.root]
        try:
            registry = workingcopy.load_registry(roots.projects_registry())
            self_pid = workingcopy.resolve(self.root, registry).get("project") or ""
            if self_pid:
                self.repoint(self.root, self_pid, registry)
                self.signing(self.root, self_pid, registry)
        except SystemExit as e:
            warn(f"  !  {self.root}: {e.code}; its origin left as it is")
            self.failed += 1
        except Exception as e:  # noqa: BLE001 — the checkout's origin is best effort, said
            warn(f"  !  {self.root}: origin not checked ({type(e).__name__}: {e})")
            self.failed += 1
        try:
            names = [n for n in os.listdir(self.projects)
                     if not n.startswith(".") and os.path.isdir(os.path.join(self.projects, n))]
        except OSError:
            names = []
        for n in glob_order(names):
            wc = os.path.join(self.projects, n)
            if wc == self.root or not self.is_work_tree(wc):
                continue
            try:
                # the fabric this bootstrap runs in, outranked by an exported operator, as every reader of the registry
                registry = workingcopy.load_registry(roots.projects_registry())
                pid = workingcopy.resolve(wc, registry).get("project") or ""
            except SystemExit as e:
                warn(f"  !  {wc}: {e.code}; its hooksPath and trust left as they are")
                self.failed += 1
                continue
            except Exception as e:  # noqa: BLE001 — any failure is this copy's, said, and the run goes on
                warn(f"  !  {wc}: not resolved ({type(e).__name__}: {e}); its hooksPath and trust left as they are")
                self.failed += 1
                continue
            if not pid:
                continue
            self.repoint(wc, pid, registry)
            trusted.append(wc)
            # A linked worktree of this checkout (a contributor's branch, as
            # python-dev's remit has it) shares the checkout's config: an
            # absolute hooksPath written there would replace step 4's relative
            # one, and the two would flip on every run (review of #86). It is
            # trusted, and its hooks are the checkout's.
            if own_common is not None and self.common_dir(wc) == own_common:
                continue
            if self.git_get(wc, "core.hooksPath") != hooks_abs:
                if not self.dry_run:
                    self.git_set(wc, "core.hooksPath", hooks_abs)
                say(f"  +  {wc} ({pid}): core.hooksPath = {hooks_abs}")
                self.changed += 1
            else:
                say(f"  =  {wc} ({pid}): core.hooksPath")
                self.same += 1
            self.signing(wc, pid, registry)
        return trusted

    def trust(self, trusted: list[str]) -> None:
        # 5b. Those same folders trusted in Claude Code — the workspace, this
        #     checkout and each registered working copy, which the fabric cloned
        #     from the registry's remotes, and the drain's ~/drain-wc/<date>/<copy> — so a new account's first session asks
        #     no trust question (tools/fabric/workspace_trust.py says why).
        try:
            rc = workspace_trust.main((["--dry-run"] if self.dry_run else []) + trusted
                                      + workspace_trust.drain_copies(self.home))
        except Exception as e:  # noqa: BLE001 — the trust is best effort, as it was
            warn(f"workspace_trust: {type(e).__name__}: {e}; nothing written")
            rc = 1
        sys.stdout.flush()
        if rc != 0:
            say("  !  workspace trust not recorded (above); a first session asks for it")

    def user_manager(self) -> bool:
        os.environ["XDG_RUNTIME_DIR"] = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.geteuid()}"
        bus = os.path.join(os.environ["XDG_RUNTIME_DIR"], "bus")
        try:
            is_socket = stat.S_ISSOCK(os.stat(bus).st_mode)
        except OSError:
            is_socket = False
        return (is_socket and shutil.which("systemctl") is not None
                and run_quiet(["systemctl", "--user", "daemon-reload"]) == 0)

    def operator_checkout(self) -> None:
        """The operator's checkout beside the engine (ADR-045 §6): cloned when absent, fast-forwarded when present.
        Its absence or an unreachable remote is one "!" line and never ends the run: the engine half stands on
        its own, and nothing resolves through this checkout yet. Said on stdout beside the other uncounted "!" lines."""
        op = operator_checkout.path(self.projects)
        was_there = os.path.lexists(op)
        s = operator_checkout.clone(self.projects, operator_checkout.clone_url(), dry_run=self.dry_run)
        if s.state in ("cloned", "would-clone"):
            say(f"  +  {op}" + (" (would clone)" if self.dry_run else ""))
            if s.state == "cloned":
                self.changed += 1
        elif s.state in ("current", "updated"):
            say(f"  =  {op}" if s.state == "current" else f"  +  {op} (fast-forwarded)")
            if s.state == "updated":
                self.changed += 1
        elif s.line:
            say(f"  !  {s.line}")
        elif not was_there:
            say(f"  !  {operator_checkout.absent_line(op)}")

    def control_agent(self) -> None:
        # 6. The control agent: a systemd user unit that answers the coordinator's
        #    fabric-ctl over the relay (runtime/control/). Enabled and started in
        #    this account's user manager — the one that exists because the account
        #    lingers (persist-accounts.sh); with no manager (a bare `sudo -u`, a
        #    scratch HOME in a test) the unit is only installed, and starts at the
        #    next login. Restarted only when the unit file itself changed: a pull
        #    that changes the daemon's code is the daemon's own business (it exits,
        #    Restart= brings it back).
        before = self.changed
        unit = self.agentd_unit()
        self.put(os.path.join(self.units, f"{UNIT}.service"), unit)
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {UNIT}: installed, not started — no user manager at {os.environ['XDG_RUNTIME_DIR']}/bus "
                f"(loginctl enable-linger {login()}, or the next login starts it)")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", UNIT])
        # Run BY the daemon (`fabric-ctl upgrade fabric`), a restart here would
        # kill the process waiting on this script: it restarts itself after
        # replying instead (tools/fabric/control/upgrade.py).
        if self.changed > before:
            if os.environ.get("AGENT_FABRIC_DEFER_AGENTD_RESTART"):
                say(f"  *  {UNIT}: unit changed; restart left to the caller")
            else:
                run_quiet(["systemctl", "--user", "restart", UNIT])
        say(f"  *  {UNIT}: {answer(['systemctl', '--user', 'is-active', UNIT])} (systemctl --user status {UNIT})")

    def state_backup(self) -> None:
        # 6a. The daily state backup: a oneshot service and the timer that runs it
        #     (runtime/control/), installed as the control agent's unit is. Only
        #     the timer is enabled; the service is the timer's to start. With no
        #     user manager (a host without systemd, a bare `sudo -u`, a scratch
        #     HOME) the units are installed and the absence said, never a failure:
        #     the next login with a manager enables them on the next bootstrap.
        #     Idempotent: `enable --now` on an enabled, running timer changes
        #     nothing, and the timer is restarted only when a unit file changed,
        #     so a new schedule takes effect.
        before = self.changed
        for suffix in ("service", "timer"):
            self.put_file(os.path.join(self.units, f"{BACKUP_UNIT}.{suffix}"), f"runtime/control/{BACKUP_UNIT}.{suffix}")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {BACKUP_UNIT}.timer: installed, not enabled — no user manager at "
                f"{os.environ['XDG_RUNTIME_DIR']}/bus (systemd absent, or no login session; the next bootstrap with one enables it)")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", f"{BACKUP_UNIT}.timer"])
        if self.changed > before:
            run_quiet(["systemctl", "--user", "restart", f"{BACKUP_UNIT}.timer"])
        say(f"  *  {BACKUP_UNIT}.timer: {answer(['systemctl', '--user', 'is-active', f'{BACKUP_UNIT}.timer'])} "
            f"(systemctl --user list-timers {BACKUP_UNIT}.timer)")

    def tidy(self) -> None:
        # 6a'. The daily build-output tidy: on every account, mechanics exactly
        #      the state backup's (6a).
        self.user_timer(TIDY_UNIT)

    def idle_sweep(self) -> None:
        # 6a'-b. The idle sweep (j250): the same mechanics, every 15 minutes.
        self.user_timer(IDLE_SWEEP_UNIT)

    def user_timer(self, unit: str) -> None:
        before = self.changed
        for suffix in ("service", "timer"):
            self.put_file(os.path.join(self.units, f"{unit}.{suffix}"), f"runtime/control/{unit}.{suffix}")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {unit}.timer: installed, not enabled — no user manager at "
                f"{os.environ['XDG_RUNTIME_DIR']}/bus (systemd absent, or no login session; the next bootstrap with one enables it)")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", f"{unit}.timer"])
        if self.changed > before:
            run_quiet(["systemctl", "--user", "restart", f"{unit}.timer"])
        say(f"  *  {unit}.timer: {answer(['systemctl', '--user', 'is-active', f'{unit}.timer'])} "
            f"(systemctl --user list-timers {unit}.timer)")

    def harness(self) -> None:
        # 6a''. The harness: the account's FleetDeck server and its session pane
        #       (runtime/control/agent-fabric-harness.service), on every account,
        #       enabled and started as the control agent is. Started, it only
        #       waits (enter --wait); an account without the binary leaves it
        #       inactive by its ConditionPathExists, which is no failure here.
        #       Never restarted, not even when the unit file changed: its stop
        #       ends the session running in the pane, which is a person's call
        #       (fabric-ctl <login> harness-stop, then harness-start). For the
        #       same reason it is started only while it has never been active
        #       under this manager: harness-stop does not disable, so `enable
        #       --now` on every run started again what a person stopped (j490),
        #       and a person's stop always follows an active run. A unit whose
        #       first start found no binary, or that was installed with no
        #       manager, has never been active and is started (#484 F1). The
        #       start is --no-block: it waits on ExecStartPost (the pane step),
        #       unbounded, inside moveto's 30 s bootstrap budget.
        before = self.changed
        self.put_file(os.path.join(self.units, f"{HARNESS_UNIT}.service"), f"runtime/control/{HARNESS_UNIT}.service")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {HARNESS_UNIT}: installed, not started — no user manager at {os.environ['XDG_RUNTIME_DIR']}/bus "
                f"(loginctl enable-linger {login()}, or the next login starts it)")
            return
        run_quiet(["systemctl", "--user", "enable", HARNESS_UNIT])
        entered = answer(["systemctl", "--user", "show", "-p", "ActiveEnterTimestampMonotonic", "--value", HARNESS_UNIT])
        if entered == "0":
            run_quiet(["systemctl", "--user", "start", "--no-block", HARNESS_UNIT])
        state = answer(["systemctl", "--user", "is-active", HARNESS_UNIT])
        if self.changed > before and state == "active":
            say(f"  *  {HARNESS_UNIT}: unit changed; not restarted, a restart ends the session in its pane "
                f"(fabric-ctl {login()} harness-stop, then harness-start)")
        if state == "activating":
            # Both a start whose ExecStartPost (the pane step) still runs and a
            # Restart=on-failure wait after a failure read activating (#484 F5).
            sub = answer(["systemctl", "--user", "show", "-p", "SubState", "--value", HARNESS_UNIT])
            hint = ("; restarting after a failure — read its journal" if sub == "auto-restart"
                    else "; starting, its pane step still running")
        elif state == "active":
            hint = ""
        else:
            hint = "; it starts only where install_fleetdeck.py put the binary"
        say(f"  *  {HARNESS_UNIT}: {state} (systemctl --user status {HARNESS_UNIT}{hint})")

    def agentd_unit(self) -> bytes:
        """The control agent's unit: runtime/control/agent-fabric-agentd.service
        as it is, whose ExecStart runs the pinned Python on
        tools/fabric/control/agentd.py (ADR-040 Wave 8, s8: the Node agent and
        the selector that chose between them are gone). Written even where the
        pinned interpreter is not executable here, with one warning line saying
        so: there is nothing else for the account to run, and an account whose
        unit says what it needs is a gap the coordinator can see, where a
        missing unit is a silent one."""
        template = self.src(f"runtime/control/{UNIT}.service")
        try:
            raw = _read(template)
        except OSError as e:
            raise Stop(1, f"bootstrap: install: cannot read {template}: {e.strerror or e}") from None
        why = agentd_unit.python_refusal()
        if why:
            warn(f"  !  {UNIT}: cannot start — {why}")
        return raw

    def relay(self) -> None:
        # 6b. The GZCoord relay as a user unit — ONLY on the account that hosts
        #     it: the one whose workspace runtime dir ($PROJECTS/.gzcoord/) holds
        #     the relay's venv. Every other account is a client and gets nothing
        #     here (BRIDGE-RELAY-SETUP.md §Hosting). Same mechanics as the control
        #     agent above; the unit's own ConditionPathExists is the second fence.
        #     The unit hard-codes %h/projects/.gzcoord (static, like the control
        #     agent's), so it is installed only where $PROJECTS is that path.
        if not os.access(os.path.join(self.projects, ".gzcoord", "venv", "bin", "claude-bridge"), os.X_OK):
            return
        if self.projects != os.path.realpath(os.path.join(self.home, "projects")):
            say(f"  !  {RELAY_UNIT}: not installed — the unit expects the workspace at $HOME/projects, "
                f"this one is {self.projects}")
            return
        before = self.changed
        self.put_file(os.path.join(self.units, f"{RELAY_UNIT}.service"),
                      f"communication/gzcoord/runtime/{RELAY_UNIT}.service")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {RELAY_UNIT}: installed, not started — no user manager at {os.environ['XDG_RUNTIME_DIR']}/bus")
            return
        # A relay that is not the unit's — hand-started, or an older session's
        # detached spawn — holds the port: starting the unit against it would
        # crash-loop every three seconds while is-active said "active". Enable
        # for the next boot, say who holds the port, and leave the start to a
        # person who has stopped it.
        state = answer(["systemctl", "--user", "is-active", RELAY_UNIT])
        if state != "active" and run_quiet(["curl", "-sf", "-m", "1", RELAY_STATUS]) == 0:
            holder = relay_holder(os.geteuid()) or "unknown"
            run_quiet(["systemctl", "--user", "enable", RELAY_UNIT])
            if state == "activating":
                say(f"  !  {RELAY_UNIT}: RESTARTING against a relay outside the unit that holds 127.0.0.1:8765 "
                    f"(pid {holder}); stop that relay and the unit takes the port (systemctl --user status {RELAY_UNIT})")
            else:
                say(f"  !  {RELAY_UNIT}: enabled, NOT started — a relay outside the unit holds 127.0.0.1:8765 "
                    f"(pid {holder}); stop it, then: systemctl --user start {RELAY_UNIT}")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", RELAY_UNIT])
        if self.changed > before:
            run_quiet(["systemctl", "--user", "restart", RELAY_UNIT])
        say(f"  *  {RELAY_UNIT} (this workspace hosts the relay): {answer(['systemctl', '--user', 'is-active', RELAY_UNIT])}")

    def relay_backup(self) -> None:
        # 6c. The relay database's 6-hourly backup (ADR-034 §7): installed on the
        #     account that hosts the relay and nowhere else, decided exactly as
        #     step 6b decides it (the relay's venv, the workspace at $HOME/projects),
        #     so the two units can never live on different accounts. Mechanics are
        #     the state backup's (6a).
        if not os.access(os.path.join(self.projects, ".gzcoord", "venv", "bin", "claude-bridge"), os.X_OK):
            return
        if self.projects != os.path.realpath(os.path.join(self.home, "projects")):
            return  # step 6b has said why
        before = self.changed
        for suffix in ("service", "timer"):
            self.put_file(os.path.join(self.units, f"{RELAY_BACKUP_UNIT}.{suffix}"),
                          f"runtime/control/{RELAY_BACKUP_UNIT}.{suffix}")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {RELAY_BACKUP_UNIT}.timer: installed, not enabled — no user manager at "
                f"{os.environ['XDG_RUNTIME_DIR']}/bus (systemd absent, or no login session; the next bootstrap with one enables it)")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", f"{RELAY_BACKUP_UNIT}.timer"])
        if self.changed > before:
            run_quiet(["systemctl", "--user", "restart", f"{RELAY_BACKUP_UNIT}.timer"])
        say(f"  *  {RELAY_BACKUP_UNIT}.timer: {answer(['systemctl', '--user', 'is-active', f'{RELAY_BACKUP_UNIT}.timer'])} "
            f"(systemctl --user list-timers {RELAY_BACKUP_UNIT}.timer)")

    def coordinator_timers(self, role: str) -> None:
        # 6d. The coordinator's timers (COORDINATOR_UNITS): installed on an
        #     account whose binding holds fabric-coordinator, mechanics the
        #     state backup's (6a). Elsewhere a job or message they file lands
        #     where nobody acts on it, so an account rebound away has the
        #     fabric's copies disabled and removed; a file the fabric did not
        #     write is a person's and stays, as tree_skills keeps one. The role
        #     is the binding at bootstrap: a rebind takes effect at the next
        #     `fabric-ctl upgrade fabric`.
        for unit in COORDINATOR_UNITS:
            files = [os.path.join(self.units, f"{unit}.{suffix}") for suffix in ("service", "timer")]
            if role == COORDINATOR_ROLE:
                self.coordinator_timer(unit, files)
                continue
            ours = [f for f in files if os.path.isfile(f) and fabric_writes.written(f)]
            if not ours:
                continue
            if self.dry_run:
                for f in ours:
                    say(f"  -  {f} (would remove: role is {role or 'unbound'})")
                continue
            if self.user_manager():
                run_quiet(["systemctl", "--user", "disable", "--now", f"{unit}.timer"])
            for f in ours:
                try:
                    os.remove(f)
                except OSError as e:
                    raise Stop(1, f"bootstrap: cannot remove {f}: {e.strerror or e}") from None
                say(f"  -  {f} (removed: role is {role or 'unbound'})")
                self.changed += 1

    def coordinator_timer(self, unit: str, files: list[str]) -> None:
        before = self.changed
        for f in files:
            self.put_file(f, f"runtime/control/{os.path.basename(f)}")
        if self.dry_run:
            return
        if not self.user_manager():
            say(f"  !  {unit}.timer: installed, not enabled — no user manager at "
                f"{os.environ['XDG_RUNTIME_DIR']}/bus (systemd absent, or no login session; the next bootstrap with one enables it)")
            return
        run_quiet(["systemctl", "--user", "enable", "--now", f"{unit}.timer"])
        if self.changed > before:
            run_quiet(["systemctl", "--user", "restart", f"{unit}.timer"])
        say(f"  *  {unit}.timer: {answer(['systemctl', '--user', 'is-active', f'{unit}.timer'])} "
            f"(systemctl --user list-timers {unit}.timer)")

    def langid(self) -> None:
        # 7. The language detector for the control agent's `script` op
        #    (runtime/langid/, pycld2 in its own venv), best effort — offline or
        #    without a C++ compiler, the op reports `language` as unavailable and
        #    nothing else changes.
        argv = ["bash", self.src("runtime/langid/install.sh")] + (["--dry-run"] if self.dry_run else [])
        try:
            rc = subprocess.run(argv, check=False).returncode
        except OSError:
            rc = 127
        if rc != 0 and not self.dry_run:
            say("  !  langid: not installed (above); fabric-ctl <login> script reports language unavailable until it is")

    def retire_doppler(self) -> None:
        # 8. Doppler, retired (ADR-038): what it left in this account goes on the
        #    upgrade that brings the fabric without it (retire-doppler.py).
        rc, _ = self.python3("runtime/claude-code/retire-doppler.py", *(["--dry-run"] if self.dry_run else []))
        if rc != 0:
            self.failed += 1

    def stores(self) -> list[str]:
        """This account's own store and its mirrors of its children's, as
        tools/fabric/secret_store.py places them; only those that exist."""
        share = os.path.join(self.home, ".local", "share", "agent-fabric")
        own = os.environ.get("AGENT_FABRIC_SECRET_STORE") or os.path.join(share, "secrets")
        children = os.path.join(share, "children")
        try:
            mirrors = sorted(os.path.join(children, n) for n in os.listdir(children))
        except OSError:
            mirrors = []
        return [d for d in [own, *mirrors] if os.path.isdir(os.path.join(d, ".git"))]

    def store_trust_base(self) -> None:
        # 10. ADR-042's migration, once per account: every store that exists
        #     now takes the head it holds as its trusted base, the history it
        #     has already applied. ONCE, by a marker, and never again by
        #     itself: a mirror deleted and re-made later would otherwise be
        #     trusted whole from its remote. Such a mirror is rebuilt by
        #     store-enroll's seed-child only from its remote's history
        #     verified against the writers on main. A child enrolled before
        #     this migration has unsigned history on its remote, so its
        #     deleted mirror cannot be rebuilt by any command: the rebuild
        #     refuses, and trust-base needs a mirror to act on. That repair is
        #     the owner's, by hand, until an owner-run rebuild exists (#94's
        #     review, round 2). A store
        #     born after the migration gets its base at first contact
        #     (seed-child, take-bundle). One that has a base is left alone.
        marker = os.path.join(fabric_writes.state_dir(), STORE_BASE_MARKER)
        if os.path.exists(marker):
            return
        todo = [d for d in self.stores() if not self.git_get(d, "agent-fabric.trustedbase")]
        if self.dry_run:
            for d in todo:
                say(f"  +  secret store {d}: would trust the head it holds as its base (ADR-042), once")
            return
        failed = 0
        for d in todo:
            rc, _ = self.python3("tools/fabric/secret_store.py", "trust-base", "--store", d)
            if rc != 0:
                failed += 1
                say(f"  !  secret store {d}: no trusted base set (above); the next bootstrap tries again")
            else:
                say(f"  +  secret store {d}: its head is its trusted base (ADR-042)")
        if failed:
            self.failed += 1
            return
        os.makedirs(os.path.dirname(marker), exist_ok=True)
        with open(marker, "w", encoding="utf-8") as f:
            f.write(f"{len(todo)} store(s) based\n")


def parse(argv: list[str]) -> tuple[str, bool]:
    projects, dry_run = os.path.dirname(FABRIC_ROOT), False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--projects":
            if i + 1 >= len(argv):
                raise Stop(1, "bootstrap: --projects needs a directory")
            projects = absolute_dir(argv[i + 1])
            i += 2
        elif a == "--dry-run":
            dry_run, i = True, i + 1
        else:
            raise Stop(2, f"bootstrap: unknown argument {a}")
    return projects, dry_run


def absolute_dir(d: str) -> str:
    """`cd DIR && pwd`: relative to the shell's own idea of where it is
    ($PWD, which keeps a symlinked path), the path made absolute, not resolved."""
    base = os.getcwd()
    pwd_env = os.environ.get("PWD")
    try:
        if pwd_env and os.path.isabs(pwd_env) and os.path.samefile(pwd_env, base):
            base = pwd_env
    except OSError:
        pass
    path = os.path.normpath(os.path.join(base, d))
    if not os.path.isdir(path):
        raise Stop(1, f"bootstrap: --projects {d}: No such directory")
    return path


def main(argv: list[str]) -> int:
    try:
        projects, dry_run = parse(argv)
        return Bootstrap(projects, dry_run).run()
    except Stop as s:
        sys.stdout.flush()
        if s.message:
            warn(s.message)
        return s.rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
