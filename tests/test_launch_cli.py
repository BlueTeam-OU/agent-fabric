#!/usr/bin/env python3
"""runtime/openrouter/launch, run end to end. The launcher execs a
session, so the cases run it in SANDBOXES: a fake agent-fabric root (the
real routing files minus the committed roles/agents layers, the real
resolver), a fake state directory holding this agent's binding, a fake
`ori` and `claude` on PATH, and HOME pointed at a scratch dir. Every
refusal, the merge order, the shim derivation and the review-grade gate
are exercised without spawning a real claude; model-audit.sh with them.
Ported from runtime/openrouter/test_launch.sh (ADR-040 Wave 6), case for
case. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import hashlib
import json
import os
import pwd
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import section_groups  # noqa: E402 — tests/, the script's own directory
from engine_copy import engine_copy  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "runtime", "openrouter")   # model-audit.sh's, which reads no engine tree
LAUNCHER_REL = os.path.join("runtime", "openrouter", "launch")
# The fixture fabric is the engine the launcher runs from (engine_root() is the code's own checkout, ADR-045 §5 rule 1):
# this checkout's code, and of its data what the fixture held when the variable named it — the routing, the agent files
# and their installer, the MCP servers, the prompt's shared sections. No gateway_plan.py: a case that wants the
# generator plants its own stand-in, and every other launch reads "not in this checkout".
ENGINE_PARTS = ("tools/fabric/", "routing/", LAUNCHER_REL, "runtime/identity.py", "runtime/claude-code/aliases.json",
                "runtime/claude-code/install-agent-files.sh", "runtime/claude-code/agents/", "runtime/mcp/",
                "identities/prompt/")
LOGIN = pwd.getpwuid(os.geteuid()).pw_name
AUTH_OK = '{"ok":true,"data":{"authenticated":true,"source":{"kind":"environment","location":"OPENROUTER_API_KEY"}}}'

# A fake ori whose auth --json reports environment-sourced auth and which
# records its argv and the child's ENVIRONMENT, not only its argv: a pin
# that lost its export would still print under --print and be absent here.
FAKE_ORI = r'''#!/usr/bin/env bash
if [[ "${1:-}" == auth ]]; then
    echo '{"ok":true,"data":{"authenticated":true,"source":{"kind":"environment","location":"OPENROUTER_API_KEY"}}}'
    exit 0
fi
echo "ORI-EXECCED:$*"
for v in ANTHROPIC_DEFAULT_HAIKU_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_FABLE_MODEL AGENT_FABRIC_LAUNCH_SESSION_MODEL AGENT_FABRIC_LAUNCH_EFFORT AGENT_FABRIC_LAUNCH_PROFILE AGENT_FABRIC_LAUNCH_AGENT AGENT_FABRIC_LAUNCH_ROLE AGENT_FABRIC_LAUNCH_PROMPT_DIGEST AGENT_FABRIC_LAUNCH_STORE_SHA AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT AGENT_FABRIC_LAUNCH_CLAUDE_VERSION AGENT_FABRIC_ROOT CLAUDE_CODE_DISABLE_TERMINAL_TITLE CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP TMPDIR; do
    echo "ORI-ENV:$v=${!v:-}"
done
# Presence only, never a value: a template token must not reach the broker.
echo "ORI-HAS-OAUTH-TOKEN:${CLAUDE_CODE_OAUTH_TOKEN+yes}"
for v in OPENROUTER_API_KEY GH_TOKEN CLAUDE_BRIDGE_AUTH_TOKEN OPENAI_API_KEY DEMO_PORT_OFFSET; do
    echo "ORI-HAS:$v=${!v+yes}"
done
'''
# A fake claude that records its argv, the tuning and the tier variables,
# and credentials by SHAPE, never by value.
FAKE_CLAUDE = r'''#!/usr/bin/env bash
echo "CLAUDE-EXECCED:$*"
for v in CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT CLAUDE_CODE_MAX_CONTEXT_TOKENS ANTHROPIC_MODEL DISABLE_TELEMETRY; do
    echo "CLAUDE-TUNE:$v=${!v-<unset>}"
done
for v in ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_CUSTOM_HEADERS; do
    if [[ -z "${!v+x}" ]]; then shape=unset; elif [[ -z "${!v}" ]]; then shape=empty
    elif [[ "${!v}" == sk-or-* ]]; then shape=sk-or; elif [[ "${!v}" == sk-ant-* ]]; then shape=sk-ant; else shape=other; fi
    echo "CLAUDE-CRED:$v=$shape"
done
for v in OPENROUTER_API_KEY GH_TOKEN CLAUDE_BRIDGE_AUTH_TOKEN OPENAI_API_KEY CLAUDE_CODE_OAUTH_TOKEN DEMO_PORT_OFFSET; do
    echo "CLAUDE-HAS:$v=${!v+yes}"
done
for v in ANTHROPIC_DEFAULT_HAIKU_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_FABLE_MODEL ANTHROPIC_BASE_URL AGENT_FABRIC_LAUNCH_SESSION_MODEL AGENT_FABRIC_LAUNCH_EFFORT AGENT_FABRIC_LAUNCH_CHANNEL AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE AGENT_FABRIC_LAUNCH_PROVIDER AGENT_FABRIC_LAUNCH_PROFILE AGENT_FABRIC_LAUNCH_ROLE AGENT_FABRIC_LAUNCH_PROMPT_DIGEST AGENT_FABRIC_LAUNCH_CLAUDE_VERSION TZ AGENT_FABRIC_LAUNCH_TZ AGENT_FABRIC_OPERATOR_TZ AGENT_FABRIC_SEARCH_COUNTRY CLAUDE_CODE_DISABLE_TERMINAL_TITLE CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP TMPDIR AGENT_FABRIC_RESTARTING AGENT_FABRIC_PULLED; do
    echo "CLAUDE-ENV:$v=${!v:-}"
done
'''
SESSION_START = "Session start: arm your GZCoord inbox watch now, exactly as the session-start context's NO INBOX WATCH line gives it"


def fp(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()[:12]


# The sections below are independent of one another (each starts from its own mkfabric), so they run as GROUPS, each in a
# process of its own with its own sandbox: the cases are the same, the wall time is the longest group's. A group is the
# sections that share state: the upgrade/restart ones share the `runa` helper and the session list of the one before.
# Slowest first, so the pool is not left waiting on the long one.
NGROUPS = 12
SLOWEST_FIRST = (10, 8, 6, 7, 5, 1, 4, 11, 9, 0, 2, 3)


def drive() -> int:
    return section_groups.drive(__file__, "test_launch_cli", NGROUPS, SLOWEST_FIRST, "LAUNCH_CLI_JOBS", 1200)


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] != "--group":
        return drive()
    selected = int(sys.argv[2])
    section_groups.child_setup()

    def _want(group: int) -> bool:
        return group == selected

    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + "\n      ".join(str(detail).split("\n")[:6]))
        fails += not good

    def has(pattern: str, text: str) -> bool:
        return re.search(pattern, text, re.M) is not None

    def grep(pattern: str, text: str) -> str:
        return "\n".join(ln for ln in text.split("\n") if re.search(pattern, ln))

    host = subprocess.run(["hostname", "-s"], stdout=subprocess.PIPE, text=True, check=True, timeout=10).stdout.strip()
    # The credential family, CLAUDE_CONFIG_DIR and every AGENT_FABRIC_,
    # CLAUDE_ and ANTHROPIC_ variable are CLEARED for every case and set
    # again only by the case: one that asserts about a base URL or a key
    # fixes it itself, or its answer depends on where the suite runs (an
    # inherited broker URL once turned a case red; an inherited
    # CLAUDE_CONFIG_DIR pointed the launcher at the runner's LIVE config).
    # TZ too: a holder's launch exports its timezone, the launcher keeps an
    # operator's TZ, and the cases that assert none were red on every holder (j619).
    base = {k: v for k, v in os.environ.items()
            if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "CLAUDE_", "ANTHROPIC_"))
            and k not in ("GIT_DIR", "OPENROUTER_API_KEY", "GH_TOKEN", "OPENAI_API_KEY", "REPO_ROOT", "USER", "LOGNAME", "TZ")}
    base.update(USER=LOGIN, LOGNAME=LOGIN)

    with tempfile.TemporaryDirectory() as sandbox:
        home, fabric, state, repo = f"{sandbox}/home", f"{sandbox}/fabric", f"{sandbox}/state", f"{sandbox}/repo"
        # Copied once per group, laid afresh by each mkfabric: a case writes into its fabric (a stub announce.py, the
        # routing files, a commit), and the next mkfabric must start from the copy as it was.
        engine = engine_copy(f"{sandbox}/engine", only=ENGINE_PARTS)
        os.remove(f"{engine}/tools/fabric/gateway_plan.py")
        LAUNCHER = f"{fabric}/{LAUNCHER_REL}"
        agent_dir = f"{state}/agents/{LOGIN}"
        prompt_file = f"{agent_dir}/launch-prompt.md"
        os.makedirs(home)
        # Every plain-claude launch needs a long-lived sign-in in the login's
        # synced record; the fixture holds one of the right shape.
        sec = f"{home}/.config/agent-fabric/secrets.env"

        def put(path: str, text: str, mode: int | None = None) -> None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            if mode is not None:
                os.chmod(path, mode)

        def read(path: str) -> str:
            try:
                with open(path, encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                return ""

        def rm(*paths: str) -> None:
            for p in paths:
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p)
                elif os.path.lexists(p):
                    os.remove(p)

        put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
        bin_ = f"{sandbox}/bin"
        os.makedirs(bin_)
        path_export = f"{bin_}:{base.get('PATH', '')}"

        def write_fake_ori() -> None:
            put(f"{bin_}/ori", FAKE_ORI, 0o755)
        write_fake_ori()

        def git(*args: str, cwd: str | None = None) -> str:
            r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                               cwd=cwd, env=base, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=60)
            return r.stdout.strip()

        def binding(role: str | None = "backend-dev", **extra: str) -> None:
            put(f"{agent_dir}/binding.json", json.dumps({"agent": LOGIN, "host": host, "role": role, **extra,
                                                         "updated_at": "x"}) + "\n")

        def mkfabric() -> None:
            """A fixture agent-fabric root, the engine the launcher runs from:
            a copy of this checkout's code and routing (minus the operator's
            profiles, which may name the login running this suite), a state
            dir with this agent's binding (role backend-dev), and a launch
            working copy with a git toplevel."""
            rm(fabric, state, repo)
            shutil.copytree(engine, fabric, symlinks=True)
            os.makedirs(f"{fabric}/projects")
            # The operator's half of the routing — the profile overlay and the
            # review grade — from the frozen fixture, never the live files
            # (ADR-045 §5 rule 2).
            shutil.copy(f"{ROOT}/tests/fixtures/routing-distinct/profiles.json", f"{fabric}/routing/")
            shutil.copytree(f"{ROOT}/tests/fixtures/routing-distinct/policies", f"{fabric}/routing/policies")
            # Classes that differ, so a case can tell which one an export or
            # an agent file came from.
            for f in ("capabilities.json", "effort.json"):
                shutil.copy(f"{ROOT}/tests/fixtures/routing-distinct/{f}", f"{fabric}/routing/")
            # The role's system prompt: the assembler and the shared sections
            # are the copy's, the charter of the bound role a fixture (no brief:
            # the placeholder).
            put(f"{fabric}/identities/roles/backend-dev/charter.md",
                '---\nrole: backend-dev\nclass: charter\ndescription: "x"\ntier: 1\ndistilled_at: 2026-09-15\n---\n\n'
                "# backend-dev — charter\n\nFIXTURE-CHARTER-LINE: the backend that owns meaning.\n")
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {}}))   # its own, never the live one
            # The launcher reads holders_specialize from the catalogue and refuses a role it does not list.
            put(f"{fabric}/identities/roles/catalog.json", json.dumps({"roles": [{"id": "backend-dev"}, {"id": "language-culture"}]}))
            binding()
            os.makedirs(repo)
            subprocess.run(["git", "init", "-q", repo], env=base, check=True, timeout=30)

        def profile(layer: str, *args: str) -> None:
            """profile('defaults', json) | profile('roles'|'agents', key, json)"""
            p = f"{fabric}/routing/profiles.json"
            d = json.loads(read(p))
            if layer == "defaults":
                d["defaults"].update(json.loads(args[0]))
            else:
                d.setdefault(layer, {})[args[0]] = json.loads(args[1])
            put(p, json.dumps(d, indent=1))

        def local(text: str) -> None:
            put(f"{agent_dir}/model-profile.local.json", text + "\n")

        def run(*args: str, plant: dict | None = None, keep_tmpdir: str | None = None, cwd: str | None = None,
                launcher: str | None = None, **env: str) -> tuple[int, str]:
            """TMPDIR is UNSET for the launcher unless a case keeps one: what
            is asserted is the launcher's default, and a TMPDIR the caller set
            wins over it by design.

            resume.py is the real tree's, so with no override it reads the
            live routing/profiles.json, whose agent layer may name the login
            running this suite (python-dev-03 declares anthropic, and every
            restart case then moved provider, j438): it reads the fixture's."""
            e = {**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_STATE_DIR": state,
                 # No managed file: the host's real one names a snapshot the agent files would be routed from.
                 "AGENT_FABRIC_MANAGED_ETC": f"{sandbox}/no-managed-etc",
                 "AGENT_FABRIC_RESUME_PROFILES": f"{fabric}/routing/profiles.json", **(plant or {}), **env}
            e.pop("TMPDIR", None)
            if keep_tmpdir is not None:
                e["TMPDIR"] = keep_tmpdir
            r = subprocess.run(["bash", launcher or LAUNCHER, *args], cwd=cwd or repo, env=e, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=300)
            return r.returncode, r.stdout

        def out_of(*args: str, **kw) -> str:
            return run(*args, **kw)[1]

        if _want(0):
            print("launch: --print resolves the capability classes through model -> family shim")
            mkfabric()
            rc, out = run("--print")
            check("exits 0", rc == 0, out)
            check("the label is role/agent, agent = login",
                  f"resolved profile for backend-dev/{LOGIN} (agent {LOGIN}, role backend-dev, provider openrouter)" in out, out)
            check("the hint to see every choice names fabric-model bare",
                  "; fabric-model list --provider openrouter shows every choice" in out and "bin/fabric-model" not in out, out)
            check("default session (the top tier, with its family shim)",
                  "session : deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            check("code-low -> glm-5.3-flash + shim -> haiku alias",
                  "export ANTHROPIC_DEFAULT_HAIKU_MODEL=z-ai/glm-5.3-flash@preset/glm2claude-shim" in out, out)
            check("code-medium -> glm-5.2 + shim -> sonnet alias",
                  "export ANTHROPIC_DEFAULT_SONNET_MODEL=z-ai/glm-5.2@preset/glm2claude-shim" in out, out)
            check("code-high -> deepseek v4 pro + its shim -> opus alias",
                  "export ANTHROPIC_DEFAULT_OPUS_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            check("code-plan -> deepseek v4 pro + its shim -> fable alias, its own export",
                  has(r"export ANTHROPIC_DEFAULT_FABLE_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim$", out), out)
            check("four aliases, four exports: the review class never shares code-high's",
                  len(re.findall(r"export ANTHROPIC_DEFAULT_", out)) == 4, out)
            # The class lines and the effort beside them, and nothing on stderr:
            # the launcher has no `set -e`, so a traceback there costs the caller
            # nothing but the output it came for.
            e = {**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_STATE_DIR": state,
                 "AGENT_FABRIC_MANAGED_ETC": f"{sandbox}/no-managed-etc"}
            r = subprocess.run(["bash", LAUNCHER, "--print"], cwd=repo, env=e, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=300)
            check("a line per capability class, from the python block",
                  len(re.findall(r"^  code-[a-z]*  *:", r.stdout, re.M)) == 5, r.stdout)
            check("…and --print writes nothing to stderr", r.stderr == "", r.stderr)
            check("each class line carries its routed effort (routing/effort.json)",
                  len(re.findall(r"^  code-[a-z]*  *:.* effort ", r.stdout, re.M)) == 5, r.stdout)
            check("a level the model does not admit prints asked -> served, never served alone",
                  has(r"code-medium .* effort high \(asked medium\)", r.stdout), r.stdout)

            # ADR-043 rule 10: with a managed snapshot the agent files carry ITS routing, and --print says so.
            snap = f"{sandbox}/snap"
            rm(snap)
            shutil.copytree(f"{fabric}/routing", f"{snap}/routing")
            # The installer runs the snapshot's own routing.py and reads its hook_entry.py: the snapshot carries both.
            for d in ("tools", "runtime", "identities", "policies", "projects"):
                os.symlink(f"{ROOT}/{d}", f"{snap}/{d}")
            with open(f"{snap}/routing/effort.json") as fh:
                eff = json.load(fh)
            eff["classes"]["code-low"] = "high" if eff["classes"]["code-low"] != "high" else "low"
            with open(f"{snap}/routing/effort.json", "w") as fh:
                json.dump(eff, fh)
            etc = f"{sandbox}/managed-etc"
            os.makedirs(etc, exist_ok=True)
            with open(f"{etc}/managed-settings.json", "w") as fh:
                json.dump({"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "args": [
                    "-I", "-S", f"{snap}/runtime/claude-code/managed/hook_entry.py", "agent-dispatch-guard"]}]}]}}, fh)
            plain = out_of("--print")
            managed_rc, managed = run("--print", AGENT_FABRIC_MANAGED_ETC=etc)
            low = lambda o: (re.search(r"^  code-low  *:.*$", o, re.M) or re.search("$", "")).group(0)
            check("no managed file: --print names no snapshot", "managed snapshot" not in plain, plain)
            check("a managed snapshot: --print says the agent files' values come from it, and prints its effort",
                  managed_rc == 0 and low(managed) != "" and f"managed snapshot {os.path.realpath(snap)}" in managed and low(managed) != low(plain), managed)

            # The values --print attributes to the agent files are the installer's own: the snapshot's routing under
            # the login's local layer, run as the installer runs it. With a snapshot whose review model differs from
            # the checkout's and a local layer that moves the review class, re-resolving in --print's process lost
            # the local layer (and ran the checkout's code), printing a model no agent file carried.
            with open(f"{snap}/routing/capabilities.json") as fh:
                caps = json.load(fh)
            caps["providers"]["openrouter"]["models"]["code-review"] = "z-ai/glm-5.2"
            with open(f"{snap}/routing/capabilities.json", "w") as fh:
                json.dump(caps, fh)
            local('{"capabilities":{"code-review":"anthropic/claude-opus-5"}}')
            snap_rc, snap_out = run("--print", AGENT_FABRIC_MANAGED_ETC=etc)
            probe = ("import json, sys\n"
                     f"sys.path.insert(0, {ROOT + '/tools/fabric'!r})\n"
                     "import install_agent_files as i\n"
                     "r = [i.routing_run(s, 'openrouter', sys.argv[1], sys.argv[2]) for s in ('pins', 'efforts')]\n"
                     "print(json.dumps([i.parse_pins(r[0].stdout), i.parse_efforts(r[1].stdout)]))\n")
            pr = subprocess.run([sys.executable, "-c", probe, fabric, os.path.realpath(snap)], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
                                env={**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_STATE_DIR": state})
            inst_pins, inst_efforts = json.loads(pr.stdout)
            cline = lambda o, k: (re.search(rf"^  {k}  *:.*$", o, re.M) or re.search("$", "")).group(0)
            check("the installer's own pin for the review class is the local layer's, not the snapshot's",
                  inst_pins.get("code-review") == "anthropic/claude-opus-5" and len(inst_efforts) >= 4, pr.stdout + pr.stderr)
            check("--print under a managed snapshot: the review class line carries the installer's pin",
                  snap_rc == 0 and re.search(rf"^  code-review  *: {re.escape(inst_pins['code-review'])}  .*=> {re.escape(inst_pins['code-review'])}  ",
                                             cline(snap_out, "code-review")) is not None, snap_out)
            check("--print under a managed snapshot: every class's effort is the installer's",
                  all(f"effort {lvl}" in cline(snap_out, k) for k, lvl in inst_efforts.items()), snap_out)
            # The snapshot's `efforts` rows keep the outcome column and its `-` rows, and a broker pin keeps its shim's
            # `@`: print_report is driven with a stubbed installer so every outcome and a bare preset pin are exercised.
            rprobe = ("import io, contextlib, json, os, sys, tempfile, types\n"
                      f"sys.path.insert(0, {ROOT + '/tools/fabric'!r})\n"
                      "import launch, routing\n"
                      "from fabric_launcher import session\n"
                      "class R: returncode = 0\n"
                      "def run(out):\n"
                      "    r = R(); r.stdout = out; return r\n"
                      "iaf = session._install_agent_files()\n"
                      "iaf.dispatch_guard_tree = lambda: '/snap'\n"
                      "iaf.routing_run = lambda sub, *a, **k: run({'pins': PINS, 'efforts': EFFORTS}[sub])\n"
                      "session._install_agent_files = lambda: iaf\n"
                      "PINS = 'code-review opus z-ai/glm-5.2@preset/glm2claude-shim\\ncode-plan fable @preset/bare\\n'\n"
                      "EFFORTS = 'code-low - unexpressible\\ncode-medium high raised\\ncode-high - unexpressible\\ncode-plan low approximated\\ncode-review - unknown-model\\ncode-extra high approximated\\ncode-asked low approximated xhigh\\ncode-none - unexpressible medium\\ncode-unset - unset -\\n'\n"
                      "ef = lambda lvl, i, o='applied': {'level': lvl, 'intent': i, 'outcome': o, 'how': '', 'source': ''}\n"
                      "mk = lambda via: {'model': 'm', 'shim': None, 'composite': 'm', 'via': via, 'source': 'x', 'effort': ef('low', 'low')}\n"
                      "d = {'session': {'source': 'x'}, 'provider': 'openrouter', 'exports': {},\n"
                      "     'classes': {k: mk('file' if k in ('code-review', 'code-plan', 'code-nopin') else 'export') for k in ('code-low', 'code-medium', 'code-high', 'code-plan', 'code-review', 'code-extra', 'code-nopin', 'code-asked', 'code-none', 'code-unset')}}\n"
                      "d['classes']['code-nopin'].update(model='CHECKOUT-MODEL', composite='CHECKOUT-MODEL', alias='opus')\n"
                      "d['classes']['code-low']['effort'] = ef(None, 'low', 'unexpressible'); d['classes']['code-medium']['effort'] = ef('high', 'medium', 'raised')\n"
                      "d['classes']['code-high']['effort'] = ef('low', 'xhigh', 'approximated')\n"
                      "d['classes']['code-extra']['effort'] = ef('low', 'xhigh', 'approximated')\n"
                      "d['classes']['code-asked']['effort'] = ef('low', 'high', 'approximated')\n"
                      "d['classes']['code-none']['effort'] = ef('low', 'low', 'applied')\n"
                      "d['classes']['code-unset']['effort'] = ef('low', 'low', 'applied')\n"
                      "d['classes']['code-plan']['effort'] = ef('low', 'low', 'applied')\n"
                      "d['classes']['code-review']['effort'] = ef('low', 'low', 'applied')\n"
                      "pf = tempfile.NamedTemporaryFile(delete=False); pf.write(b'x\\n'); pf.close()\n"
                      "try:\n"
                      "    session.print_report(d, routing, label='l', agent='a', role='r', provider='openrouter', session='s', effective_session='s',\n"
                      "                         session_effort='', caller_effort=False, prompt_file=pf.name, prompt_flag='f')\n"
                      "finally:\n"
                      "    os.unlink(pf.name)\n")
            rr = subprocess.run([sys.executable, "-c", rprobe], text=True, capture_output=True, timeout=120,
                                env={**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_STATE_DIR": state})
            rl = lambda k: cline(rr.stdout, k)
            check("a managed snapshot's raised class prints asked -> served, not the served level alone",
                  "effort high (asked medium)" in rl("code-medium"), rr.stdout + rr.stderr)
            check("a managed snapshot's unexpressible row the checkout disagrees on prints no asked level (F11)",
                  "effort - (this model expresses none; the asked level is not known here)" in rl("code-high")
                  and "asked low" not in rl("code-high") and "asked None" not in rl("code-high"), rr.stdout + rr.stderr)
            check("a managed snapshot row with the checkout's level and another outcome prints no asked level (F11)",
                  "effort low (approximated; the asked level is not known here)" in rl("code-plan"), rr.stdout + rr.stderr)
            check("a managed snapshot row with the checkout's outcome and another level prints no asked level (F11)",
                  "effort high (approximated; the asked level is not known here)" in rl("code-extra"), rr.stdout + rr.stderr)
            # A snapshot that emits the asked level (the fourth column) is read for it, never this checkout's: an equal
            # (level, outcome) pair with another asked level is the case the pair alone could not tell apart (#693).
            check("a managed snapshot's asked column wins over the checkout's, though the served pair is equal",
                  "effort low (asked xhigh)" in rl("code-asked") and "asked high" not in rl("code-asked"), rr.stdout + rr.stderr)
            check("a managed snapshot's asked column is printed for an unexpressible row the checkout disagrees on",
                  "effort - (asked medium; this model expresses none)" in rl("code-none"), rr.stdout + rr.stderr)
            check("a managed snapshot's `- unset -` row prints no effort and no asked level",
                  "effort" not in rl("code-unset") and "asked" not in rl("code-unset"), rr.stdout + rr.stderr)
            check("a file-pinned class the snapshot pins nothing for prints the tier alias, never this checkout's model",
                  re.search(r"code-nopin  *: opus  shim -  => opus  \(harness default for its tier\)", rl("code-nopin")) is not None
                  and "CHECKOUT-MODEL" not in rr.stdout, rr.stdout + rr.stderr)
            check("a managed snapshot's unknown-model row prints no asked level (F11)",
                  "effort - (no model pinned, the harness's tier decides)" in rl("code-review")
                  and "asked" not in rl("code-review"), rr.stdout + rr.stderr)
            check("a managed snapshot's unexpressible class (a `-` row) prints the expresses-none form, never nothing",
                  "effort - (asked low; this model expresses none)" in rl("code-low"), rr.stdout + rr.stderr)
            check("a managed snapshot's broker pin keeps its shim's @",
                  "shim @preset/glm2claude-shim  => z-ai/glm-5.2@preset/glm2claude-shim" in rl("code-review"), rr.stdout + rr.stderr)
            check("a managed snapshot's bare @preset pin prints the composite as its model and shim -, as the unmanaged path (F12)",
                  re.search(r"code-plan  *: @preset/bare  shim -  => @preset/bare  ", rl("code-plan")) is not None,
                  rr.stdout + rr.stderr)
            # A snapshot whose routing cannot run: one line saying so, and --print goes on.
            os.remove(f"{snap}/routing/capabilities.json")
            bad_rc, bad_out = run("--print", AGENT_FABRIC_MANAGED_ETC=etc)
            check("a snapshot whose routing cannot be read: --print says so and does not crash",
                  bad_rc == 0 and "routing could not be read" in bad_out and "Traceback" not in bad_out, bad_out)
            local("{}")

            print("launch: a non-GLM override receives no shim; a GLM override keeps it")
            mkfabric()
            profile("roles", "backend-dev", '{"capabilities":{"code-high":"anthropic/claude-sonnet-5"}}')
            out = out_of("--print")
            check("a role override to a non-GLM model gets no shim",
                  has(r"export ANTHROPIC_DEFAULT_OPUS_MODEL=anthropic/claude-sonnet-5$", out), out)
            check("the untouched GLM class keeps its shim",
                  "export ANTHROPIC_DEFAULT_HAIKU_MODEL=z-ai/glm-5.3-flash@preset/glm2claude-shim" in out, out)
            mkfabric()
            profile("agents", LOGIN, '{"capabilities":{"code-low":"z-ai/glm-5.2"},"session":"z-ai/glm-5.3"}')
            out = out_of("--print")
            check("an agent (login-keyed) override to another GLM model keeps the family shim",
                  "export ANTHROPIC_DEFAULT_HAIKU_MODEL=z-ai/glm-5.2@preset/glm2claude-shim" in out, out)
            check("the session (main agent) gets the family shim too, separately from the classes",
                  "session : z-ai/glm-5.3@preset/glm2claude-shim" in out, out)

            print("launch: merge order — defaults <- role <- agent <- local, later wins")
            mkfabric()
            profile("defaults", '{"capabilities":{"code-low":"vendor/default-low"}}')
            profile("roles", "backend-dev", '{"capabilities":{"code-low":"vendor/role-low","code-medium":"vendor/role-medium"}}')
            profile("agents", LOGIN, '{"capabilities":{"code-medium":"vendor/agent-medium"},"session":"vendor/agent-session"}')
            local('{"session":"vendor/local-session"}')
            out = out_of("--print")
            check("role row wins over defaults", "ANTHROPIC_DEFAULT_HAIKU_MODEL=vendor/role-low" in out, out)
            check("agent row wins over role", "ANTHROPIC_DEFAULT_SONNET_MODEL=vendor/agent-medium" in out, out)
            check("the local override wins over the agent row", "session : vendor/local-session" in out, out)

            print("launch: the review gate")
            mkfabric()
            local('{"capabilities":{"code-review":"anthropic/claude-opus-5"}}')
            rc, out = run("--print")
            check("another review-grade model in the local override is allowed; it reaches the reviewer file, never the "
                  "fable export (code-plan's)",
                  rc == 0 and "code-review : anthropic/claude-opus-5  shim -  => anthropic/claude-opus-5  (pinned in the agent file"
                  in out and "ANTHROPIC_DEFAULT_FABLE_MODEL=anthropic/claude-opus-5" not in out, out)
            check("the fable export is code-plan's",
                  "export ANTHROPIC_DEFAULT_FABLE_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            mkfabric()
            local('{"capabilities":{"code-review":"z-ai/glm-5.3-flash"}}')
            check("a review model outside review-grade.json in the local override is REFUSED", run("--print")[0] != 0)
            mkfabric()
            local('{"capabilities":{"code-high":"z-ai/glm-5.3-flash"}}')
            rc, out = run("--print")
            check("the coding classes are NOT review-gated: a cheap code-high is allowed",
                  rc == 0 and "ANTHROPIC_DEFAULT_OPUS_MODEL=z-ai/glm-5.3-flash@preset/glm2claude-shim" in out, out)

            print("launch: --print moves no checkout (ADR-017 §5 rule 8)")
            mkfabric()
            rm(f"{sandbox}/origins", f"{sandbox}/seeds", f"{sandbox}/blueteam-fabric")

            def make_origin(name: str) -> tuple[str, str]:
                """A bare origin and a seed clone that pushes to it."""
                bare, seed = f"{sandbox}/origins/{name}.git", f"{sandbox}/seeds/{name}"
                os.makedirs(os.path.dirname(bare), exist_ok=True)
                os.makedirs(os.path.dirname(seed), exist_ok=True)
                git("init", "-q", "--bare", "-b", "main", bare)
                git("init", "-q", "-b", "main", seed)
                git("remote", "add", "origin", bare, cwd=seed)
                return bare, seed

            def push_commit(seed: str, name: str) -> None:
                put(f"{seed}/{name}.txt", name)
                git("add", "-A", cwd=seed)
                git("commit", "-q", "-m", name, cwd=seed)
                git("push", "-q", "origin", "main", cwd=seed)

            eng_bare, eng_seed = make_origin("engine")
            # The engine is the fixture fabric itself: committed as it stands, with the seed holding the same tree.
            git("init", "-q", "-b", "main", cwd=fabric)
            git("add", "-A", cwd=fabric)
            git("commit", "-q", "-m", "fixture", cwd=fabric)
            git("remote", "add", "origin", eng_bare, cwd=fabric)
            git("push", "-q", "origin", "main", cwd=fabric)
            git("pull", "-q", "origin", "main", cwd=eng_seed)
            op_bare, op_seed = make_origin("operator")
            push_commit(op_seed, "op-one")
            git("clone", "-q", op_bare, f"{sandbox}/blueteam-fabric")
            wc_bare, wc_seed = make_origin("wc")
            push_commit(wc_seed, "wc-one")
            rm(repo)
            git("clone", "-q", wc_bare, repo)
            for seed, name in ((eng_seed, "eng-two"), (op_seed, "op-two"), (wc_seed, "wc-two")):
                push_commit(seed, name)

            def heads() -> dict[str, str]:
                return {n: git("rev-parse", "HEAD", cwd=d) for n, d in
                        (("engine", fabric), ("operator", f"{sandbox}/blueteam-fabric"), ("working copy", repo))}

            before = heads()
            put(prompt_file, "THE LIVE SESSION'S PROMPT\n")
            r = subprocess.run(["bash", LAUNCHER, "--print"], cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=300, env={**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_STATE_DIR": state,
                                                 "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_RESUME_PROFILES": f"{fabric}/routing/profiles.json",
                                                 "AGENT_FABRIC_MANAGED_ETC": f"{sandbox}/no-managed-etc"})
            check("--print with all three checkouts behind exits 0", r.returncode == 0, r.stderr + r.stdout)
            check("…and leaves the engine, the operator checkout and the working copy where they were",
                  heads() == before, f"{before} -> {heads()}")
            check("…says on stderr what a launch would move, for each of the three",
                  "agent-fabric is 1 commit(s) behind origin/main; a launch would fast-forward it (--print moved nothing)" in r.stderr
                  and "blueteam-fabric is 1 commit(s) behind origin/main; a launch would fast-forward it" in r.stderr
                  and f"{repo} is 1 commit(s) behind origin/main; a launch would fast-forward it" in r.stderr, r.stderr)
            check("…and never says it moved one", "fast-forwarded" not in r.stderr and "pulled to" not in r.stderr, r.stderr)
            check("…but fetched: the engine's and the working copy's origin/main are where the remote is",
                  git("rev-parse", "origin/main", cwd=fabric) == git("rev-parse", "HEAD", cwd=eng_seed)
                  and git("rev-parse", "origin/main", cwd=repo) == git("rev-parse", "HEAD", cwd=wc_seed))
            check("…the stdout report still names the state directory's prompt",
                  f"  prompt  : {prompt_file} (" in r.stdout, r.stdout)
            check("…and the live session's prompt file is the bytes it was",
                  read(prompt_file) == "THE LIVE SESSION'S PROMPT\n", read(prompt_file))
            check("…with no render left in the temporary directory",
                  not any(n.startswith("launch-print-") for n in os.listdir(tempfile.gettempdir())), "")

            # The positive control: the same fixture, launched plainly, moves the working copy (and the engine, by
            # re-executing onto it); a --print that skipped nothing would be green above for the wrong reason.
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            rc, out = run("--provider", "anthropic", cwd=repo, PATH=path_export)
            after = heads()
            check("a plain launch moves the engine, the operator checkout and the working copy to origin/main",
                  after["engine"] == git("rev-parse", "HEAD", cwd=eng_seed) and after["working copy"] == git("rev-parse", "HEAD", cwd=wc_seed)
                  and after["operator"] == git("rev-parse", "HEAD", cwd=op_seed),
                  f"rc={rc} {after}\n{out}")

            # A signal ends the launcher by its default action unless it is handled, and atexit does not run then: the
            # render --print made must still go. The stand-in renderer waits where the launcher is mid-render.
            held_dir, waiting = f"{sandbox}/print-tmp", f"{sandbox}/render-waiting"
            rm(held_dir, waiting)
            os.makedirs(held_dir)
            put(f"{fabric}/tools/fabric/launch_prompt.py",
                # Writes its output late, as the real renderer would if it outlived the launcher: the directory a dead
                # launcher removed must not come back.
                f"import os, sys, time\nopen({waiting!r}, 'w').close()\ntime.sleep(2)\n"
                "out = sys.argv[sys.argv.index('--out') + 1]\nos.makedirs(os.path.dirname(out), exist_ok=True)\n"
                "open(out, 'w').write('late')\n")
            for signame in ("SIGTERM", "SIGHUP", "SIGINT", "SIGQUIT"):
                rm(waiting)
                proc = subprocess.Popen(["bash", LAUNCHER, "--print"], cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, start_new_session=True,
                                        env={**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_STATE_DIR": state,
                                             "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_RESUME_PROFILES": f"{fabric}/routing/profiles.json",
                                             "AGENT_FABRIC_MANAGED_ETC": f"{sandbox}/no-managed-etc", "TMPDIR": held_dir})
                end = time.monotonic() + 120
                while not os.path.exists(waiting) and proc.poll() is None and time.monotonic() < end:
                    time.sleep(0.05)
                made = [n for n in os.listdir(held_dir) if n.startswith("launch-print-")]
                proc.send_signal(getattr(signal, signame))
                try:
                    proc.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                time.sleep(3)   # past the stand-in's late write
                left = [n for n in os.listdir(held_dir) if n.startswith("launch-print-")]
                check(f"{signame} mid-render: the launcher ended by the signal, its render existed and is removed",
                      bool(made) and not left and proc.returncode == -int(getattr(signal, signame)), f"made={made} left={left} rc={proc.returncode}")
                for n in left:
                    shutil.rmtree(f"{held_dir}/{n}", ignore_errors=True)
            git("checkout", "--", "tools/fabric/launch_prompt.py", cwd=fabric)

            print("launch: --print keeps every refusal")
            for label, plant, want in (
                    ("a diverged engine", lambda: (put(f"{fabric}/local.txt", "local"), git("add", "-A", cwd=fabric),
                                                   git("commit", "-q", "-m", "local", cwd=fabric), push_commit(eng_seed, "eng-three")),
                     "cannot fast-forward"),
                    ("a malformed pin", lambda: (put(f"{op_seed}/engine-ref", "oops\n"), git("add", "-A", cwd=op_seed),
                                                 git("commit", "-q", "-m", "pin", cwd=op_seed), git("push", "-q", "origin", "main", cwd=op_seed)),
                     "not one full 40-hex commit id")):
                plant()
                head = git("rev-parse", "HEAD", cwd=fabric)
                r = subprocess.run(["bash", LAUNCHER, "--print"], cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                   timeout=300, env={**base, "HOME": home, "PATH": path_export, "AGENT_FABRIC_STATE_DIR": state,
                                                     "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_RESUME_PROFILES": f"{fabric}/routing/profiles.json",
                                                     "AGENT_FABRIC_MANAGED_ETC": f"{sandbox}/no-managed-etc"})
                check(f"{label}: --print exits 1 with the refusal a launch gives", r.returncode == 1 and want in r.stderr, r.stderr)
                check(f"{label}: …and moved nothing", git("rev-parse", "HEAD", cwd=fabric) == head, "")

        if _want(1):
            print("launch: the refusals")
            mkfabric()
            rm(f"{agent_dir}/binding.json")
            rc, out = run("--print")
            check("no binding: refused, names fabric-role by its bare name",
                  rc == 1 and "no active role binding" in out and "fabric-role bind" in out and "bin/fabric-role" not in out, out)
            mkfabric()
            binding(None)
            check("binding with no role: refused", run("--print")[0] == 1)
            mkfabric()
            rm(f"{fabric}/routing/capabilities.json")
            check("no capabilities.json: refused", run("--print")[0] == 1)
            mkfabric()
            check("--settings passthrough refused", run("--settings", "foo.json")[0] != 0)
            mkfabric()
            check("--setting-sources passthrough refused", run("--setting-sources", "user,project")[0] != 0)
            for flag in ("--system-prompt", "--system-prompt-file", "--append-system-prompt", "--append-system-prompt-file"):
                mkfabric()
                rc, out = run(flag, "x.md")
                check(f"{flag} passthrough refused: the role's prompt is the launcher's",
                      rc != 0 and "role's system prompt is the" in out, out)
                mkfabric()
                check(f"{flag}=… refused too", run(f"{flag}=x.md")[0] != 0)
            mkfabric()
            put(f"{home}/.claude/settings.json", '{"env":{"ANTHROPIC_DEFAULT_OPUS_MODEL":"vendor/sneaky"}}\n')
            check("user-scope ANTHROPIC_DEFAULT pin: refused", run("--print")[0] == 1)
            rm(f"{home}/.claude/settings.json")

            # EVERY settings scope is fenced, and the refusal names the file and
            # key.
            def pin_in(path: str, text: str, **kw) -> tuple[int, str]:
                mkfabric()
                put(path, text + "\n")
                rc, out = run("--print", **kw)
                rm(path)
                return rc, out
            rc, out = pin_in(f"{home}/.claude/settings.local.json", '{"env":{"ANTHROPIC_DEFAULT_HAIKU_MODEL":"vendor/sneaky"}}')
            check("user LOCAL scope pin: refused", rc == 1, out)
            rc, out = pin_in(f"{repo}/.claude/settings.json", '{"modelOverrides":{"claude-opus-5":"vendor/sneaky"}}')
            check("project scope modelOverrides: refused", rc == 1, out)
            rc, out = pin_in(f"{repo}/.claude/settings.local.json", '{"env":{"CLAUDE_CODE_SUBAGENT_MODEL":"vendor/sneaky"}}')
            check("project LOCAL scope subagent pin: refused", rc == 1, out)
            check("…naming the file and the key",
                  "settings.local.json carries model pins (env.CLAUDE_CODE_SUBAGENT_MODEL)" in out, out)
            mkfabric()
            put(f"{sandbox}/cfgdir/settings.json", '{"env":{"ANTHROPIC_MODEL":"vendor/sneaky"}}\n')
            rc, out = run("--print", plant={"CLAUDE_CONFIG_DIR": f"{sandbox}/cfgdir"})
            check("CLAUDE_CONFIG_DIR scope, ANTHROPIC_MODEL (not only _DEFAULT_): refused", rc == 1, out)
            rm(f"{sandbox}/cfgdir")
            rc, out = pin_in(f"{repo}/.claude/settings.local.json",
                             '{"env":{"CLAUDE_BRIDGE_AUTH_TOKEN":"not-a-pin"},"model":"opus"}')
            check("a non-pin env entry and a top-level model preference are not refused", rc == 0, out)
            mkfabric()
            rc, out = run("--print", CLAUDE_CODE_SUBAGENT_MODEL="vendor/sneaky")
            check("CLAUDE_CODE_SUBAGENT_MODEL in the caller's environment: refused", rc == 1, out)
            mkfabric()
            rc, out = run("--print", CLAUDE_CODE_SUBAGENT_MODEL_FORCE="1")
            check("CLAUDE_CODE_SUBAGENT_MODEL_FORCE: refused", rc == 1 and "SUBAGENT_MODEL_FORCE" in out, out)
            # The fence is on the LAUNCH directory, never an inherited REPO_ROOT.
            mkfabric()
            shutil.copytree(repo, f"{sandbox}/other")
            put(f"{repo}/.claude/settings.local.json", '{"env":{"ANTHROPIC_DEFAULT_OPUS_MODEL":"vendor/sneaky"}}\n')
            rc, out = run("--print", REPO_ROOT=f"{sandbox}/other")
            check("an inherited REPO_ROOT does not move the fence off the launch directory",
                  rc == 1 and "repo/.claude/settings.local.json carries model pins" in out, out)
            rm(f"{sandbox}/other")

        if _want(2):
            print("launch: identity comes from the OS, not from the directory or the environment")
            mkfabric()
            rm(repo)
            os.makedirs(f"{sandbox}/architect-cto-01")
            subprocess.run(["git", "init", "-q", f"{sandbox}/architect-cto-01"], env=base, check=True, timeout=30)
            out = out_of("--print", cwd=f"{sandbox}/architect-cto-01", USER="architect-cto-01", LOGNAME="architect-cto-01")
            check(f"launched from a directory named for another agent, with USER forged: still agent {LOGIN}",
                  f"(agent {LOGIN}, role backend-dev, provider openrouter)" in out, out)
            os.makedirs(repo)
            subprocess.run(["git", "init", "-q", repo], env=base, check=True, timeout=30)

            # A malformed LOCAL override is refused, not exported as "None".
            def override(text: str) -> tuple[int, str]:
                mkfabric()
                local(text)
                return run("--print")
            rc, out = override('{"session": null}')
            check("session: null refused, named", rc == 1 and "session is None" in out, out)
            check("capabilities.code-low: null refused", override('{"capabilities": {"code-low": null}}')[0] == 1)
            check("a class that is not a model id refused", override('{"capabilities": {"code-low": "Not A Model"}}')[0] == 1)
            check("an empty class refused (ori would silently substitute its own default)",
                  override('{"capabilities": {"code-low": ""}}')[0] == 1)
            check("a COMPOSITE in a profile layer is refused: the shim is derived, never configured",
                  override('{"capabilities": {"code-low": "z-ai/glm-5.3@preset/glm2claude-shim"}}')[0] == 1)
            check("variant and [1m] spellings accepted", override('{"session": "anthropic/claude-opus-5:floor[1m]"}')[0] == 0)
            rc, out = override('{"session": "vendor/model\\n"}')
            check("a trailing newline is not a model id", rc == 1 and "session is 'vendor/model\\n'" in out, out)

            # --print anywhere in the arguments, not only first.
            mkfabric()
            out = out_of("--verbose", "--print")
            check("--print after another flag still prints, never execs",
                  "resolved profile" in out and "ORI-EXECCED" not in out, out)

            # Auth is a CONJUNCTION — authenticated AND source.kind == environment.
            def fake_auth(answer: str, status: int = 0) -> None:
                put(f"{bin_}/ori", f"#!/usr/bin/env bash\necho '{answer}'\nexit {status}\n", 0o755)
            for answer, status, label in (
                    ('{"ok":false,"data":{"authenticated":false}}', 1, "unauthenticated ori: refused"),
                    ('{"ok":true,"data":{"authenticated":false,"source":{"kind":"environment","location":"OPENROUTER_API_KEY"}}}', 0,
                     "unauthenticated but environment-sourced: refused"),
                    ('{"ok":true,"data":{"authenticated":true,"source":{"kind":"workspace"}}}', 0,
                     "authenticated from a stored credential: refused"),
                    ('{"ok":true,"data":{"authenticated":true,"source":{"kind":"environment"}}}', 3, "ori auth exit status is kept")):
                mkfabric()
                fake_auth(answer, status)
                check(label, run("--print")[0] == 1)
            write_fake_ori()

        if _want(3):
            print("launch: --provider anthropic execs plain claude with only the pinned tiers exported")
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            mkfabric()
            rc, out = run("--provider", "anthropic", "--print")
            check("--print exits 0", rc == 0, out)
            check("the header names the provider", "provider anthropic)" in out, out)
            check("the session is the anthropic default, Opus 5.5 (its own, not the broker's spelled natively)",
                  has(r"session : claude-opus-5-5$", out), out)
            check("the review class is pinned to claude-opus-5[1m] (the column's native id), through the agent file",
                  "code-review : claude-opus-5[1m]  (pinned in the agent file; the dispatch guard applies it; from "
                  "capabilities.providers.anthropic)" in out, out)
            check("a coding class pinned by the column is exported for the tier it rides (the top of each class)",
                  "code-high   : claude-opus-5-5  (exported for its tier; from capabilities.providers.anthropic)" in out
                  and has(r"export ANTHROPIC_DEFAULT_OPUS_MODEL=claude-opus-5-5$", out), out)
            check("the fable export is code-plan's pin; the reviewer never rides it",
                  has(r"export ANTHROPIC_DEFAULT_FABLE_MODEL=claude-fable-5-1$", out), out)

            print("launch: a caller's --settings — ori's refusal stays ori's; elsewhere it is tested for model pins")
            hook = '{"hooks":{"PostToolUse":[{"hooks":[{"type":"command","command":"true"}]}]}}'
            mkfabric()
            rc, out = run("--settings", hook)
            check("on openrouter a --settings is still refused: it would replace ori's provider fence",
                  rc != 0 and "ori's provider fence" in out, out)
            for provider in ("anthropic",):
                mkfabric()
                rc, out = run("--provider", provider, "--settings", hook, "--version")
                check(f"on {provider} a --settings that carries no pin reaches claude, unchanged",
                      rc == 0 and f"--settings {hook}" in out.replace("CLAUDE-EXECCED:", ""), out)
                mkfabric()
                rc, out = run("--provider", provider, "--settings", '{"env":{"ANTHROPIC_BASE_URL":"http://127.0.0.1:1"}}', "--version")
                check(f"on {provider} a --settings JSON carrying env.ANTHROPIC_* is refused, naming the key",
                      rc != 0 and "env.ANTHROPIC_BASE_URL" in out and "CLAUDE-EXECCED" not in out, out)
                mkfabric()
                put(f"{repo}/pin.json", '{"modelOverrides":{"a":"b"}}\n')
                rc, out = run("--provider", provider, "--settings=pin.json", "--version")
                check(f"on {provider} a --settings file with a pin is refused, relative to the launch directory",
                      rc != 0 and "modelOverrides" in out and "CLAUDE-EXECCED" not in out, out)
                rm(f"{repo}/pin.json")
                mkfabric()
                put(f"{repo}/hook.json", hook + "\n")
                rc, out = run("--provider", provider, "--settings", "hook.json", "--version")
                check(f"on {provider} a clean --settings file reaches claude", rc == 0 and "CLAUDE-EXECCED" in out, out)
                rm(f"{repo}/hook.json")
                mkfabric()
                check(f"on {provider} --setting-sources is still refused",
                      run("--provider", provider, "--setting-sources", "user", "--version")[0] != 0)
            mkfabric()
            rc, out = run("--provider", "gateway", "--settings", '{"env":{"ANTHROPIC_API_KEY":"x"}}', "--print")
            check("on the gateway a pinning --settings is refused before anything starts", rc != 0 and "env.ANTHROPIC_API_KEY" in out, out)
            mkfabric()
            rc, out = run("--provider", "gateway", "--settings", hook, "--print")
            check("…and one with only a hook passes the refusals (the --print plan is printed)", rc == 0 and "provider anthropic" in out, out)

        if _want(4):
            print("launch: the session's effort — resolved, stamped, overridable, and never from the environment")
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)   # as the section before it left it on PATH
            mkfabric()
            out = out_of("--provider", "anthropic", "--print")
            check("--print names the session level and where it came from",
                  has(r"^  effort  : high  \(routing/effort\.json\)", out), out)
            out = out_of("--provider", "anthropic", "--version")
            check("…and it reaches claude as --effort", has(r"CLAUDE-EXECCED:.*--effort high", out), out)
            check("…and is stamped, so fabric-status can compare it with the read-back",
                  "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_EFFORT=high" in out, out)
            # The stamp says what the CHILD applies, never what the fabric wanted.
            out = out_of("--provider", "anthropic", "--effort", "low", "--version")
            check("a caller's --effort is what gets stamped", "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_EFFORT=low" in out, out)
            # "caller" is a fourth source, beside managed/user/none, because a caller's own --channels makes the plugin's source irrelevant;
            # fabric-status prints the value as stamped, so a launch that stamped another would be read as the plugin's.
            out = out_of("--provider", "anthropic", "--channels", "server:x", "--version")
            check("a caller's own --channels is stamped as the channel and its source, never as the plugin's",
                  "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_CHANNEL=caller" in out and "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_CHANNEL_SOURCE=caller" in out, out)
            # The marker is the loop guard of the relaunches after a pull; a session that carries it would pull again
            # (up to the bound) on a later launch that finds the checkout behind, so the child must not carry it.
            out = out_of("--provider", "anthropic", "--version", AGENT_FABRIC_PULLED="1")
            check("the pulled marker ends at the launch that read it: the child does not carry it",
                  has(r"^CLAUDE-ENV:AGENT_FABRIC_PULLED=$", out) and "CLAUDE-EXECCED" in out, grep("PULLED", out))
            check("…and without it planted the child's value is the same empty one (positive control: the probe reads the child)",
                  has(r"^CLAUDE-ENV:AGENT_FABRIC_LAUNCH_EFFORT=high$", out), grep("LAUNCH_EFFORT", out))
            check("…and only one --effort reaches the child", grep("CLAUDE-EXECCED", out).count("--effort") == 1, out)
            rc, out = run("--provider", "anthropic", "--version", CLAUDE_CODE_EFFORT_LEVEL="max")
            check("CLAUDE_CODE_EFFORT_LEVEL in the environment: REFUSED, never launched", rc != 0 and "EXECCED" not in out, out)
            rc, out = run("--provider", "anthropic", "--version", CLAUDE_CODE_EFFORT_LEVEL="auto")
            check("…'auto' too: it is a value meaning 'use the model default', not an absence", rc != 0, out)
            # Every scope fenced for models is fenced for effort: a settings key
            # is merged into the CHILD, past the process-environment refusal.
            mkfabric()
            put(f"{home}/.claude/settings.json", '{"maxEffortLevel":"low"}\n')
            rc, out = run("--provider", "anthropic", "--version")
            check("a settings scope capping effort: REFUSED", rc != 0 and "EXECCED" not in out, out)
            put(f"{home}/.claude/settings.json", '{"env":{"CLAUDE_CODE_EFFORT_LEVEL":"max"}}\n')
            check("…and one carrying the variable in its env block", run("--provider", "anthropic", "--version")[0] != 0)
            # …but NOT the two the harness writes itself: /effort persists
            # modelSettings into the user scope, and --effort outranks both.
            put(f"{home}/.claude/settings.json",
                '{"modelSettings":{"claude-opus-5":{"effortLevel":"high"}},"effortLevel":"high"}\n')
            rc, out = run("--provider", "anthropic", "--version")
            check("a user scope carrying modelSettings/effortLevel still launches: --effort outranks them",
                  rc == 0 and "EXECCED" in out, out)
            rm(f"{home}/.claude/settings.json")
            check("exported but EMPTY is still set, and still refused",
                  run("--provider", "anthropic", "--version", CLAUDE_CODE_EFFORT_LEVEL="")[0] != 0)
            # The subagent-effort variable (2.1.316+) is fenced the same way.
            for val in ("max", "inherit", ""):
                rc, out = run("--provider", "anthropic", "--version", CLAUDE_CODE_SUBAGENT_EFFORT=val)
                check(f"CLAUDE_CODE_SUBAGENT_EFFORT={val!r}: REFUSED, naming it and routing/effort.json, never launched",
                      rc != 0 and "EXECCED" not in out and "CLAUDE_CODE_SUBAGENT_EFFORT" in out
                      and "routing/effort.json" in out, out)
            mkfabric()
            put(f"{home}/.claude/settings.json", '{"env":{"CLAUDE_CODE_SUBAGENT_EFFORT":"max"}}\n')
            rc, out = run("--provider", "anthropic", "--version")
            check("a settings scope carrying it in its env block: REFUSED", rc != 0 and "EXECCED" not in out
                  and "env.CLAUDE_CODE_SUBAGENT_EFFORT" in out, out)
            rm(f"{home}/.claude/settings.json")
            # A trailing bare --effort is the caller's; adding ours makes the
            # child read "--effort" as the level.
            mkfabric()
            out = out_of("--provider", "anthropic", "--version", "--effort")
            check("a trailing bare --effort is not doubled", grep("CLAUDE-EXECCED", out).count("--effort") == 1, out)
            # A session on a model with no effort control gets no flag at all.
            mkfabric()
            profile("defaults", '{"providers":{"anthropic":{"session":"claude-haiku-4-5-20251001"}}}')
            out = out_of("--provider", "anthropic", "--print")
            check("a session model with no effort control says so",
                  has(r"^  effort  : -  \(this session's model expresses none", out), out)
            # Planted: a launch from inside another fabric session arrives carrying
            # that session's stamp, and must clear it rather than pass it on.
            out = out_of("--provider", "anthropic", "--version", AGENT_FABRIC_LAUNCH_EFFORT="high")
            check("…and passes no --effort and stamps nothing, even over an inherited stamp",
                  "--effort" not in out and not has(r"AGENT_FABRIC_LAUNCH_EFFORT=.", out), out)
            caps = json.loads(read(f"{fabric}/routing/capabilities.json"))
            caps["providers"]["anthropic"]["models"]["code-high"] = None
            put(f"{fabric}/routing/capabilities.json", json.dumps(caps))
            out = out_of("--provider", "anthropic", "--print")
            check("a null in the column is the harness's own tier: nothing exported for it",
                  "code-high   : opus  (harness default for its tier)" in out and "export ANTHROPIC_DEFAULT_OPUS_MODEL" not in out, out)
            # --print only shows the plan; the CHILD's environment is what runs.
            out = out_of("--provider", "anthropic", "--version", ANTHROPIC_DEFAULT_OPUS_MODEL="claude-parent-leftover")
            check("…and an alias export inherited from a parent session is cleared, not passed on",
                  has(r"CLAUDE-ENV:ANTHROPIC_DEFAULT_OPUS_MODEL=$", out), grep("OPUS", out))
        if _want(10):
            # the middle of the effort section, from its fifth fabric (it starts with a fresh fabric, as every part of it does): its own group, so the wall time is not group 4's whole
            print("launch: the session's effort, continued — plain claude's exec, environment and pins")
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            mkfabric()
            out = out_of("--provider=anthropic", "--version")
            check("execs plain claude with the native session model and the role's prompt file",
                  f"CLAUDE-EXECCED:--model claude-opus-5-5 --effort high --append-system-prompt-file {prompt_file} --version" in out,
                  out)
            check("role stamped on plain claude", has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_ROLE=backend-dev$", out), out)
            check("no tool removed from a login that is not language-culture", "--disallowedTools" not in out, out)
            plain = out
            # THE WATCH STARTS WITH THE SESSION: a bare interactive launch opens
            # with a prompt that arms it, after `--` and last; print mode, the
            # caller's own prompt, --version and a caller's own `--` add none.
            out = out_of("--provider", "anthropic")
            check("a bare launch opens with the prompt that arms the watch, after --",
                  has(rf"CLAUDE-EXECCED:.*launch-prompt\.md -- {re.escape(SESSION_START)}", out), out)
            # The watch no longer exits 5: a quiet end (an unreachable carrier included) is the one to run again.
            check("the opening prompt runs the watch again after a quiet end and names no exit 5",
                  "when its deadline ended it quiet" in out and "exit 5" not in out, out)
            # The prompt stays in claude's argv; a kill by the watch's command
            # pattern once matched it and ended the session.
            check("…and names no command a process pattern could match", "gzcoord-inbox" not in grep("CLAUDE-EXECCED:", out), out)
            out = out_of("--provider", "anthropic", "--resume", "abc123")
            check("…and a resume, after the session id",
                  has(r"CLAUDE-EXECCED:.*--resume abc123 -- Session start: arm your GZCoord inbox watch", out), out)
            # An upgrade's restart resumed the whole fleet into "wait for
            # instructions" and every agent went idle (2026-10-10).
            check("…a resumed session is told to carry on, in place of the next-job tail",
                  has(r"CLAUDE-EXECCED:.*--resume abc123 -- .*This session was resumed: carry on", out)
                  and "wait for instructions only when nothing is queued" not in grep("CLAUDE-EXECCED:", out), out)
            # ADR-022 §5 rule 1: the prompt stays in argv, so it names no command.
            check("…and the opening names no fabric command", "fabric-jobs" not in grep("CLAUDE-EXECCED:", out), out)
            for spelling in (("-c",), ("--continue",), ("-r", "abc"), ("--resume=abc",), ("--from-pr", "12"), ("--teleport",)):
                out = out_of("--provider", "anthropic", *spelling)
                check(f"…{spelling[0]} is a resume", has(r"CLAUDE-EXECCED:.*This session was resumed: carry on", out), out)
            out = out_of("--provider", "anthropic")
            check("…a fresh launch takes the next job and is not told it was resumed",
                  has(r"CLAUDE-EXECCED:.*Then take your next job as the session-start context's jobs line says", out)
                  and "This session was resumed" not in out, out)
            out = out_of("--provider", "anthropic", "--resume")
            check("…a bare --resume keeps its picker: the prompt is not its value",
                  has(r"CLAUDE-EXECCED:.*--resume -- Session start: arm", out), out)
            out = out_of("--provider", "anthropic", "--add-dir", "/x")
            check("…and a variadic option does not swallow it", has(r"CLAUDE-EXECCED:.*--add-dir /x -- Session start: arm", out), out)
            for args in (["-p"], ["do-the-thing"], ["--version"], ["--", "do-it"], ["--"]):
                out = out_of("--provider", "anthropic", *args)
                check(f"…none with: {' '.join(args)}", "Session start: arm" not in out, out)
            out = out_of("--provider", "anthropic", AGENT_FABRIC_NO_OPENING="1")
            check("…and none when AGENT_FABRIC_NO_OPENING is set", "Session start: arm" not in out, out)
            # A language-culture login whose locale has a search: the harness's
            # WebSearch is removed at exec.
            # The locale is en: no holder.json names another, and the login's name chooses none (ADR-060 rule 8). The
            # checks that need a timezone run from a tree whose addenda stand-in writes a holder.json (group 7's).
            suffix = "en"
            lc = f"{fabric}/identities/roles/language-culture"
            shutil.copytree(f"{fabric}/identities/roles/backend-dev", lc)   # a charter to render
            put(f"{lc}/locale/{suffix}/locale.json", '{"timezone":"Asia/Tbilisi","brave":{"country":"ALL","tool_description":"ძიება"}}')
            binding("language-culture")
            code = f"{sandbox}/code4"
            rm(code)
            # A second engine, the fixture's with an addenda stand-in: the launcher reads its routing, its prompt
            # sections and its installer from the tree it runs from (ADR-045 §5 rule 1); the roles stay the operator's.
            shutil.copytree(fabric, code, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            put(f"{code}/tools/fabric/addenda.py", """import json, os, sys
out = sys.argv[sys.argv.index("--out") + 1]
with open(out, "w", encoding="utf-8") as fh:
    json.dump({"role": "language-culture", "agent_id": "a", "charter": None, "brief": None,
               "holder": {"locale": "en", "timezone": "Asia/Tbilisi"}, "against": {},
               "store_sha": "a" * 40, "addenda_commit": "b" * 40}, fh)
print("a" * 40, "b" * 40)
""", 0o644)
            tree4 = f"{code}/runtime/openrouter/launch"
            outlc = out_of("--provider", "anthropic", "--", "--version")
            check("a language-culture login with a locale search execs claude without WebSearch — the variadic flag last, "
                  "after the caller's arguments", has(r"CLAUDE-EXECCED:.*--version --disallowedTools WebSearch$", outlc), outlc)
            check("…with no holder.json no timezone and no search country are named, though en's file carries one",
                  has(r"CLAUDE-ENV:TZ=$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_SEARCH_COUNTRY=$", outlc),
                  grep("CLAUDE-ENV:(TZ|AGENT_FABRIC_SEARCH)", outlc))
            outlc = out_of("--provider", "anthropic", "--", "--version", launcher=tree4, TZ="Europe/Stale", AGENT_FABRIC_SEARCH_COUNTRY="zz")
            check("…and what the launching environment held is overwritten (TZ) or dropped (country), not inherited",
                  has(r"CLAUDE-ENV:TZ=Asia/Tbilisi$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_SEARCH_COUNTRY=$", outlc),
                  grep("CLAUDE-ENV:(TZ|AGENT_FABRIC_SEARCH)", outlc))
            outlc = out_of("--provider", "anthropic", "--", "--version", launcher=tree4, TZ="Europe/Rome")
            check("…a first launch overwrites the operator's TZ and stamps theirs beside",
                  has(r"CLAUDE-ENV:TZ=Asia/Tbilisi$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_OPERATOR_TZ=Europe/Rome$", outlc)
                  and has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_TZ=Asia/Tbilisi$", outlc), grep("CLAUDE-ENV:(TZ|AGENT_FABRIC_(LAUNCH|OPERATOR)_TZ)", outlc))
            outlc = out_of("--provider", "anthropic", "--", "--version", launcher=tree4, TZ="Asia/Tbilisi",
                           AGENT_FABRIC_LAUNCH_TZ="Asia/Tbilisi", AGENT_FABRIC_OPERATOR_TZ="Europe/Rome")
            check("…and a restart keeps the operator's stamp, not the stamped value, as theirs",
                  has(r"CLAUDE-ENV:TZ=Asia/Tbilisi$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_OPERATOR_TZ=Europe/Rome$", outlc), outlc)
            outlc = out_of("--provider", "anthropic", "--", "--version", launcher=tree4, TZ="Operator/Zone",
                           AGENT_FABRIC_LAUNCH_TZ="Asia/Tbilisi", AGENT_FABRIC_OPERATOR_TZ="Europe/Rome")
            check("…and a TZ the operator changed since is the one stamped as theirs when the restart knows a timezone",
                  has(r"CLAUDE-ENV:TZ=Asia/Tbilisi$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_OPERATOR_TZ=Operator/Zone$", outlc), outlc)
            outlc = out_of("--provider", "anthropic")
            check("…and a bare launch there: the opening after the variadic flag, behind --",
                  has(r"CLAUDE-EXECCED:.*--disallowedTools WebSearch -- Session start: arm", outlc), outlc)
            check("…with the prompt still appended and no build stamp: the locale carries no harness text",
                  has(rf"CLAUDE-EXECCED:.*--append-system-prompt-file {re.escape(prompt_file)}", outlc)
                  and has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_CLAUDE_VERSION=$", outlc), outlc)
            # The build stamp means "the prompt is replaced": inherited from a
            # replaced session, it would say so of this child. Planted.
            outlc = out_of("--provider", "anthropic", "--", "--version", AGENT_FABRIC_LAUNCH_CLAUDE_VERSION="9.9.9 (Claude Code)")
            check("…and a build stamp inherited from a replaced session is cleared",
                  has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_CLAUDE_VERSION=$", outlc), grep("CLAUDE_VERSION", outlc))
            # The locale carries the harness text: the whole prompt is replaced,
            # the build stamped, on both providers.
            harness = ("---\nclass: harness-translation\ntranslates: runtime/claude-code/harness/en.md\n"
                "translates_digest: sha256:x\n---\nშენ ხარ Claude Code. მეხსიერება: `{memory_dir}`.\n")
            put(f"{lc}/locale/{suffix}/harness.md", harness)
            # launch_prompt.py renders the harness text by the login's suffix until it takes the launcher's answer
            # (launch_locale.py); the launcher chooses the replacement from the locale it resolved.
            login_suffix = LOGIN.rsplit("-", 1)[-1]
            if login_suffix != suffix:
                put(f"{lc}/locale/{login_suffix}/harness.md", harness)
            outlc = out_of("--provider", "anthropic", "--", "--version")
            check("a locale with the harness text execs claude with the whole prompt replaced",
                  has(rf"CLAUDE-EXECCED:.*--system-prompt-file {re.escape(prompt_file)}", outlc)
                  and "--append-system-prompt-file" not in outlc, outlc)
            check("…and the build it ran is stamped", has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_CLAUDE_VERSION=.", outlc), outlc)
            rendered = read(prompt_file)
            check("the rendered file ends with the harness text, its memory directory filled",
                  f"შენ ხარ Claude Code. მეხსიერება: `{home}/.claude/projects/" in rendered and "{memory_dir}" not in rendered,
                  rendered[-300:])
            outp = out_of("--provider", "anthropic", "--print")
            check("--print names the flag and the build",
                  "bytes; --system-prompt-file)" in outp and "AGENT_FABRIC_LAUNCH_CLAUDE_VERSION=" in outp, outp)
            outori = out_of("--", "--version")
            check("the broker path carries the same flag",
                  has(rf"ORI-EXECCED:claude .*--system-prompt-file {re.escape(prompt_file)}", outori), outori)
            rm(f"{lc}/locale/{suffix}")
            outlc = out_of("--provider", "anthropic", "--", "--version")
            check("…and not when its locale has no search authored", "--disallowedTools" not in outlc, outlc)
            check("…and with no locale file no timezone is known: TZ stays empty here (and stays the operator's, below)",
                  has(r"CLAUDE-ENV:TZ=$", outlc), outlc)
            outlc = out_of("--provider", "anthropic", "--", "--version", TZ="Operator/Zone")
            check("…a TZ the operator set is not unset by a launch that knows no timezone",
                  has(r"CLAUDE-ENV:TZ=Operator/Zone$", outlc), outlc)
            outlc = out_of("--provider", "anthropic", "--", "--version", TZ="Asia/Tbilisi", AGENT_FABRIC_LAUNCH_TZ="Asia/Tbilisi")
            check("…but the TZ a previous launch set (a restart's inheritance) is dropped once the timezone is no longer known",
                  has(r"CLAUDE-ENV:TZ=$", outlc), outlc)
            outlc = out_of("--provider", "anthropic", "--", "--version", TZ="Operator/Zone", AGENT_FABRIC_LAUNCH_TZ="Asia/Tbilisi")
            check("…and a TZ the operator changed since is kept", has(r"CLAUDE-ENV:TZ=Operator/Zone$", outlc), outlc)
            # A restart re-executes with the environment the first launch left: the operator's own TZ is stamped beside.
            outlc = out_of("--provider", "anthropic", "--", "--version", TZ="Asia/Tbilisi", AGENT_FABRIC_LAUNCH_TZ="Asia/Tbilisi",
                           AGENT_FABRIC_OPERATOR_TZ="Europe/Rome")
            check("…and a restart that knows no timezone puts the operator's own TZ back, not UTC",
                  has(r"CLAUDE-ENV:TZ=Europe/Rome$", outlc) and has(r"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_TZ=$", outlc)
                  and has(r"CLAUDE-ENV:AGENT_FABRIC_OPERATOR_TZ=$", outlc), grep("CLAUDE-ENV:(TZ|AGENT_FABRIC_(LAUNCH|OPERATOR)_TZ)", outlc))
            rm(lc, code)
            binding()
            out = plain
            check("tab-title writer off on plain claude too", "CLAUDE-ENV:CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1" in out, out)
            check("the harness's background-shell pressure reap is off on plain claude: a watch must outlive memory pressure",
                  "CLAUDE-ENV:CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1" in out, out)
            tmp_default = f"{home}/agent-fabric-tmp"
            check("TMPDIR is a per-login directory in the home, in no hidden one, created 700 (pruned: test_launch_tmpdir)",
                  f"CLAUDE-ENV:TMPDIR={tmp_default}" in out and os.path.isdir(tmp_default)
                  and oct(os.stat(tmp_default).st_mode & 0o777) == "0o700", out)
            os.makedirs(f"{sandbox}/own-tmp")
            out2 = out_of("--provider=anthropic", "--version", keep_tmpdir=f"{sandbox}/own-tmp")
            check("a TMPDIR the account set wins", f"CLAUDE-ENV:TMPDIR={sandbox}/own-tmp" in out2, out2)
            # /tmp is root's: the account's own choice is never held to the
            # per-login directory's owner check (review of #87).
            # Under root /tmp is this account's own, and the case proves nothing.
            if os.geteuid() != 0:
                out3 = out_of("--provider=anthropic", "--version", keep_tmpdir="/tmp")
                check("…even one another account owns, as /tmp is root's",
                      "CLAUDE-ENV:TMPDIR=/tmp\n" in out3 + "\n" and "launch: TMPDIR" not in out3, out3)
            check("…not ori", "ORI-EXECCED" not in out, out)
            check("FABLE exported as code-plan's pin, the native id",
                  has(r"CLAUDE-ENV:ANTHROPIC_DEFAULT_FABLE_MODEL=claude-fable-5-1$", out), out)
            check("OPUS exported as code-high's pin", has(r"CLAUDE-ENV:ANTHROPIC_DEFAULT_OPUS_MODEL=claude-opus-5-5$", out), out)
            check("the exec installed the reviewer file for plain claude: claude-opus-5[1m]",
                  has(r"^model: claude-opus-5\[1m\]$", read(f"{home}/.claude/agents/code-review.md")),
                  read(f"{home}/.claude/agents/code-review.md")[:300])
            out_of("--version")
            check("…and a broker launch rewrites it with the composite: one file, one launch at a time",
                  has(r"^model: deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim$", read(f"{home}/.claude/agents/code-review.md")),
                  read(f"{home}/.claude/agents/code-review.md")[:300])
            out_of("--provider=anthropic", "--help")
            check("…but a help read on the other provider rewrites nothing (2026-10-02: it broke the review guard)",
                  has(r"^model: deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim$", read(f"{home}/.claude/agents/code-review.md")),
                  read(f"{home}/.claude/agents/code-review.md")[:300])
            check("code-plan keeps its alias line: its pin is the export",
                  has(r"^model: fable$", read(f"{home}/.claude/agents/code-plan.md")), read(f"{home}/.claude/agents/code-plan.md")[:300])
            out = out_of("--provider=anthropic", "--version")
            check("no base URL: Anthropic direct", has(r"CLAUDE-ENV:ANTHROPIC_BASE_URL=$", out), out)
            # Over a base URL the CALLER carries: a launch from inside a broker
            # session would otherwise run and bill on the broker while every
            # stamp says "anthropic". Planted.
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_BASE_URL": "https://openrouter.ai/api"})
            check("an inherited broker base URL is cleared on the anthropic path",
                  has(r"CLAUDE-ENV:ANTHROPIC_BASE_URL=$", out), grep("BASE_URL|PROVIDER", out))
            # …and ONLY the broker's: any other base URL is someone's choice.
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_BASE_URL": "https://gateway.example.com"})
            check("a base URL naming anything else is left alone",
                  has(r"CLAUDE-ENV:ANTHROPIC_BASE_URL=https://gateway\.example\.com$", out), grep("BASE_URL", out))
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_BASE_URL": "https://example.com/openrouter.ai"})
            check("…including a look-alike with openrouter.ai in its path: the host decides",
                  has(r"CLAUDE-ENV:ANTHROPIC_BASE_URL=https://example\.com/openrouter\.ai$", out), grep("BASE_URL", out))
            # The CREDENTIALS, which the base URL alone missed: the environment
            # `ori claude` gives its child, planted whole.
            fake_or = "sk-or-v1-fixture-not-a-real-key"
            out = out_of("--provider", "anthropic", "--version", OPENROUTER_API_KEY=fake_or,
                         plant={"ANTHROPIC_BASE_URL": "https://openrouter.ai/api", "ANTHROPIC_AUTH_TOKEN": "",
                                "ANTHROPIC_API_KEY": fake_or, "ANTHROPIC_CUSTOM_HEADERS": "X-Session-Id: s1"})
            check("the broker's key never reaches a plain-claude child", "CLAUDE-CRED:ANTHROPIC_API_KEY=unset" in out,
                  grep("CLAUDE-CRED", out))
            check("…nor its headers, nor its (empty) token",
                  "CLAUDE-CRED:ANTHROPIC_CUSTOM_HEADERS=unset" in out and "CLAUDE-CRED:ANTHROPIC_AUTH_TOKEN=unset" in out,
                  grep("CLAUDE-CRED", out))
            # The broker branch must clear the key BY ITSELF: this one is neither
            # sk-or shaped nor equal to OPENROUTER_API_KEY.
            out = out_of("--provider", "anthropic", "--version", OPENROUTER_API_KEY="a-different-value",
                         plant={"ANTHROPIC_BASE_URL": "https://openrouter.ai/api", "ANTHROPIC_API_KEY": "opaque-fixture-token"})
            check("…the branch clears the key whatever its shape, with no second check to lean on",
                  "CLAUDE-CRED:ANTHROPIC_API_KEY=unset" in out, grep("CLAUDE-CRED", out))
            # Not only credentials: ori tunes its child for the BROKER'S model;
            # the privacy opt-outs are left.
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_BASE_URL": "https://openrouter.ai/api"},
                         CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT="1", CLAUDE_CODE_MAX_CONTEXT_TOKENS="163840",
                         ANTHROPIC_MODEL="deepseek/deepseek-v4-pro", DISABLE_TELEMETRY="1")
            check("the broker's model tuning does not follow onto plain claude",
                  "CLAUDE-TUNE:CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=<unset>" in out
                  and "CLAUDE-TUNE:CLAUDE_CODE_MAX_CONTEXT_TOKENS=<unset>" in out and "CLAUDE-TUNE:ANTHROPIC_MODEL=<unset>" in out,
                  grep("CLAUDE-TUNE", out))
            check("…but a privacy opt-out is left as it was", "CLAUDE-TUNE:DISABLE_TELEMETRY=1" in out, grep("CLAUDE-TUNE", out))
            check("…and what was dropped is said, by name",
                  has(r"^launch: plain claude goes to Anthropic direct — dropped .*ANTHROPIC_BASE_URL.*CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT",
                      out), grep("^launch:", out))
            check("…names only, never values",
                  not re.search(r"openrouter\.ai/api|163840|deepseek/deepseek-v4-pro", grep("^launch:", out)), grep("^launch:", out))
            # Without a broker base URL, the same variables are someone's own.
            out = out_of("--provider", "anthropic", "--version", CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT="1")
            check("with no broker base URL the tuning is a person's own: kept, and nothing said",
                  "CLAUDE-TUNE:CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=1" in out and not has(r"^launch: plain claude goes", out),
                  grep("CLAUDE-TUNE|^launch:", out))
            # The secret check stands on its own, without the base URL beside it.
            out = out_of("--provider", "anthropic", "--version", OPENROUTER_API_KEY=fake_or, plant={"ANTHROPIC_API_KEY": fake_or})
            check("an OpenRouter key in ANTHROPIC_API_KEY is dropped even with no broker base URL",
                  "CLAUDE-CRED:ANTHROPIC_API_KEY=unset" in out, grep("CLAUDE-CRED", out))
            out = out_of("--provider", "anthropic", "--version", OPENROUTER_API_KEY="a-different-value",
                         plant={"ANTHROPIC_API_KEY": fake_or})
            check("…recognised by its shape alone, when it matches no known key", "CLAUDE-CRED:ANTHROPIC_API_KEY=unset" in out,
                  grep("CLAUDE-CRED", out))
            # And ONLY that: a real Anthropic key is the person's own.
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_API_KEY": "sk-ant-fixture-not-a-real-key"})
            check("an Anthropic key is left alone", "CLAUDE-CRED:ANTHROPIC_API_KEY=sk-ant" in out, grep("CLAUDE-CRED", out))
            out = out_of("--provider", "anthropic", "--version", plant={"ANTHROPIC_BASE_URL": "https://gateway.example.com",
                                                                       "ANTHROPIC_API_KEY": "sk-ant-fixture-not-a-real-key"})
            check("…including beside a non-broker base URL", "CLAUDE-CRED:ANTHROPIC_API_KEY=sk-ant" in out, grep("CLAUDE-CRED", out))
            check("provider stamped", "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_PROVIDER=anthropic" in out, out)
            check("profile stamped on vanilla too", f"CLAUDE-ENV:AGENT_FABRIC_LAUNCH_PROFILE=backend-dev/{LOGIN}" in out, out)
        if _want(11):
            # the rest of the effort section, from its sixth fabric: its own group, so the wall time is not group 4's whole
            print("launch: the session's effort, continued — the last cases")
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            mkfabric()
            rm(f"{agent_dir}/binding.json")
            rc, out = run("--provider", "anthropic", "--print")
            check("vanilla through the launcher still needs a bound role", rc != 0 and "no active role binding" in out, out)
            mkfabric()
            profile("defaults", '{"session": "z-ai/glm-5.3", "providers": {}}')
            rc, out = run("--provider", "anthropic", "--print")
            check("a non-Anthropic session with no Anthropic layer is refused on vanilla, not mistranslated",
                  rc != 0 and "not an Anthropic model and no profile layer names one" in out, out)
            # A layer is per provider: plain claude's session and pins are named
            # in its own vocabulary and never leak to the broker.
            mkfabric()
            local('{"providers":{"openrouter":{"session":"z-ai/glm-5.3"},"anthropic":{"session":"code-plan","capabilities":'
                  '{"code-high":"claude-opus-5[1m]","code-low":"claude-haiku-4-5"}}}}')
            rc, out = run("--provider", "anthropic", "--print")
            check("plain claude's session is providers.anthropic.session, a class, resolved on this provider, with no skip to "
                  "report", rc == 0 and "session : claude-fable-5-1  (the code-plan class)" in out
                  and "is not an Anthropic model" not in out, out)
            check("a local pin of a coding class is exported for the tier it rides and says where it came from",
                  "code-high   : claude-opus-5[1m]  (exported for its tier; from local)" in out
                  and "export ANTHROPIC_DEFAULT_OPUS_MODEL=claude-opus-5[1m]" in out, out)
            check("the other tiers keep the column's pins",
                  has(r"export ANTHROPIC_DEFAULT_HAIKU_MODEL=claude-haiku-4-5$", out)
                  and has(r"export ANTHROPIC_DEFAULT_SONNET_MODEL=claude-sonnet-5$", out), out)
            rc, out = run("--print")
            check("the same file on the broker: its own session, and the native pins do not reach the broker's exports",
                  rc == 0 and "session : z-ai/glm-5.3@preset/glm2claude-shim" in out
                  and "export ANTHROPIC_DEFAULT_OPUS_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            local('{"session":"code-high"}')
            rc, out = run("--print")
            check("a flat class-named session is that class's composite on the broker",
                  rc == 0 and "session : deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim  (the code-high class)" in out,
                  out)
            rc, out = run("--provider", "anthropic", "--print")
            check("…and that class's native pin on plain claude",
                  rc == 0 and "session : claude-opus-5-5  (the code-high class)" in out, out)
            local('{"providers":{"anthropic":{"capabilities":{"code-review":"claude-haiku-4-5"}}}}')
            rc, out = run("--provider", "anthropic", "--print")
            check("a local review pin outside the grade is refused on vanilla",
                  rc != 0 and "not in routing/policies/review-grade.json" in out, out)
            local('{"providers":{"anthropic":{"capabilities":{"code-high":"z-ai/glm-5.3"}}}}')
            rc, out = run("--provider", "anthropic", "--print")
            check("a class pinned to a broker id on plain claude is refused by name",
                  rc != 0 and "providers.anthropic.capabilities.code-high is 'z-ai/glm-5.3', not a native Claude id" in out, out)
            check("…on the broker path too: one malformed layer refuses every launch", run("--print")[0] != 0)
            local('{"providers":{"anthropic":{"capabilities":{"code-high":"opus"}}}}')
            rc, out = run("--provider", "anthropic", "--print")
            check("a tier alias is not a model: the class is the vocabulary, the alias is the adapter's",
                  rc != 0 and "not a native Claude id" in out, out)
            mkfabric()
            caps = json.loads(read(f"{fabric}/routing/capabilities.json"))
            caps["providers"]["anthropic"]["models"]["code-review"] = "claude-haiku-4-5"
            put(f"{fabric}/routing/capabilities.json", json.dumps(caps))
            rc, out = run("--provider", "anthropic", "--print")
            check("a pinned review model outside the grade is refused on vanilla too",
                  rc != 0 and "not in routing/policies/review-grade.json" in out, out)
            rc, out = run("--provider", "nowhere", "--print")
            check("an unknown provider is refused", rc != 0 and "must be openrouter, anthropic or gateway" in out, out)
            rm(f"{bin_}/claude")

        if _want(5):
            print("launch: the exec carries the pins to the child")
            mkfabric()
            out = out_of("--version")
            check("execs via ori claude", "ORI-EXECCED:" in out, out)
            check("session model passed as --model", "--model deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            check("HAIKU pin (code-low composite) is in the child's environment",
                  "ORI-ENV:ANTHROPIC_DEFAULT_HAIKU_MODEL=z-ai/glm-5.3-flash@preset/glm2claude-shim" in out, out)
            check("SONNET pin (code-medium composite) is in the child's environment",
                  "ORI-ENV:ANTHROPIC_DEFAULT_SONNET_MODEL=z-ai/glm-5.2@preset/glm2claude-shim" in out, out)
            check("OPUS pin (code-high composite) is in the child's environment",
                  "ORI-ENV:ANTHROPIC_DEFAULT_OPUS_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            check("FABLE pin (code-plan composite) is in the child's environment, separate from OPUS",
                  has(r"ORI-ENV:ANTHROPIC_DEFAULT_FABLE_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim$", out), out)
            check("session model stamped in the child env",
                  "ORI-ENV:AGENT_FABRIC_LAUNCH_SESSION_MODEL=deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim" in out, out)
            check("profile stamped as role/agent", f"ORI-ENV:AGENT_FABRIC_LAUNCH_PROFILE=backend-dev/{LOGIN}" in out, out)
            check("agent stamped", f"ORI-ENV:AGENT_FABRIC_LAUNCH_AGENT={LOGIN}" in out, out)
            check("the harness's tab-title writer is off in the child: the hook is the only writer",
                  "ORI-ENV:CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1" in out, out)
            check("the harness's background-shell pressure reap is off in the broker child too",
                  "ORI-ENV:CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1" in out, out)
            mkfabric()
            out = out_of("--model", "vendor/override", "--version")
            check("a caller's --model is what gets stamped", "ORI-ENV:AGENT_FABRIC_LAUNCH_SESSION_MODEL=vendor/override" in out, out)
            check("…and the launcher's own --model is omitted, so the child sees one; the prompt file still rides",
                  f"ORI-EXECCED:claude --effort high --append-system-prompt-file {prompt_file} --model vendor/override --version" in out
                  and "--model anthropic/claude-sonnet-5" not in out, out)
            mkfabric()
            out = out_of("--print", "--model=vendor/override2")
            check("--print shows the override", "overridden by --model on the command line: vendor/override2" in out, out)
            mkfabric()
            out = out_of("-p", "hi")
            check("-p passes through to claude untouched, after the prompt file",
                  f"ORI-EXECCED:claude --model deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim --effort high "
                  f"--append-system-prompt-file {prompt_file} -p hi" in out, out)

            print("launch: a Claude-account template's token never reaches a broker session")
            mkfabric()
            out = out_of("--version", CLAUDE_CODE_OAUTH_TOKEN="sk-ant-oat01-TEMPLATE-FIXTURE")
            check("broker path: the template token is dropped before the session, and that is said",
                  has(r"^ORI-HAS-OAUTH-TOKEN:$", out) and "dropped CLAUDE_CODE_OAUTH_TOKEN" in out, grep("(?i)oauth", out))
            check("…by name, never by value", "sk-ant-oat01-TEMPLATE-FIXTURE" not in out)
            # On plain claude the login's synced record decides, not the
            # inherited shell: a fake that reports its token by fingerprint only.
            put(f"{bin_}/claude", '#!/usr/bin/env bash\nv="${CLAUDE_CODE_OAUTH_TOKEN:-}"; if [ -n "$v" ]; then echo '
                '"CLAUDE-OAUTH-SHA:$(printf %s "$v" | sha256sum | cut -c1-12)"; else echo "CLAUDE-OAUTH-SHA:none"; fi\n', 0o755)
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-NEW-TEMPLATE'\n")
            out = out_of("--provider", "anthropic", "--version", CLAUDE_CODE_OAUTH_TOKEN="sk-ant-oat01-OLD-TEMPLATE")
            check("plain claude: the synced record's token, not the older one the shell inherited, and that is said",
                  has(rf"^CLAUDE-OAUTH-SHA:{fp('sk-ant-oat01-NEW-TEMPLATE')}$", out) and "taken from the login's synced record" in out,
                  grep("(?i)oauth|synced", out))
            check("…by name, never by value", "sk-ant-oat01-" not in out)
            put(sec, "")
            rc, out = run("--provider", "anthropic", "--version", CLAUDE_CODE_OAUTH_TOKEN="sk-ant-oat01-OLD-TEMPLATE")
            check("no template in the record: an inherited one is dropped, by name",
                  "the login's synced record has none" in out, grep("(?i)oauth|synced", out))
            check("…and the launch is refused: no session on a login's own /login",
                  rc == 1 and "no long-lived Claude sign-in" in out and not has(r"^CLAUDE-OAUTH-SHA:", out), f"rc={rc}\n{out}")
            check("…its hint naming the commands on PATH, not a checkout's bin/",
                  "(fabric-accounts assign " in out and "then fabric-secrets sync here" in out and "bin/fabric-" not in out,
                  grep("fabric-", out))
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='a-login-access-token'\n")
            rc, out = run("--provider", "anthropic", "--version")
            check("a token not of a setup-token's shape is refused too", rc == 1 and "no long-lived Claude sign-in" in out,
                  f"rc={rc}")
            print("launch: the session holds its own credential and no other synced secret (ADR-038 rule 9)")
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\nexport OPENROUTER_API_KEY=sk-or-FILE\n"
                     "export GH_TOKEN=gh-FILE\nexport OPENAI_API_KEY=oa-FILE\nexport DEMO_PORT_OFFSET=640\n"
                     "export CLAUDE_BRIDGE_AUTH_TOKEN=br-FILE\n")
            put(f"{home}/.config/agent-fabric/env.sh", "export DEMO_PORT_OFFSET=640\n")
            inherited = {"GH_TOKEN": "gh-SHELL", "CLAUDE_BRIDGE_AUTH_TOKEN": "br-SHELL", "OPENAI_API_KEY": "oa-SHELL",
                         "DEMO_PORT_OFFSET": "640"}
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            out = out_of("--provider", "anthropic", "--version", OPENROUTER_API_KEY="sk-or-SHELL", **inherited)
            got = dict(re.findall(r"^CLAUDE-HAS:(\w+)=(\w*)$", out, re.M))
            check("plain claude: only the OAuth token and the plain value reach the session",
                  got == {"OPENROUTER_API_KEY": "", "GH_TOKEN": "", "CLAUDE_BRIDGE_AUTH_TOKEN": "yes", "OPENAI_API_KEY": "",
                          "CLAUDE_CODE_OAUTH_TOKEN": "yes", "DEMO_PORT_OFFSET": "yes"}, got)
            check("…the drop is said by name, never by value",
                  "dropped what this shell inherited: GH_TOKEN OPENAI_API_KEY OPENROUTER_API_KEY" in out
                  and "-SHELL" not in out and "-FILE" not in out, grep("(?i)dropped", out))
            mkfabric()
            out = out_of("--version", **inherited)
            got = dict(re.findall(r"^ORI-HAS:(\w+)=(\w*)$", out, re.M))
            check("broker: the OpenRouter key from the file reaches ori, though no shell exported it; nothing else",
                  got == {"OPENROUTER_API_KEY": "yes", "GH_TOKEN": "", "CLAUDE_BRIDGE_AUTH_TOKEN": "yes", "OPENAI_API_KEY": "",
                          "DEMO_PORT_OFFSET": "yes"} and has(r"^ORI-HAS-OAUTH-TOKEN:$", out), got)
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
            rm(f"{home}/.config/agent-fabric/env.sh")
            out = out_of("--provider", "anthropic", "--version", GH_TOKEN="gh-SHELL", CLAUDE_BRIDGE_AUTH_TOKEN="br-SHELL")
            check("a fixed secret name is dropped even when the file no longer lists it (the stale shell)",
                  has(r"^CLAUDE-HAS:GH_TOKEN=$", out), grep("CLAUDE-HAS", out))
            check("…the relay token too: the harness holds the file's or none, never a stale shell's",
                  has(r"^CLAUDE-HAS:CLAUDE_BRIDGE_AUTH_TOKEN=$", out), grep("CLAUDE-HAS", out))
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": false, "theme": "dark"}\n')
            out = out_of("--provider", "anthropic", "--help")
            check("a help read leaves onboarding alone: no session follows it (#91's review)",
                  "marked the harness's onboarding done" not in out
                  and json.loads(read(f"{home}/.claude.json")).get("hasCompletedOnboarding") is False,
                  read(f"{home}/.claude.json"))
            out = out_of("--provider", "anthropic", "--version")
            try:
                d = json.loads(read(f"{home}/.claude.json"))
                onboarded = d.get("hasCompletedOnboarding") is True and d.get("theme") == "dark"
            except ValueError:
                onboarded = False
            check("a template login's unfinished onboarding is marked done before the session — the wizard would ask for a /login",
                  onboarded and "marked the harness's onboarding done" in out, read(f"{home}/.claude.json"))
            out = out_of("--provider", "anthropic", "--version")
            check("…once: an onboarded login's file is not rewritten", "marked the harness's onboarding done" not in out)
            # j1368: a drain makes its copy just before it launches into it, after bootstrap's trust ran.
            def trusted_dirs() -> list[str]:
                try:
                    return sorted(k for k, v in json.loads(read(f"{home}/.claude.json")).get("projects", {}).items()
                                  if v.get("hasTrustDialogAccepted"))
                except (OSError, ValueError):
                    return []
            drain = f"{home}/drain-wc/2026-12-09/copy1"
            os.makedirs(drain)
            git("init", "-q", cwd=drain)
            elsewhere = f"{home}/elsewhere/2026-12-09/copy1"
            os.makedirs(elsewhere)
            git("init", "-q", cwd=elsewhere)
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=elsewhere)
            check("a launch outside the drain's root writes no trust",
                  trusted_dirs() == [] and "trusted the drain copy" not in out, read(f"{home}/.claude.json"))
            out = out_of("--provider", "anthropic", "do-it", cwd=drain)
            check("a launch in a fresh drain copy trusts it before claude starts, and says so",
                  trusted_dirs() == [os.path.realpath(drain)] and "launch: trusted the drain copy" in out
                  and "CLAUDE-EXECCED" in out, out[-400:])
            out = out_of("--provider", "anthropic", "do-it", cwd=drain)
            check("…once: a trusted copy is not rewritten", "trusted the drain copy" not in out, out[-300:])
            sub = f"{drain}/sub"
            os.makedirs(sub)
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out_of("--provider", "anthropic", "do-it", cwd=sub)
            check("a subdirectory of the copy trusts the copy's top, never the subdirectory",
                  trusted_dirs() == [os.path.realpath(drain)], read(f"{home}/.claude.json"))
            os.symlink(elsewhere, f"{home}/drain-wc/2026-12-09/link")
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out_of("--provider", "anthropic", "do-it", cwd=f"{home}/drain-wc/2026-12-09/link")
            check("a link under the root that leads elsewhere trusts nothing", trusted_dirs() == [], read(f"{home}/.claude.json"))
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "--help", cwd=drain)
            check("a help read trusts nothing", trusted_dirs() == [], read(f"{home}/.claude.json"))
            for flag in ("--version", "-v"):
                put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
                out = out_of("--provider", "anthropic", flag, cwd=drain)
                check(f"a {flag} read trusts nothing: no session follows", trusted_dirs() == []
                      and "trusted the drain copy" not in out and "CLAUDE-EXECCED" in out, out[-300:])
            # A HOME reached through a link is the same home: its copies still match the folder git reports.
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            os.symlink(home, f"{sandbox}/home-link")
            out = out_of("--provider", "anthropic", "do-it", cwd=drain, HOME=f"{sandbox}/home-link")
            check("a HOME reached through a symlink still trusts the drain copy",
                  trusted_dirs() == [os.path.realpath(drain)] and "launch: trusted the drain copy" in out,
                  f"{len(trusted_dirs())} trusted")
            os.unlink(f"{sandbox}/home-link")
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true, "projects": []}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=drain)
            check("a trust that cannot be recorded (projects not an object) is said, and the session still starts",
                  "trust was not recorded" in out and "CLAUDE-EXECCED" in out, out[-400:])
            # ADR-009 A 2026-12-19 (j1559): a registered project's job copy is a linked worktree; its main checkout's trust decides.
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {"fixture-proj": {"remotes": ["https://example.org/acme/fixture-proj.git"]}}}))
            main_co = f"{home}/projects/fixture-proj"
            os.makedirs(main_co)
            git("init", "-q", cwd=main_co)
            git("remote", "add", "origin", "https://example.org/acme/fixture-proj.git", cwd=main_co)
            git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "--allow-empty", "-m", "x", cwd=main_co)
            job_copy = f"{home}/projects/fixture-proj-j1-copy"
            git("worktree", "add", "-q", "-b", "j1", job_copy, cwd=main_co)
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("a launch in a registered project's fresh job copy trusts it and its main checkout, and says so",
                  trusted_dirs() == sorted([os.path.realpath(job_copy), os.path.realpath(main_co)])
                  and "launch: trusted " in out and "(fixture-proj)" in out and os.path.realpath(main_co) in out
                  and "CLAUDE-EXECCED" in out, out[-500:] + read(f"{home}/.claude.json"))
            before = read(f"{home}/.claude.json")
            os.utime(f"{home}/.claude.json", (1, 1))
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("…once: copies already trusted are not rewritten, and nothing is said",
                  "launch: trusted " not in out and read(f"{home}/.claude.json") == before
                  and os.stat(f"{home}/.claude.json").st_mtime == 1, out[-300:])
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=main_co)
            check("a launch in the registered main checkout trusts it alone",
                  trusted_dirs() == [os.path.realpath(main_co)] and "launch: trusted " in out, out[-300:])
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", "--help", cwd=job_copy)
            check("a help read in a registered copy trusts nothing", trusted_dirs() == [], read(f"{home}/.claude.json"))
            stray = f"{home}/projects/stranger"
            os.makedirs(stray)
            git("init", "-q", cwd=stray)
            git("remote", "add", "origin", "https://example.org/acme/stranger.git", cwd=stray)
            git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "--allow-empty", "-m", "x", cwd=stray)
            stray_wt = f"{home}/projects/stranger-j2"
            git("worktree", "add", "-q", "-b", "j2", stray_wt, cwd=stray)
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            for where in (stray, stray_wt):
                out = out_of("--provider", "anthropic", "do-it", cwd=where)
                check(f"an unregistered repository's {'worktree' if where == stray_wt else 'checkout'} is trusted by no one",
                      trusted_dirs() == [] and "launch: trusted " not in out and "CLAUDE-EXECCED" in out, out[-300:])
            # A repository's own marker names a registered id; the registry names no remote of its own (review 1, F1).
            put(f"{stray}/.agent-fabric-project", "fixture-proj\n")
            put(f"{stray_wt}/.agent-fabric-project", "fixture-proj\n")   # untracked in each: a worktree does not share the checkout's untracked files
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            for where in (stray, stray_wt):
                out = out_of("--provider", "anthropic", "do-it", cwd=where)
                check(f"a marker in an unregistered repository's {'worktree' if where == stray_wt else 'checkout'} earns no trust",
                      trusted_dirs() == [] and "launch: trusted " not in out and "CLAUDE-EXECCED" in out, out[-300:])
            rm(f"{stray}/.agent-fabric-project", f"{stray_wt}/.agent-fabric-project")
            # The registry names this remote AND the copy carries its marker: still trusted (review 2, F2).
            for d in (main_co, job_copy):
                put(f"{d}/.agent-fabric-project", "fixture-proj\n")
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("a registered job copy that also carries its marker is still trusted, with its main checkout",
                  trusted_dirs() == sorted([os.path.realpath(job_copy), os.path.realpath(main_co)]), out[-300:])
            # A remote two projects share is both's; the marker names the second, which project_for_remote would not return (review 3, F2).
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {
                "other-proj": {"remotes": ["https://example.org/acme/fixture-proj.git"]},
                "fixture-proj": {"remotes": ["https://example.org/acme/fixture-proj.git"]}}}))
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("a copy of a remote two projects share, its marker naming the second, is trusted with its main checkout",
                  trusted_dirs() == sorted([os.path.realpath(job_copy), os.path.realpath(main_co)]), out[-300:])
            put(f"{job_copy}/.agent-fabric-project", "unlisted-proj\n")
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {
                "other-proj": {"remotes": ["https://example.org/acme/fixture-proj.git"]},
                "unlisted-proj": {"remotes": ["https://example.org/acme/elsewhere.git"]}}}))
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("…and a marker naming a project that does not list the copy's remote earns none",
                  trusted_dirs() == [], out[-300:])
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {"fixture-proj": {"remotes": ["https://example.org/acme/fixture-proj.git"]}}}))
            rm(f"{main_co}/.agent-fabric-project", f"{job_copy}/.agent-fabric-project")
            put(f"{home}/.claude.json", '{"hasCompletedOnboarding": true, "projects": []}\n')
            out = out_of("--provider", "anthropic", "do-it", cwd=job_copy)
            check("a registered copy whose trust cannot be recorded is said, and the session still starts",
                  "its trust was not recorded" in out and "CLAUDE-EXECCED" in out, out[-400:])
            rm(f"{home}/projects/fixture-proj", f"{home}/projects/fixture-proj-j1-copy", f"{home}/projects/stranger", f"{home}/projects/stranger-j2")
            put(f"{fabric}/projects/registry.json", json.dumps({"projects": {}}))
            rm(f"{home}/drain-wc", f"{home}/elsewhere")
            rm(f"{home}/.claude.json")
            put(sec, "")
            rc, out = run("--provider", "anthropic", "--print")
            check("--print needs no sign-in: a prompt read-back still works", rc == 0, f"rc={rc}\n{out[-300:]}")
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
            rm(f"{bin_}/claude")

        if _want(6):
            print("launch: announces nothing — presence is the control plane's; the session's exit status is still the launcher's")
            # A tripwire: a stub announce.py that records any call, where the
            # launcher used to call it from; the binding names a project, which
            # is what once made it announce.
            mkfabric()
            binding(project="gzapp")
            put(f"{fabric}/tools/fabric/announce.py", 'import os, sys, time\nwith open(os.environ["ANNOUNCE_LOG"], "a") as fh:\n'
                '    fh.write(" ".join(sys.argv[1:]) + f" @{time.time():.3f}\\n")\n')
            alog = f"{sandbox}/announce.log"

            def runa(*args: str, **env: str) -> tuple[int, str]:
                return run(*args, ANNOUNCE_LOG=alog, **env)
            rc, out = runa("--version")
            check("the launcher's exit status is the session's (0)", rc == 0, out)
            check("nothing announced before the session or after it (HELLO and GOODBYE are retired)", not read(alog), read(alog))
            # A plain-claude launch refused for want of a sign-in starts nothing
            # and announces nothing.
            put(f"{bin_}/claude", '#!/usr/bin/env bash\necho "CLAUDE-RAN"\n', 0o755)
            put(sec, "")
            rm(alog)
            rc, out = runa("--provider", "anthropic", "--version")
            check("a launch refused for want of a long-lived sign-in starts nothing and announces nothing",
                  rc == 1 and "no long-lived Claude sign-in" in out and "CLAUDE-RAN" not in out and not read(alog), f"rc={rc}\n{out}")
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
            rm(alog, f"{bin_}/claude")
            # The session's failure is the launcher's failure.
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                'echo "ORI-EXECCED:$*"; exit 3\n', 0o755)
            rc, out = runa("--version")
            check("a session exiting 3 makes the launcher exit 3", rc == 3, out)
            check("…and announces nothing", not read(alog), read(alog))
            # A session killed by a signal is the launcher's status too.
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                'echo "ORI-EXECCED:$*"; kill -TERM $$\n', 0o755)
            rm(alog)
            rc, out = runa("--version")
            check("a session ended by SIGTERM: the launcher reports 143", rc == 143, out)
            check("…and announces nothing", not read(alog), read(alog))
            write_fake_ori()

            print("launch: a session stopped for an upgrade comes back, resumed, on the new version")
            # The fake session plays the control agent's part: on its first run
            # it writes the restart marker as upgrade.mjs does and ends as SIGTERM
            # leaves it (143); on the second it records its arguments. The binding
            # names the session id the restart must resume.
            binding(project="gzapp", session="sess-123")
            runs = f"{sandbox}/runs"

            # requested_at is stamped by the fake session when it writes the marker, as upgrade.py does: a stamp composed here
            # would be measured against a launcher whose start a loaded host delays by seconds (a stamp a second ahead was
            # "older than the launch" and the marker not obeyed). A literal is for the marker that must be older.
            def upgrade_session(status: str, requested_at: str | None = None) -> None:
                marker = json.dumps({"request_id": "r1", "requested_at": requested_at or "@NOW@", "piece": "claude", "from": "2.1.280",
                                     "to": "2.1.281", "installed": "2.1.281", "status": status, "reason": "network"})
                put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                    f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                    f'if [[ "$n" == 0 ]]; then\n  m=\'{marker}\'; printf \'%s\\n\' "${{m/@NOW@/$(date -u +%Y-%m-%dT%H:%M:%SZ)}}" > "{agent_dir}/restart.json"\n'
                    '  echo "RUN1:$*"; exit 143\nfi\necho "RUN2:$*"; exit 0\n', 0o755)
                rm(runs, alog)
            upgrade_session("done")
            rc, out = runa("--resume", "old-id", "--model", "x")
            check("the upgrade is said, and the launcher does not exit with the stopped session",
                  rc == 0 and "claude upgraded 2.1.280 → 2.1.281; resuming the session on it" in out, f"rc={rc}\n{out}")
            check("…resumed by the stopped session's id; the caller's own --resume replaced, the rest passed on",
                  has(r"^RUN2:.*--model x", out) and has(r"^RUN2:.*--resume sess-123", out) and not has(r"^RUN2:.*old-id", out),
                  grep("RUN2", out))
            # The fleet went idle after this very path (2026-10-10): the relaunch
            # must say the session was resumed, not wait for instructions.
            check("…and the relaunch's opening says it was resumed", has(r"^RUN2:.*This session was resumed: carry on", out), grep("RUN2", out))
            check("…and the marker is consumed", not os.path.exists(f"{agent_dir}/restart.json"))
            check("…and a stop and resume announce nothing either", not read(alog), read(alog))
            upgrade_session("failed")
            rc, out = runa()
            check("a failed upgrade still brings the session back, and says why",
                  rc == 0 and "FAILED (network); resuming the session on what is installed" in out
                  and has(r"^RUN2:.*--resume sess-123", out), out)
            upgrade_session("pending")
            rc, out = runa(AGENT_FABRIC_RESTART_WAIT_S="1")
            check("an upgrade that never finishes: the wait is bounded, the session comes back",
                  "waiting for it" in out and "did not finish within 1 s; resuming" in out and has(r"^RUN2:", out), out)
            upgrade_session("done", "2026-01-01T00:00:00Z")
            rc, out = runa()
            check("a marker older than the launch is another session's: removed, not obeyed",
                  rc == 143 and not has(r"^RUN2:", out) and not os.path.exists(f"{agent_dir}/restart.json"), f"rc={rc}\n{out}")
            write_fake_ori()

            print("launch: a restart onto the declared provider resolves the session for that provider (j417)")
            # The incident of 2026-10-26: an account on the broker whose launch carried a broker --model of its own, its
            # agent layer then declared anthropic. The restart put the declaration in place of --provider and replayed the
            # rest, so plain claude was started with z-ai/glm-5.2@preset/glm2claude-shim, which Anthropic refuses.
            glm = "z-ai/glm-5.2@preset/glm2claude-shim"
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            profile("agents", LOGIN, json.dumps({"launch_provider": "anthropic"}))
            restart_marker = json.dumps({"request_id": "r2", "requested_at": "@NOW@", "piece": "the session", "from": "-",
                                         "to": "-", "installed": "-", "status": "done"})
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                f'm=\'{restart_marker}\'; printf \'%s\\n\' "${{m/@NOW@/$(date -u +%Y-%m-%dT%H:%M:%SZ)}}" > "{agent_dir}/restart.json"\n'
                'echo "RUN1:$*"; exit 143\n', 0o755)
            rm(runs, alog)
            rc, out = runa("--provider", "openrouter", "--model", glm, "--effort", "max")
            relaunched = grep("^CLAUDE-EXECCED:", out)
            check("(the broker session ran on the caller's own broker model)", has(rf"^RUN1:.*--model {re.escape(glm)}", out),
                  grep("RUN1", out))
            check("the restart comes back on plain claude with the anthropic session model and effort, no broker model in it",
                  rc == 0 and has(r"^CLAUDE-EXECCED:--model claude-opus-5-5 --effort high .*--resume sess-123", relaunched)
                  and glm not in relaunched and "--effort max" not in relaunched, f"rc={rc}\n{out}")
            check("…stamped as it runs", "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_PROVIDER=anthropic" in out
                  and "CLAUDE-ENV:AGENT_FABRIC_LAUNCH_SESSION_MODEL=claude-opus-5-5" in out, grep("CLAUDE-ENV:AGENT_FABRIC", out))
            check("…and the restart's own flag is not the session's: it ends at the relaunch",
                  has(r"^CLAUDE-ENV:AGENT_FABRIC_RESTARTING=$", out), grep("RESTARTING", out))
            check("…and what the original launch chose for the broker is said as dropped, by name",
                  f"launch: the restart moves this session from openrouter to anthropic; dropped what the original launch "
                  f"passed for openrouter's models: --model {glm} --effort max" in out, out)
            # A relaunch the new provider refuses must not leave the pane quietly at a shell: here plain claude has no
            # long-lived sign-in, which the broker session never needed.
            put(sec, "")
            rm(runs, alog)
            rc, out = runa("--provider", "openrouter")
            check("a relaunch refused after a restart is said as a restart not completed, after the refusal itself",
                  rc == 1 and "no long-lived Claude sign-in" in out and "CLAUDE-EXECCED" not in out
                  and has(r"^launch: RESTART NOT COMPLETED: the session stopped for a restart was not brought back", out),
                  f"rc={rc}\n{out}")
            rm(runs, alog)
            rc, out = runa("--provider", "anthropic", "--version")
            check("…and the same refusal outside a restart says nothing of one",
                  rc == 1 and "no long-lived Claude sign-in" in out and "RESTART NOT COMPLETED" not in out, out)
            # A fresh relaunch the same refusal stops is not mended by fabric-resume, which reopens the finished job's
            # conversation: it names the job and the fresh start instead.
            fresh_marker = json.dumps({"requested_at": "@NOW@", "piece": "a fresh session", "status": "done", "fresh": True,
                                       "job": "j417", "note": "PR merged"})
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                f'm=\'{fresh_marker}\'; printf \'%s\\n\' "${{m/@NOW@/$(date -u +%Y-%m-%dT%H:%M:%SZ)}}" > "{agent_dir}/restart.json"\n'
                'echo "RUN1:$*"; exit 143\n', 0o755)
            rm(runs, alog)
            binding(project="gzapp")   # no session recorded: the fresh start cannot be kept, the older route is said
            rc, out = runa("--provider", "openrouter")
            check("a fresh relaunch refused is said as not completed, naming the job and the fresh start, the route through fabric-resume",
                  rc == 1 and "no long-lived Claude sign-in" in out and "CLAUDE-EXECCED" not in out
                  and has(r"^launch: RESTART NOT COMPLETED: the session that finished its job was not brought back fresh", out)
                  and "run fabric-resume, and inside the session it opens run fabric-fresh --job j417, which brings job j417 fresh" in out
                  and "start a new session here" not in out and "fabric-resume alone reopens the finished job's conversation" in out,
                  f"rc={rc}\n{out}")
            # The same refusal on a session the binding names keeps the fresh intent in restart.json (2026-12-09: the
            # refusal lost it, and fabric-resume reopened the finished job's conversation).
            finished = "0f0e0d0c-aaaa-4bbb-8ccc-ddddeeeeffff"
            binding(project="gzapp", session=finished)
            rm(runs, alog, f"{agent_dir}/restart.json")
            rc, out = runa("--provider", "openrouter")
            kept = json.loads(read(f"{agent_dir}/restart.json") or "{}")
            check("a fresh relaunch refused keeps the fresh start: restart.json holds fresh, the job, the note and the session",
                  rc == 1 and kept.get("fresh") is True and kept.get("job") == "j417" and kept.get("note") == "PR merged"
                  and kept.get("session") == finished and "fabric-resume alone reopens" not in out
                  and "the fresh start is kept in restart.json" in out.replace("The fresh", "the fresh"), f"rc={rc} {kept}\n{out}")
            # The plain start that follows once the refusal is mended: not --resume, the job's fresh start, the marker consumed.
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                'echo "RUN2:$*"; exit 0\n', 0o755)
            rm(runs, alog)
            rc, out = runa("--provider", "openrouter")
            check("the plain start after it starts the job fresh, not --resume, and takes the marker",
                  rc == 0 and "CLAUDE-EXECCED:" in out and "--resume" not in out.split("CLAUDE-EXECCED:", 1)[1].split("\n")[0]
                  and "starting job j417 fresh, not resuming it" in out and "finished its job and started this one fresh: PR merged" in out
                  and not os.path.exists(f"{agent_dir}/restart.json"),
                  f"rc={rc}\n{out}")
            write_kept = lambda doc: put(f"{agent_dir}/restart.json", json.dumps(doc) + "\n")
            # requested_at ahead of the launch: what read_restart would obey as fabric-fresh's own decision, if it ever saw the marker
            # (a second launcher alive when it was written: round 3, F8).
            write_kept({**kept, "session": "aaaabbbb-1111-4222-8333-444455556666", "requested_at": "2099-01-01T00:00:00Z"})
            rc, out = runa("--provider", "openrouter")
            check("a kept marker for another session is stale: today's behaviour (the session's end removes a marker it did not obey)",
                  rc == 0 and "RUN2:" in out and "fresh, not resuming" not in out and "started this one fresh" not in out
                  and not os.path.exists(f"{agent_dir}/restart.json"), f"rc={rc}\n{out}")
            write_kept(kept)
            rc, out = runa("--provider", "openrouter", "--resume", "someid-1234")
            check("an explicit --resume overrides the kept marker: resumed as asked, no fresh start",
                  rc == 0 and "--resume someid-1234" in out and "fresh, not resuming" not in out
                  and "started this one fresh" not in out, f"rc={rc}\n{out}")
            # What leaves the kept marker alone (a launch that asks for something else, or a marker that is not the launcher's).
            for label, args_, doc in (
                    ("--print", ("--print",), kept),
                    ("--help", ("--help",), kept),
                    ("--version", ("--provider", "openrouter", "--version"), kept),
                    ("a launch with its own prompt", ("--provider", "openrouter", "-p", "say hi"), kept),
                    ("fresh as a string", ("--provider", "openrouter"), {**kept, "fresh": "true"}),
                    ("a marker naming no session", ("--provider", "openrouter"), {k: v for k, v in kept.items() if k != "session"}),
                    ("a job id that is not one", ("--provider", "openrouter"), {**kept, "job": "--help"}),
                    ("a NUL byte in the note", ("--provider", "openrouter"), {**kept, "note": "a\u0000b"})):
                write_kept(doc)
                rc, out = runa(*args_)
                check(f"{label}: the kept fresh start is not taken",
                      "fresh, not resuming" not in out and "started this one fresh" not in out and "Traceback" not in out,
                      f"rc={rc}\n{out}")
                if doc.get("fresh") is True and doc.get("session") == finished:
                    # A launch that runs no session of its own leaves the binding where it was, and restart() must not delete a
                    # marker that still names the bound session (round 1 of #967: fabric-resume then reopened the finished job).
                    check(f"…and the marker is still on disk after it ({label})", os.path.exists(f"{agent_dir}/restart.json"),
                          f"rc={rc}\n{out}")
            for label, doc in (("a C1 control character in the note", {**kept, "note": "a\u009b31mb"}),):
                write_kept(doc)
                rc, out = runa("--provider", "openrouter")
                check(f"{label}: not taken", "fresh, not resuming" not in out and "started this one fresh" not in out, f"rc={rc}\n{out}")
            rm(f"{agent_dir}/restart.json")
            binding(project="gzapp")
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                'echo "RUN1:$*"; exit 143\n', 0o755)
            put(sec, "export CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-SUITE-FIXTURE'\n")
            prof = json.loads(read(f"{fabric}/routing/profiles.json"))
            prof["agents"].pop(LOGIN, None)
            put(f"{fabric}/routing/profiles.json", json.dumps(prof, indent=1))
            write_fake_ori()

            print("launch: plain claude never starts on a model that is not Anthropic's, nor the broker on a native id (j417)")
            for provider in ("anthropic", "gateway"):
                for alias in ("best", "best[1m]"):
                    rc, out = run("--provider", provider, "--model", alias, "--version")
                    check(f"{provider}: the harness alias {alias} is not refused",
                          "is not an Anthropic model" not in out, f"rc={rc}\n{out}")
                rc, out = run("--provider", provider, "--model", glm, "--version")
                check(f"{provider}: a broker model on the command line is refused in one line naming it and its source, "
                      "nothing started",
                      rc == 1 and f"launch: the session model '{glm}' (from --model on the command line) is not an Anthropic "
                      "model" in out and "CLAUDE-EXECCED" not in out, f"rc={rc}\n{out}")
            rc, out = run("--provider", "anthropic", "--print", "--model", glm)
            check("…--print says the same refusal", rc == 1 and "is not an Anthropic model" in out, f"rc={rc}\n{out}")
            for ok in ("claude-sonnet-5", "opus", "sonnet[1m]", "best", "best[1m]"):
                rc, out = run("--provider", "anthropic", "--model", ok, "--version")
                check(f"…a native id or a harness alias ({ok}) runs", rc == 0 and has(rf"^CLAUDE-EXECCED:.*--model {re.escape(ok)}", out),
                      f"rc={rc}\n{out}")
            rc, out = run("--provider", "openrouter", "--model", "claude-opus-5-5", "--version")
            check("the broker: a native Claude id is refused, naming it and the broker's spelling",
                  rc == 1 and "launch: the session model 'claude-opus-5-5' (from --model on the command line) is a native "
                  "Claude id" in out and "anthropic/claude-opus-5-5" in out and "ORI-EXECCED" not in out, f"rc={rc}\n{out}")
            rm(f"{bin_}/claude")
            write_fake_ori()

            print("launch: a session that ends its own job comes back fresh, not resumed")
            # The fake session plays bin/fabric-fresh: a fresh marker with a
            # note, then the stop; the relaunch names no session and says the note.
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                'if [[ "$n" == 0 ]]; then\n'
                '  printf \'{"requested_at":"%s","piece":"a fresh session","status":"done","fresh":true,"note":"PR 981 merged"}\\n\' '
                f'"$(date -u -d \'+2 seconds\' +%Y-%m-%dT%H:%M:%SZ)" > "{agent_dir}/restart.json"\n'
                '  echo "RUN1:opening=${AGENT_FABRIC_LAUNCH_OPENING:-unset}:$*"; exit 143\nfi\necho "RUN2:$*"; exit 0\n', 0o755)
            rm(runs)
            rc, out = runa("--resume", "old-id")
            check("the session is told the launcher wrote its opening (fabric-fresh reads it)", has(r"^RUN1:opening=1:", out),
                  grep("RUN1", out))
            check("a fresh marker is said, and the launcher brings a session back",
                  rc == 0 and "the session finished its job: PR 981 merged; starting a fresh one" in out, f"rc={rc}\n{out}")
            check("…with no --resume and no --continue: a new conversation",
                  has(r"^RUN2:", out) and not has(r"^RUN2:.*--resume", out) and not has(r"^RUN2:.*--continue", out), grep("RUN2", out))
            check("…and the opening prompt carries the note",
                  has(r"^RUN2:.*finished its job and started this one fresh: PR 981 merged", out), grep("RUN2", out))
            check("…and the marker is consumed", not os.path.exists(f"{agent_dir}/restart.json"))
            # A launch with its own prompt would be relaunched with that prompt
            # and no note: the finished job again. Not relaunched, and said.
            rm(runs)
            rc, out = runa("do the job")
            check("a launch with its own prompt tells the session so", has(r"^RUN1:opening=0:", out), grep("RUN1", out))
            check("…and a fresh marker under it is not a relaunch of that prompt",
                  rc == 143 and not has(r"^RUN2:", out) and "carried its own prompt; not relaunching" in out
                  and not os.path.exists(f"{agent_dir}/restart.json"), f"rc={rc}\n{out}")
            write_fake_ori()

            print("launch: a fresh session for a job starts in that job's working copy, with the job in its opening")

            def fresh_job_session(job: str) -> None:
                put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                    f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                    'if [[ "$n" == 0 ]]; then\n'
                    '  printf \'{"requested_at":"%s","piece":"a fresh session","status":"done","fresh":true,"note":"","job":"'
                    f'{job}"}}\\n\' "$(date -u -d \'+2 seconds\' +%Y-%m-%dT%H:%M:%SZ)" > "{agent_dir}/restart.json"\n'
                    '  exit 143\nfi\necho "RUN2:pwd=$PWD:$*"; exit 0\n', 0o755)
                rm(runs)

            def jobs_cmd(*args: str) -> None:
                subprocess.run([sys.executable, f"{fabric}/tools/fabric/jobs.py", *args],
                               env={**base, "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_STATE_DIR": state},
                               stdout=subprocess.DEVNULL, check=True, timeout=60)
            other = f"{sandbox}/other"
            rm(other)
            os.makedirs(other)
            subprocess.run(["git", "init", "-q", other], env=base, check=True, timeout=30)
            jobs_cmd("add", "ship the other thing", "--working-copy", other, "--topic", "routing")
            jobs_cmd("add", "a job whose copy is gone", "--working-copy", f"{sandbox}/gone")
            fresh_job_session("j1")
            rc, out = runa()
            check("the relaunch starts in the job's working copy, and says so",
                  rc == 0 and has(rf"^RUN2:pwd={re.escape(other)}:", out) and f"starting job j1 in {other}" in out, f"rc={rc}\n{out}")
            check("…and the opening prompt carries the job in place of waiting for instructions",
                  has(r"^RUN2:.*It is for your job j1, ship the other thing \([^)]*topic routing\): read job j1 in full from your job list",
                      out) and not has(r"^RUN2:.*Then take your next job", out), grep("RUN2", out))
            # Started by a relative path, as the README runs it from projects/:
            # the relaunch changes directory first, and must still find itself —
            # and a relative path argument must still name its file.
            rel = os.path.relpath(LAUNCHER, repo)
            os.makedirs(f"{repo}/extra")
            fresh_job_session("j1")
            rc, out = run("--add-dir", "extra", "--mcp-config=m.json", "--model", "extra", launcher=rel, ANNOUNCE_LOG=alog)
            check("…started by a relative path: it finds itself after the move, and only path options' values are made absolute "
                  "(both forms, existing or not; a model named like a file is left alone)",
                  rc == 0 and has(rf"^RUN2:pwd={re.escape(other)}:", out)
                  and has(rf"^RUN2:.*--add-dir {re.escape(repo)}/extra --mcp-config={re.escape(repo)}/m\.json", out)
                  and has(r"^RUN2:.* --model extra", out), f"rc={rc}\n{out}")
            os.rmdir(f"{repo}/extra")
            put(f"{other}/f", "dirty\n")
            fresh_job_session("j1")
            rc, out = runa()
            check("a job's copy with uncommitted changes is still the place to start: the dirt is the job's work in "
                  "progress, and the job-copy guard refuses its commit anywhere else (the 2026-10-27 loop)",
                  has(rf"^RUN2:pwd={re.escape(other)}:", out)
                  and f"starting in {other} with 1 uncommitted change(s): the job's own work" in out, out)
            subprocess.run(["git", "-C", other, "add", "f"], env=base, check=True, timeout=30)
            fresh_job_session("j1")
            rc, out = runa()
            check("…a staged change counts as the same", has(rf"^RUN2:pwd={re.escape(other)}:", out)
                  and "with 1 uncommitted change(s)" in out, out)
            # Another job's worktree is that job's dirt, not this one's.
            jobs_file = f"{agent_dir}/jobs.json"
            doc = json.loads(read(jobs_file))
            for j in doc["jobs"]:
                if j["id"] == "j2":
                    j["worktree"] = other
            put(jobs_file, json.dumps(doc))
            fresh_job_session("j1")
            rc, out = runa()
            check("a dirty copy that is another unfinished job's worktree: the old directory, and whose it is",
                  has(rf"^RUN2:pwd={re.escape(repo)}:", out)
                  and f"job j1's working copy {other} has uncommitted changes that are job j2's worktree; starting in {repo}" in out, out)
            for j in doc["jobs"]:
                if j["id"] == "j2":
                    j["state"] = "done"
            put(jobs_file, json.dumps(doc))
            fresh_job_session("j1")
            rc, out = runa()
            check("…positive control: once that job is done the copy is j1's again",
                  has(rf"^RUN2:pwd={re.escape(other)}:", out), out)
            put(jobs_file, json.dumps(doc))
            os.rename(f"{other}/.git", f"{other}/.git.real")
            put(f"{other}/.git", "gitdir: /nonexistent\n")
            fresh_job_session("j1")
            rc, out = runa()
            check("a copy whose status cannot be read: the old directory, not taken for clean",
                  has(rf"^RUN2:pwd={re.escape(repo)}:", out) and f"job j1's working copy {other} status could not be read" in out, out)
            os.remove(f"{other}/.git")
            os.rename(f"{other}/.git.real", f"{other}/.git")
            # j2 held `other` as its worktree for the foreign-owner case above; a worktree that is there is taken before the
            # working copy, so this case is about the working copy alone.
            for j in doc["jobs"]:
                if j["id"] == "j2":
                    j.pop("worktree", None)
            put(jobs_file, json.dumps(doc))
            fresh_job_session("j2")
            rc, out = runa()
            check("a job's copy that is gone: the old directory, and why — the job is still said",
                  has(rf"^RUN2:pwd={re.escape(repo)}:", out) and f"job j2's working copy {sandbox}/gone is not there" in out
                  and has(r"^RUN2:.*It is for your job j2", out), out)

            print("launch: a fresh session starts in the job's worktree before its working copy (j474)")
            stale, wt = f"{sandbox}/stale-copy", f"{sandbox}/job-worktree"
            for d in (stale, wt):
                rm(d)
                os.makedirs(d)
                subprocess.run(["git", "init", "-q", d], env=base, check=True, timeout=30)
            jobs_cmd("add", "a job whose record drifted", "--working-copy", stale)
            doc = json.loads(read(jobs_file))
            drifted = doc["jobs"][-1]["id"]
            doc["jobs"][-1]["worktree"] = wt
            put(jobs_file, json.dumps(doc))
            fresh_job_session(drifted)
            rc, out = runa()
            check("a job whose worktree differs from its working copy starts in the worktree, and says which it took",
                  rc == 0 and has(rf"^RUN2:pwd={re.escape(wt)}:", out)
                  and f"job {drifted} records working copy {stale} and worktree {wt}; taking the worktree" in out, f"rc={rc}\n{out}")
            doc["jobs"][-1]["worktree"] = stale
            put(jobs_file, json.dumps(doc))
            fresh_job_session(drifted)
            rc, out = runa()
            check("…a worktree that is the working copy says nothing of the two", has(rf"^RUN2:pwd={re.escape(stale)}:", out)
                  and "taking the worktree" not in out, out)
            doc["jobs"][-1]["worktree"] = f"{sandbox}/worktree-gone"
            put(jobs_file, json.dumps(doc))
            fresh_job_session(drifted)
            rc, out = runa()
            check("a worktree that is not there: the working copy, with the line said",
                  has(rf"^RUN2:pwd={re.escape(stale)}:", out)
                  and f"job {drifted}'s worktree {sandbox}/worktree-gone is not there; trying its working copy {stale}" in out, out)
            rm(stale, wt)
            write_fake_ori()

            print("launch: a resume starts in the folder the session ran in, and nothing starts in $HOME (j173)")
            # The incident: a launcher started from a login shell stands in $HOME; claude resumed there and sat at its trust
            # prompt. The fake session prints the folder it was exec'd in; the transcript is where claude keeps it.
            mkfabric()
            os.makedirs(home, exist_ok=True)
            ran, wc_dir = f"{sandbox}/ran-here", f"{sandbox}/binding-wc"
            os.makedirs(f"{ran}/.git")   # a git copy: a folder outside ~/projects counts only as one (ADR-009 rule 4, A 2026-12-15)
            os.makedirs(wc_dir)

            def where_session() -> None:
                put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                    'echo "WHERE:$(pwd -P):$*"\n', 0o755)

            def transcript(session: str, *cwds: str) -> None:
                put(f"{home}/.claude/projects/-enc-{session}/{session}.jsonl",
                    "".join(json.dumps({"type": "user", "cwd": c}) + "\n" for c in cwds) + '{"type":"last-prompt"}\n')

            def where(*args: str, cwd: str = home) -> tuple[str, str]:
                rc, out = run(*args, cwd=cwd, CLAUDE_CONFIG_DIR="")
                m = re.search(r"^WHERE:(.*?):", out, re.M)
                return (m.group(1) if m else ""), out
            where_session()
            binding(project="gzapp", session="sess-123", working_copy=wc_dir)
            real = os.path.realpath
            transcript("sess-123", f"{sandbox}/older", ran)
            got, out = where("--resume", "sess-123")
            check("a resume launched from $HOME starts in its transcript's folder (the latest record's)", got == real(ran), out)
            check("…and the launch: line names the folder", f"launch: resuming in {ran} (the folder session sess-123 ran in)." in out, out)
            got, out = where("--resume=sess-123", "--model", "x")
            check("…--resume=ID is read the same", got == real(ran), out)
            shutil.rmtree(ran)
            got, out = where("--resume", "sess-123")
            check("the folder gone: the binding's working copy", got == real(wc_dir), out)
            # The transcript's older folder never existed: it is gone too, and named behind the newest (j1521).
            check("…said, with every folder that is gone", f"launch: resuming in {wc_dir} (the folder session sess-123 ran in, {ran}, is gone or not this account's, "
                  f"{sandbox}/older, is gone or not this account's; the binding's working copy)." in out, out)
            os.rmdir(wc_dir)
            got, out = where("--resume", "sess-123")
            check("both gone: ~/projects", got == real(f"{home}/projects"), out)
            check("…said", f"launch: resuming in {home}/projects (no folder the session ran in is left; the projects folder)." in out, out)
            os.makedirs(f"{ran}/.git")
            transcript("sess-123", home)
            got, out = where("--resume", "sess-123")
            check("a session that ran in $HOME is resumed in ~/projects, not there", got == real(f"{home}/projects"), out)
            got, out = where("--continue")
            check("a bare --continue from $HOME takes the bound session's folder, ~/projects here", got == real(f"{home}/projects"), out)
            transcript("sess-123", ran)
            got, out = where("--continue")
            check("…and the bound session's own folder when its transcript has one", got == real(ran), out)
            got, out = where("--resume", "sess-123", cwd=repo)
            check("a resume from another folder still goes to the session's", got == real(ran), out)
            got, out = where()
            check("a cold launch from $HOME starts in ~/projects", got == real(f"{home}/projects"), out)
            check("…and says so", f"launch: starting in {home}/projects (a session is never started in the home directory; the projects folder)." in out, out)
            # F7 of #746: ~/projects another login owns is no place to start (its CLAUDE.md and settings would load); the
            # launcher says so and starts nothing. /usr stands for it: a directory that exists and is root's.
            if os.getuid() != 0:
                mine = f"{home}/projects"
                os.rename(mine, f"{mine}.mine")
                os.symlink("/usr", mine)
                try:
                    rc, out = run(cwd=home, CLAUDE_CONFIG_DIR="")
                    check("a cold launch from $HOME with ~/projects owned by another login refuses, starting nothing",
                          rc == 1 and "WHERE:" not in out
                          and f"which is not a directory this account owns; it was launched from {home}." in out, (rc, out))
                    rc, out = run("--resume", "sess-123", cwd=home, CLAUDE_CONFIG_DIR="")
                    check("positive control: a resume whose transcript folder is this account's still starts there",
                          rc == 0 and f"WHERE:{os.path.realpath(ran)}:" in out, (rc, out))
                    transcript("sess-123", home)
                    rc, out = run("--resume", "sess-123", cwd=home, CLAUDE_CONFIG_DIR="")
                    check("a resume that falls back to ~/projects refuses the same way",
                          rc == 1 and "WHERE:" not in out and f"would start in {mine} (" in out and "not a directory this account owns" in out, (rc, out))
                    transcript("sess-123", ran)
                finally:
                    os.unlink(mine)
                    os.rename(f"{mine}.mine", mine)
            else:
                print("  skip ~/projects owned by another login: running as root, every directory is this account's")
            got, out = where(cwd=repo)
            check("a cold launch from a folder that is not $HOME stays there, saying nothing of it", got == real(repo) and "starting in" not in out, out)
            got, out = where("--resume", "no-such-session", cwd=repo)
            check("a resume whose transcript is not found, launched from a folder: stays there", got == real(repo), out)

            # The incident's own path: the control plane's restart marker, the launcher standing in $HOME.
            transcript("sess-123", ran)
            marker = json.dumps({"request_id": "r9", "requested_at": "@NOW@", "piece": "the session", "from": "-", "to": "-",
                                 "installed": "-", "status": "done"})
            runs = f"{sandbox}/runs"
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                f'n="$(cat "{runs}" 2>/dev/null || echo 0)"; echo $((n+1)) > "{runs}"\n'
                f'if [[ "$n" == 0 ]]; then\n  m=\'{marker}\'; printf \'%s\\n\' "${{m/@NOW@/$(date -u +%Y-%m-%dT%H:%M:%SZ)}}" > "{agent_dir}/restart.json"\n'
                '  exit 143\nfi\necho "WHERE:$(pwd -P):$*"; exit 0\n', 0o755)
            rm(runs)
            got, out = where("--provider", "openrouter")
            check("a restart the launcher stood in $HOME for resumes the session in its own folder", got == real(ran)
                  and has(r"^WHERE:.*--resume sess-123", out) and f"launch: resuming in {ran}" in out, out)
            write_fake_ori()

            print("launch: a plain launch resumes the account's last session when it ended without a clean exit (j1680)")
            # session-state.json is the hook's (hooks/session-state.py); a dead pid is one past pid_max, as nothing can hold it.
            states = f"{agent_dir}/session-state.json"
            gone_pid = 2 ** 22 + 1

            def ended(entry: dict | None) -> None:
                """The hook's record of the binding's session: an entry (or none: a clean exit removed it)."""
                put(states, json.dumps({"sessions": {} if entry is None else {"sess-123": entry}}))
                rm(f"{agent_dir}/restart.json")

            dead = {"state": "idle", "since": "2026-12-27T00:00:00Z", "pid": gone_pid, "start": 1}
            os.makedirs(wc_dir, exist_ok=True)   # the section above removed it
            where_session()
            binding(project="gzapp", session="sess-123", working_copy=wc_dir)
            transcript("sess-123", ran)
            ended(dead)
            got, out = where("--provider", "openrouter")
            check("an entry whose process is gone (a kill, a crash, a reboot): resumed, in its own folder",
                  got == real(ran) and has(r"^WHERE:.*--resume sess-123 -- ", out), out)
            check("…said, with what was read and the way out", "launch: session sess-123 ended without a clean exit" in out
                  and "resuming it (--fresh starts a new session)" in out, out)
            ended({**dead, "ended": "other"})
            got, out = where("--provider", "openrouter")
            check("a SIGTERM's entry, kept by SessionEnd with its reason: resumed, and the reason said",
                  got == real(ran) and has(r"^WHERE:.*--resume sess-123 -- ", out) and "its SessionEnd said 'other'" in out, out)
            ended(None)
            got, out = where("--provider", "openrouter")
            check("a clean exit (no entry): fresh, in ~/projects, saying nothing of a resume",
                  got == real(f"{home}/projects") and "--resume" not in out and "ended without a clean exit" not in out, out)
            ended(dead)
            put(f"{agent_dir}/restart.json", json.dumps({"requested_at": "2020-01-01T00:00:00Z", "fresh": True, "job": "j1"}))
            got, out = where("--provider", "openrouter")
            check("fabric-fresh's marker left by a launcher that died: fresh", "--resume" not in out and "ended without a clean exit" not in out, out)
            ended(dead)
            got, out = where("--provider", "openrouter", "--fresh")
            check("--fresh over an interrupted session: fresh, and the flag is the launcher's, never claude's",
                  "--resume" not in out and "--fresh" not in out, out)
            got, out = where("--fresh", "--provider=openrouter")
            check("…in any position", "--resume" not in out and "--fresh" not in out, out)
            ended(dead)
            rc, out = run("--provider", "openrouter", cwd=home, CLAUDE_CONFIG_DIR="", AGENT_FABRIC_RESTARTING="fresh:j1")
            check("a restart's own relaunch (fabric-fresh's, RESTARTING set) decides for itself: not resumed",
                  "--resume" not in out and "ended without a clean exit" not in out, out)
            rc, out = run("--provider", "openrouter", cwd=home, CLAUDE_CONFIG_DIR="")
            check("…control: the same launch without RESTARTING resumes", "--resume sess-123" in out, out)
            sleeper = subprocess.Popen(["sleep", "300"])
            try:
                with open(f"/proc/{sleeper.pid}/stat") as fh:
                    raw = fh.read()
                ended({**dead, "pid": sleeper.pid, "start": int(raw[raw.rindex(")") + 2:].split()[19])})
                got, out = where("--provider", "openrouter")
                check("a session still running (control for the dead pid): not resumed", "--resume" not in out, out)
                ended({**dead, "pid": sleeper.pid, "start": 1})
                got, out = where("--provider", "openrouter")
                check("…its pid reused by another process (another start time): the session is gone, resumed",
                      has(r"^WHERE:.*--resume sess-123 -- ", out), out)
            finally:
                sleeper.kill()
                sleeper.wait()
            ended(dead)
            put(states, "{not json")
            got, out = where("--provider", "openrouter")
            check("a session-state file that cannot be read: unknown is not interrupted, fresh, and the launch says why",
                  "--resume" not in out and "session-state.json cannot be read" in out and "so how session sess-123 ended is unknown; starting fresh" in out, out)
            ended(None)
            got, out = where("--provider", "openrouter")
            check("…a clean exit says nothing of it (control: the line is for the unknown)", "is unknown" not in out and "--resume" not in out, out)
            ended(dead)
            for own in (("--model", "x"), ("-p", "hello"), ("hello",), ("--resume", "other-id"), ("--help",)):
                got, out = where("--provider", "openrouter", *own)
                check(f"a launch that is no plain one ({' '.join(own)}) never gains a session of its own choosing"
                      if own[0] != "--model" else "a plain launch with only an option is still plain: resumed",
                      (has(r"^WHERE:.*--resume sess-123 -- ", out) if own[0] == "--model"
                       else "sess-123" not in out and "ended without a clean exit" not in out), out)
            transcript("sess-123", f"{sandbox}/this-folder-is-gone")
            got, out = where("--provider", "openrouter")
            check("a transcript whose folders are all gone: the resume's existing fallback, the binding's working copy",
                  got == real(wc_dir) and has(r"^WHERE:.*--resume sess-123 -- ", out) and "the binding's working copy" in out, out)
            rm(f"{home}/.claude/projects/-enc-sess-123")
            got, out = where("--provider", "openrouter")
            check("no transcript left to resume: fresh, said, and no --resume claude would refuse",
                  "--resume" not in out and "no transcript of it is left to resume, so starting fresh" in out, out)
            # The launcher decides before the session starts: the hook that session runs rewrites the very record read.
            transcript("sess-123", ran)
            ended(dead)
            put(f"{bin_}/ori", f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == auth ]]; then echo '{AUTH_OK}'; exit 0; fi\n"
                'echo "WHERE:$(pwd -P):$*"\n'
                f"printf '%s' '{{\"sessions\": {{\"new-sess-1\": {{\"state\": \"idle\", \"pid\": 1, \"start\": 1}}}}}}' > \"{states}\"\n"
                f"sed -i 's/sess-123/new-sess-1/' \"{agent_dir}/binding.json\"\n", 0o755)
            got, out = where("--provider", "openrouter")
            check("the session's own SessionStart (it rewrites the record) comes after the decision: resumed",
                  has(r"^WHERE:.*--resume sess-123 -- ", out), out)
            got, out = where("--provider", "openrouter")
            check("…and the launch after it reads the new session's record, not the old one's: fresh",
                  "sess-123" not in out, out)
            write_fake_ori()

        if _want(7):
            print("launch: a fabric checkout behind origin/main is pulled and the launcher re-executes on it")
            # The fixture fabric becomes a git checkout with a bare origin one
            # commit ahead.
            mkfabric()
            git("init", "-q", "-b", "main", cwd=fabric)
            git("add", "-A", cwd=fabric)
            git("commit", "-q", "-m", "base", cwd=fabric)
            origin = f"{sandbox}/origin.git"
            rm(origin)
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin], env=base, check=True, timeout=30)
            git("remote", "add", "origin", origin, cwd=fabric)
            git("push", "-q", "origin", "main", cwd=fabric)
            rc, out = run("--print")
            check("current: the fetch finds nothing behind, launch proceeds", rc == 0, out)
            other = f"{sandbox}/other"
            rm(other)
            subprocess.run(["git", "clone", "-q", origin, other], env=base, check=True, timeout=60, stderr=subprocess.DEVNULL)

            def origin_ahead(msg: str) -> None:
                git("commit", "-q", "--allow-empty", "-m", msg, cwd=other)
                git("push", "-q", "origin", "main", cwd=other)
            origin_ahead("newer")
            held = git("rev-parse", "HEAD", cwd=fabric)
            rc, out = run("--print")
            check("behind, under --print: said, refused nothing, moved nothing (ADR-017 §5 rule 8)",
                  rc == 0 and "agent-fabric is 1 commit(s) behind origin/main; a launch would fast-forward it (--print moved nothing)" in out
                  and "pulled to" not in out and git("rev-parse", "HEAD", cwd=fabric) == held, out)
            # A plain launch is the one that pulls: --version reaches the fake ori.
            rc, out = run("--version")
            check("behind: pulled, said so, relaunched",
                  rc == 0 and "was 1 commit(s) behind origin/main; pulled to" in out and "relaunching on it" in out, out)
            check("…the checkout is at origin/main", git("rev-parse", "HEAD", cwd=fabric) == git("rev-parse", "HEAD", cwd=other))
            check("…and the relaunch ran the session (one pull, one relaunch)", "ORI-EXECCED" in out, out)
            # Behind again, with a local commit that cannot fast-forward.
            origin_ahead("newer2")
            git("commit", "-q", "--allow-empty", "-m", "local-divergence", cwd=fabric)
            rc, out = run("--version")
            check("diverged: refused with the reason, before starting anything",
                  rc == 1 and "cannot fast-forward" in out and "local commits that origin/main does not contain" in out
                  and "ORI-EXECCED" not in out, out)
            git("reset", "-q", "--hard", "origin/main", cwd=fabric)
            # A file staged with exactly what origin brings is "uncommitted
            # changes in the way" to a prediction and pulls fine: git decides.
            # …and a tracked file that only had its timestamp changed, which merge refreshes and a bare read-tree does not.
            put(f"{other}/touched", "v1\n")
            git("add", "touched", cwd=other)
            git("commit", "-q", "-m", "touched", cwd=other)
            git("push", "-q", "origin", "main", cwd=other)
            git("pull", "-q", "--ff-only", "origin", "main", cwd=fabric)
            put(f"{other}/touched", "v2\n")
            git("add", "touched", cwd=other)
            put(f"{other}/same", "x\n")
            git("add", "same", cwd=other)
            origin_ahead("adds same")
            put(f"{fabric}/same", "x\n")
            git("add", "same", cwd=fabric)
            stamp = os.stat(f"{fabric}/touched").st_mtime + 100
            os.utime(f"{fabric}/touched", (stamp, stamp))
            held = git("rev-parse", "HEAD", cwd=fabric)
            rc, out = run("--print")
            check("…under --print git's own dry run agrees: it is said as a fast-forward, never refused on the prediction",
                  rc == 0 and "a launch would fast-forward it" in out and "cannot fast-forward" not in out
                  and git("rev-parse", "HEAD", cwd=fabric) == held, out)
            rc, out = run("--version")
            check("a file staged with the incoming content: pulled, not refused on a prediction",
                  rc == 0 and "pulled to" in out and git("rev-parse", "HEAD", cwd=fabric) == git("rev-parse", "HEAD", cwd=other), out)
            # The control: an edit that DIFFERS from what origin brings is refused by a launch, so --print refuses it too.
            put(f"{other}/tracked", "from origin\n")
            git("add", "tracked", cwd=other)
            git("commit", "-q", "-m", "tracked", cwd=other)
            git("push", "-q", "origin", "main", cwd=other)
            git("pull", "-q", "--ff-only", "origin", "main", cwd=fabric)
            put(f"{other}/tracked", "from origin, again\n")
            git("commit", "-q", "-am", "tracked again", cwd=other)
            git("push", "-q", "origin", "main", cwd=other)
            put(f"{fabric}/tracked", "a local edit\n")
            held = git("rev-parse", "HEAD", cwd=fabric)
            rc, out = run("--print")
            check("a local edit that differs from the incoming file: --print refuses as a launch does, moving nothing",
                  rc == 1 and "cannot fast-forward" in out and "uncommitted changes would be overwritten (tracked)" in out
                  and git("rev-parse", "HEAD", cwd=fabric) == held, out)
            rc, out = run("--version")
            check("…and the launch refuses it the same way", rc == 1 and "cannot fast-forward" in out, out)
            git("checkout", "--", "tracked", cwd=fabric)
            git("pull", "-q", "--ff-only", "origin", "main", cwd=fabric)
            origin_ahead("newer3")
            rc, out = run("--version", AGENT_FABRIC_ALLOW_STALE="1")
            check("AGENT_FABRIC_ALLOW_STALE=1: launches without pulling, loudly",
                  rc == 0 and "WARNING — agent-fabric is 1 commit(s) behind" in out
                  and git("rev-parse", "HEAD", cwd=fabric) != git("rev-parse", "HEAD", cwd=other), out)
            # A relaunch that is still behind after the bound of pulls does not loop; one pull made (the bare "1" an older launcher
            # sets) is not the bound, since the target may have moved past it (2026-12-09).
            for flag in ("--version", "--print"):
                rc, out = run(flag, AGENT_FABRIC_PULLED="3:" + git("rev-parse", "HEAD", cwd=fabric))
                check(f"a relaunch past the bound of pulls is refused: no loop ({flag})",
                      rc == 1 and "still 1 commit(s) behind origin/main after 3 pull(s)" in out and "not relaunching again" in out, out)
            git("pull", "-q", "--ff-only", "origin", "main", cwd=fabric)
            git("remote", "set-url", "origin", "/nonexistent/origin.git", cwd=fabric)
            rc, out = run("--print")
            check("origin unreachable: launches on what is checked out, and says so",
                  rc == 0 and "could not fetch origin/main" in out, out)

            print("launch: the working copy the session starts in is brought up to date, or its gap is said")
            mkfabric()
            git("symbolic-ref", "HEAD", "refs/heads/main", cwd=repo)
            git("commit", "-q", "--allow-empty", "-m", "base", cwd=repo)
            wc_origin, wc_other = f"{sandbox}/wc-origin.git", f"{sandbox}/wc-other"
            rm(wc_origin, wc_other)
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", wc_origin], env=base, check=True, timeout=30)
            git("remote", "add", "origin", wc_origin, cwd=repo)
            git("push", "-q", "origin", "main", cwd=repo)
            subprocess.run(["git", "clone", "-q", wc_origin, wc_other], env=base, check=True, timeout=60, stderr=subprocess.DEVNULL)

            def wc_ahead(msg: str) -> None:
                git("commit", "-q", "--allow-empty", "-m", msg, cwd=wc_other)
                git("push", "-q", "origin", "main", cwd=wc_other)
            wc_ahead("newer")
            held = git("rev-parse", "HEAD", cwd=repo)
            rc, out = run("--print")
            check("on a clean main, under --print: the fast-forward is said and not made",
                  rc == 0 and f"{repo} is 1 commit(s) behind origin/main; a launch would fast-forward it (--print moved nothing)" in out
                  and git("rev-parse", "HEAD", cwd=repo) == held, out)
            rc, out = run("--version")
            check("on a clean main: fast-forwarded before the session loads its CLAUDE.md",
                  rc == 0 and "was 1 commit(s) behind origin/main; fast-forwarded to" in out
                  and git("rev-parse", "HEAD", cwd=repo) == git("rev-parse", "HEAD", cwd=wc_other), out)
            wc_ahead("newer2")
            git("checkout", "-q", "-b", "feature", cwd=repo)
            rc, out = run("--print")
            check("on another branch: the gap is said and nothing moves",
                  rc == 0 and "(feature) lacks 1 commit(s) of origin/main" in out
                  and git("rev-parse", "HEAD", cwd=repo) != git("rev-parse", "HEAD", cwd=wc_other), out)
            check("…and says nothing of a fabric root when the checkout is not an agent-fabric one",
                  "agent-fabric checkout other than the fabric root" not in out, out)
            put(f"{repo}/tools/fabric/launch.py", "")
            rc, out = run("--print")
            check("…a behind agent-fabric checkout other than the fabric root says its hooks and settings are its own and names the root",
                  rc == 0 and f"launch: {repo} is an agent-fabric checkout other than the fabric root: its hooks and "
                  f".claude/settings.json are its own, and the fabric root is {fabric}." in out, out)
            rm(f"{repo}/tools")
            git("checkout", "-q", "main", cwd=repo)
            put(f"{repo}/tracked", "change\n")
            git("add", "tracked", cwd=repo)
            rc, out = run("--print")
            staged = subprocess.run(["git", "diff", "--cached", "--quiet", "--", "tracked"], cwd=repo, env=base,
                                    timeout=30).returncode != 0
            check("on a main with staged changes: the gap is said and nothing moves",
                  rc == 0 and "(main) lacks 1 commit(s) of origin/main" in out and staged, out)
            git("reset", "-q", "--hard", cwd=repo)
            git("remote", "remove", "origin", cwd=repo)
            rm(wc_origin, wc_other)

            print("launch: the role rides in the system prompt file")
            mkfabric()
            out = out_of("--version")
            prompt = read(prompt_file)
            check("the prompt file is written under the agent's state dir", os.path.isfile(prompt_file))
            check("…and carries the bound role's charter body", "FIXTURE-CHARTER-LINE" in prompt, prompt[:400])
            check("…the identity header names agent and role",
                  has(rf"^You are agent `{re.escape(LOGIN)}` on host", prompt) and "the role **backend-dev**" in prompt, prompt[:300])
            check("…a missing brief is a placeholder, not a refusal", "No brief has been distilled" in prompt)
            check("…the team and memory sections are rendered for the role",
                  "REPLY-EXPECTED: yes" in prompt and "memory/domains/backend-dev/" in prompt)
            check("…without frontmatter", "class: charter" not in prompt)
            digest = "sha256:" + hashlib.sha256(prompt.encode()).hexdigest()
            check("role stamped in the child env", has(r"ORI-ENV:AGENT_FABRIC_LAUNCH_ROLE=backend-dev$", out), out)
            # The launcher is the fixture fabric's own copy, so the stamp names that tree; the session starts in the
            # repo or in another agent-fabric checkout, whose session-start hook would name itself the root, and an
            # inherited AGENT_FABRIC_ROOT naming another tree is no say over which engine runs (ADR-045 §5 rule 1).
            out = out_of("--version")
            check("the root is the launcher's own tree and is stamped as such",
                  has(rf"ORI-ENV:AGENT_FABRIC_ROOT={re.escape(fabric)}$", out), out)
            other_fabric = f"{sandbox}/other-fabric"
            rm(other_fabric)
            os.makedirs(f"{other_fabric}/tools/fabric")
            put(f"{other_fabric}/tools/fabric/launch.py", "")
            subprocess.run(["git", "init", "-q", other_fabric], env=base, check=True, timeout=30)
            out = out_of("--version", cwd=other_fabric)
            check("…and started in another agent-fabric checkout it is still the launcher's root, never that checkout",
                  has(rf"ORI-ENV:AGENT_FABRIC_ROOT={re.escape(fabric)}$", out), out)
            out = out_of("--version", AGENT_FABRIC_ROOT=other_fabric)
            check("…and an inherited AGENT_FABRIC_ROOT naming another tree is not the one stamped",
                  has(rf"ORI-ENV:AGENT_FABRIC_ROOT={re.escape(fabric)}$", out), out)
            rm(other_fabric)
            mkfabric()
            out = out_of("--version")
            check("the prompt's sha256 stamped, and it is the file's",
                  has(rf"ORI-ENV:AGENT_FABRIC_LAUNCH_PROMPT_DIGEST={digest}$", out), out)
            mkfabric()
            out = out_of("--print")
            check("--print shows the role, the digest and the prompt path",
                  "export AGENT_FABRIC_LAUNCH_ROLE=backend-dev" in out and "export AGENT_FABRIC_LAUNCH_PROMPT_DIGEST=sha256:" in out
                  and f"prompt  : {prompt_file} (" in out, out)
            check("…and execs nothing", "EXECCED" not in out, out)
            mkfabric()
            rm(f"{fabric}/identities/roles/backend-dev/charter.md")
            rc, out = run("--version")
            check("a role with no charter cannot launch: refused before exec",
                  rc != 0 and "could not render the role's system prompt" in out and "EXECCED" not in out, out)

            print("launch: the holder's addenda of the bound role (ADR-060) — none is today's launch; unverifiable is a refusal")
            mkfabric()
            out = out_of("--version", AGENT_FABRIC_LAUNCH_STORE_SHA="inherited", AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT="inherited")
            check("no addenda: the launch execs, and a stamp inherited from a replaced session is dropped",
                  "ORI-EXECCED:" in out and has(r"ORI-ENV:AGENT_FABRIC_LAUNCH_STORE_SHA=$", out)
                  and has(r"ORI-ENV:AGENT_FABRIC_LAUNCH_ADDENDA_COMMIT=$", out), out)
            check("…and leaves no holder file beside the prompt", not os.path.exists(f"{agent_dir}/launch-holder.json"))
            store = f"{home}/.local/share/agent-fabric/secrets"
            os.makedirs(store)
            git("init", "-q", "-b", "main", store)

            def commit_addendum(role: str) -> None:
                put(f"{store}/settings/roles/{role}/charter-addendum.md", "---\nclass: charter-addendum\n---\nx\n")
                git("add", "-A", cwd=store)
                git("commit", "-q", "-m", f"addendum {role}", cwd=store)
            commit_addendum("brand-comms")
            rc, out = run("--version")
            check("addenda of ANOTHER role in the store do not stop this launch (control)", rc == 0 and "ORI-EXECCED:" in out, out)
            commit_addendum("backend-dev")
            rc, out = run("--version")
            check("addenda for the bound role that cannot be verified refuse the launch before exec, naming the role",
                  rc != 0 and "addenda" in out and "backend-dev" in out and "EXECCED" not in out, out)
            check("…and nothing is read as absence: no holder file is left", not os.path.exists(f"{agent_dir}/launch-holder.json"))
            rm(store)
            print("launch: the holder's locale (ADR-060 rule 8) — holder.json first, en while it has none, never the suffix")
            # addenda.py is test_addenda.py's (the signed store); here only what the launcher does with the Holder
            # it writes, so the tree runs a stand-in that writes the Holder of addenda.py's docstring from FAKE_HOLDER.
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            code = f"{sandbox}/code"
            rm(code)
            # A second engine, the fixture's with an addenda stand-in: the launcher reads its routing, its prompt
            # sections and its installer from the tree it runs from (ADR-045 §5 rule 1); the roles stay the operator's.
            shutil.copytree(fabric, code, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            put(f"{code}/tools/fabric/addenda.py", """import json, os, sys
out = sys.argv[sys.argv.index("--out") + 1]
spec = os.environ.get("FAKE_HOLDER")
if spec is not None:
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"role": "language-culture", "agent_id": "a", "charter": None, "brief": None,
                   "holder": None if spec == "none" else json.loads(spec), "against": {},
                   "store_sha": "a" * 40, "addenda_commit": "b" * 40}, fh)
    print("a" * 40, "b" * 40)
""", 0o644)
            tree = f"{code}/runtime/openrouter/launch"
            suffix = LOGIN.rsplit("-", 1)[-1]
            lc = f"{fabric}/identities/roles/language-culture"
            shutil.copytree(f"{fabric}/identities/roles/backend-dev", lc)

            def locale_json(tag: str, tz: str, gl: str | None) -> None:
                put(f"{lc}/locale/{tag}/locale.json", json.dumps(
                    {"timezone": tz, **({"serpapi": {"gl": gl}} if gl else {}), "brave": {"country": "ALL", "tool_description": "x"}}))
            locale_json(suffix, "Europe/Paris", "sx")   # what the login's name would choose: must lose to holder.json
            locale_json("ge", "Asia/Tbilisi", "ge")
            locale_json("en", "Asia/Tbilisi", "ge")
            binding("language-culture")

            def held(holder_json: str | None, **env: str) -> str:
                extra = {} if holder_json is None else {"FAKE_HOLDER": holder_json}
                return out_of("--provider", "anthropic", "--", "--version", launcher=tree, **extra, **env)

            def exports(out: str) -> tuple[str, str]:
                return tuple((re.search(rf"^CLAUDE-ENV:{v}=(.*)$", out, re.M) or [None, "<absent>"])[1]
                             for v in ("TZ", "AGENT_FABRIC_SEARCH_COUNTRY"))

            def recorded() -> str:
                return read(f"{agent_dir}/launch-locale.json").strip()
            # Mutation caught: resolving the locale from the login's suffix (Europe/Paris, sx, the decoy above) turns
            # the next four checks red.
            out = held(None)
            check("no addenda at all: English, none of its file's facts put on the login, the harness's search still removed",
                  exports(out) == ("", "") and "--disallowedTools WebSearch" in out, out)
            check("…and the launch records en for the readers that never open the store", recorded() == '{"locale": "en"}', recorded())
            out = held("none")
            check("addenda but no holder.json: the same — the login's suffix chooses nothing",
                  exports(out) == ("", "") and "--disallowedTools WebSearch" in out, out)
            check("…recorded as en", recorded() == '{"locale": "en"}', recorded())
            out = held('{"locale":"ge","timezone":"Asia/Yerevan","search":{"country":"am"}}')
            check("holder.json present: its locale, timezone and country win over the suffix and the locale file",
                  exports(out) == ("Asia/Yerevan", "am"), out)
            check("…and the launch records ge, the same answer for a login with no suffix", recorded() == '{"locale": "ge"}', recorded())
            out = held('{"locale":"ge"}')
            check("…one that names only a locale takes the deployment facts from that locale's file",
                  exports(out) == ("Asia/Tbilisi", "ge"), out)
            out = held('{"locale":"en"}')
            check("…English too: en is a locale like another, carrying Asia/Tbilisi and its country in its file",
                  exports(out) == ("Asia/Tbilisi", "ge"), out)
            check("…and the harness's search is removed by the holder's locale (en has a locale.json), not the suffix's",
                  "--disallowedTools WebSearch" in out, out)
            # The installer is handed the holder's locale, not left to the suffix (a spy in place of the shim).
            spy = f"{code}/runtime/claude-code/install-agent-files.sh"   # the installer of the engine `tree` runs from
            real = read(spy)
            put(spy, '#!/usr/bin/env bash\necho "$@" >> "$SPY_LOG"\n', 0o755)
            spylog = f"{sandbox}/install-spy.log"

            def installed_with(spec: str | None) -> str:
                rm(spylog)
                held(spec, SPY_LOG=spylog)
                return read(spylog).strip() if os.path.exists(spylog) else "<not run>"
            check("the installer gets --locale from holder.json",
                  installed_with('{"locale":"ge"}') == "--provider anthropic --locale ge", installed_with('{"locale":"ge"}'))
            check("…with no holder.json en, whatever the suffix is",
                  installed_with(None) == "--provider anthropic --locale en", installed_with(None))
            put(spy, real, 0o755)
            put(f"{lc}/locale/en/harness.md", "x\n")
            out = held('{"locale":"en"}')
            check("a holder locale with the harness text replaces the prompt, whatever the suffix has",
                  "--system-prompt-file" in out and exports(out) == ("Asia/Tbilisi", "ge"), out)
            rm(f"{lc}/locale/en/harness.md")
            put(f"{lc}/locale/ge/locale.json", "{ nope")
            rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER='{"locale":"ge"}')
            check("a locale.json that does not parse stops the launch, naming it — the timezone is not silently dropped",
                  rc != 0 and "EXECCED" not in out and "ge/locale.json" in out, out)
            locale_json("ge", "Asia/Tbilsi", "ge")
            rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER='{"locale":"ge"}')
            check("a locale.json timezone that is no IANA name stops the launch, not a silent UTC",
                  rc != 0 and "EXECCED" not in out and "ge/locale.json" in out and "Asia/Tbilsi" not in out, out)
            rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER='{"locale":"ge","timezone":"Mars/Base"}')
            check("…and one from holder.json names holder.json, never the value",
                  rc != 0 and "EXECCED" not in out and "the timezone in holder.json is no IANA" in out and "Mars/Base" not in out, out)
            # A host with no tz database cannot judge a name: a stated refusal, not a traceback.
            checker = f"{code}/tools/fabric/addenda_check.py"
            real_check = read(checker)
            put(checker, real_check.replace("    import zoneinfo\n", "    import zoneinfo\n    zoneinfo.available_timezones = lambda: set()\n", 1))
            locale_json("ge", "Asia/Tbilisi", "ge")
            rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER='{"locale":"ge"}')
            put(checker, real_check)
            check("no tz database on the host: the launch stops saying so and naming the file, with no traceback",
                  rc != 0 and "EXECCED" not in out and "no IANA time zone database" in out and "ge/locale.json" in out
                  and "Traceback" not in out, out)
            locale_json("ge", "Asia/Tbilisi", "ge")
            for bad in ('{"locale":"GE"}', '{"locale":"../ge"}', '{"timezone":"Asia/Yerevan"}', '"ge"'):
                rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER=bad)
                check(f"a holder.json the launcher cannot take a locale from ({bad}) stops the launch, not a guess from the suffix",
                      rc != 0 and "EXECCED" not in out and "locale" in out, out)
            rc, out = run("--provider", "anthropic", "--", "--version", launcher=tree, FAKE_HOLDER='{"locale":"en"}')
            check("(positive control: the same tree launches with a valid holder.json)", rc == 0 and "CLAUDE-EXECCED:" in out, out)
            rm(lc, code)
            binding()

            # F7: the policy of the bound role is read or the launch stops; a missing catalogue, and a role
            # the catalogue does not list, are refusals (positive control: the cases above launch with both).
            catalog = f"{fabric}/identities/roles/catalog.json"
            rm(catalog)
            rc, out = run("--version")
            check("a missing role catalogue stops the launch: the policy is unknown, not optional",
                  rc != 0 and "catalog.json" in out and "EXECCED" not in out, out)
            put(catalog, json.dumps({"roles": [{"id": "other-role"}]}))
            rc, out = run("--version")
            check("…and a bound role the catalogue does not list stops it too",
                  rc != 0 and "does not list the role backend-dev" in out and "EXECCED" not in out, out)

        if _want(8):
            print("launch: --provider gateway — the harness talks to the gateway, holding a local key and no upstream credential")
            FAKE_GATEWAY = r"""#!/usr/bin/env python3
import ctypes, hashlib, json, os, signal, socket, stat, sys, time
mode = os.environ.get("FAKE_GW_MODE", "ok")
log = os.environ["FAKE_GW_LOG"]
def note(**rec):
    with open(log, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
if sys.argv[1:] == ["--version", "--json"]:
    if mode == "badjson":
        print("not json"); sys.exit(0)
    print(json.dumps({"gateway_version": "0.1.0-fake", "runtime_contract": 2 if mode == "contract2" else 1,
                      "plan_schemas": [1] if mode == "schema1" else [0]}))
    sys.exit(0)
args = dict(zip(sys.argv[2::2], sys.argv[3::2]))
plan = open(args["--plan"], "rb").read()
key = os.read(int(args["--local-key-fd"]), 200).decode()
libc = ctypes.CDLL(None)
sig = ctypes.c_int()
libc.prctl(2, ctypes.byref(sig))   # PR_GET_PDEATHSIG
control = os.fstat(int(args["--control-fd"]))
note(event="serve", argv=sys.argv[1:], key_sha=hashlib.sha256(key.encode()).hexdigest(), key_tail=key[-20:], key_is_64_hex=len(key) == 64 and all(c in "0123456789abcdef" for c in key),
     pdeathsig=sig.value, own_session=os.getsid(0) == os.getpid(), control_is_socket=stat.S_ISSOCK(control.st_mode),
     plan_sha="sha256:" + hashlib.sha256(plan).hexdigest(), pid=os.getpid(), stdout_is_null=os.path.samestat(os.fstat(1), os.stat(os.devnull)))
if mode == "exit4":
    sys.exit(4)
if mode == "hang":
    time.sleep(60)
ready = {"event": "ready", "gateway_version": "0.1.0-fake", "runtime_contract": 1, "plan_schema": 0,
         "listener": "http://0.0.0.0:54321" if mode == "publiclistener" else "http://127.0.0.1:54321",
         "plan_digest": "sha256:" + "0" * 64 if mode == "baddigest" else "sha256:" + hashlib.sha256(plan).hexdigest()}
if mode == "contract2ready":
    ready["runtime_contract"] = 2
os.write(int(args["--ready-fd"]), (json.dumps(ready) + "\n").encode())
os.close(int(args["--ready-fd"]))
signal.signal(signal.SIGTERM, lambda *a: (note(event="term"), sys.exit(0)))
import socket as _socket
if mode == "silentcontrol":
    # Reads the ask and never answers it, and says so: the session ends only once the ask is in flight.
    held_open = _socket.socket(fileno=int(args["--control-fd"]))   # kept: a collected socket would close the channel under the ask
    held_open.recv(4096)
    note(event="asked", at=time.time())
    while True:
        time.sleep(0.1)
ctl = _socket.socket(fileno=int(args["--control-fd"]))
buf = b""
while True:
    chunk = ctl.recv(4096)
    if not chunk:
        break   # end of file ends activations, not the gateway: it runs until it is signalled
    buf += chunk
    while b"\n" in buf:
        line, buf = buf.split(b"\n", 1)
        note(event="control", line=line.decode())
        if line == b'{"op":"usage"}':
            ctl.sendall((json.dumps({"event": "usage", "credentials": [{"source": {"token_file": "/t"}, "generation": None,
                         "read_at": 1, "usage": {"status": "allowed"}}]}) + "\n").encode())
while True:
    time.sleep(0.1)
"""
            FAKE_CLAUDE_GW = r"""#!/usr/bin/env bash
echo "CLAUDE-EXECCED:$*"
echo "CLAUDE-BASE:${ANTHROPIC_BASE_URL-<unset>}"
echo "CLAUDE-KEYSHA:$(printf %s "${ANTHROPIC_API_KEY-}" | sha256sum | cut -d' ' -f1)"
for v in CLAUDE_CODE_OAUTH_TOKEN ANTHROPIC_AUTH_TOKEN OPENROUTER_API_KEY ANTHROPIC_CUSTOM_HEADERS; do echo "CLAUDE-HAS:$v=${!v+yes}"; done
echo "CLAUDE-GATEWAY-LINES-ALREADY:$(grep -c '"event": "serve"' "$FAKE_GW_LOG")"
echo "CLAUDE-STATE:$(cat "$AGENT_FABRIC_STATE_DIR/agents/$LOGNAME/gateway.json" 2>/dev/null || echo none)"
echo "CLAUDE-PROVIDER:${AGENT_FABRIC_LAUNCH_PROVIDER-}"
echo "CLAUDE-TRANSPORT:${AGENT_FABRIC_LAUNCH_TRANSPORT-}"
u="$AGENT_FABRIC_STATE_DIR/agents/$LOGNAME/gateway-usage.json"
# Leaves the moment the file exists, so the deadline is free when a relay answers: it is long for a loaded host, whose relay
# may take seconds. With no gateway up (the record is absent) no file will ever come, so it does not wait at all; a gateway
# that never answers shortens it.
w="${FAKE_USAGE_WAIT_TENTHS:-300}"; [ -e "$AGENT_FABRIC_STATE_DIR/agents/$LOGNAME/gateway.json" ] || w=0
for _ in $(seq 1 "$w"); do [ -s "$u" ] && break; sleep 0.1; done
# FAKE_WAIT_FOR_ASK: leaves the moment the gateway has the ask, so what the test measures is the launcher's end from there.
if [ -n "${FAKE_WAIT_FOR_ASK:-}" ]; then for _ in $(seq 1 600); do grep -q '"event": "asked"' "$FAKE_GW_LOG" && break; sleep 0.1; done; fi
echo "CLAUDE-USAGE:$(cat "$u" 2>/dev/null || echo none)"
echo "CLAUDE-ENDED:$(date +%s.%N)"
"""
            gw_log = f"{sandbox}/gateway.log"
            gw_env = {"AGENT_FABRIC_GW_BIN": f"{bin_}/fake-gateway", "FAKE_GW_LOG": gw_log,
                      "CLAUDE_CODE_OAUTH_TOKEN": "sk-ant-oat01-LEAK-CHECK", "OPENROUTER_API_KEY": "sk-or-LEAK-CHECK",
                      "ANTHROPIC_AUTH_TOKEN": "leak-auth-token", "ANTHROPIC_CUSTOM_HEADERS": "x-leak: 1",
                      "ANTHROPIC_API_KEY": "sk-ant-api03-LEAK-CHECK"}
            put(f"{bin_}/fake-gateway", FAKE_GATEWAY, 0o755)
            put(f"{bin_}/claude", FAKE_CLAUDE_GW, 0o755)
            def put_generator() -> None:
              put(f"{fabric}/tools/fabric/gateway_plan.py", (
                  "import json, os\n"
                  "class Plan:\n    pass\n"
                  "def build(login, provider='anthropic', role=None, port=0, session=None):\n"
                  "    p = Plan()\n"
                  "    models = [v for k, v in os.environ.items() if k.startswith('ANTHROPIC_DEFAULT_') and k.endswith('_MODEL')]\n"
                  "    models.append(os.environ.get('FAKE_PLAN_SESSION') or os.environ['AGENT_FABRIC_LAUNCH_SESSION_MODEL'])\n"
                  "    drop = os.environ.get('FAKE_PLAN_DROP')\n"
                  "    p.selectors = [{'selector': m, 'model': m, 'route_id': 'r'} for m in models if m != drop]\n"
                  "    p.skipped = ['code-plan: rides a harness alias'] if drop else []\n"
                  "    p.bytes = json.dumps({'login': login, 'provider': provider, 'role': role, 'session': session}).encode() + b'\\n'\n"
                  "    return p\n"
                  "def write(plan, path):\n    open(path, 'wb').write(plan.bytes)\n    return path\n"))

            def gw_records() -> list[dict]:
                return [json.loads(l) for l in read(gw_log).splitlines() if l.strip()]

            def alive(pid: int) -> bool:
                try:
                    os.kill(pid, 0)
                except OSError:
                    return False
                try:
                    with open(f"/proc/{pid}/stat") as fh:
                        return fh.read().rsplit(") ", 1)[1].split()[0] != "Z"
                except OSError:
                    return False
            state_file = f"{agent_dir}/gateway.json"
            mkfabric()
            put_generator()
            rm(gw_log, state_file)
            rc, out = run("--provider", "gateway", plant=gw_env)
            recs = gw_records()
            serve = next((r for r in recs if r.get("event") == "serve"), {})
            check("a launch with a fake gateway runs the harness: exit 0", rc == 0 and "CLAUDE-EXECCED:" in out, out)
            check("the gateway got a 64-hex key on --local-key-fd, a ready fd and a control fd that is a socket",
                  serve.get("key_is_64_hex") and "--local-key-fd" in serve.get("argv", []) and "--ready-fd" in serve.get("argv", [])
                  and serve.get("control_is_socket") is True and "--control-fd" in serve.get("argv", []), serve)
            check("…and was already running when the harness started (READY awaited)", has(r"CLAUDE-GATEWAY-LINES-ALREADY:1$", out), out)
            check("the harness gets ANTHROPIC_BASE_URL = the listener READY reported", has(r"CLAUDE-BASE:http://127\.0\.0\.1:54321$", out), out)
            check("…and ANTHROPIC_API_KEY = the key the gateway was given, not the one the shell had",
                  has(rf"CLAUDE-KEYSHA:{re.escape(serve.get('key_sha', 'x'))}$", out)
                  and serve.get("key_sha") != hashlib.sha256(b"sk-ant-api03-LEAK-CHECK").hexdigest(), (out, serve))
            check("the harness holds no upstream credential: no OAuth token, auth token, OpenRouter key or custom headers",
                  all(has(rf"CLAUDE-HAS:{v}=$", out) for v in ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_AUTH_TOKEN", "OPENROUTER_API_KEY",
                                                               "ANTHROPIC_CUSTOM_HEADERS")), out)
            cfg_after = json.loads(read(f"{home}/.claude.json") or "{}")
            check("the harness is told it may use the gateway-local key (its last 20 characters approved) and its wizard is done, so it opens with no question",
                  serve.get("key_tail") in cfg_after.get("customApiKeyResponses", {}).get("approved", []) and cfg_after.get("hasCompletedOnboarding") is True, cfg_after)
            check("…the file stays the owner's alone",
                  (os.stat(f"{home}/.claude.json").st_mode & 0o777) == 0o600)
            check("the plan the gateway served is the file written, digest and all",
                  serve.get("plan_sha") == "sha256:" + hashlib.sha256(open(f"{agent_dir}/gateway-plan.json", "rb").read()).hexdigest(), serve)
            check("the plan was built for the login, as anthropic, with a per-launch session id",
                  '"provider": "anthropic"' in read(f"{agent_dir}/gateway-plan.json") and f'"login": "{LOGIN}"' in read(f"{agent_dir}/gateway-plan.json"))
            check("the gateway is a child in a session of its own, with the parent-death signal SIGTERM",
                  serve.get("own_session") is True and serve.get("pdeathsig") == 15, serve)
            check("its stdout is /dev/null (READY goes by the descriptor, never by prose)", serve.get("stdout_is_null") is True, serve)
            state_during = next(iter(re.findall(r"CLAUDE-STATE:(.*)$", out, re.M)), "")
            check("the state record the harness could read has pid, version, listener and plan digest, and no key",
                  all(k in state_during for k in ('"pid"', '"gateway_version": "0.1.0-fake"', '"listener": "http://127.0.0.1:54321"',
                                                  '"plan_digest": "sha256:'))
                  and not re.search(r"[0-9a-f]{64}", state_during.replace(serve.get("plan_sha", "")[7:], "")), state_during)
            check("when the session ends the gateway is stopped (SIGTERM), its pid gone, its record removed",
                  any(r.get("event") == "term" for r in gw_records()) and not alive(serve.get("pid", 0)) and not os.path.exists(state_file), gw_records())
            usage_during = next(iter(re.findall(r"CLAUDE-USAGE:(.*)$", out, re.M)), "")
            try:
                usage_doc = json.loads(usage_during)
            except ValueError:
                usage_doc = {}
            check("the launcher relayed the gateway's usage to gateway-usage.json while the session ran: its pid, a time, the entries verbatim",
                  usage_doc.get("gateway_pid") == serve.get("pid") and usage_doc.get("version") == 1 and usage_doc.get("fetched_at", "").endswith("Z")
                  and usage_doc.get("credentials", [{}])[0].get("source") == {"token_file": "/t"} and "error" not in usage_doc, usage_during)
            check("…by asking {\"op\":\"usage\"} on the control descriptor, and nothing else",
                  [r.get("line") for r in gw_records() if r.get("event") == "control"][:1] == ['{"op":"usage"}']
                  and all(r.get("line") == '{"op":"usage"}' for r in gw_records() if r.get("event") == "control"), gw_records())
            check("…and the file is removed with the gateway's record when the session ends",
                  not os.path.exists(f"{agent_dir}/gateway-usage.json"), os.listdir(agent_dir))
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant={**gw_env, "FAKE_GW_MODE": "silentcontrol", "FAKE_USAGE_WAIT_TENTHS": "0", "FAKE_WAIT_FOR_ASK": "1"})
            ended = float(next(iter(re.findall(r"CLAUDE-ENDED:(\S+)", out)), "nan"))
            back = time.time() - ended
            asked_at = next((r.get("at") for r in gw_records() if r.get("event") == "asked"), None)
            # The ask's 10 s run from its send; a harness that took more than 5 s to get from there to its end would let a held
            # session look cut, so such a host fails the case loudly instead of passing the defect.
            lag = ended - asked_at if asked_at else float("nan")
            # The ask has a timeout of 10 s (gateway_usage.IO_TIMEOUT_S) from the moment the gateway has it; the fake harness ends
            # at that moment. A session held for the ask ends ~10 s later; one cut with the session ends at once, which is only
            # teardown. 5 s is between them, ~4 s of room each way for a loaded host, with no wall time of the launch in it.
            check("a gateway that never answers the ask does not hold the end of the session (the ask is cut with the session)",
                  rc == 0 and any(r.get("event") == "asked" for r in gw_records()) and 0 <= lag < 5 and 0 <= back < 5
                  and not os.path.exists(f"{agent_dir}/gateway-usage.json"),
                  f"rc={rc} launcher ended {back:.1f}s after the session, which ended {lag:.1f}s after the ask\n{out[-300:]}")
            check("the provider stamp stays the routing column and the transport is stamped as the gateway",
                  has(r"CLAUDE-PROVIDER:anthropic$", out) and has(r"CLAUDE-TRANSPORT:gateway$", out), out)
            check("…and recorded beside the provider, so a resume comes back through the gateway; the agent files were installed for anthropic",
                  json.loads(read(f"{agent_dir}/launch-provider.json")).get("provider") == "anthropic"
                  and json.loads(read(f"{agent_dir}/launch-provider.json")).get("transport") == "gateway", read(f"{agent_dir}/launch-provider.json"))
            for mode, why, wants in (("contract2", "a gateway whose runtime contract it does not support", "speaks runtime contract 2"),
                                     ("schema1", "a gateway that does not accept the plan schema", "accepts plan schemas [1]"),
                                     ("badjson", "a --version --json that is not JSON", "did not answer")):
                rm(gw_log)
                rc, out = run("--provider", "gateway", plant={**gw_env, "FAKE_GW_MODE": mode})
                check(f"{why}: refused before the harness starts, and before serve", rc == 1 and wants in out and "CLAUDE-EXECCED" not in out
                      and not any(r.get("event") == "serve" for r in gw_records()), (rc, out))
            for mode, wants in (("exit4", "credential source or the local key was unavailable"), ("baddigest", "not the sha256:"),
                                ("publiclistener", "not loopback http"), ("contract2ready", "READY names runtime contract 2"),
                                ("hang", "did not report READY within")):
                rm(gw_log)
                # Only the hang is meant to run out the wait; the others answer at once, and a fake gateway started on a loaded
                # host can take longer than 2 s to get as far as its answer.
                rc, out = run("--provider", "gateway", plant={**gw_env, "FAKE_GW_MODE": mode,
                                                              "AGENT_FABRIC_GW_READY_TIMEOUT_S": "2" if mode == "hang" else "60"})
                serve = next((r for r in gw_records() if r.get("event") == "serve"), {})
                check(f"READY failure ({mode}): refused before the harness, the gateway not left running", rc == 1 and wants in out
                      and "CLAUDE-EXECCED" not in out and not alive(serve.get("pid", 0)) and not os.path.exists(state_file), (rc, out))
            # A fresh relaunch the gateway refuses (#395 re-review F3): the refusal comes after opening_prompt has put the
            # job in the prompt and dropped AGENT_FABRIC_FRESH_JOB, so the line that says how to mend it reads the job from
            # the restart's own flag. The environment is the one restart() hands its relaunch, for a job the list holds.
            subprocess.run([sys.executable, f"{fabric}/tools/fabric/jobs.py", "add", "ship the gateway thing"],
                           env={**base, "AGENT_FABRIC_OPERATOR": fabric, "AGENT_FABRIC_STATE_DIR": state},
                           stdout=subprocess.DEVNULL, check=True, timeout=60)
            relaunch = {**gw_env, "AGENT_FABRIC_RESTARTING": "fresh:j1", "AGENT_FABRIC_FRESH_JOB": "j1",
                        "AGENT_FABRIC_FRESH_NOTE": "PR merged"}
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant={**relaunch, "FAKE_GW_MODE": "contract2"})
            check("a fresh relaunch the gateway refuses names the job and the fresh start, after the refusal",
                  rc == 1 and "speaks runtime contract 2" in out and "CLAUDE-EXECCED" not in out
                  and has(r"^launch: RESTART NOT COMPLETED: the session that finished its job was not brought back fresh", out)
                  and "run fabric-resume, and inside the session it opens run fabric-fresh --job j1, which brings job j1 fresh" in out, f"rc={rc}\n{out}")
            # A launcher from before the job rode the flag hands this one a bare "fresh" and the job beside it (#485 F1).
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant={**relaunch, "AGENT_FABRIC_RESTARTING": "fresh", "FAKE_GW_MODE": "contract2"})
            check("…an older launcher's bare fresh flag: the refusal after the opening prompt still names the job",
                  rc == 1 and "speaks runtime contract 2" in out
                  and "run fabric-resume, and inside the session it opens run fabric-fresh --job j1, which brings job j1 fresh" in out, f"rc={rc}\n{out}")
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant=relaunch)
            check("…the control: the same relaunch the gateway accepts had the job in its opening prompt",
                  rc == 0 and has(r"^CLAUDE-EXECCED:.*It is for your job j1, ship the gateway thing", out), f"rc={rc}\n{out}")
            rm(gw_log)
            rc2, out2 = run("--provider", "gateway", plant=gw_env)
            check("the control: the same launch with nothing dropped runs", rc2 == 0 and "CLAUDE-EXECCED" in out2, out2)
            # a real tier pin and the real session model, from the --print report
            rep = out_of("--provider", "gateway", "--print")
            session_model = next(iter(re.findall(r"CLAUDE-EXECCED:.*--model (\S+)", out2)), "")
            pin_model = next((m for m in re.findall(r"^  code-[a-z]+\s*: (\S+)", rep, re.M) if m != session_model), "")
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant={**gw_env, "FAKE_PLAN_DROP": pin_model})
            check("a tier pin the harness would send for a subagent but the plan has no route for: refused, naming it, the gateway not started",
                  pin_model != "" and pin_model != session_model and rc == 1 and f"the plan has no route for {pin_model}" in out
                  and "CLAUDE-EXECCED" not in out and not os.path.exists(gw_log), f"{pin_model!r} {session_model!r} {rc} {out}")
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant={**gw_env, "FAKE_PLAN_DROP": session_model})
            check("…the same with the session model dropped from the plan",
                  rc == 1 and f"the plan has no route for {session_model}" in out and "skipped: code-plan" in out
                  and "CLAUDE-EXECCED" not in out and not os.path.exists(gw_log), (rc, out))
            rm(gw_log)
            only = {**gw_env, "FAKE_PLAN_SESSION": session_model}
            rc, out = run("--provider", "gateway", "--model", "claude-not-in-the-plan-9", plant=only)
            check("a caller's own --model is what the session sends: no route for it, the launch is refused, naming it, nothing started",
                  rc == 1 and "the plan has no route for claude-not-in-the-plan-9" in out and "CLAUDE-EXECCED" not in out and not os.path.exists(gw_log), (rc, out))
            for alias in ("sonnet", "opus[1m]"):
                rm(gw_log)
                rc, out = run("--provider", "gateway", "--model", alias, plant=only)
                check(f"…a harness alias ({alias}) is the pins' to route: the launch runs", rc == 0 and f"--model {alias}" in out, (rc, out))
            rc, out = run("--provider", "gateway", plant={**gw_env, "AGENT_FABRIC_GW_BIN": f"{bin_}/nope"})
            check("no installed gateway: refused, nothing started", rc == 1 and "cannot run" in out and "CLAUDE-EXECCED" not in out, out)
            rm(f"{fabric}/tools/fabric/gateway_plan.py")
            rm(gw_log)
            rc, out = run("--provider", "gateway", plant=gw_env)
            check("no plan generator in the checkout: refused before the gateway starts",
                  rc == 1 and "gateway plan generator" in out and not os.path.exists(gw_log) and "CLAUDE-EXECCED" not in out, out)
            rc, out = run("--provider", "gateway", "--print", plant=gw_env)
            check("--print on the gateway path resolves as anthropic, says so, and starts nothing",
                  rc == 0 and "provider anthropic)" in out and "launched through the gateway" in out and not os.path.exists(gw_log)
                  and "EXECCED" not in out, out)
            rc, out = run("--provider", "gateway", "--help", plant=gw_env)
            check("claude's own --help on the gateway path starts no gateway", not os.path.exists(gw_log), out)
            rm(gw_log)
            rc, out = run("--provider", "anthropic", plant={"ANTHROPIC_BASE_URL": "http://127.0.0.1:54321", "ANTHROPIC_API_KEY": "k-from-the-gateway-session",
                                                              "AGENT_FABRIC_LAUNCH_TRANSPORT": "gateway"})
            check("a launch started from inside a gateway session drops its loopback URL and key, said; plain claude is Anthropic direct",
                  rc == 0 and has(r"CLAUDE-BASE:<unset>$", out) and has(r"CLAUDE-KEYSHA:" + hashlib.sha256(b"").hexdigest() + "$", out)
                  and "started from inside a gateway session — dropped what it left in this shell: ANTHROPIC_BASE_URL ANTHROPIC_API_KEY" in out
                  and has(r"CLAUDE-TRANSPORT:$", out), out)
            rc, out = run("--provider", "anthropic", plant={"ANTHROPIC_BASE_URL": "http://127.0.0.1:54321"})
            check("…and without the gateway stamp a loopback base URL is left alone (the control)", has(r"CLAUDE-BASE:http://127\.0\.0\.1:54321$", out), out)
            put(f"{bin_}/claude", FAKE_CLAUDE, 0o755)
            rm(f"{bin_}/fake-gateway")

        if _want(9):
            print("model-audit: provider values are allowlisted, never echoed by default")

            def audit(**env: str) -> str:
                r = subprocess.run(["bash", os.path.join(HERE, "model-audit.sh")],
                                   env={"PATH": base.get("PATH", ""), "HOME": home, **env},
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
                return r.stdout
            out = audit(ANTHROPIC_CUSTOM_HEADERS="Authorization: Bearer test-secret",
                        ANTHROPIC_BASE_URL="https://key-secret@proxy.example/api", ANTHROPIC_DEFAULT_OPUS_MODEL="anthropic/claude-opus-5")
            check("a non-allowlisted provider variable is reported set, not printed",
                  "test-secret" not in out and "ANTHROPIC_CUSTOM_HEADERS = <set, " in out, out)
            check("the base URL prints scheme+host, no userinfo",
                  "key-secret" not in out and has(r"ANTHROPIC_BASE_URL = https://proxy\.example$", out), out)
            check("an allowlisted pin prints its value", "ANTHROPIC_DEFAULT_OPUS_MODEL = anthropic/claude-opus-5" in out, out)
            out = audit(CLAUDE_CODE_SUBAGENT_EFFORT="inherit")
            check("the subagent effort variable is listed, with its value, as the effort level is",
                  "CLAUDE_CODE_SUBAGENT_EFFORT = inherit" in out, out)
            check("no stamp: says the session model is not visible", "not launched via runtime/openrouter/launch" in out, out)
            out = audit(ANTHROPIC_BASE_URL="HTTPS://key@proxy.example:8443?api_key=qs-secret#frag-secret")
            check("uppercase scheme, no path, query+fragment: scheme://host:port only",
                  not re.search(r"key@|qs-secret|frag-secret", out) and has(r"ANTHROPIC_BASE_URL = https://proxy\.example:8443$", out), out)
            out = audit(ANTHROPIC_BASE_URL="sk-or-v1-notaurl")
            check("a non-URL base value is reported set, never echoed",
                  "sk-or" not in out and "ANTHROPIC_BASE_URL = <set, 16 chars>" in out, out)
            out = audit(AGENT_FABRIC_LAUNCH_SESSION_MODEL="vendor/s", AGENT_FABRIC_LAUNCH_PROFILE="r/a", AGENT_FABRIC_LAUNCH_AGENT="a")
            check("the launcher's stamp is reported, agent included",
                  "session : vendor/s" in out and "profile : r/a" in out and "agent   : a" in out, out)
            out = audit(ANTHROPIC_CUSTOM_HEADERS="Authorization: Bearer first-secret\nANTHROPIC_MODEL=second-secret")
            check("a newline inside a redacted value neither splits the entry nor truncates the count",
                  not re.search(r"first-secret|second-secret", out) and "ANTHROPIC_CUSTOM_HEADERS = <set, 64 chars>" in out
                  and "ANTHROPIC_MODEL = " not in out, out)
            out = audit(ANTHROPIC_BASE_URL="HTTPS://OPENROUTER.AI/api")
            check("an uppercase openrouter.ai host classifies as OpenRouter", "routed through OpenRouter" in out, out)
            out = audit(ANTHROPIC_BASE_URL="https://notopenrouter.example/openrouter")
            check("a look-alike host with openrouter in the path is not OpenRouter", "does not name OpenRouter" in out, out)

    print(f"group {selected}: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
