#!/usr/bin/env python3
"""tools/fabric/install_agent_files.py — install THIS account's
capability-class agent files,
~/.claude/agents/{code-low,code-medium,code-high,code-plan,code-review}.md,
from runtime/claude-code/agents/, with the routed pin and effort applied —
and, on a language-culture login, the locale worker (below). Ported from
runtime/claude-code/install-agent-files.sh (ADR-040 §5), which is now its
shim; tests/test_install_agent_files_cli.py is the parity oracle (its bash
predecessor is gone, Wave 9 batch 8).

CONTRACT, frozen from the bash (ADR-040 §5 rule 1):

  argv         [--provider openrouter|anthropic | --provider=P]
               [--locale TAG | --locale=TAG] [--dry-run]
               (--locale: the holder's locale, which the language-culture
               files are chosen by; without it, the locale the last launch
               recorded, else en, never the login's name; a value that is
               no locale tag: exit 2)
               anything else: "install-agent-files: unknown argument X" on
               stderr, exit 2 (as does a --provider with no value)
  environment  AGENT_FABRIC_LAUNCH_PROVIDER (the default provider; else
               the provider this account last launched on, from
               <state>/agents/<login>/launch-provider.json, which the
               launcher writes; else anthropic), the locale with no --locale
               from <state>/agents/<login>/launch-locale.json (launch_locale.py,
               which the launcher writes), else launch-holder.json's
               holder.locale for a session that predates it, CLAUDE_CONFIG_DIR (else ~/.claude for the agent
               files and the user settings; else $HOME for .claude.json),
               HOME. AGENT_FABRIC_MANAGED_ETC (the directory of the managed
               settings file for a non-root run; /etc/claude-code for root and
               without it) and that directory's managed-settings.json, read
               for the dispatch guard's tree (ADR-043 §5 rule 10).
               AGENT_FABRIC_ROOT is SET for the children and never read: to
               this checkout (the module's own location), except for the two
               routing children of a managed snapshot, which get the
               environment hook_entry.py gives the guard (the snapshot's KEEP
               variables from this one, AGENT_FABRIC_ROOT=<snapshot>,
               AGENT_FABRIC_PYTHON, PATH).
  stdout       one line per file: "  =  dest" (already current),
               "  +  dest" (written; "  +  dest (would write)" on a dry
               run), "     (kept the previous file as ...)", "  -  dest
               (removed: ...)" ("would remove" on a dry run), the lines of
               runtime/mcp/websearch-locale/install.py and
               runtime/mcp/fabric-memory/install.py and
               runtime/mcp/fabric-review/install.py and
               runtime/mcp/remote/install.py, and last
               "agent files (P): N written, M already current."
  stderr       the routing and install.py children's own, and the refusals
  exit         0; 1 when routing.py pins or efforts fails (nothing is
               written) or a class source is missing; 2 on a bad argument;
               install.py's own non-zero status when it fails, after the
               class files and the worker were written (as the bash did)
  writes       ~/.claude/agents/<class>.md for the five classes (the repo
               file, `model:` replaced by the routed pin and an `effort:`
               line added after it, where routing resolves one), a
               person's version of a file it replaces, every time it
               differs from the fabric's last write, under the first free
               <file>.before-agent-fabric[.N] with its own mode, the hash of
               each file written or found current in
               <state>/agents/<login>/fabric-written.json (and its .lock),
               ~/.claude/agents/locale-worker.md (language-culture
               login with an authored worker for its locale; removed by the
               agent-fabric marker anywhere else), the locale MCP entry in
               .claude.json and the WebSearch deny in settings.json (both
               through install.py), the fabric-memory MCP entry in
               .claude.json (every login, ADR-049; fabric-memory/install.py),
               the fabric-review MCP entry beside it (ADR-065; fabric-review/install.py),
               the remote (HTTP) MCP entries of runtime/mcp/remote/servers.json
               in .claude.json, written for a holder's role and locale and
               removed from every other login (ADR-043 A 2026-12-11;
               remote/install.py),
               and the removal of the retired
               blind-reviewer.md. All with mode 644. Nothing under
               --dry-run.
  calls        routing.py pins --me --provider P; routing.py efforts --me
               --provider P; runtime/identity.py --role; install.py
               <claude.json> set|remove, <settings.json>
               deny-websearch|allow-websearch; fabric-memory/install.py and
               fabric-review/install.py <claude.json> set; remote/install.py
               <claude.json> sync <role> <locale>
               The two routing calls run from the tree the dispatch guard
               reads (dispatch_guard_tree: the installed managed settings'
               agent-dispatch-guard hook, ADR-043 §5 rule 10) as
               `-E -s <tree>/tools/fabric/routing.py --fabric <tree> ...`;
               with no managed file in force, from this checkout.
  relied on    launcher (tools/fabric/launch.py): exit status only, stdout
               discarded; bootstrap.sh: plain and --dry-run, stdout shown;
               bin/fabric-model (tools/fabric/model_profile.py): stdout
               shown or discarded, non-zero status reported.

The notes below are carried from the bash.

WHY A FILE CARRIES THE PIN. The review class rides the same tier alias
as code-plan (fable): the Agent tool's `model` takes only the four
aliases, and one alias carries one export, so through the export the
reviewer would follow code-plan (as it once followed code-high on opus,
2026-09-13). The one route left (verified live on plain claude,
2026-09-15): the agent file's `model:` line decides when the dispatch
leaves `model` unset, and the dispatch guard drops the dispatch's alias
under a fabric launch after checking it was `fable`. The coding classes
ride the exported aliases and keep the repo file's alias line; the pin
here is the review class's alone, from routing, so there is one source.
One file serves one launch at a time: two sessions of one account on
different providers would rewrite it in turn, which the guard catches.
"""
from __future__ import annotations

import ast
import json
import os
import pwd
import re
import subprocess
import sys
import tempfile

# The fabric is the one the shim was run from, as the bash found it from its
# own place: abspath keeps the path the shim gave, so a fabric whose tools/
# is a link elsewhere is still itself, not where the link points.
FABRIC_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import fabric_writes  # noqa: E402
import launch_locale  # noqa: E402
import roots  # noqa: E402

# managed_settings.py's own: ENTRY, and ETC with its non-root override. Not imported: it is a root installer's
# module, and the fixture trees that copy this file's siblings would each have to carry it.
MANAGED_ENTRY = "runtime/claude-code/managed/hook_entry.py"
MANAGED_ETC_OVERRIDE = "AGENT_FABRIC_MANAGED_ETC"
CLASS_FILES = ("code-low.md", "code-medium.md", "code-high.md", "code-plan.md", "code-review.md")
MARKER = b"agent-fabric"
MODEL_LINE = re.compile(rb"^model: .*", re.M)


def dispatch_guard_tree(etc: str | None = None) -> str | None:
    """The tree the dispatch guard runs from, read from the installed managed
    settings (ADR-043 §5 rule 10): the agent-dispatch-guard hook's
    hook_entry.py path minus that file's place in the tree, resolved (the
    `current` link is the snapshot the operator last installed). None when
    the file is absent, unreadable, not an object or names no such hook: no
    managed file is in force, and the checkout is the only tree there is.
    `etc` is where the file lives (/etc/claude-code, overridable by
    AGENT_FABRIC_MANAGED_ETC for a non-root test, never for root, as
    managed_settings.py has it)."""
    if etc is None:
        etc = "/etc/claude-code" if os.geteuid() == 0 else os.environ.get(MANAGED_ETC_OVERRIDE, "/etc/claude-code")
    path = os.path.join(etc, "managed-settings.json")
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
    except (OSError, ValueError):
        return None
    hooks = settings.get("hooks") if isinstance(settings, dict) else None
    if not isinstance(hooks, dict):
        return None
    for groups in hooks.values():
        for group in groups if isinstance(groups, list) else []:
            for hook in group.get("hooks", []) if isinstance(group, dict) else []:
                args = hook.get("args") if isinstance(hook, dict) else None
                if not isinstance(args, list) or not args or args[-1] != "agent-dispatch-guard":
                    continue
                for arg in args:
                    if isinstance(arg, str) and arg.endswith("/" + MANAGED_ENTRY):
                        return os.path.realpath(arg[:-len(MANAGED_ENTRY)])
    return None


def snapshot_environment(tree: str) -> dict[str, str] | None:
    """The environment hook_entry.main gives the guard: only the KEEP variables from this one, AGENT_FABRIC_ROOT=tree,
    AGENT_FABRIC_OPERATOR=<tree>/<OPERATOR> where it names one, AGENT_FABRIC_PYTHON and PATH. KEEP, PATH and
    OPERATOR are read from the SNAPSHOT'S OWN hook_entry.py, parsed and never run:
    a copy here would drift from the file the guard actually runs under (a KEEP that grows is the guard's environment
    changing), and an older snapshot has the older list. None when that file does not say them."""
    try:
        with open(os.path.join(tree, MANAGED_ENTRY), encoding="utf-8") as f:
            module = ast.parse(f.read())
        found = {t.id: ast.literal_eval(n.value) for n in module.body if isinstance(n, ast.Assign)
                 for t in n.targets if isinstance(t, ast.Name) and t.id in ("KEEP", "PATH", "OPERATOR")}
    except (OSError, SyntaxError, ValueError):
        return None
    keep, path, operator = found.get("KEEP"), found.get("PATH"), found.get("OPERATOR")
    if not isinstance(keep, tuple) or not isinstance(path, str):
        return None
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(AGENT_FABRIC_ROOT=tree, AGENT_FABRIC_PYTHON=sys.executable, PATH=path)
    # A hook_entry.py that names OPERATOR exports the snapshot's operator/ (ADR-043 rule 2, A 2026-12-12); an older
    # one exports none, and its guards fall back to <tree>/operator as they did.
    if isinstance(operator, str):
        env["AGENT_FABRIC_OPERATOR"] = os.path.join(tree, operator)
    return env


def routing_run(sub: str, provider: str, root: str, tree: str | None, *, stderr=None,
                timeout: float | None = None) -> subprocess.CompletedProcess:
    """`routing.py <sub> --me --provider P`. From the guard's tree where there is one, exactly as
    dispatch_guard.routing_map runs it under hook_entry.py: `-E -s ... --fabric <tree>`, and the environment
    snapshot_environment builds, so the session's AGENT_FABRIC_OPERATOR or PYTHONPATH reaches neither answer. Else from
    the checkout as before, with this process's environment and AGENT_FABRIC_ROOT=<checkout>. A snapshot whose
    hook_entry.py cannot be read is a failed run, never the checkout's answer. `stderr` and `timeout` are
    subprocess.run's (a caller that must print nothing and not wait for ever: status's probe); the installer
    passes neither, so routing.py's own stderr reaches its caller as it always did."""
    if tree is None:
        cmd = [sys.executable, os.path.join(root, "tools", "fabric", "routing.py"), sub, "--me", "--provider", provider]
        return subprocess.run(cmd, stdout=subprocess.PIPE, text=True, env={**os.environ, "AGENT_FABRIC_ROOT": root},
                              stderr=stderr, timeout=timeout, check=False)
    cmd = [sys.executable, "-E", "-s", os.path.join(tree, "tools", "fabric", "routing.py"), "--fabric", tree, sub,
           "--me", "--provider", provider]
    env = snapshot_environment(tree)
    if env is None:
        return subprocess.CompletedProcess(cmd, 1, "", "")
    return subprocess.run(cmd, stdout=subprocess.PIPE, text=True, env=env, stderr=stderr, timeout=timeout, check=False)


def parse_pins(text: str) -> dict[str, str]:
    pins: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split(None, 2)
        if parts:
            pins[parts[0]] = parts[2] if len(parts) > 2 else ""
    return pins


def parse_efforts(text: str) -> dict[str, str]:
    efforts: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[1] != "-":
            efforts[parts[0]] = parts[1]
    return efforts


def say(line: str) -> None:
    print(line, flush=True)


class WriteError(Exception):
    """A file that could not be written or removed: one line, exit 1, as
    install(1) and rm(1) said it under the bash (review of #86)."""


def _read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def marked(path: str) -> bool:
    try:
        return MARKER in _read(path)
    except OSError:
        return False


def home() -> str:
    return os.path.expanduser("~")


def login() -> str:
    return pwd.getpwuid(os.getuid()).pw_name


class Installer:
    def __init__(self, provider: str, dry_run: bool, root: str = FABRIC_ROOT, locale: str | None = None,
                 etc: str | None = None) -> None:
        self.provider, self.dry_run, self.root = provider, dry_run, root
        # Where routing is read from: the tree the dispatch guard holds these
        # files to, or None (the checkout). Read once, so the pins and the
        # efforts of one run cannot come from two snapshots.
        self.tree = dispatch_guard_tree(etc)
        # The holder's locale as the launcher resolved it (holder.json,
        # agent-fabric ADR-060 §5 rule 8), passed as --locale. Bootstrap runs
        # outside a launch and passes none: it reads the locale the last
        # launch recorded (launch_locale.py), so an upgrade between launches
        # keeps the holder's worker and search; the login's name is never read.
        self.locale = locale
        self.changed = 0
        self.same = 0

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
            # fabric last wrote, under a name of its own. Backing up only once
            # lost a person's later edit; the marker alone re-made the backup
            # on every run and replaced the user's original with the fabric's
            # own previous file (found when effort: started rewriting files
            # that were already the fabric's). fabric_writes has both.
            backup = fabric_writes.keep_person_version(dest)
            if backup:
                say(f"     (kept the previous file as {backup})")
            # install(1) replaces the destination rather than writing through
            # it; a rename does the same, and never leaves a half-written agent
            # file for a session starting at that moment.
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix=".iaf-")
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(content)
                os.chmod(tmp, 0o644)
                os.replace(tmp, dest)
            except BaseException:
                os.unlink(tmp)
                raise
        except OSError as e:
            raise WriteError(f"install-agent-files: cannot write {dest}: {e.strerror or e}") from None
        fabric_writes.record(dest, content)
        self.changed += 1
        say(f"  +  {dest}")

    def remove(self, path: str, reason: str) -> None:
        if self.dry_run:
            say(f"  -  {path} (would remove: {reason})")
        else:
            try:
                os.remove(path)
            except OSError as e:
                raise WriteError(f"install-agent-files: cannot remove {path}: {e.strerror or e}") from None
            say(f"  -  {path} (removed: {reason})")
            self.changed += 1

    def route(self, sub: str) -> str:
        r = routing_run(sub, self.provider, self.root, self.tree)
        # Captured whole and its status checked, NOT streamed through a
        # reader: a routing.py that raised once left the map empty, every
        # class lost its pin or its level, and the script still printed
        # "N written" and exited 0 (review of 2026-09-23, F8; the pins loop
        # had the same hole since long before effort existed).
        # bootstrap.sh calls this without the launcher's prior validation,
        # so it is the first thing a bad local layer reaches. Each call is
        # its own check.
        if r.returncode != 0:
            print(f"install-agent-files: routing.py {sub} failed; refusing to write agent files with no routing.",
                  file=sys.stderr)
            sys.exit(1)
        return r.stdout

    def run(self) -> int:
        pins = parse_pins(self.route("pins"))
        # ONE LAUNCH OF AN ACCOUNT AT A TIME, now for every class. Before effort,
        # only code-review.md differed between providers, and agent-dispatch-guard.sh
        # catches that one by comparing its `model:` with the launch's resolution.
        # Effort is written into ALL five files per provider, so an openrouter
        # launch leaves GLM's clamp in code-medium.md and an anthropic session
        # dispatching afterwards runs at a level nothing chose for it — and no
        # guard compares that. Extending the guard per dispatched class is the
        # real fix and is deliberately NOT done here: it means buffering the hook's
        # stdin so the class's file can be read before jq sees the call, and a
        # half-made change to that fence is worse than a documented constraint
        # (review of 2026-09-23, F7). Until then: run one launch of an account at a
        # time, or re-run `bin/fabric-model apply` from the session you are in.
        #
        # The agent file is the ONLY per-class channel for effort: the Agent tool
        # takes no effort on a dispatch (2.1.280, read back), and the environment
        # variable would reach every subagent at once and flatten the per-class
        # decision. So the level routing resolves for each class is written into
        # its frontmatter here, exactly as the review class's model is.
        # A class whose model expresses no effort gets NO line — absent is not the
        # same as a default, and writing one would claim a decision nobody made.
        efforts = parse_efforts(self.route("efforts"))
        claude_home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home(), ".claude")
        for f in CLASS_FILES:
            klass = f[:-3]
            pin, effort = pins.get(klass, ""), efforts.get(klass, "")
            src = os.path.join(self.root, "runtime", "claude-code", "agents", f)
            try:
                content = _read(src)
            except OSError as e:
                print(f"install-agent-files: cannot read {src}: {e.strerror}", file=sys.stderr)
                return 1
            if pin:
                content = MODEL_LINE.sub(lambda m: b"model: " + pin.encode(), content, count=1)
            if effort:
                # After `model:`, so the two routed values sit together; the
                # committed sources carry no effort: line, and lint refuses one.
                content = MODEL_LINE.sub(lambda m: m.group(0) + b"\neffort: " + effort.encode(), content, count=1)
            self.put(os.path.join(claude_home, "agents", f), content)
        role = self.role()
        locale = self.locale or launch_locale.read(login())
        self.locale_worker(claude_home, role, locale)
        rc = self.locale_search(claude_home, role, locale) or self.mcp_entry("fabric-memory") or self.mcp_entry("fabric-review") or self.remote_mcp(role, locale)
        if rc:
            return rc
        # The review class was installed as blind-reviewer.md until 2026-09-15; a
        # copy of ours left there would offer the retired type beside the new one.
        old = os.path.join(claude_home, "agents", "blind-reviewer.md")
        if os.path.isfile(old) and marked(old):
            if self.dry_run:
                say(f"  -  {old} (would remove: retired name of code-review)")
            else:
                # Its own line, not remove()'s "removed: …", which the oracle
                # pins; the failure is remove()'s one line all the same.
                try:
                    os.remove(old)
                except OSError as e:
                    raise WriteError(f"install-agent-files: cannot remove {old}: {e.strerror or e}") from None
                say(f"  -  {old} (retired name of code-review)")
                self.changed += 1
        say(f"agent files ({self.provider}): {self.changed} written, {self.same} already current.")
        return 0

    def role(self) -> str:
        try:
            r = subprocess.run([sys.executable, os.path.join(self.root, "runtime", "identity.py"), "--role"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                               env={**os.environ, "AGENT_FABRIC_ROOT": self.root}, check=False)
        except OSError:
            return ""
        return r.stdout.rstrip("\n") if r.returncode == 0 else ""

    def locale_worker(self, claude_home: str, role: str, locale: str) -> None:
        # The locale worker: the language-culture role's subagent, one inert tool, whose
        # system prompt is the locale's language (docs/adr/ADR-027-language-and-culture-shape-the-work-the-bridge.md).
        # Installed as ~/.claude/agents/locale-worker.md on a login of that role
        # whose locale (--locale, else the last launch's record) the fabric
        # authored a worker for (identities/roles/language-culture/locale/<locale>/worker.md); removed —
        # by the `agent-fabric` marker in its description, as blind-reviewer.md
        # below — from any other login, and from one whose locale has no worker,
        # so a rebind never serves another locale's worker. No per-provider pin:
        # the worker shares no alias with another class, so its model line rides
        # as authored (the reviewer's file pin exists only because fable is
        # code-plan's too). No routed EFFORT either, for the same reason — it is
        # not a capability class, so routing/effort.json has nothing to say about
        # it and it runs at whatever its model does by itself. Lint refuses a
        # hand-written `effort:` in its source (one writer, as for the classes),
        # so a level here would need a routed home first: the absence is a
        # decision, not an oversight (re-review of 2026-09-23).
        src = os.path.join(roots.locale_dir("language-culture", locale, engine=self.root), "worker.md")
        dest = os.path.join(claude_home, "agents", "locale-worker.md")
        if role == "language-culture" and os.path.isfile(src):
            self.put(dest, _read(src))
        elif os.path.isfile(dest) and marked(dest):
            self.remove(dest, f"role is {role or 'unbound'}, or no worker authored for locale {locale}")

    def locale_search(self, claude_home: str, role: str, locale: str) -> int:
        # The locale search tools: an MCP server with one tool per engine the
        # locale file configures — Google's results through SerpAPI, located in
        # the locale, and Brave as a second index (bin/fabric-websearch-locale, entered by runtime/mcp/websearch-locale/install.py), in the login's user-scope
        # configuration (~/.claude.json, or $CLAUDE_CONFIG_DIR/.claude.json) on a
        # language-culture login whose locale has a locale.json; removed — by the
        # server path in its command or args — from any other. The key it needs is synced,
        # never written here (docs/adr/ADR-027-language-and-culture-shape-the-work-the-bridge.md §5 rule 13).
        locale_file = os.path.join(roots.locale_dir("language-culture", locale, engine=self.root), "locale.json")
        claude_json = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or home(), ".claude.json")
        mcp = os.path.join(self.root, "runtime", "mcp", "websearch-locale")
        flags = ["--dry-run"] if self.dry_run else []
        # …and, on that login, the harness's own WebSearch denied in the user
        # settings (the launcher removes it at exec; this is the fence for a
        # session launched otherwise): a login that searches through its locale
        # searches through that alone (the CEO, 2026-09-17).
        settings = os.path.join(claude_home, "settings.json")
        if role == "language-culture" and os.path.isfile(locale_file):
            calls = [[claude_json, "set", os.path.join(self.root, "bin", "fabric-websearch-locale"), locale_file], [settings, "deny-websearch"]]
        else:
            calls = [[claude_json, "remove"], [settings, "allow-websearch"]]
        outs = []
        for call in calls:
            r = subprocess.run([sys.executable, os.path.join(mcp, "install.py"), *call, *flags],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            if r.returncode == 3:
                # The installer's UNUSABLE: the login's own file cannot be read or is not JSON, nothing was written.
                # websearch-locale is not configured there; the step says so on both streams and goes on (as
                # mcp_entry does), rather than failing every login's bootstrap on a file only it can fix.
                for line in (ln for ln in r.stderr.split("\n") if ln != ""):
                    print(line, file=sys.stderr)
                    say(line)
                continue
            sys.stderr.write(r.stderr)
            if r.returncode != 0:
                return r.returncode
            outs.append(r.stdout.rstrip("\n"))
        lines = [ln for ln in "\n".join(o for o in outs if o).split("\n") if ln != ""]
        for line in lines:
            say(line)
            if line.startswith("  +  ") and "would write" not in line:
                self.changed += 1
            if line.startswith("  =  "):
                self.same += 1
        return 0

    def mcp_entry(self, server: str) -> int:
        # A fabric stdio MCP server on every login, whatever its role: fabric-memory (ADR-049 §5 rule 1, the corpus
        # is every login's) and fabric-review (ADR-065, any session may dispatch the review class). Its entry runs
        # `<server>-mcp` by bare name (ADR-040 rule 7), so no bin/ path is passed.
        claude_json = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or home(), ".claude.json")
        call = [sys.executable, os.path.join(self.root, "runtime", "mcp", server, "install.py"), claude_json, "set",
                *(["--dry-run"] if self.dry_run else [])]
        r = subprocess.run(call, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        if r.returncode == 3:
            # The installer's exit 3 (UNUSABLE) is "the file is the login's to fix, nothing written". Bootstrap's
            # contract for an unusable .claude.json (step 5b, the locale step's remove path) is to say it on both
            # streams and go on with exit 0. Any other code, 1 included (an uncaught fault such as an unwritable
            # directory), is a real fault and fails the step.
            for line in (ln for ln in r.stderr.split("\n") if ln != ""):
                print(line, file=sys.stderr)
                say(line)
            return 0
        if r.returncode != 0:
            sys.stderr.write(r.stderr)
            return r.returncode
        for line in (ln for ln in r.stdout.split("\n") if ln != ""):
            say(line)
            if line.startswith("  +  ") and "would write" not in line:
                self.changed += 1
            if line.startswith("  =  "):
                self.same += 1
        return 0

    def remote_mcp(self, role: str, locale: str) -> int:
        # The fabric's remote (HTTP) MCP servers (runtime/mcp/remote/servers.json, ADR-043 A 2026-12-11): the installer
        # writes the entry on a login whose role and locale are a holder and removes ours from every other, so it runs
        # on every login. Exit 3 (UNUSABLE) is the login's own file: said on both streams, go on, as mcp_entry does.
        claude_json = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or home(), ".claude.json")
        call = [sys.executable, os.path.join(self.root, "runtime", "mcp", "remote", "install.py"), claude_json, "sync", role, locale,
                *(["--dry-run"] if self.dry_run else [])]
        r = subprocess.run(call, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        if r.returncode == 3:
            for line in (ln for ln in r.stderr.split("\n") if ln != ""):
                print(line, file=sys.stderr)
                say(line)
            return 0
        if r.returncode != 0:
            sys.stderr.write(r.stderr)
            return r.returncode
        for line in (ln for ln in r.stdout.split("\n") if ln != ""):
            say(line)
            if line.startswith("  +  ") and "would write" not in line:
                self.changed += 1
            if line.startswith("  =  "):
                self.same += 1
        return 0


LAUNCH_RECORD = "launch-provider.json"
PROVIDERS = ("anthropic", "openrouter")


def last_launch_provider() -> str | None:
    """The provider this account's last launch installed for. A run with no
    provider of its own — bootstrap from the control agent, fabric-ctl
    upgrade, fabric-model apply — wrote the agent files for anthropic, and a
    session on the broker then had a reviewer file for the other provider,
    which the dispatch guard refused (2026-10-01). Unreadable or unknown is
    None: the default stands."""
    try:
        with open(os.path.join(fabric_writes.state_dir(), LAUNCH_RECORD), encoding="utf-8") as f:
            p = json.load(f).get("provider")
    except (OSError, ValueError, AttributeError):
        return None
    return p if p in PROVIDERS else None


def main(argv: list[str]) -> int:
    dry_run = False
    locale = None
    provider = os.environ.get("AGENT_FABRIC_LAUNCH_PROVIDER") or last_launch_provider() or "anthropic"
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--dry-run":
            dry_run, i = True, i + 1
        elif a == "--provider" and i + 1 < len(argv):
            provider, i = argv[i + 1], i + 2
        elif a.startswith("--provider="):
            provider, i = a[len("--provider="):], i + 1
        elif a == "--locale" and i + 1 < len(argv):
            locale, i = argv[i + 1], i + 2
        elif a.startswith("--locale="):
            locale, i = a[len("--locale="):], i + 1
        else:
            print(f"install-agent-files: unknown argument {a}", file=sys.stderr)
            return 2
    try:
        if locale is not None and not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", locale):
            print(f"install-agent-files: --locale {locale!r} is not a locale tag", file=sys.stderr)
            return 2
        return Installer(provider, dry_run, locale=locale).run()
    except WriteError as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
