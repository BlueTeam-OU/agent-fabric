#!/usr/bin/env python3
"""Tests for tools/fabric/status.py's internals; the behaviour is
tests/test_fabric_status_cli.py's, run against the bin/fabric-status shim
(ADR-040 §5 rule 5). Plain script: prints ok/FAIL, exit 1 on any failure.

The binding is read once, by identity.resolve_context: binding_is_read_once <- status.build_report back on a second raw
identity.read_binding (two reads of one file can disagree), or a field of the report read from anywhere but ctx.binding."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import pwd
import socket
import subprocess
import sys
import shutil
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import status  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import write_routing_overlay  # noqa: E402
own_instance_tree()

LOGIN = pwd.getpwuid(os.getuid()).pw_name
HOST = socket.gethostname().split(".")[0]
SHIM = os.path.join(HERE, "bin", "fabric-status")


def clean_env(**extra) -> dict:
    """What a fabric process sees in CI: nothing of this session's launch."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "ANTHROPIC_", "CLAUDE_", "OPENROUTER_", "MOVETO_"))}
    # An empty managed directory: this host's real /etc/claude-code names a snapshot, which the report would compare.
    env.setdefault("AGENT_FABRIC_MANAGED_ETC", os.path.join(tempfile.gettempdir(), "no-managed-etc-for-tests"))
    env.update(extra)
    return env


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        home = os.path.join(tmp, "home")
        os.makedirs(home)

        def put(path: str, text: str) -> str:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            return path

        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(clean_env(HOME=home))
        try:
            print("which API path")
            check("no base URL: vanilla, not launched", status.api_path({})[:2] == (
                "anthropic", "vanilla claude, Anthropic direct, not launched by the fabric (harness defaults for every tier)"))
            check("launched by the fabric", status.api_path({"AGENT_FABRIC_LAUNCH_PROVIDER": "anthropic"})[1].endswith(", launched by the fabric"))
            check("another launch provider is not 'launched'", status.api_path({"AGENT_FABRIC_LAUNCH_PROVIDER": "openrouter"})[1].endswith("(harness defaults for every tier)"))
            check("openrouter.ai is the broker", status.api_path({"ANTHROPIC_BASE_URL": "https://openrouter.ai/api"})[:2] == ("openrouter", "broker (ori)"))
            check("a subdomain is the broker", status.api_path({"ANTHROPIC_BASE_URL": "https://eu.openrouter.ai/x"})[0] == "openrouter")
            check("a look-alike host is custom", status.api_path({"ANTHROPIC_BASE_URL": "https://evilopenrouter.ai/x"})[1] == "custom base URL (evilopenrouter.ai)")
            check("the gateway launch: its loopback listener is named, not a custom host",
                  status.api_path({"ANTHROPIC_BASE_URL": "http://127.0.0.1:54321", "AGENT_FABRIC_LAUNCH_TRANSPORT": "gateway"})[:2]
                  == ("anthropic", "the gateway (http://127.0.0.1:54321)"))
            check("…but a loopback base URL without the gateway stamp stays custom",
                  status.api_path({"ANTHROPIC_BASE_URL": "http://127.0.0.1:54321"})[1] == "custom base URL (127.0.0.1)")
            check("a launch provider does not change a custom path", status.api_path({"ANTHROPIC_BASE_URL": "http://h:1", "AGENT_FABRIC_LAUNCH_PROVIDER": "anthropic"})[1] == "custom base URL (h)")
            check("an unparsable URL has no host and is custom", status.api_path({"ANTHROPIC_BASE_URL": "http://[::1"})[1:3] == ("custom base URL ()", ""))

            # The session's credentials are read from the harness process
            # (its Bash holds none now): a fake /proc, a bash under a claude.
            proc = os.path.join(tmp, "proc")
            for pid, comm, ppid, env in ((40, "bash", 30, b"PATH=/x\0"), (30, "claude", 20, b"CLAUDE_CODE_OAUTH_TOKEN=t\0A=b=c\0"),
                                         (20, "python3", 1, b"")):
                os.makedirs(os.path.join(proc, str(pid)))
                for name, body in (("comm", f"{comm}\n".encode()), ("status", f"Name:\t{comm}\nPPid:\t{ppid}\n".encode()),
                                   ("stat", f"{pid} ({comm}) S {ppid} 0 0\n".encode()),
                                   ("environ", env)):
                    with open(os.path.join(proc, str(pid), name), "wb") as fh:
                        fh.write(body)
            check("the nearest claude ancestor's environment is the session's",
                  status.harness_environ(40, proc) == {"CLAUDE_CODE_OAUTH_TOKEN": "t", "A": "b=c"})
            check("no claude up the chain: None, and the caller uses its own", status.harness_environ(20, proc) is None)
            check("an unreadable /proc: None, never a crash", status.harness_environ(99, proc) is None)
            found = lambda: {"CLAUDE_CODE_OAUTH_TOKEN": "t"}  # noqa: E731
            check("outside a session's Bash the harness is never asked",
                  status.session_environ({}, found) is None and status.session_environ({"CLAUDECODE": "0"}, found) is None)
            check("…inside one it is", status.session_environ({"CLAUDECODE": "1"}, found) == {"CLAUDE_CODE_OAUTH_TOKEN": "t"})

            print("the fallback marker")
            fb = os.path.join(tmp, "fb")
            alive = os.getpid()
            put(os.path.join(fb, "a.json"), json.dumps({"pid": alive, "from_model": "x", "to_model": "y", "at": "t"}))
            env = {"AGENT_FABRIC_FALLBACK_DIR": fb}
            m = status.fallback_marker(env)
            check("a live marker is found", bool(m) and m["from_model"] == "x")
            check("…and said as drift with both models", "fell back from x to y at t" in (status.fallback_drift_line(m) or ""))
            check("no marker, no line", status.fallback_drift_line(None) is None)
            # 2**22 - 5 can be live where pid_max is 2**22; no pid reaches 2**22.
            put(os.path.join(fb, "a.json"), json.dumps({"pid": 2 ** 22 + 1}))
            check("a dead pid is not a fallback", status.fallback_marker(env) is None)
            put(os.path.join(fb, "a.json"), json.dumps({"pid": 0}))
            check("pid 0 is not a fallback", status.fallback_marker(env) is None)
            put(os.path.join(fb, "a.json"), "[1]")
            check("a marker that is not an object is skipped, not a crash", status.fallback_marker(env) is None)
            put(os.path.join(fb, "a.json"), "{{")
            check("garbage is skipped", status.fallback_marker(env) is None)
            put(os.path.join(fb, "7.json"), json.dumps({"pid": alive, "from_model": "mine"}))
            put(os.path.join(fb, "a.json"), json.dumps({"pid": alive, "from_model": "other"}))
            check("CLAUDE_PID picks its own marker over the scan", status.fallback_marker({**env, "CLAUDE_PID": "7"})["from_model"] == "mine")
            check("CLAUDE_PID without a file falls back to the scan", status.fallback_marker({**env, "CLAUDE_PID": "8"})["from_model"] in ("other", "mine"))
            check("a missing directory is no marker", status.fallback_marker({"AGENT_FABRIC_FALLBACK_DIR": os.path.join(tmp, "none")}) is None)

            print("the sign-in")
            fp = hashlib.sha256(b"tok").hexdigest()[:12]
            check("fp12 is the first twelve hex of sha256", status.fp12("tok") == fp)
            check("no record: None", status.synced_template_token() is None)
            rec = os.path.join(home, ".config", "agent-fabric", "secrets.env")
            for text, want in (("export CLAUDE_CODE_OAUTH_TOKEN='tok'\n", "tok"), ('export CLAUDE_CODE_OAUTH_TOKEN="tok"\n', "tok"),
                               ("export CLAUDE_CODE_OAUTH_TOKEN=tok\n", "tok"), ("export CLAUDE_CODE_OAUTH_TOKEN=\n", None),
                               ("export CLAUDE_CODE_OAUTH_TOKEN=''\n", None), ("export CLAUDE_CODE_OAUTH_TOKEN='\n", "'"),
                               ("# c\nexport X=1\nexport CLAUDE_CODE_OAUTH_TOKEN=tok  \n", "tok"), ("export OTHER=1\n", None)):
                put(rec, text)
                check(f"record {text.strip()!r} -> {want!r}", status.synced_template_token() == want)
            os.remove(rec)
            check("env and record agree: no drift", status.signin_drift_line("a", "a", "") is None)
            check("env and record both absent: no drift", status.signin_drift_line(None, None, "") is None)
            check("no env, a record, direct path: drift naming the record", "runs on no token, the login's synced record names setup-token" in (status.signin_drift_line(None, "tok", "") or ""))
            check("no env, a record, broker: the launcher removed it, no drift", status.signin_drift_line(None, "tok", "https://openrouter.ai") is None)
            check("env differs from record on the broker: still drift", status.signin_drift_line("a", "b", "https://openrouter.ai") is not None)
            check("env, no record: drift says none", "names none" in (status.signin_drift_line("a", None, "") or ""))
            check("the token is fingerprinted, never printed", "tok-secret" not in (status.signin_drift_line("tok-secret", "other", "") or "")
                  and "tok-secret" not in status.claude_sign_in("tok-secret", None, {}))
            check("the environment outranks the record", "CLAUDE_CODE_OAUTH_TOKEN in this session" in status.claude_sign_in("e", "r", {}))
            check("the record when there is no environment", "the login's synced record" in status.claude_sign_in(None, "r", {}))
            check("no token, no profile", status.claude_sign_in(None, None, {}) == "own /login (none recorded)")
            put(os.path.join(home, ".claude.json"), json.dumps({"oauthAccount": {"emailAddress": "a@b.c"}}))
            check("no token: the email", status.claude_sign_in(None, None, {}) == "own /login (a@b.c)")
            put(os.path.join(tmp, "cfg", ".claude.json"), json.dumps({"oauthAccount": {"emailAddress": "cfg@x"}}))
            check("CLAUDE_CONFIG_DIR outranks HOME", status.claude_sign_in(None, None, {"CLAUDE_CONFIG_DIR": os.path.join(tmp, "cfg")}) == "own /login (cfg@x)")
            put(os.path.join(home, ".claude.json"), "{x")
            check("an unparsable profile is 'none recorded'", status.claude_sign_in(None, None, {}) == "own /login (none recorded)")

            print("the launched prompt")
            state = os.path.join(tmp, "state")
            body = b"prompt text\n"
            digest = "sha256:" + hashlib.sha256(body).hexdigest()
            check("no digest, no question", status.prompt_drift_line(None, state) is None)
            check("a digest and no file: gone", "the launched prompt file is gone (" in (status.prompt_drift_line(digest, state) or ""))
            os.makedirs(state)
            with open(os.path.join(state, "launch-prompt.md"), "wb") as fh:
                fh.write(body)
            check("a digest that matches: no drift", status.prompt_drift_line(digest, state) is None)
            check("a digest that differs: rewritten", "was rewritten since launch" in (status.prompt_drift_line("sha256:0", state) or ""))

            print("placement")
            ctx = {"agent": LOGIN, "host": HOST}
            reg = os.path.join(tmp, "reg.json")
            env = {"AGENT_FABRIC_HOSTS_REGISTRY": reg}
            put(reg, json.dumps({"placement": {LOGIN: HOST}}))
            check("placed here: the placement and no drift", status.placement_of(ctx, env) == (HOST, None))
            put(reg, json.dumps({"placement": {LOGIN: "elsewhere"}}))
            p, d = status.placement_of(ctx, env)
            check("placed elsewhere: both hosts named", p == "elsewhere" and f"registered on elsewhere, running on {HOST}" in d)
            put(reg, json.dumps({"placement": {}}))
            check("not placed: said", status.placement_of(ctx, env)[1].startswith("not placed in runtime/hosts/registry.json"))
            put(reg, "{x")
            check("an invalid registry says nothing", status.placement_of(ctx, env) == (None, None))
            check("a missing registry says nothing", status.placement_of(ctx, {"AGENT_FABRIC_HOSTS_REGISTRY": reg + ".none"}) == (None, None))

            print("the job summary")

            class Fake:
                def __init__(self, doc=None, exc=None):
                    self.doc, self.exc = doc, exc

                def read_jobs(self, agent):
                    if self.exc:
                        raise self.exc
                    return self.doc

            jobs = [{"id": "j1", "state": "queued"}, {"id": "j2", "state": "active", "title": "x" * 80, "working_copy": "/w"},
                    {"id": "j3", "state": "blocked"}, {"id": "j8", "state": "paused"}, {"id": "j4", "state": "delivered"}, {"id": "j5", "state": "done"}, {"id": "j6", "state": "handing-over"}, "junk"]
            s = status.jobs_summary(Fake({"jobs": jobs}), "a")
            check("counts by state, done and junk left out, a handed-over job counted apart", (s["queued"], s["blocked"], s["delivered"], s["paused"], s["handing-over"]) == (1, 1, 1, 1, 1))
            check("the active job, its working copy, its title whole", s["active"] == {"id": "j2", "title": "x" * 80, "working_copy": "/w"})
            check("none active", status.jobs_summary(Fake({"jobs": []}), "a")["active"] is None)
            check("a refusal (SystemExit) is said, not raised", status.jobs_summary(Fake(exc=SystemExit("identity: bad")), "a") == {"error": "identity: bad"})
            check("an OSError is said by its strerror", status.jobs_summary(Fake(exc=OSError(13, "Permission denied")), "a") == {"error": "Permission denied"})

            print("the human report")
            report = {
                "agent": "a", "host": "h", "placement": None, "role": None, "project": None, "working_copy": None, "session": None,
                "binding_updated": None, "launched_role": None, "launch_prompt_digest": None, "drift": None,
                "session_effort": None, "undrained_memories": None, "jobs": {"active": None, "queued": 0, "paused": 0, "blocked": 0, "delivered": 0},
                "api": {"provider": "anthropic", "path": "vanilla claude", "base_url_host": None, "session_model": "m", "launch_profile": None,
                        "pins": "none (harness defaults)", "credentials": "none visible in the environment", "claude_sign_in": "own /login (none recorded)"},
                "capabilities": {"code-low": "haiku"}, "routing_check": "clean", "host_tools": {"moveto": {"installed": False}}, "control_plane": "/r",
            }
            lines = status.render(report, "")
            check("the minimal report, line for line", lines == [
                "agent        a@h", "role         (none — fabric-role bind <role>, from a login shell)",
                "project      (none)    working copy  (none)", "session      (unknown)    binding updated -",
                "jobs         none active; 0 queued, 0 paused, 0 blocked, 0 delivered  (fabric-jobs list)", "", "api          vanilla claude", "session model m",
                "pins         none (harness defaults)", "credentials  none visible in the environment", "claude sign-in own /login (none recorded)", "",
                "capabilities on anthropic (fabric-model list for every choice, per provider, with its source):",
                "  code-low     haiku", "routing      clean", "control plane /r"])
            check("channel_of: no launch stamp is no channel line", status.channel_of({}) is None)
            check("channel_of: the launch request is said, registration said unknown",
                  status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "off"}) == {"asked": "off", "source": status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "x"})["source"], "registered": status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "x"})["registered"]}
                  and "unknown" in status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "plugin:interweave@interweave"})["registered"])
            check("channel_of: the launcher's source is named, an unrecorded one is unknown and never a default source",
                  [status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "x", "AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE": src})["source"] for src in ("managed", "user", "none")] == ["managed", "user", "none"]
                  and status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "x"})["source"].startswith("unknown"))
            report["channel"] = status.channel_of({"AGENT_FABRIC_LAUNCH_CHANNEL": "plugin:interweave@interweave", "AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE": "managed"})
            check("the human report names the channel the launch asked for",
                  any(l.startswith("channel        plugin:interweave@interweave (launch request; source: managed); registered: unknown") for l in status.render(report, "")))
            del report["channel"]
            report["engines"] = {"openai code-review": "gpt-6.1-sol (from capabilities.providers.openai) effort high (sent on --gateway chatgpt)"}
            check("an engine provider's class follows the capabilities, named as the Codex engine's",
                  status.render(report, "")[-4:-1] == [
                      "  code-low     haiku",
                      "review engine openai code-review gpt-6.1-sol (from capabilities.providers.openai) effort high"
                      " (sent on --gateway chatgpt)  (fabric-review --engine codex)", "routing      clean"])
            report.update(launched_role="r", drift=["d1", "d2"], undrained_memories={"drainable": 1, "no_roles_class": 2, "since": "the last drain", "dir": "/m"},
                          session_effort={"asked": "high", "reported": "high", "launched": None}, routing_check=["f1", "f2"])
            report["host_tools"] = {"moveto": {"installed": True, "status": "drift", "detail": "behind"}}
            report["api"].update(launch_profile="p", pins={"A": "1", "B": "2"}, credentials={"K": "set"})
            text = "\n".join(status.render(report, "https://x"))
            check("launched as, with the no-digest placeholder", "launched as  r    prompt (no digest stamped)" in text)
            check("one DRIFT line per drift, after launched-as", text.index("launched as") < text.index("DRIFT        d1\nDRIFT        d2") < text.index("project "))
            check("unpinned effort: asked, with the running level confirmed", "session effort high (asked; not pinned at launch) (confirmed)" in text)
            check("launch profile, pins and credentials", "launch profile p\npins         A=1, B=2\ncredentials  K: set" in text)
            check("a base URL says the sign-in is plain claude's", "claude sign-in own /login (none recorded)  (plain claude's; this session goes to vanilla claude and uses neither)" in text)
            check("findings are counted and joined", "routing      2 finding(s): f1; f2" in text)
            report["obsolete_memories"] = [{"file": "/m/a.md", "slice": "s/t.md", "heading": "H", "action": "re-send it"}]
            check("an obsolete memory is one a correction replaced or a curation took out",
                  "obsolete     /m/a.md: the text of s/t.md#H, which a correction replaced or a curation took out, and the drain did not write — re-send it"
                  in status.render(report, "https://x"))
            check("memory line", "memory       1 drainable (roles_class set) and 2 private (none) written since the last drain — /m" in text)
            now_ms = 1_800_000_000_000
            check("the age: whole days waited, against the bound",
                  status.oldest_note({"drainable": 2, "oldest_ms": now_ms - 15 * 86_400_000 - 5, "bound_days": 14}, now_ms) == ", oldest 15 d (bound 14)")
            check("no age without a drainable memory or without a recorded time",
                  status.oldest_note({"drainable": 0, "oldest_ms": now_ms, "bound_days": 14}, now_ms) == ""
                  and status.oldest_note({"drainable": 1, "oldest_ms": None, "bound_days": 14}, now_ms) == ""
                  and status.oldest_note({"drainable": 1, "bound_days": 14}, now_ms) == "")
            check("moveto drift carries its detail", "moveto       drift: behind" in text)
            report["host_tools"]["managed"] = {"status": "in force", "detail": "in force (fabric-0123abcd)", "snapshot": "0123abcdef", "reasons": []}
            check("managed in force is one line with the snapshot's first eight", "managed      in force (fabric-0123abcd)\n" in "\n".join(status.render(report, "")) + "\n")
            report["host_tools"]["managed"] = {"status": "drifted", "detail": "drifted (fabric-0123abcd): etc differs", "snapshot": "0123abcdef", "reasons": ["etc differs", "second"]}
            check("managed not in force carries its first reason only", "managed      drifted (fabric-0123abcd): etc differs\n" in "\n".join(status.render(report, "")) + "\n"
                  and "second" not in "\n".join(status.render(report, "")))
            check("no operator half (before ADR-045 step D): no operator line", "  operator " not in "\n".join(status.render(report, "")))
            report["host_tools"]["managed"]["operator"] = {"status": "drifted", "detail": "drifted (operator 89abcdef): moved"}
            check("after step D the operator half is one line of its own under managed",
                  "managed      drifted (fabric-0123abcd): etc differs\n  operator   drifted (operator 89abcdef): moved\n"
                  in "\n".join(status.render(report, "")) + "\n")
            report["host_tools"]["managed"] = {"status": "unknown", "detail": "boom"}
            check("a managed check that could not run is UNKNOWN with its cause", "managed      UNKNOWN: boom" in "\n".join(status.render(report, "")))
            del report["host_tools"]["managed"]
            with tempfile.TemporaryDirectory() as scratch:
                m = status.managed_state(HERE, prefix=os.path.join(scratch, "p"), etc=os.path.join(scratch, "e"))
                check("managed_state asks the checker against a scratch prefix and etc: missing, the absent file first",
                      m["status"] == "missing" and m["detail"] == f"missing: {os.path.join(scratch, 'e', 'managed-settings.json')} is absent")
                os.makedirs(os.path.join(scratch, "tools", "fabric"))
                with open(os.path.join(scratch, "tools", "fabric", "managed_settings.py"), "w") as fh:
                    fh.write('def check(**kw):\n    return {"state": "in force", "reasons": [], "snapshot": "0123456789abcdef", "ref": kw["ref"]}\n')
                check("an in-force snapshot is named by its first eight, and the ref asked is origin/main",
                      status.managed_state(scratch)["detail"] == "in force (fabric-01234567)")
                check("no operator_state from the checker: no operator entry", "operator" not in status.managed_state(scratch))
                with open(os.path.join(scratch, "tools", "fabric", "managed_settings.py"), "w") as fh:
                    fh.write('def check(**kw):\n    return {"state": "drifted", "reasons": ["the operator moved"], '
                             '"snapshot": "0123456789abcdef", "operator_snapshot": "89abcdef01234567", '
                             '"operator_state": "drifted", "operator_reasons": ["the operator moved", "two"]}\n')
                check("the checker's operator_state is its own entry, named by the operator sha's first eight, first reason only",
                      status.managed_state(scratch).get("operator")
                      == {"status": "drifted", "detail": "drifted (operator 89abcdef): the operator moved"})
                with open(os.path.join(scratch, "tools", "fabric", "managed_settings.py"), "w") as fh:
                    fh.write('def check(**kw):\n    return {"state": "in force", "reasons": [], "snapshot": "0123456789abcdef", '
                             '"operator_snapshot": "89abcdef01234567", "operator_state": "in force", "operator_reasons": []}\n')
                check("an operator half in force is said in force", status.managed_state(scratch).get("operator")
                      == {"status": "in force", "detail": "in force (operator 89abcdef)"})
                os.remove(os.path.join(scratch, "tools", "fabric", "managed_settings.py"))
                check("managed_state, given a root with no checker, is unknown rather than a default",
                      status.managed_state(scratch)["status"] == "unknown")
            report["jobs"] = {"error": "boom"}
            check("an unreadable job list is said", "jobs         unreadable: boom" in "\n".join(status.render(report, "")))
            report["jobs"] = {"active": {"id": "j9", "title": "t" * 70, "working_copy": None}, "queued": 1, "paused": 4, "blocked": 2, "delivered": 3}
            check("the active title is cut at 60", f"active j9 ({'t' * 60}); 1 queued, 4 paused, 2 blocked, 3 delivered" in "\n".join(status.render(report, "")))
            report["jobs"]["handing-over"] = 2
            check("a handed-over job is counted after the others, and only when there is one",
                  "1 queued, 4 paused, 2 blocked, 3 delivered, 2 handing-over  (fabric-jobs list)" in "\n".join(status.render(report, "")))
        finally:
            os.environ.clear()
            os.environ.update(saved)

        print("the shim and the contract")
        text = open(SHIM, encoding="utf-8").read()
        check("the shim runs the pinned Python and nothing else", 'exec "$py"' in text
              and 'py="${AGENT_FABRIC_PYTHON:-/usr/local/bin/fabric-python}"' in text
              and not any(w in text.split("exec", 1)[1] for w in ("readlink", "$(", "`", "\ncd ")))
        check("the shim has no logic of its own to drift from the module", len(text.splitlines()) < 30)
        with open(os.path.join(HERE, "tools", "fabric", "bash-allowlist.json"), encoding="utf-8") as fh:
            allow = json.load(fh)
            check("bin/fabric-status is off the bash allowlist",
                  all("bin/fabric-status" not in (allow.get(s) or {}) for s in ("stays", "ports")))
        doc = status.__doc__
        check("the header freezes argv, env, stdout, exit and the json shape", all(w in doc for w in ("argv", "env", "stdout", "exit", "--json object")))

        sb = os.path.join(tmp, "sb")
        agent_dir = os.path.join(sb, "state", "agents", LOGIN)
        os.makedirs(agent_dir)
        with open(os.path.join(agent_dir, "binding.json"), "w", encoding="utf-8") as fh:
            json.dump({"agent": LOGIN, "host": HOST, "role": "db-admin", "updated_at": "x"}, fh)
        reg = os.path.join(sb, "reg.json")
        with open(reg, "w", encoding="utf-8") as fh:
            json.dump({"placement": {LOGIN: HOST}}, fh)
        env = clean_env(HOME=os.path.join(sb, "home"), AGENT_FABRIC_STATE_DIR=os.path.join(sb, "state"), AGENT_FABRIC_HOSTS_REGISTRY=reg)

        def run(path, *args, **kw):
            return subprocess.run(["bash", path, *args], env=env, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=sb, **kw)

        a, b, c = run(SHIM), run(SHIM, "--json"), run(SHIM, "--help")
        check("exit 0 and nothing on stderr", (a.returncode, a.stderr) == (0, "") and (b.returncode, b.stderr) == (0, ""))
        check("an unknown argument is ignored: the same report", c.stdout == a.stdout and c.returncode == 0)
        check("only the FIRST argument selects --json, as the bash's ${1:-}", run(SHIM, "x", "--json").stdout == a.stdout
              and run(SHIM, "--json", "x").stdout == b.stdout)
        secret = "sk-secret-value-123"
        leaky = subprocess.run(["bash", SHIM], env={**env, "ANTHROPIC_AUTH_TOKEN": secret, "OPENROUTER_API_KEY": secret}, capture_output=True,
                               text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=sb)
        leaky_json = subprocess.run(["bash", SHIM, "--json"], env={**env, "ANTHROPIC_AUTH_TOKEN": secret}, capture_output=True,
                                    text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=sb)
        check("a credential variable is reported set, never echoed, in both forms",
              "ANTHROPIC_AUTH_TOKEN: set" in leaky.stdout and secret not in leaky.stdout + leaky.stderr
              and json.loads(leaky_json.stdout)["api"]["credentials"]["ANTHROPIC_AUTH_TOKEN"] == "set" and secret not in leaky_json.stdout)
        # The pinned Python, present and absent (python_pin.py's own check).
        with open(os.path.join(HERE, "runtime", "python.json"), encoding="utf-8") as fh:
            pin = json.load(fh)
        built = os.path.join(sb, "py", f"python-{pin['python']}+{pin['release']}", "bin")
        os.makedirs(built)
        # It answers python_pin's probe as the pinned build would: the
        # version, then each of this machine's pinned wheels at its version.
        wheels = "".join(f"echo {w['name']} {w['version']}\n"
                         for w in pin["builds"].get(platform.machine(), {}).get("wheels", []))
        with open(os.path.join(built, "python3"), "w") as fh:
            fh.write(f"#!/bin/sh\necho {pin['python']}\n{wheels}")
        os.chmod(os.path.join(built, "python3"), 0o755)
        os.symlink(os.path.join(built, "python3"), os.path.join(sb, "fabric-python"))
        here_env = {**env, "AGENT_FABRIC_PYTHON_PREFIX": os.path.join(sb, "py"), "AGENT_FABRIC_PYTHON_LINK": os.path.join(sb, "fabric-python")}
        present = subprocess.run(["bash", SHIM, "--json"], env=here_env, capture_output=True, text=True, timeout=120,
                                 stdin=subprocess.DEVNULL, cwd=sb)
        absent = subprocess.run(["bash", SHIM], env={**here_env, "AGENT_FABRIC_PYTHON_LINK": os.path.join(sb, "nope")},
                                capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=sb)
        check("the pinned Python is reported: as pinned when the link reaches it, MISSING with the install command when not",
              json.loads(present.stdout)["host_tools"]["python"]["status"] == "ok"
              and "python       MISSING: " in absent.stdout and "python_pin.py install" in absent.stdout)
        # A pin that reads but whose check raises (a builds of the wrong shape
        # was an AttributeError) is a status line, never a traceback. The stub
        # python_pin.py is the seam: its check() either raises or answers None.
        for label, check_body in (("raises", "raise AttributeError('boom')"), ("passes", "return None")):
            stub = os.path.join(sb, f"stub-{label}")
            os.makedirs(os.path.join(stub, "tools", "fabric"))
            os.makedirs(os.path.join(stub, "runtime"))
            with open(os.path.join(stub, "tools", "fabric", "python_pin.py"), "w") as fh:
                fh.write("def pin(path):\n    return {'python': '3.14.9', 'release': '1'}\n"
                         f"def check(p):\n    {check_body}\n")
            if label == "raises":
                raised = status.pinned_python(stub)
            else:
                passed = status.pinned_python(stub)
        check("a pin check that raises is unknown with its cause, and one that passes is ok (the control)",
              raised["status"] == "unknown" and "boom" in raised["detail"] and passed["status"] == "ok")
        # The episodic journal (ADR-041): none yet, then counted, and
        # another agent's named as such.
        store = os.path.join(sb, "store"); os.makedirs(store)
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write("01a0f782-7e06-7dee-811f-0a860ed93bf3\n")
        # Its own state: the reports compared below must not see this journal.
        jenv = {**env, "AGENT_FABRIC_SECRET_STORE": store, "AGENT_FABRIC_STATE_DIR": os.path.join(sb, "journal-state")}
        def journal_state(e):
            return json.loads(subprocess.run(["bash", SHIM, "--json"], env=e, capture_output=True, text=True, timeout=120,
                                             stdin=subprocess.DEVNULL, cwd=sb).stdout)["host_tools"]["journal"]
        before = journal_state(jenv)
        subprocess.run([sys.executable, os.path.join(HERE, "tools", "fabric", "episodic.py"), "gzcoord-in"], env=jenv,
                       input=json.dumps({"content": "[GZCOORD/1] INFO\nFROM: h/x\nMESSAGE-ID: j-1\n\nINFO:\nx\n", "seq": 1}) + "\n",
                       capture_output=True, text=True, timeout=60, check=True)
        after = journal_state(jenv)
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write("01a0f7ea-15b0-7ed9-a176-6eb006592db1\n")
        foreign = journal_state(jenv)
        check("the journal is reported: none yet, then counted, and another agent's named",
              before["status"] == "none" and after["status"] == "ok" and after["detail"].startswith("1 episode(s)")
              and foreign["status"] == "foreign")
        check("…with whose it is, and nothing counted of it",
              "belongs to agent 01a0f782-7e06-7dee-811f-0a860ed93bf3" in foreign["detail"])
        check("…its episode count is not in what is said of another agent's journal",
              "episode(s)" not in foreign["detail"] and "last " not in foreign["detail"])
        import sqlite3 as _sq
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write("01a0f782-7e06-7dee-811f-0a860ed93bf3\n")
        db = os.path.join(sb, "journal-state", "agents")
        db_files = [os.path.join(d, "episodic.db") for d, _, fs in os.walk(db) if "episodic.db" in fs]
        c = _sq.connect(db_files[0])
        was = c.execute("SELECT schema_version FROM meta").fetchone()[0]   # put back below: a lower stamp re-runs migrations
        c.execute("UPDATE meta SET schema_version=99"); c.commit(); c.close()
        stamp = os.stat(db_files[0]).st_mtime_ns
        newer = journal_state(jenv)
        check("a journal of newer code is `unknown` with the reason, and is left as it is",
              newer["status"] == "unknown" and "newer than this code" in newer["detail"]
              and os.stat(db_files[0]).st_mtime_ns == stamp)
        c = _sq.connect(db_files[0]); c.execute("UPDATE meta SET schema_version=?", (was,)); c.commit(); c.close()
        # A state directory with a ? and a # in its name: the path is the file it names, not the start of a URI's query.
        odd = os.path.join(sb, "journal?state#1")
        oenv = {**jenv, "AGENT_FABRIC_STATE_DIR": odd}
        subprocess.run([sys.executable, os.path.join(HERE, "tools", "fabric", "episodic.py"), "gzcoord-in"], env=oenv,
                       input=json.dumps({"content": "[GZCOORD/1] INFO\nFROM: h/x\nMESSAGE-ID: j-2\n\nINFO:\nx\n", "seq": 1}) + "\n",
                       capture_output=True, text=True, timeout=60, check=True)
        odd_state = journal_state(oenv)
        check("a journal under a path with ? and # in it is counted", odd_state["status"] == "ok"
              and odd_state["detail"].startswith("1 episode(s)"))
        # The control agent: read from the installed unit, against a fixture
        # tree whose pinned interpreter is a file the case makes or does not.
        fx = os.path.join(sb, "agentd-fabric")
        os.makedirs(os.path.join(fx, "tools", "fabric"))
        pin = os.path.join(sb, "agentd-pinned-python")
        with open(os.path.join(HERE, "tools", "fabric", "agentd_unit.py"), encoding="utf-8") as fh:
            src = fh.read().replace('FABRIC_PYTHON = "/usr/local/bin/fabric-python"', f'FABRIC_PYTHON = "{pin}"')
        put(os.path.join(fx, "tools", "fabric", "agentd_unit.py"), src)
        xdg = os.path.join(sb, "agentd-xdg")
        unit = os.path.join(xdg, "systemd", "user", "agent-fabric-agentd.service")
        with open(os.path.join(HERE, "runtime", "control", "agent-fabric-agentd.service"), encoding="utf-8") as fh:
            real_unit = fh.read()
        env_x = {"XDG_CONFIG_HOME": xdg}
        none = status.agentd_implementation(fx, "any-login", env_x)
        put(unit, real_unit.replace("/usr/local/bin/fabric-python %h/projects/agent-fabric/tools/fabric/control/agentd.py",
                                    "/usr/bin/env node %h/projects/agent-fabric/runtime/control/agentd.mjs"))
        legacy = status.agentd_implementation(fx, "any-login", env_x)
        put(unit, real_unit.replace("tools/fabric/control/agentd.py", "something/else.py"))
        other = status.agentd_implementation(fx, "any-login", env_x)
        put(unit, real_unit)
        no_pin = status.agentd_implementation(fx, "any-login", env_x)
        put(pin, "#!/bin/sh\n")
        os.chmod(pin, 0o755)
        python = status.agentd_implementation(fx, "any-login", env_x)
        check("the control agent: no unit, a unit still on the deleted Node agent, one that is neither, python without its pinned interpreter, python",
              none["status"] == "none" and legacy["status"] == "drift" and "deleted Node agent" in legacy["detail"]
              and other["status"] == "unknown" and no_pin["status"] == "refused" and "python_pin.py install" in no_pin["detail"]
              and python == {"status": "python", "detail": "python (the unit's ExecStart)"})
        check("the shipped unit runs the pinned interpreter on tools/fabric/control/agentd.py and nothing from runtime/control/*.mjs",
              "ExecStart=/usr/local/bin/fabric-python %h/projects/agent-fabric/tools/fabric/control/agentd.py\n" in real_unit
              and ".mjs" not in real_unit.replace("\n#", "\n").split("[Unit]")[1])
        human = status.render({**json.loads(b.stdout), "host_tools": {"moveto": {"installed": False}, "agentd": python}}, None)
        check("…and its line in the human report", f"agentd       {python['detail']}" in human)
        # The session the launch is compared with is the operator's profiles.json,
        # instance data a stripped tree does not carry: the fixture's stands in.
        drift_operator = os.path.join(sb, "operator")
        os.makedirs(os.path.join(drift_operator, "routing"))
        write_routing_overlay(os.path.join(drift_operator, "routing"))
        drifted = subprocess.run(["bash", SHIM], env={**env, "AGENT_FABRIC_OPERATOR": drift_operator, "AGENT_FABRIC_LAUNCH_ROLE": "backend-dev", "AGENT_FABRIC_LAUNCH_PROMPT_DIGEST": "sha256:0",
                                      "AGENT_FABRIC_LAUNCH_PROVIDER": "anthropic", "AGENT_FABRIC_LAUNCH_SESSION_MODEL": "claude-sonnet-5"},
                                 capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=sb).stdout
        check("DRIFT lines come in the contract's order: role, model, prompt",
              0 < drifted.index("DRIFT        launched as backend-dev") < drifted.index("DRIFT        launched on claude-sonnet-5")
              < drifted.index("DRIFT        the launched prompt file is gone"))
        saved_env = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
        try:
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = status.main([])
            # identity.py's FABRIC_ROOT is the checkout it is in and reads no variable (ADR-045 §5 rule 1), so
            # main() has nothing to export for the modules it loads, and an export would only reach its children.
            check("main() leaves AGENT_FABRIC_ROOT unset",
                  rc == 0 and "AGENT_FABRIC_ROOT" not in os.environ and buf.getvalue().startswith("agent        "))
            os.environ["AGENT_FABRIC_ROOT"] = os.path.join(sb, "another-engine")
            identity_root = status.load("fabric_identity", os.path.join(HERE, "runtime", "identity.py")).FABRIC_ROOT
            check("…and the identity module it loads takes the checkout as its root, whatever the variable names",
                  identity_root == os.path.realpath(HERE))
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
        obj = json.loads(b.stdout)
        check("--json is one object with the frozen keys", list(obj) == [
            "agent", "host", "placement", "role", "project", "working_copy", "session", "binding_updated", "launched_role",
            "launch_prompt_digest", "drift", "session_effort", "channel", "undrained_memories", "obsolete_memories", "jobs", "hold", "api", "capabilities", "engines", "routing_check",
            "host_tools", "control_plane"])
        check("…whose api keys are frozen too", list(obj["api"]) == [
            "provider", "path", "base_url_host", "session_model", "launch_profile", "pins", "credentials", "claude_sign_in"])
        check("the control plane is the repository the shim is in", obj["control_plane"] == HERE)
        link = os.path.join(sb, "linked", "fabric-status")
        os.makedirs(os.path.dirname(link))
        os.symlink(SHIM, link)
        d = run(link)
        check("reached through a symlink (the ~/.local/bin link) it finds its module", d.returncode == 0 and d.stdout == a.stdout)
        os.remove(os.path.join(agent_dir, "binding.json"))
        e = run(SHIM)
        check("no binding is still a report, not a crash", e.returncode == 0 and "role         (none" in e.stdout)
        with open(os.path.join(agent_dir, "binding.json"), "w", encoding="utf-8") as fh:
            fh.write("{nope")
        f = run(SHIM)
        check("an unreadable binding fails loudly, not as a silent clean report", f.returncode != 0 and f.stdout == "" and f.stderr.strip() != "")

        print("the binding is read once")
        reads: list[str] = []
        real_load = status.load

        def counting_load(name, path):
            module = real_load(name, path)
            if name == "fabric_identity":
                raw = module.read_binding

                def counted(*a, **kw):
                    reads.append("read")
                    return raw(*a, **kw)
                module.read_binding = counted
            return module
        with open(os.path.join(agent_dir, "binding.json"), "w", encoding="utf-8") as fh:
            json.dump({"agent": LOGIN, "host": HOST, "role": "db-admin", "session": "s-1", "updated_at": "2026-01-02T03:04:05Z"}, fh)
        saved_env = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
        status.load = counting_load
        try:
            report, _ = status.build_report(HERE, environ=dict(env), cred_environ=dict(env))
        finally:
            status.load = real_load
            os.environ.clear()
            os.environ.update(saved_env)
        check("build_report reads the binding file once: resolve_context's read, no second raw one", reads == ["read"])
        check("…and role, session and updated_at come from that record",
              (report["role"], report["session"], report["binding_updated"]) == ("db-admin", "s-1", "2026-01-02T03:04:05Z"))
        with open(os.path.join(agent_dir, "binding.json"), "w", encoding="utf-8") as fh:
            json.dump({"agent": LOGIN, "host": HOST, "role": 5, "session": "", "updated_at": 7}, fh)
        os.environ.clear()
        os.environ.update(env)
        try:
            odd, _ = status.build_report(HERE, environ=dict(env), cred_environ=dict(env))
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
        check("…and a value the record reads as none is none in the report, not the file's raw one (ctx['role'] is raw)",
              (odd["role"], odd["session"], odd["binding_updated"]) == (None, None, None))
        # Both effort variables are listed as set and their values never echoed.
        eff = {**env, "CLAUDE_CODE_SUBAGENT_EFFORT": "zq-effort-value", "CLAUDE_CODE_EFFORT_LEVEL": "zq-level-value"}
        os.environ.clear()
        os.environ.update(eff)
        try:
            with_eff, _ = status.build_report(HERE, environ=dict(eff), cred_environ=dict(eff))
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
        creds = with_eff["api"]["credentials"]
        check("the effort variables are reported set, in the credentials line",
              isinstance(creds, dict) and creds.get("CLAUDE_CODE_SUBAGENT_EFFORT") == "set"
              and creds.get("CLAUDE_CODE_EFFORT_LEVEL") == "set")
        check("…and their values are never echoed", "zq-effort-value" not in json.dumps(with_eff)
              and "zq-level-value" not in json.dumps(with_eff))

        # j220: the files are judged on the provider they were installed for, not the shell's ANTHROPIC_BASE_URL.
        asked: list[str] = []
        real_drift = status.agent_file_routing_drift
        status.agent_file_routing_drift = lambda root, provider, *a, **kw: asked.append(provider) or []
        try:
            def provider_judged(extra, record):
                e2 = {k: v for k, v in env.items() if k not in ("AGENT_FABRIC_LAUNCH_PROVIDER", "ANTHROPIC_BASE_URL")}
                e2.update(extra)
                rec = os.path.join(agent_dir, "launch-provider.json")
                if record is None:
                    if os.path.exists(rec):
                        os.remove(rec)
                else:
                    with open(rec, "w", encoding="utf-8") as fh:
                        json.dump({"provider": record}, fh)
                os.environ.clear()
                os.environ.update(e2)
                asked.clear()
                try:
                    status.build_report(HERE, environ=dict(e2), cred_environ=dict(e2))
                finally:
                    os.environ.clear()
                    os.environ.update(saved_env)
                return list(asked)
            check("unlaunched shell, no base URL, account recorded openrouter: files judged on openrouter",
                  provider_judged({}, "openrouter") == ["openrouter"])
            check("unlaunched shell, nothing recorded: anthropic", provider_judged({}, None) == ["anthropic"])
            check("unlaunched shell on an openrouter base URL, nothing recorded: the shell's URL does not pick the column",
                  provider_judged({"ANTHROPIC_BASE_URL": "https://openrouter.ai/api"}, None) == ["anthropic"])
            check("unlaunched shell on an openrouter base URL, record anthropic: anthropic",
                  provider_judged({"ANTHROPIC_BASE_URL": "https://openrouter.ai/api"}, "anthropic") == ["anthropic"])
            check("a launched anthropic session keeps the session's provider whatever the record says",
                  provider_judged({"AGENT_FABRIC_LAUNCH_PROVIDER": "anthropic"}, "openrouter") == ["anthropic"])
            check("a launched openrouter session keeps its own provider against a record saying anthropic",
                  provider_judged({"AGENT_FABRIC_LAUNCH_PROVIDER": "openrouter",
                                   "ANTHROPIC_BASE_URL": "https://openrouter.ai/api"}, "anthropic") == ["openrouter"])
        finally:
            status.agent_file_routing_drift = real_drift
            rec = os.path.join(agent_dir, "launch-provider.json")
            if os.path.exists(rec):
                os.remove(rec)

        # ADR-043 §5 rule 10: a class whose routing the guard's snapshot reads otherwise than the checkout.
        def snapshot(name: str, differ: bool) -> str:
            snap = os.path.join(tmp, name)
            os.makedirs(snap)
            for d in ("tools", "runtime", "policies", "projects", "identities"):
                os.symlink(os.path.join(HERE, d), os.path.join(snap, d))
            shutil.copytree(os.path.join(HERE, "routing"), os.path.join(snap, "routing"))
            if differ:
                eff = os.path.join(snap, "routing", "effort.json")
                doc = json.load(open(eff))
                doc["classes"]["code-low"] = "low"
                json.dump(doc, open(eff, "w"))
                caps = os.path.join(snap, "routing", "capabilities.json")
                doc = json.load(open(caps))
                doc["providers"]["anthropic"]["models"]["code-review"] = "claude-sonnet-5-5"
                json.dump(doc, open(caps, "w"))
            etc = os.path.join(tmp, name + "-etc")
            entry = snap + "/runtime/claude-code/managed/hook_entry.py"
            put(os.path.join(etc, "managed-settings.json"), json.dumps({"hooks": {"PreToolUse": [{"hooks": [
                {"type": "command", "args": ["-I", "-S", entry, "agent-dispatch-guard"]}]}]}}))
            return etc

        no_files = os.path.join(tmp, "no-agent-files")
        os.makedirs(no_files)
        lines = status.agent_file_routing_drift(HERE, "anthropic", snapshot("differs", True), no_files)
        check("a snapshot routing a class otherwise: a line for each such class, both values and the snapshot",
              len(lines) == 2 and any("code-low: effort" in l and "medium (checkout) vs low (snapshot)" in l and " on anthropic " in l for l in lines)
              and any("code-review: pin" in l and "claude-sonnet-5-5 (snapshot)" in l for l in lines)
              and all(os.path.join(tmp, "differs") in l for l in lines))
        check("a snapshot that agrees with the checkout: no line (the comparison ran: it is not the checkout itself)",
              status.agent_file_routing_drift(HERE, "anthropic", snapshot("agrees", False), no_files) == [])
        check("no managed file: no line", status.agent_file_routing_drift(HERE, "anthropic", os.path.join(tmp, "nothing"), no_files) == [])

        def managed_etc(name: str, snap: str) -> str:
            etc = os.path.join(tmp, name + "-etc")
            entry = snap + "/runtime/claude-code/managed/hook_entry.py"
            put(os.path.join(etc, "managed-settings.json"), json.dumps({"hooks": {"PreToolUse": [{"hooks": [
                {"type": "command", "args": ["-I", "-S", entry, "agent-dispatch-guard"]}]}]}}))
            return etc

        lines = status.agent_file_routing_drift(HERE, "anthropic", managed_etc("gone", os.path.join(tmp, "absent-tree")), no_files)
        check("a managed file naming a tree that is not there: one cannot-compare line, never a silent agree",
              len(lines) == 1 and "agent files  cannot compare" in lines[0] and "absent-tree" in lines[0] and " on anthropic " in lines[0])
        slow = os.path.join(tmp, "slow")
        put(os.path.join(slow, "tools", "fabric", "routing.py"), "import time\ntime.sleep(30)\n")
        os.symlink(os.path.join(HERE, "runtime"), os.path.join(slow, "runtime"))
        status.ROUTING_PROBE_TIMEOUT_S = 1
        lines = status.agent_file_routing_drift(HERE, "anthropic", managed_etc("slow", slow), no_files)
        check("a snapshot whose routing.py does not answer in time: the cannot-compare line too",
              len(lines) == 1 and "agent files  cannot compare" in lines[0] and "snapshot's" in lines[0] and " on anthropic " in lines[0])

        # The window after a reinstall: files written from an older snapshot, the guard on the new one.
        status.ROUTING_PROBE_TIMEOUT_S = 20
        etc_now = snapshot("now", True)
        old_files = os.path.join(tmp, "old-agent-files")
        put(os.path.join(old_files, "code-low.md"), "---\nname: code-low\neffort: medium\n---\n")
        put(os.path.join(old_files, "code-review.md"), "---\nname: code-review\nmodel: claude-opus-5-5\neffort: high\n---\n")
        lines = [l for l in status.agent_file_routing_drift(HERE, "anthropic", etc_now, old_files) if "(file)" in l]
        check("files written before the reinstall: a line per class the guard would refuse, file and snapshot values",
              len(lines) == 2 and any("code-low: effort medium (file) vs low (snapshot)" in l for l in lines)
              and any("code-review: model claude-opus-5-5 (file) vs claude-sonnet-5-5 (snapshot)" in l for l in lines)
              and all("fabric-model apply" in l for l in lines))
        new_files = os.path.join(tmp, "new-agent-files")
        put(os.path.join(new_files, "code-low.md"), "---\nname: code-low\neffort: low\n---\n")
        put(os.path.join(new_files, "code-review.md"), "---\nname: code-review\nmodel: claude-sonnet-5-5\neffort: high\n---\n")
        check("files written from the installed snapshot: no file line",
              not [l for l in status.agent_file_routing_drift(HERE, "anthropic", etc_now, new_files) if "(file)" in l])
        # A class the snapshot routes no effort: in neither of its maps, and still refused by the guard for its file's line.
        unexpressible = snapshot("unexpressible", False)
        caps = os.path.join(tmp, "unexpressible", "routing", "capabilities.json")
        doc = json.load(open(caps))
        doc["providers"]["anthropic"]["models"]["code-low"] = "claude-haiku-4-5"
        json.dump(doc, open(caps, "w"))
        stale_low = os.path.join(tmp, "stale-low-files")
        put(os.path.join(stale_low, "code-low.md"), "---\nname: code-low\neffort: medium\n---\n")
        lines = [l for l in status.agent_file_routing_drift(HERE, "anthropic", unexpressible, stale_low) if "(file)" in l]
        check("a class the snapshot routes no effort, whose file still carries one: named, as the guard refuses it",
              len(lines) == 1 and "code-low: effort medium (file) vs none (snapshot)" in lines[0])
        orr_ok = os.path.join(tmp, "orr-ok-files")
        import importlib.util as _u
        _s = _u.spec_from_file_location("zq_iaf", os.path.join(HERE, "tools", "fabric", "install_agent_files.py"))
        _m = _u.module_from_spec(_s)
        _s.loader.exec_module(_m)
        want_pins = _m.parse_pins(_m.routing_run("pins", "openrouter", HERE, None, stderr=subprocess.DEVNULL, timeout=20).stdout)
        want_eff = _m.parse_efforts(_m.routing_run("efforts", "openrouter", HERE, None, stderr=subprocess.DEVNULL, timeout=20).stdout)
        _etc_or = snapshot("orr", False)
        for k in ("code-low", "code-review"):
            put(os.path.join(orr_ok, k + ".md"), "---\nname: %s\n%seffort: %s\n---\n" % (
                k, ("model: %s\n" % want_pins[k]) if k == "code-review" else "", want_eff.get(k, "")))
        check("files agreeing with the openrouter column: no file line judged on openrouter",
              not [l for l in status.agent_file_routing_drift(HERE, "openrouter", _etc_or, orr_ok) if "(file)" in l])
        orr_bad = os.path.join(tmp, "orr-bad-files")
        put(os.path.join(orr_bad, "code-review.md"), "---\nname: code-review\nmodel: zq-other-model\n---\n")
        bad = [l for l in status.agent_file_routing_drift(HERE, "openrouter", _etc_or, orr_bad) if "(file)" in l]
        check("one file edited away from openrouter: its line, naming the provider judged",
              len(bad) == 1 and "code-review: model zq-other-model (file)" in bad[0] and " on openrouter " in bad[0])
        no_effort = os.path.join(tmp, "no-effort-files")
        put(os.path.join(no_effort, "code-low.md"), "---\nname: code-low\n---\n")
        check("a file with no effort line is not a difference, as the guard reads it",
              not [l for l in status.agent_file_routing_drift(HERE, "anthropic", etc_now, no_effort) if "(file)" in l])

    print("ok" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
