#!/usr/bin/env python3
"""Tests for tools/fabric/launch.py's internals; the behaviour is
tests/test_launch_cli.py's, run against the
runtime/openrouter/launch shim (ADR-040 §5 rule 5). What is here is what
that suite cannot reach: the paths that only crash or hang, the signal
handling around the session, the relaunch's environment, and the shim's
own refusal. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import io
import json
import os
import pwd
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
from unittest import mock
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import launch  # noqa: E402
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
from engine_copy import engine_copy  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

SHIM = os.path.join(HERE, "runtime", "openrouter", "launch")
MODULE = os.path.join(HERE, "tools", "fabric", "launch.py")


def clean_env(**extra) -> dict:
    """What a fabric process sees in CI: nothing of this session's launch."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "ANTHROPIC_", "CLAUDE_", "OPENROUTER_"))}
    env.update(extra)
    return env


def fake_routing(**over) -> types.SimpleNamespace:
    """The routing calls launch.resolve makes, answering for one class."""
    res = {"via": "export", "composite": "vendor/m@preset/s", "model": "vendor/m", "shim": "preset/s",
           "source": "defaults", "effort": ("high", "high")}
    r = types.SimpleNamespace(
        normalize_layer=lambda layer, name: None,
        resolve=lambda klass, provider, role, agent, local: dict(res),
        ADAPTERS={"openrouter": types.SimpleNamespace(is_runtime=lambda c: True)},
        exports=lambda provider, role, agent, local: {"ANTHROPIC_DEFAULT_OPUS_MODEL": {"model": "vendor/m@preset/s"}},
        resolve_session=lambda role, agent, local, provider: {"composite": "vendor/s", "source": "defaults"},
        merged_provider=lambda provider, role, agent, local: {"session_effort": None},
        load_review_grade=lambda: {"capability": "code-review"},
        review_grade_ok=lambda model: True,
        effort_phrase=lambda e: "effort high")
    for k, v in over.items():
        setattr(r, k, v)
    return r


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        # print_report reads the host's managed settings (install_agent_files.dispatch_guard_tree): on a host with
        # /etc/claude-code the class block below took the snapshot path and never reached the crash. tests/run.py sets
        # this for CI; a suite started by hand needs it here (root ignores it, as the reader does).
        os.environ["AGENT_FABRIC_MANAGED_ETC"] = f"{tmp}/no-managed-etc"
        def put(path: str, text: str, mode: int = 0o644) -> str:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.chmod(path, mode)
            return path

        print("argv")
        check("--print anywhere; --provider spaced and =; the rest in order",
              launch.parse_argv(["-p", "x", "--print", "--provider", "anthropic", "--verbose"])
              == (True, "anthropic", ["-p", "x", "--verbose"]))
        check("--provider= form", launch.parse_argv(["--provider=anthropic"]) == (False, "anthropic", []))
        check("--print as --provider's value is --print, not a provider",
              launch.parse_argv(["--provider", "--print"]) == (True, "openrouter", []))
        check("a caller's --model, spaced, = and trailing",
              launch.caller_value(["--model", "a"], "--model") == ("a", True, False)
              and launch.caller_value(["--model=b"], "--model") == ("b", True, False)
              and launch.caller_value(["-p", "--model"], "--model") == (None, True, True)
              and launch.caller_value(["-p"], "--model") == (None, False, False))

        print("the session's effort")
        check("the routed level, unless the caller passed one",
              launch.effort_for([], "high") == ("high", False)
              and launch.effort_for(["--effort", "low"], "high") == ("low", True)
              and launch.effort_for(["--effort=max"], "high") == ("max", True))
        check("a trailing bare --effort is the caller's: no level added, none stamped",
              launch.effort_for(["--version", "--effort"], "high") == ("", True)
              and launch.effort_for(["--effort", "low", "--effort"], "high") == ("", True))

        print("the session's command line")
        args = ["--effort", "low", "--model", "m"]
        cmd = launch.session_command("anthropic", "claude-x", True, "low", True, "--append-system-prompt-file", "p", args)
        check("the caller's --model and --effort reach claude once each, the launcher adding neither",
              cmd.count("--effort") == 1 and cmd.count("--model") == 1 and cmd[:3] == ["claude", "--append-system-prompt-file", "p"])
        cmd = launch.session_command("openrouter", "s@p", False, "high", False, "--append-system-prompt-file", "p", [])
        check("…and the launcher's own when the caller passed none, through ori on the broker",
              cmd == ["ori", "claude", "--model", "s@p", "--effort", "high", "--append-system-prompt-file", "p"])

        print("InterWeave's channel")
        cmd = launch.session_command("anthropic", "claude-x", False, "low", False, "--append-system-prompt-file", "p", ["-p", "x"], channel=True)
        check("the flag is added when the plugin is listed, before the caller's arguments (print mode too)",
              cmd[cmd.index("--channels"):cmd.index("--channels") + 2] == ["--channels", "plugin:interweave@interweave"]
              and cmd.index("--channels") < cmd.index("-p"))
        cmd = launch.session_command("anthropic", "claude-x", False, "low", False, "--append-system-prompt-file", "p", ["-p", "x"], channel=False)
        check("…and not when it is not", "--channels" not in cmd)
        cmd = launch.session_command("anthropic", "claude-x", False, "low", False, "--append-system-prompt-file", "p", ["--resume", "s-1"], channel=True)
        check("a resume keeps the flag", cmd.count("--channels") == 1 and cmd[-2:] == ["--resume", "s-1"])
        cmd = launch.session_command("anthropic", "claude-x", False, "low", False, "--append-system-prompt-file", "p", ["--channels", "server:x"], channel=True)
        check("a caller's own --channels is the only one", cmd.count("--channels") == 1 and "server:x" in cmd)
        # The host's real managed file never decides a test: every call names its own, absent or planted.
        nomanaged = f"{tmp}/no-managed/managed-settings.json"

        def installed_at(listed, managed_path=nomanaged):
            home = tempfile.mkdtemp(dir=tmp)
            put(f"{home}/.claude/plugins/installed_plugins.json", json.dumps(listed))
            return home, launch.channel_source("", home, managed_path)[0]
        for listed, why in (({"plugins": {"interweave@interweave": [{"scope": "user"}]}}, "user"), ({"plugins": {}}, "none"),
                            ({"plugins": {"interweave@interweave": []}}, "none"), ({}, "none"), ([], "none")):
            check(f"installed_plugins.json {json.dumps(listed)} reads source {why}", installed_at(listed)[1] == why)
        home = tempfile.mkdtemp(dir=tmp)
        check("no installed_plugins.json reads not installed", launch.channel_installed("", home, nomanaged) is False)
        put(f"{home}/.claude/plugins/installed_plugins.json", "{torn")
        check("a torn file reads not installed, never an error", launch.channel_installed("", home, nomanaged) is False)
        put(f"{home}/cfg/plugins/installed_plugins.json", json.dumps({"plugins": {"interweave@interweave": [{}]}}))
        check("CLAUDE_CONFIG_DIR, when set, is where it is read", launch.channel_source(f"{home}/cfg", home, nomanaged)[0] == "user")

        print("InterWeave's channel from the host's managed settings (j1359)")
        mdir = tempfile.mkdtemp(dir=tmp)

        def managed(doc, name="managed-settings.json"):
            return put(f"{tmp}/m-{os.path.basename(mdir)}-{len(os.listdir(tmp))}/{name}", doc if isinstance(doc, str) else json.dumps(doc))
        good = {"enabledPlugins": {launch.CHANNEL_PLUGIN: True},
                "extraKnownMarketplaces": {launch.CHANNEL_PLUGIN.split("@")[1]: {"source": {"source": "directory", "path": mdir}}}}
        user = {"plugins": {launch.CHANNEL_PLUGIN: [{"scope": "user"}]}}
        h_user, _ = installed_at(user)
        h_none, _ = installed_at({})
        check("managed only: source managed", launch.channel_source("", h_none, managed(good)) == ("managed", ""))
        check("user only: source user, the managed check's reason said", (lambda r: r[0] == "user" and "absent" in r[1])(launch.channel_source("", h_user, nomanaged)))
        check("both: managed wins", launch.channel_source("", h_user, managed(good))[0] == "managed")
        check("neither: none, the reason says why", (lambda r: r[0] == "none" and "absent" in r[1])(launch.channel_source("", h_none, nomanaged)))
        unreadable = managed(good)
        os.chmod(unreadable, 0)
        if os.access(unreadable, os.R_OK):   # root reads a mode-0 file: the control would prove nothing
            check("(running as root: the mode-0 case is skipped)", True)
        else:
            check("an unreadable managed file reads not managed, and the user record still counts",
                  launch.channel_source("", h_user, unreadable)[0] == "user" and launch.channel_source("", h_none, unreadable)[0] == "none")
        os.chmod(unreadable, 0o644)
        check("positive control: the same file readable is managed", launch.channel_source("", h_none, unreadable)[0] == "managed")
        gone = dict(good, extraKnownMarketplaces={launch.CHANNEL_PLUGIN.split("@")[1]: {"source": {"source": "directory", "path": f"{mdir}/gone"}}})
        r = launch.channel_source("", h_none, managed(gone))
        check("a managed path that is missing reads not managed, naming it", r[0] == "none" and "does not exist" in r[1])
        check("…and falls to the user record when there is one", launch.channel_source("", h_user, managed(gone))[0] == "user")
        for label, doc in (("torn JSON", "{torn"), ("not an object", "[]"),
                           ("plugin not enabled", dict(good, enabledPlugins={launch.CHANNEL_PLUGIN: False})),
                           ("enabled as a string", dict(good, enabledPlugins={launch.CHANNEL_PLUGIN: "true"})),
                           ("no marketplace", {"enabledPlugins": good["enabledPlugins"]}),
                           ("a github marketplace", dict(good, extraKnownMarketplaces={launch.CHANNEL_PLUGIN.split("@")[1]: {"source": {"source": "github", "repo": "a/b"}}})),
                           ("a relative path", dict(good, extraKnownMarketplaces={launch.CHANNEL_PLUGIN.split("@")[1]: {"source": {"source": "directory", "path": "rel"}}}))):
            check(f"managed file with {label} reads not managed", launch.channel_source("", h_none, managed(doc))[0] == "none")

        print("the files a launch needs")
        present = put(f"{tmp}/routing/capabilities.json", "{}")
        try:
            launch.require_files(present, f"{tmp}/routing/aliases.json")
            check("a missing routing file is refused", False)
        except launch.Refused as exc:
            check("a missing routing file is refused, by its path", str(exc) == f"{tmp}/routing/aliases.json is missing.")

        # End to end through the shim: the call in launch() is what refuses,
        # not only the helper. A fixture engine with an identity and a
        # binding, and no routing/capabilities.json: a copy of this checkout's
        # code run from the copy's own shim, since the engine root is the
        # code's own checkout (ADR-045 §5 rule 1).
        fixture, state = f"{tmp}/fixture", f"{tmp}/fixture-state"
        engine_copy(fixture, only=("runtime/", "tools/", "routing/"))
        os.remove(f"{fixture}/routing/capabilities.json")
        os.makedirs(f"{fixture}/projects")
        # Its own registry, never the live one (ADR-045 §5 rule 2): the launch
        # starts in no project's working copy, so no project is needed.
        put(f"{fixture}/projects/registry.json", json.dumps({"projects": {}}))
        login = pwd.getpwuid(os.getuid()).pw_name
        put(f"{state}/agents/{login}/binding.json", json.dumps({"agent": login, "role": "backend-dev"}))
        put(f"{tmp}/bin/ori", "#!/usr/bin/env bash\nexit 0\n", 0o755)
        os.makedirs(f"{tmp}/nowhere")
        r = subprocess.run(["bash", f"{fixture}/runtime/openrouter/launch", "--print"], cwd=f"{tmp}/nowhere",
                           capture_output=True, text=True, timeout=60,
                           env=clean_env(AGENT_FABRIC_STATE_DIR=state, HOME=f"{tmp}/home",
                                         PATH=f"{tmp}/bin:{os.environ['PATH']}", PWD=f"{tmp}/nowhere",
                                         AGENT_FABRIC_PYTHON=sys.executable))
        check("a launch with no capabilities.json is refused before anything else, by its path",
              r.returncode == 1 and r.stderr == f"launch: {fixture}/routing/capabilities.json is missing.\n")

        print("settings scopes")
        repo, other = f"{tmp}/repo", f"{tmp}/other"
        for d in (repo, other):
            os.makedirs(d)
            subprocess.run(["git", "init", "-q", d], check=True, timeout=30, env=git_env())
        os.makedirs(f"{repo}/sub")
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(clean_env(REPO_ROOT=other))
        try:
            scopes = launch.settings_scopes(f"{tmp}/home", f"{repo}/sub")
        finally:
            os.environ.clear()
            os.environ.update(saved)
        check("launched from a subdirectory: the repository's scopes and the directory's, never an inherited "
              "REPO_ROOT's",
              f"{repo}/.claude/settings.local.json" in scopes and f"{repo}/sub/.claude/settings.json" in scopes
              and not any(p.startswith(other) for p in scopes))
        check("pins are named", launch.settings_pins(put(f"{tmp}/s1.json", json.dumps(
            {"env": {"ANTHROPIC_MODEL": "x", "OTHER": "y"}, "modelOverrides": {}, "maxEffortLevel": "low"})))
            == ["env.ANTHROPIC_MODEL", "modelOverrides", "maxEffortLevel"])
        check("null and [] are empty, as `or {}` had them",
              launch.settings_pins(put(f"{tmp}/s2.json", "null")) == []
              and launch.settings_pins(put(f"{tmp}/s3.json", "[]")) == [])
        check("an unreadable or non-JSON file is not evidence of pins",
              launch.settings_pins(put(f"{tmp}/s4.json", "{not json")) == []
              and launch.settings_pins(f"{tmp}/absent.json") == [])
        check("JSON that is not an object is told apart (None)",
              launch.settings_pins(put(f"{tmp}/s5.json", "[1]")) is None
              and launch.settings_pins(put(f"{tmp}/s6.json", '"text"')) is None)
        err = io.StringIO()
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(clean_env())
        try:
            with redirect_stderr(err):
                launch.refuse_pins([f"{tmp}/s5.json"], "local")
            refused = False
        except launch.Refused:
            refused = True
        finally:
            os.environ.clear()
            os.environ.update(saved)
        check("…and is said in one line, never a traceback, and does not refuse the launch (it never did)",
              not refused and err.getvalue().count("\n") == 1 and "not a JSON object" in err.getvalue()
              and "Traceback" not in err.getvalue())

        print("resolve")
        local = put(f"{tmp}/local.json", "{}")
        aliases = put(f"{tmp}/aliases.json", json.dumps({"aliases": {"code-high": "opus"}, "env": {}}))
        got = launch.resolve(fake_routing(), aliases, local, "r", "a", "openrouter")
        check("the resolution reaches the report through JSON: a tuple is a list",
              got["classes"]["code-high"]["effort"] == ["high", "high"])
        refusing = fake_routing(ADAPTERS={"openrouter": types.SimpleNamespace(is_runtime=lambda c: False)})
        try:
            launch.resolve(refusing, aliases, local, "r", "a", "openrouter")
            check("a pinned model the adapter does not accept is refused", False)
        except launch.ResolveError as exc:
            check("a pinned model the adapter does not accept is refused, by class",
                  "resolved code-high is 'vendor/m@preset/s', not a model reference the openrouter adapter accepts"
                  == str(exc))
        put(local, "[]")
        try:
            launch.resolve(fake_routing(), aliases, local, "r", "a", "openrouter")
            check("a local override that is not an object is refused", False)
        except launch.ResolveError as exc:
            check("a local override that is not an object is refused, by its type",
                  str(exc) == "model-profile.local.json is list, not an object")

        print("the session model is the provider's (j417)")
        real = launch.load_routing(os.path.join(HERE, "tools", "fabric", "routing.py"))
        glm = "z-ai/glm-5.2@preset/glm2claude-shim"
        src = launch.session_source(False, "agent", "r", "a-1", "/s/model-profile.local.json")
        check("the source names the layer a person fixes it in",
              src == "from routing/profiles.json agents.a-1"
              and launch.session_source(False, "local", "r", "a", "/s/l.json") == "from /s/l.json"
              and launch.session_source(True, "defaults", "r", "a", "l") == "from --model on the command line")
        check("plain claude and the gateway refuse a broker composite, naming the model and its source",
              all((launch.foreign_session_model(real, p, glm, src) or "").startswith(
                  f"the session model '{glm}' (from routing/profiles.json agents.a-1) is not an Anthropic model")
                  for p in ("anthropic", "gateway")))
        check("…and take a native id or claude's aliases",
              all(launch.foreign_session_model(real, "anthropic", m, src) is None
                  for m in ("claude-opus-5-5", "claude-opus-5[1m]", "opus", "sonnet[1m]", "default", "opusplan")))
        check("the broker refuses a native id, naming its broker spelling, and leaves its own spellings to ori",
              "anthropic/claude-opus-5-5" in (launch.foreign_session_model(real, "openrouter", "claude-opus-5-5", src) or "")
              and launch.foreign_session_model(real, "openrouter", glm, src) is None
              and launch.foreign_session_model(real, "openrouter", "x", src) is None)

        print("--print")
        prompt = put(f"{tmp}/prompt.md", "first line\nsecond\n")
        out, err = io.StringIO(), io.StringIO()
        boom = fake_routing(effort_phrase=lambda e: 1 / 0)
        code = None
        try:
            with redirect_stdout(out), redirect_stderr(err):
                launch.print_report(json.loads(json.dumps(got)), boom, label="r/a", agent="a", role="r",
                                    provider="openrouter", session="vendor/s", effective_session="vendor/s",
                                    session_effort="high", caller_effort=False, prompt_file=prompt,
                                    prompt_flag="--append-system-prompt-file")
        except SystemExit as exc:
            code = exc.code
        check("a class block that crashes fails --print (exit 1) with its traceback, never a quiet 0",
              code == 1 and "ZeroDivisionError" in err.getvalue())

        out = io.StringIO()
        skipping = json.loads(json.dumps(got))
        skipping["session"] = {"composite": "claude-x", "source": "agents", "skipped": "z-ai/glm-5.3"}
        with redirect_stdout(out):
            launch.print_report(skipping, fake_routing(), label="r/a", agent="a", role="r", provider="anthropic",
                                session="claude-x", effective_session="claude-x", session_effort="",
                                caller_effort=False, prompt_file=prompt, prompt_flag="--append-system-prompt-file")
        check("a session the merge skipped is said, with the layer used instead",
              "  (the merged session z-ai/glm-5.3 is not an Anthropic model; the agents layer's is used on plain "
              "claude)\n" in out.getvalue())

        # The session's level is said with the layer that decided it: a role layer's effort.session outranks
        # routing/effort.json's, and --print once named the file for both (review 6312407153 F5).
        for over, said in ((None, "  effort  : high  (routing/effort.json)\n"),
                           ({"level": "high", "source": "role"}, "  effort  : high  (the role layer)\n")):
            put(local, "{}")
            layered = launch.resolve(fake_routing(merged_provider=lambda provider, role, agent, local, o=over:
                                                  {"session_effort": o}), aliases, local, "r", "a", "openrouter")
            out = io.StringIO()
            with redirect_stdout(out):
                launch.print_report(layered, fake_routing(), label="r/a", agent="a", role="r", provider="openrouter",
                                    session="vendor/s", effective_session="vendor/s", session_effort="high",
                                    caller_effort=False, prompt_file=prompt, prompt_flag="--append-system-prompt-file")
            check(f"the session's level names the layer that decided it ({said.strip()})", said in out.getvalue(),
                  out.getvalue())

        print("TMPDIR")
        old_umask = os.umask(0o022)
        try:
            launch.make_tmpdir(f"{tmp}/var/agent-fabric-x")
            made = os.stat(f"{tmp}/var/agent-fabric-x").st_mode & 0o777
            os.chmod(f"{tmp}/var/agent-fabric-x", 0o755)
            launch.make_tmpdir(f"{tmp}/var/agent-fabric-x")
            kept = os.stat(f"{tmp}/var/agent-fabric-x").st_mode & 0o777
        finally:
            os.umask(old_umask)
        check("a new per-login TMPDIR is 700 whatever the umask; one that exists is left as it is",
              made == 0o700 and kept == 0o755)
        os.symlink(f"{tmp}/var/agent-fabric-x", f"{tmp}/var/agent-fabric-link")
        try:
            launch.make_tmpdir(f"{tmp}/var/agent-fabric-link")
            linked = None
        except launch.Refused as exc:
            linked = str(exc)
        check("a symlink where the per-login TMPDIR goes is refused, naming it",
              linked is not None and "agent-fabric-link" in linked, linked)
        with open(f"{tmp}/var/agent-fabric-file", "w") as f:
            f.write("not a directory\n")
        try:
            launch.make_tmpdir(f"{tmp}/var/agent-fabric-file")
            plain = None
        except launch.Refused as exc:
            plain = str(exc)
        check("…and so is a regular file of this account's own",
              plain is not None and "agent-fabric-file" in plain and "not a directory" in plain, plain)
        real_euid = os.geteuid
        os.geteuid = lambda: real_euid() + 1
        try:
            try:
                launch.make_tmpdir(f"{tmp}/var/agent-fabric-x")
                foreign = None
            except launch.Refused as exc:
                foreign = str(exc)
            launch.make_tmpdir(f"{tmp}/var/agent-fabric-x", ours=False)
            set_by_account = True
        except launch.Refused:
            set_by_account = False
        finally:
            os.geteuid = real_euid
        check("a per-login TMPDIR another account owns is refused, naming its owner",
              foreign is not None and f"uid {os.geteuid()}" in foreign, foreign)
        check("…but a TMPDIR the account set itself is taken whoever owns it (/tmp is root's)", set_by_account)

        print("the agent files")
        fab = f"{tmp}/fab"
        put(f"{fab}/runtime/claude-code/install-agent-files.sh", "exit 3\n")
        rec_state = f"{tmp}/state-rec"
        try:
            launch.install_agent_files(fab, "anthropic", rec_state)
            check("an installer that fails stops the launch", False)
        except launch.Refused as exc:
            check("an installer that fails stops the launch, naming the provider",
                  "could not install the capability-class agent files for anthropic" in str(exc))
        put(f"{fab}/runtime/claude-code/install-agent-files.sh", "exit 0\n")
        try:
            launch.install_agent_files(fab, "anthropic")
            check("…and one that succeeds does not", True)
        except launch.Refused:
            check("…and one that succeeds does not", False)
        check("…a failed install records no provider", not os.path.exists(f"{rec_state}/launch-provider.json"))
        launch.install_agent_files(fab, "openrouter", rec_state)
        recorded = json.load(open(f"{rec_state}/launch-provider.json"))
        check("a successful install records its provider for the next run with none (install_agent_files.py)",
              recorded.get("provider") == "openrouter" and recorded.get("at", "").endswith("Z")
              and not [n for n in os.listdir(rec_state) if ".tmp-" in n], (recorded, os.listdir(rec_state)))

        check("a help read asks for help; a prompt after -- that says --help does not",
              launch.asks_help(["--help"]) and launch.asks_help(["--model", "x", "-h"])
              and not launch.asks_help(["--", "--help"]) and not launch.asks_help(["--version"]))

        print("the session is a child")
        # The launcher ignores Ctrl-C while the session runs, forwards
        # SIGTERM to it, and returns the session's status.
        child = ("trap 'echo got-term; exit 7' TERM; echo ready; while :; do sleep 0.1; done")
        p = subprocess.Popen([sys.executable, "-c",
                              f"import sys; sys.path.insert(0, {os.path.dirname(MODULE)!r}); import launch; "
                              f"sys.exit(launch.run_session(['bash', '-c', {child!r}]))"],
                             stdout=subprocess.PIPE, text=True, start_new_session=True)
        ready = p.stdout.readline().strip()
        p.send_signal(signal.SIGINT)
        time.sleep(0.3)
        alive_after_int = p.poll() is None
        p.send_signal(signal.SIGTERM)
        rest, _ = p.communicate(timeout=10)
        check("SIGINT to the launcher leaves it and the session running", ready == "ready" and alive_after_int)
        check("SIGTERM is forwarded and the session's status is the launcher's",
              "got-term" in rest and p.returncode == 7)
        check("a session ended by a signal is 128+n",
              launch.run_session(["bash", "-c", "kill -TERM $$"]) == 143)
        with redirect_stderr(io.StringIO()) as err:
            status = launch.run_session([f"{tmp}/no-such-command"])
        check("a session that cannot start is 127 and one line, not a traceback",
              status == 127 and err.getvalue().count("\n") == 1)

        print("the relaunch")
        calls = []
        launch_reexec = launch.reexec
        launch.reexec = lambda env, args: calls.append((env, args)) or (_ for _ in ()).throw(SystemExit(0))
        state = f"{tmp}/state"
        put(f"{state}/binding.json", json.dumps({"session": "sess-9"}))
        # The launch's start is one value, taken once: a marker is obeyed only when it was requested at or after it, and the
        # cases below run seconds apart (a loaded run took longer than the 5 s that stood here, and a later case then
        # met its own marker as stale: exit with no resume). Passing the clock at each call made "after" a race.
        launched = int(time.time())
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(launched + 5))
        put(f"{state}/restart.json", json.dumps({"requested_at": when, "status": "done", "piece": "claude",
                                                 "from": "1", "to": "2"}))
        saved = dict(os.environ)
        os.environ["AGENT_FABRIC_PULLED"] = "1"
        # No profile to read: the running login's real declaration must not reach the arguments checked below.
        os.environ["AGENT_FABRIC_RESUME_PROFILES"] = f"{tmp}/no-profiles.json"
        try:
            with redirect_stderr(io.StringIO()):
                launch.restart(state, launched, True, 143, ["--resume", "old", "-p", "x"], tmp, tmp)
        except SystemExit:
            pass
        finally:
            os.environ.clear()
            os.environ.update(saved)
            launch.reexec = launch_reexec
        check("a relaunch drops AGENT_FABRIC_PULLED (the next launch may pull again) and resumes the stopped session",
              len(calls) == 1 and "AGENT_FABRIC_PULLED" not in calls[0][0]
              and calls[0][1] == ["-p", "x", "--resume", "sess-9"])
        check("…and the marker is consumed", not os.path.exists(f"{state}/restart.json"))
        # A restart replays the original --provider; the agent layer's declaration replaces it (j411 review F1).
        login = pwd.getpwuid(os.geteuid()).pw_name
        put(f"{tmp}/profiles.json", json.dumps({"agents": {login: {"launch_provider": "openrouter"}}}))
        for orig, want in ((["--provider", "anthropic", "-p", "x"], ["--provider", "openrouter", "-p", "x", "--resume", "sess-9"]),
                           (["--provider=gateway", "-p", "x"], ["--provider=openrouter", "-p", "x", "--resume", "sess-9"])):
            calls.clear()
            put(f"{state}/restart.json", json.dumps({"requested_at": when, "status": "done", "piece": "claude",
                                                     "from": "1", "to": "2"}))
            launch.reexec = lambda env, args: calls.append((env, args)) or (_ for _ in ()).throw(SystemExit(0))
            os.environ["AGENT_FABRIC_RESUME_PROFILES"] = f"{tmp}/profiles.json"
            try:
                with redirect_stderr(io.StringIO()):
                    launch.restart(state, launched, True, 143, orig, tmp, tmp)
            except SystemExit:
                pass
            finally:
                os.environ.clear()
                os.environ.update(saved)
                launch.reexec = launch_reexec
            check(f"a restart relaunches on the declared provider, not the original's ({orig[0]})",
                  len(calls) == 1 and calls[0][1] == want)
        # j417: a declaration that moves the session to another column drops what the original chose for the old
        # one's models; a move within a column (anthropic and the gateway) keeps it.
        glm = "z-ai/glm-5.2@preset/glm2claude-shim"
        put(f"{tmp}/profiles.json", json.dumps({"agents": {login: {"launch_provider": "anthropic"}}}))
        for orig, want in ((["--provider", "openrouter", "--model", glm, "--effort=max", "--verbose"],
                            ["--provider", "anthropic", "--verbose", "--resume", "sess-9"]),
                           (["--model", glm, "--fallback-model", "x/y", "--", "--model"],
                            ["--provider", "anthropic", "--", "--model", "--resume", "sess-9"]),
                           (["--provider", "gateway", "--model", "claude-sonnet-5", "--effort", "low"],
                            ["--provider", "anthropic", "--model", "claude-sonnet-5", "--effort", "low", "--resume", "sess-9"])):
            calls.clear()
            put(f"{state}/restart.json", json.dumps({"requested_at": when, "status": "done", "piece": "claude",
                                                     "from": "1", "to": "2"}))
            launch.reexec = lambda env, args: calls.append((env, args)) or (_ for _ in ()).throw(SystemExit(0))
            os.environ["AGENT_FABRIC_RESUME_PROFILES"] = f"{tmp}/profiles.json"
            err = io.StringIO()
            try:
                with redirect_stderr(err):
                    launch.restart(state, launched, True, 143, orig, tmp, tmp)
            except SystemExit:
                pass
            finally:
                os.environ.clear()
                os.environ.update(saved)
                launch.reexec = launch_reexec
            moved = orig[:2] != ["--provider", "gateway"]
            check(f"a restart onto another column drops the old one's model and effort, a move within one keeps them "
                  f"({' '.join(orig[:2])})",
                  len(calls) == 1 and calls[0][1] == want and calls[0][0].get(launch.RESTARTING) == "1"
                  and ("dropped what the original launch passed for openrouter's models" in err.getvalue()) == moved,
                  f"{calls[-1][1] if calls else None}\n{err.getvalue()}")
        check("without_options: spaced and =, a trailing bare flag, nothing after --",
              launch.without_options(["--model", "a", "-p", "--effort=x", "--", "--effort", "y"], launch.PROVIDER_BOUND)
              == (["-p", "--", "--effort", "y"], ["--model", "a", "--effort=x"])
              and launch.without_options(["-p", "--model"], ("--model",)) == (["-p"], ["--model"]))
        check("the caller's resume flags are replaced, a bare -r keeps the option after it",
              launch.without_resume(["-c", "--resume=a", "-r", "--model", "m", "--continue", "x"])
              == ["--model", "m", "x"])
        def refused(fn, *a) -> str | None:
            try:
                fn(*a)
            except launch.Refused as exc:
                return str(exc)
            return None
        hook = '{"hooks":{}}'
        check("--settings is refused for openrouter and let through for anthropic and gateway",
              refused(launch.refuse_passthrough, ["--settings", hook]) is not None
              and refused(launch.refuse_passthrough, ["--settings=x.json"], "openrouter") is not None
              and refused(launch.refuse_passthrough, ["--settings", hook], "anthropic") is None
              and refused(launch.refuse_passthrough, ["--settings=x.json"], "gateway") is None)
        check("--setting-sources is refused for every provider",
              all(refused(launch.refuse_passthrough, ["--setting-sources", "user"], p) is not None
                  for p in ("openrouter", "anthropic", "gateway")))
        check("a --settings JSON without a pin passes the pin test, and one with env.ANTHROPIC_* or modelOverrides does not",
              refused(launch.refuse_cli_settings, ["--settings", hook], "/w", "local.json") is None
              and "env.ANTHROPIC_BASE_URL" in (refused(launch.refuse_cli_settings, ["--settings",
                                               '{"env":{"ANTHROPIC_BASE_URL":"u"}}'], "/w", "local.json") or "")
              and "modelOverrides" in (refused(launch.refuse_cli_settings, ["--settings={\"modelOverrides\":{}}"], "/w", "l") or ""))
        pin = '{"modelOverrides":{"a":"b"}}'
        check("a --settings is tested wherever it stands: after a `--` that is an option's value, claude still parses it",
              all("modelOverrides" in (refused(launch.refuse_cli_settings, args, "/w", "l") or "")
                  for args in (["-n", "--", "--settings", pin], ["--model", "--", "--settings=" + pin],
                               ["--add-dir", "--", "--settings", pin])))
        check("a value claude reads as JSON is read as JSON here: a BOM in front, a no-break space behind",
              all("modelOverrides" in (refused(launch.refuse_cli_settings, ["--settings", v], "/w", "l") or "")
                  for v in ("\ufeff" + pin, pin + "\u00a0", "\u2028" + pin + "\u2028")))
        pin_dir = tempfile.mkdtemp(prefix="test_launch.")
        try:
            with open(f"{pin_dir}/pin.json", "w", encoding="utf-8") as fh:
                fh.write('{"maxEffortLevel":"low"}')
            with open(f"{pin_dir}/{{x", "w", encoding="utf-8") as fh:
                fh.write('{"modelOverrides":{}}')
            with open(f"{pin_dir}/bom.json", "w", encoding="utf-8-sig") as fh:
                fh.write('{"modelOverrides":{}}')
            check("a name that starts with a brace but is no JSON is a file claude reads; a BOM does not hide a pin",
                  all("modelOverrides" in (refused(launch.refuse_cli_settings, ["--settings", n], pin_dir, "l") or "")
                      for n in ("{x", "bom.json")))
            check("a --settings file is read relative to the launch directory; a missing one is the harness's refusal",
                  "maxEffortLevel" in (refused(launch.refuse_cli_settings, ["--settings", "pin.json"], pin_dir, "l") or "")
                  and refused(launch.refuse_cli_settings, ["--settings", "absent.json"], pin_dir, "l") is None)
        finally:
            shutil.rmtree(pin_dir, ignore_errors=True)
        check("…and --from-pr and --teleport, with or without a value, are resume flags too",
              launch.without_resume(["--from-pr", "12", "--teleport", "--model", "m", "--from-pr=3", "--teleport=x", "y"])
              == ["--model", "m", "y"])
        check("only path options' values are made absolute; JSON and absolute paths are left",
              launch.absolute_path_options(["--add-dir", "d", "--settings", "{}", "--mcp-config=/m", "--model", "f",
                                            "--settings=s"], "/w")
              == ["--add-dir", "/w/d", "--settings", "{}", "--mcp-config=/m", "--model", "f", "--settings=/w/s"])

        print("an upgrade the launcher waits for")
        marker = put(f"{tmp}/up/restart.json", json.dumps({"requested_at": when, "status": "pending",
                                                           "piece": "claude", "from": "1", "to": "2"}))
        binding = put(f"{tmp}/up/binding.json", json.dumps({"session": "sess-7"}))

        def finish_later() -> None:
            time.sleep(1.5)
            put(marker, json.dumps({"requested_at": when, "status": "done", "piece": "claude", "from": "1",
                                    "to": "2", "installed": "2"}))
        t = threading.Thread(target=finish_later)
        t.start()
        err = io.StringIO()
        with redirect_stderr(err):
            resumed = launch.read_restart(marker, launched, binding, "30")
        t.join()
        check("a pending upgrade is waited for, and the session resumed once it is done",
              resumed == "sess-7" and "waiting for it" in err.getvalue()
              and "claude upgraded 1 → 2; resuming the session on it." in err.getvalue())
        put(marker, json.dumps({"requested_at": when, "status": "pending", "piece": "claude", "to": "2"}))
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {os.path.dirname(MODULE)!r}); "
                            f"import launch; print(launch.read_restart({marker!r}, 0, {binding!r}, '1'))"],
                           capture_output=True, text=True, timeout=20)
        check("…and one that never finishes is waited for no longer than AGENT_FABRIC_RESTART_WAIT_S",
              r.stdout.strip() == "sess-7" and "did not finish within 1 s" in r.stderr)

        print("the restart wait (review of #79)")
        put(f"{state}/binding.json", json.dumps({"session": "sess-9"}))

        def restart_with(wait):
            put(f"{state}/restart.json", json.dumps({"requested_at": when, "status": "done", "piece": "claude",
                                                     "from": "1", "to": "2"}))
            calls.clear()
            launch.reexec = lambda env, args: calls.append((env, args)) or (_ for _ in ()).throw(SystemExit(0))
            saved = dict(os.environ)
            os.environ["AGENT_FABRIC_RESTART_WAIT_S"] = wait
            # The running login's real declaration (an anthropic account adds --provider) must not reach the arguments.
            os.environ["AGENT_FABRIC_RESUME_PROFILES"] = f"{tmp}/no-profiles.json"
            err = io.StringIO()
            try:
                with redirect_stderr(err):
                    launch.restart(state, launched, True, 143, [], tmp, tmp)
            except SystemExit:
                pass
            finally:
                os.environ.clear()
                os.environ.update(saved)
                launch.reexec = launch_reexec
            return err.getvalue()
        restart_with("")
        check("an EMPTY AGENT_FABRIC_RESTART_WAIT_S is the default, as the bash's :-600 had it: the session resumes",
              len(calls) == 1 and calls[0][1] == ["--resume", "sess-9"], str(calls))
        said = restart_with("ten")
        check("a malformed one is said in one launch: line naming it, and the resume is given up",
              calls == [] and said.count("\n") == 1 and said.startswith("launch: AGENT_FABRIC_RESTART_WAIT_S is 'ten'"),
              said)

        print("a fast-forward does not fetch again (j224)")
        # The verdict's fetch is the only network step: a pull fetched a second time, and a failure there
        # (python-dev-03's relaunch of 2026-11-09) was said as "cannot fast-forward" on a clean checkout.
        gtmp = tempfile.mkdtemp(dir=tmp)
        genv = git_env()

        def gg(cwd, *a):
            return subprocess.run(["git", "-C", cwd, *a], env=genv, capture_output=True, text=True, timeout=60, check=True)
        gg(gtmp, "init", "-q", "-b", "main", "up")
        gg(f"{gtmp}/up", "commit", "-q", "--allow-empty", "-m", "one")
        gg(gtmp, "clone", "-q", "up", "w")
        gg(f"{gtmp}/up", "commit", "-q", "--allow-empty", "-m", "two")
        gg(f"{gtmp}/w", "fetch", "-q", "origin", "main")
        gg(f"{gtmp}/w", "remote", "set-url", "origin", f"{gtmp}/gone")
        gtip = gg(f"{gtmp}/w", "rev-parse", "origin/main").stdout
        check("control: a pull of the same clean checkout fails once origin is unreachable again",
              subprocess.run(["git", "-C", f"{gtmp}/w", "pull", "-q", "--ff-only", "origin", "main"], env=genv,
                             capture_output=True, timeout=60).returncode != 0)
        check("the launcher's fast-forward uses the fetched origin/main and needs no network",
              launch.pull_ff(f"{gtmp}/w") == ("ok", "") and gg(f"{gtmp}/w", "rev-parse", "HEAD").stdout == gtip)
        gg(f"{gtmp}/w", "reset", "-q", "--hard", "HEAD~1")
        gg(f"{gtmp}/w", "commit", "-q", "--allow-empty", "-m", "local")
        status, why = launch.pull_ff(f"{gtmp}/w")
        check("a real refusal carries git's own words", status == "failed" and "fast-forward" in why.lower(), why)

        print("a refused fast-forward carries git's own words (review of #547, F2)")

        def merge_refused_run(repo, *args, check=True, timeout=120, overwrite=False, **kw):
            out = "1\n" if args[:1] == ("rev-list",) else ""
            if args[:1] == ("merge",):
                return types.SimpleNamespace(returncode=128, stdout="", stderr="fatal: index.lock held by pid 4242\nhint: x\n" if not overwrite else
                                       "error: Your local changes would be overwritten by merge:\n\tf\nPlease commit them.\nAborting\n")
            return types.SimpleNamespace(returncode=0, stdout=out, stderr="")
        saved_run, launch.git.run = launch.git.run, merge_refused_run
        saved_env = dict(os.environ)
        os.environ.pop("AGENT_FABRIC_ALLOW_STALE", None)
        os.environ.pop("AGENT_FABRIC_PULLED", None)
        try:
            with redirect_stderr(io.StringIO()):
                launch.keep_fabric_current(tmp, [])
            check("a clean checkout git refuses is refused", False)
        except launch.Refused as exc:
            check("…naming git's line, not the guess about local commits",
                  "index.lock held by pid 4242" in str(exc) and "local commits or changes" not in str(exc), str(exc))
        finally:
            launch.git.run = saved_run
            os.environ.clear()
            os.environ.update(saved_env)

        merge_refused_overwrite = lambda *a, **kw: merge_refused_run(*a, overwrite=True, **kw)  # noqa: E731
        launch.git.run = merge_refused_overwrite
        check("the cause is git's first error: line, not the advice or the trailing Aborting",
              launch.pull_ff(tmp) == ("failed", "error: Your local changes would be overwritten by merge:"))
        launch.git.run = saved_run

        print("a pull the bound ends (review of #79)")
        GitError = launch.git.GitError

        def fake_git_run(repo, *args, check=True, timeout=120, **kw):
            if args[:1] == ("merge",):
                raise GitError("git merge", f"no answer within {timeout:g} s")
            out = "1\n" if args[:1] == ("rev-list",) else ""
            return types.SimpleNamespace(returncode=0, stdout=out, stderr="")
        saved_run, launch.git.run = launch.git.run, fake_git_run
        saved_env = dict(os.environ)
        os.environ.pop("AGENT_FABRIC_ALLOW_STALE", None)
        os.environ.pop("AGENT_FABRIC_PULLED", None)
        try:
            with redirect_stderr(io.StringIO()):
                launch.keep_fabric_current(tmp, [])
            check("a timed-out pull is refused", False)
        except launch.Refused as exc:
            check("a timed-out pull is said as a timeout, with the lock it may leave, never as 'cannot fast-forward'",
                  "fast-forward did not answer within 120 s" in str(exc) and "index.lock" in str(exc)
                  and "cannot fast-forward" not in str(exc), str(exc))
        finally:
            launch.git.run = saved_run
            os.environ.clear()
            os.environ.update(saved_env)
        check("the departures list names both new bounds", "git.py's 120 s" in launch.__doc__
              and "HELPER_TIMEOUT_S" in launch.__doc__)

        print("the session's signals and descriptors (review of #79)")
        # The session here is a Python child reading its own mask and
        # descriptor table: bash cannot be the probe, since `bash -c` on
        # these hosts ignores SIGQUIT itself, whatever it inherited. SIGQUIT
        # starts at its default, as in a terminal; whatever runs this suite
        # may ignore it already.
        child = ("import os; m = [l for l in open('/proc/self/status') if l.startswith('SigIgn')][0].split()[1]; "
                 "open(%r, 'w').write(m); open(%r, 'w').write('leaked' if os.path.exists('/proc/self/fd/%%d' %% "
                 "int(os.environ['W'])) else 'clean')") % (f"{tmp}/sig", f"{tmp}/fds")
        probe = ("import os, signal, sys; signal.signal(signal.SIGQUIT, signal.SIG_DFL); "
                 "sys.path.insert(0, %r); import launch; "
                 "r, w = os.pipe(); os.set_inheritable(w, True); os.environ['W'] = str(w); "
                 "sys.exit(launch.run_session([sys.executable, '-c', %r]))") % (os.path.dirname(launch.__file__), child)
        subprocess.run([sys.executable, "-c", probe], timeout=60)
        ignored = int(open(f"{tmp}/sig").read().strip(), 16)
        check("the session ignores SIGINT and SIGQUIT, as bash's `&` job did",
              bool(ignored & (1 << 1)) and bool(ignored & (1 << 2)), hex(ignored))
        check("…and a descriptor the launcher holds does not reach it (close_fds)",
              open(f"{tmp}/fds").read().strip() == "clean")

        print("the opening")
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(clean_env())
        try:
            check("a bare launch opens; a caller's prompt, -p, --version or -- does not",
                  launch.wants_opening([]) and launch.wants_opening(["--resume", "abc"])
                  and launch.wants_opening(["--resume"]) and not launch.wants_opening(["do it"])
                  and not launch.wants_opening(["-p"]) and not launch.wants_opening(["--"]))
        finally:
            os.environ.clear()
            os.environ.update(saved)

        print("ori's auth")
        check("authenticated AND from the environment, nothing less",
              launch.ori_auth_ok('{"ok":true,"data":{"authenticated":true,"source":{"kind":"environment"}}}')
              and not launch.ori_auth_ok('{"data":{"authenticated":true,"source":{"kind":"workspace"}}}')
              and not launch.ori_auth_ok('{"data":{"authenticated":false,"source":{"kind":"environment"}}}')
              and not launch.ori_auth_ok("not json") and not launch.ori_auth_ok("[]"))

        print("the launch directory")
        real = os.path.join(tmp, "real")
        os.makedirs(real)
        link = os.path.join(tmp, "link")
        os.symlink(real, link)
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {os.path.dirname(MODULE)!r}); "
                            "import launch; print(launch.logical_cwd())"], cwd=link,
                           env=clean_env(PWD=link), capture_output=True, text=True, timeout=30)
        check("$PWD as bash has it: the symlinked path the launch was given", r.stdout.strip() == link)
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {os.path.dirname(MODULE)!r}); "
                            "import launch; print(launch.logical_cwd())"], cwd=real,
                           env=clean_env(PWD="/"), capture_output=True, text=True, timeout=30)
        check("…and the real directory when PWD names another", r.stdout.strip() == real)

        print("a closed stdout")
        code = ("import sys; sys.path.insert(0, %r); import launch\n"
                "def flood(argv):\n    [print('x' * 80) for _ in range(100000)]\n    return 0\n"
                "launch.launch = flood\nsys.exit(launch.main([]))\n") % os.path.dirname(MODULE)
        r = subprocess.run(["bash", "-c", 'set -o pipefail; "$0" -c "$1" | head -c 1 >/dev/null; echo "rc=${PIPESTATUS[0]}"',
                            sys.executable, code], capture_output=True, text=True, timeout=60)
        check("`--print | head` ends quietly with 141, as bash's SIGPIPE did",
              r.stdout.strip() == "rc=141" and "Traceback" not in r.stderr and "Exception" not in r.stderr)

        print("the shim")
        r = subprocess.run(["bash", SHIM, "--print"], env=clean_env(AGENT_FABRIC_PYTHON=f"{tmp}/no-python"),
                           capture_output=True, text=True, timeout=30)
        check("no pinned interpreter: exit 127, one line naming the path and the install",
              r.returncode == 127 and r.stdout == "" and r.stderr.count("\n") == 1
              and f"{tmp}/no-python" in r.stderr and "python_pin.py install" in r.stderr)
        r = subprocess.run(["bash", SHIM, "--provider", "nowhere"], env=clean_env(AGENT_FABRIC_PYTHON=sys.executable),
                           capture_output=True, text=True, timeout=30)
        check("the shim runs the module by absolute path, its argv untouched",
              r.returncode == 1 and r.stderr == "launch: --provider must be openrouter, anthropic or gateway, not 'nowhere'\n")

        print("two launchers in one process")
        # A fixture copy and the real launcher loaded in one process each run
        # their own parts: the package is loaded by path, and a second load
        # must not take the first one's cached parts (#102's review).
        copy = f"{tmp}/copy/tools/fabric"
        os.makedirs(copy)
        shutil.copytree(os.path.join(os.path.dirname(MODULE), "launcher"), f"{copy}/launcher",
                        ignore=shutil.ignore_patterns("__pycache__"))
        for f in ("launch.py", "git.py", "roots.py", "launch_provider_record.py", "resume_folder.py", "last_session.py", "addenda_check.py", "launch_locale.py", "process.py", "operator_checkout.py"):   # launcher/holder.py loads these: its locale rules, the record it leaves
            shutil.copy(os.path.join(os.path.dirname(MODULE), f), f"{copy}/{f}")
        os.makedirs(f"{copy}/gzcoord/carrier")      # launcher/session.py loads the carrier's names
        shutil.copy(os.path.join(os.path.dirname(MODULE), "gzcoord", "carrier", "__init__.py"), f"{copy}/gzcoord/carrier/__init__.py")
        os.makedirs(f"{tmp}/copy/runtime")
        shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(MODULE))), "runtime", "identity.py"), f"{tmp}/copy/runtime/identity.py")   # launcher/base.py and launch_locale.py load it
        code = ("import importlib.util, inspect, sys\n"
                "def load(name, path):\n"
                "    spec = importlib.util.spec_from_file_location(name, path)\n"
                "    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m\n"
                "a = load('launch_a', sys.argv[1]); b = load('launch_b', sys.argv[2])\n"
                "print(inspect.getsourcefile(a.helper)); print(inspect.getsourcefile(b.helper))\n"
                "print(a.helper is b.helper)\n")
        r = subprocess.run([sys.executable, "-I", "-c", code, MODULE, f"{copy}/launch.py"],
                           capture_output=True, text=True, timeout=60)
        files = r.stdout.splitlines()
        # Resolved on both sides: launch.py names its parts by realpath, and a
        # clone or $TMPDIR may sit behind a symlink.
        real = [os.path.realpath(f) for f in files[:2]]
        check("each launcher runs its own parts, whichever loaded first",
              r.returncode == 0 and len(files) == 3
              and real[0].startswith(os.path.realpath(os.path.dirname(MODULE)) + os.sep)
              and real[1].startswith(os.path.realpath(copy) + os.sep) and files[2] == "False", f"{r.stdout}{r.stderr}")

    print("foreign_owner: whose dirt a job's working copy holds")
    real_helper = launch.helper
    try:
        def listing(stdout: str, rc: int = 0):
            launch.helper = lambda *a, **k: types.SimpleNamespace(stdout=stdout, returncode=rc)
        wt = os.path.realpath(tempfile.gettempdir())
        jobs = [{"id": "j1", "state": "active"}, {"id": "j2", "state": "queued", "worktree": wt},
                {"id": "j3", "state": "done", "worktree": wt + "/elsewhere"},
                {"id": "j4", "state": "dropped", "worktree": wt + "/gone"}]
        listing(json.dumps(jobs))
        check("another unfinished job's worktree is named", launch.foreign_owner(wt, "j1", "/f") == "j2")
        check("…positive control: the job's own record, and a done or dropped job's, are not foreign",
              launch.foreign_owner(wt, "j2", "/f") == "" and launch.foreign_owner(wt + "/elsewhere", "j1", "/f") == ""
              and launch.foreign_owner(wt + "/gone", "j1", "/f") == "")
        for label, out, rc in (("not JSON", "{no", 0), ("a failed listing", "[]", 1), ("not a list", "{}", 0)):
            listing(out, rc)
            check(f"an unreadable job list ({label}) is unknown, not nobody's", launch.foreign_owner(wt, "j1", "/f") is None)
        launch.helper = lambda *a, **k: None
        check("…a listing that could not run is unknown", launch.foreign_owner(wt, "j1", "/f") is None)
    finally:
        launch.helper = real_helper

    # j173: the folder a resume starts in, from odd transcripts and bindings (the CLI cases are test_launch_cli.py's).
    sess_mod = sys.modules["fabric_launcher.session"]
    with tempfile.TemporaryDirectory() as tmp:
        home, ran, other, wcdir = (f"{tmp}/{n}" for n in ("home", "ran", "other", "wc"))
        for d in (home, ran, other, wcdir):
            os.makedirs(d)
        # ran is a git copy, the kind of folder outside ~/projects a resume starts in; TMPDIR is the test's own, not the session's
        # (a run from a scratchpad would put every fixture under a scratch root).
        os.mkdir(f"{ran}/.git")
        env_patch = mock.patch.dict(os.environ, {"TMPDIR": f"{tmp}/own-tmp"})
        env_patch.start()
        os.environ.pop("CLAUDE_CODE_TMPDIR", None)

        def write_transcript(root: str, session: str, lines: list[str]) -> None:
            os.makedirs(f"{root}/projects/-p-{session}", exist_ok=True)
            with open(f"{root}/projects/-p-{session}/{session}.jsonl", "w", encoding="utf-8") as fh:
                fh.write("".join(line + "\n" for line in lines))
        good = json.dumps({"cwd": ran})
        write_transcript(f"{home}/.claude", "s1", [good, "not json", json.dumps({"cwd": "relative/dir"}), json.dumps({"cwd": 7}),
                                                   json.dumps([1, 2]), "[" * 200000])
        check("the latest record that names an absolute folder wins; torn, relative, non-string, non-object and over-nested lines are skipped",
              launch.transcript_cwd(home, "s1") == ran)
        write_transcript(f"{home}/.claude", "s2", ["[" * 200000, json.dumps({"cwd": "rel"})])
        check("a transcript with no usable cwd is unknown, not home", launch.transcript_cwd(home, "s2") is None)
        write_transcript(f"{home}/.claude", "other-session", [json.dumps({"cwd": other})])
        for bad in ("*", "[o]ther-session", "../-p-other-session/other-session", "", "a/b"):
            check(f"a session that is not an id ({bad!r}) is never a pattern", launch.transcript_cwd(home, bad) is None)
        write_transcript(f"{tmp}/cfg", "s3", [json.dumps({"cwd": ran})])
        check("CLAUDE_CONFIG_DIR is where the transcripts are looked for", launch.transcript_cwd(home, "s3", f"{tmp}/cfg") == ran
              and launch.transcript_cwd(home, "s3") is None)
        binding = f"{tmp}/binding.json"
        for session in ("*", "[o]ther-session", ["x"]):
            with open(binding, "w", encoding="utf-8") as fh:
                json.dump({"session": session, "working_copy": wcdir}, fh)
            folder, why = launch.launch_folder(home, home, ["--continue"], binding)
            check(f"a binding whose session is {session!r} never reaches another session's folder: the working copy",
                  folder == wcdir and "no transcript of the session names its folder" in why, f"{folder} {why}")
        with open(binding, "w", encoding="utf-8") as fh:
            json.dump({"session": "s1", "working_copy": wcdir}, fh)
        real_own = sess_mod.own_dir
        sess_mod.own_dir = lambda path: path != ran
        try:
            folder, why = launch.launch_folder(home, home, ["--resume", "s1"], binding)
            check("a transcript folder another login owns counts as gone: the binding's working copy",
                  folder == wcdir and "is gone or not this account's" in why, f"{folder} {why}")
        finally:
            sess_mod.own_dir = real_own
        check("a binding that is not JSON is unknown: ~/projects, never home",
              launch.launch_folder(home, home, ["--continue"], f"{tmp}/missing.json")[0] == f"{home}/projects")

        # j1420: a transcript folder counts only under ~/projects or in a git copy, and under no scratch root.
        os.makedirs(f"{home}/projects/copy")
        plain = f"{tmp}/plain"
        os.makedirs(plain)
        scratch = {"launcher": f"{home}/agent-fabric-tmp/claude-1/sp", "TMPDIR": f"{tmp}/own-tmp/sp",
                   "CLAUDE_CODE_TMPDIR": f"{tmp}/cct/sp", "claude-uid": f"{tmp}/own-tmp/claude-{os.geteuid()}/s/sp"}
        for d in scratch.values():
            os.makedirs(d)
        inproj = f"{home}/projects/copy"

        def folder_for(cwds: list[str], session: str = "s9", wc: str = wcdir, **env: str) -> tuple[str, str]:
            write_transcript(f"{home}/.claude", session, [json.dumps({"cwd": c}) for c in cwds])
            with open(binding, "w", encoding="utf-8") as fh:
                json.dump({"session": session, "working_copy": wc}, fh)
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_TMPDIR": f"{tmp}/cct", **env}):
                return launch.launch_folder(home, home, ["--resume", session], binding)
        for label, sp in scratch.items():
            folder, why = folder_for([ran, sp])
            check(f"a transcript whose last folder is under the {label} scratch root resumes in the newest earlier one that counts",
                  folder == ran and f"scratch folder {sp} skipped" in why, f"{folder} {why}")
            folder, why = folder_for([sp])
            check(f"…all of it scratch ({label}): the binding's working copy, naming the folder",
                  folder == wcdir and sp in why, f"{folder} {why}")
            folder, why = folder_for([sp], wc=f"{tmp}/gone")
            check(f"…and with no working copy ours, ~/projects ({label})", folder == f"{home}/projects" and sp in why, f"{folder} {why}")
        folder, why = folder_for([ran, plain])
        check("a newer folder passed over for an older that counts is named, with why",
              folder == ran and f", {plain}, is neither under ~/projects" in why, f"{folder} {why}")
        check("a folder under ~/projects counts without a .git", folder_for([inproj])[0] == inproj)
        folder, why = folder_for([plain])
        check("a folder outside ~/projects and in no git copy does not count", folder == wcdir and f"ran in, {plain}, is neither under ~/projects nor in a git working copy" in why, f"{folder} {why}")
        folder, why = folder_for([scratch["TMPDIR"], plain])
        check("…and a scratch folder behind it is named too, in order",
              folder == wcdir and f"ran in, {plain}, is neither under ~/projects nor in a git working copy, the scratch folder {scratch['TMPDIR']} skipped" in why, f"{folder} {why}")
        gone_a, gone_b = f"{home}/projects/gone-a", f"{home}/projects/gone-b"
        folder, why = folder_for([ran, gone_b, gone_a])
        check("two gone folders before the one picked are both named, not only the newest",
              folder == ran and f"{gone_a}, is gone or not this account's" in why and f"{gone_b}, is gone or not this account's" in why, f"{folder} {why}")
        os.makedirs(f"{ran}/sub/deeper")
        check("a folder below a git copy's root counts", folder_for([f"{ran}/sub/deeper"])[0] == f"{ran}/sub/deeper")
        check("TMPDIR=$HOME does not reject ~/projects", folder_for([inproj], TMPDIR=home, CLAUDE_CODE_TMPDIR=home)[0] == inproj)
        check("a scratch root above ~/projects is ignored", folder_for([inproj], TMPDIR=tmp)[0] == inproj)
        # A relative root resolves against the launcher's cwd: from ~/projects, TMPDIR=copy would otherwise make ~/projects/copy scratch.
        cwd0 = os.getcwd()
        os.chdir(f"{home}/projects")
        try:
            check("a relative TMPDIR names no scratch root", folder_for([inproj], TMPDIR="copy", CLAUDE_CODE_TMPDIR="copy")[0] == inproj)
        finally:
            os.chdir(cwd0)
        check("positive control: the newest of several that count wins", folder_for([ran, inproj])[0] == inproj)
        env_patch.stop()

    print("test_launch.py: OK" if not fails else f"test_launch.py: {fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
