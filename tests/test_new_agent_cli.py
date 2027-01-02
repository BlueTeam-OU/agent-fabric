#!/usr/bin/env python3
"""tools/fabric/new_agent.py refuses what the fabric does not
know, its dry run names every step without touching the host, and the
REAL sequence — against fakes for sudo, useradd, getent, id, curl (the
vendor installers), ssh-keyscan, git clone, store_enroll.py and
fabric-secrets provision, in a sandbox — stops where a step fails, names
it, runs nothing after it, and converges on the re-run (review,
2026-09-16). Root, the stores and the network are what the fakes stand in
for. Ported from runtime/provisioning/test_new-agent.sh (ADR-040 Wave 6),
case for case. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import hashlib
import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "runtime", "provisioning")
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402
import section_groups  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import SECRETS_REGISTRY, write_json  # noqa: E402
LOGIN = pwd.getpwuid(os.geteuid()).pw_name
# The fixture template's token and its fingerprint, as store templates prints it.
TOKEN = "sk-ant-oat01-fixture-token"
FP = hashlib.sha256(TOKEN.encode()).hexdigest()[:12]
ACCOUNT_FLAGS = ("--claude-account", "--no-claude-account")


def with_account(args: tuple[str, ...], default: tuple[str, ...]) -> list[str]:
    """Every run names its Claude account (2026-10-07); a case that does
    not is about something else and gets the default."""
    named = any(a in ACCOUNT_FLAGS or a.startswith("--claude-account=") or a == "--human" for a in args)
    return [*args] if named or "--no-account-flag" in args else [*args, *default]

# grep -qsxF "$1" "$2" without the exec: a line of the file equal to $1; a file that cannot be read has no such line.
HAS_LINE = '''has_line() { local l; [[ -r "$2" ]] || return 1; while IFS= read -r l || [[ -n $l ]]; do [[ "$l" == "$1" ]] && return 0; done < "$2"; return 1; }
'''

# The fakes, as the bash suite wrote them: {SEQ}, {BIN}, {HOMES}, {CALLS},
# {FAULT}, {SANDBOX} are filled in.
FAKES = {
    # sudo drops `-n -u X -H` and runs the rest as this user. The fakes
    # first, and never /usr/local/bin: a real claude there must not be what
    # the fixture account runs. Whole lines in the log: a cap only moves
    # where a long TMPDIR truncates an assertion away.
    "sudo": r'''#!/usr/bin/env bash
[[ "$1" == -n ]] && shift; [[ "$1" == true ]] && exit 0
[[ "$1" == -u ]] && shift 2; [[ "$1" == -H ]] && shift
args=(); for a in "$@"; do
  [[ "$a" == PATH=* ]] && a="PATH={BIN}:${a#PATH=}" && a="${a//\/usr\/local\/bin:/}"
  [[ "$a" == AGENT_FABRIC_PATH=* ]] && a="AGENT_FABRIC_PATH={BIN}:${a#AGENT_FABRIC_PATH=}" && a="${a//\/usr\/local\/bin:/}"
  args+=("$a"); done
echo "sudo ${args[*]}" >> "{CALLS}"
has_line "${args[0]}" "{FAULT}" && { echo "fake: ${args[0]} failed (injected)" >&2; exit 1; }
[[ "${args[0]}" == chown ]] && exit 0
# The worker runs the account's commands in a LOGIN shell (bash -lc), which reads /etc/profile and /etc/profile.d: about 25 execs
# each, 1,400 times in this suite, and the host's own files in a suite that owns its environment. The call line above is logged as
# the worker built it; what runs is the same script in a plain shell. The fixture accounts have no profile of their own, so
# nothing a login shell would read here changes an answer. What a real profile does to PATH (Debian's assigns it outright) is
# covered where a real login shell runs: tests/test_provisioning_worker.py and tests/test_new_agent.py.
for ((i = 1; i < ${#args[@]}; i++)); do
  [[ "${args[i-1]}" == bash && "${args[i]}" == -lc ]] && { args[i]=-c; break; }
done
exec "${args[@]}"
''',
    # Never reaches a real sudo; the line it logs is the tripwire the guard case reads.
    "refused-sudo": r'''#!/bin/sh
echo "$*" >> "{SANDBOX}/refused-sudo.log"
echo "sudo: unknown user: refused by the test's stub" >&2
exit 1
''',
    "useradd": r'''#!/usr/bin/env bash
login="${@: -1}"; mkdir -p "{HOMES}/$login"
# The account reaches the operator's repository as GitHub's SSH URL, which the sandbox must never dial: its git config maps that
# URL onto the fixture's bare origin, so the seed's origin stays the real URL and 6c's fetch goes local.
printf '[url "file://{SEQ}/operator-origin.git"]\n\tinsteadOf = git@github.com:BlueTeam-OU/blueteam-fabric.git\n' > "{HOMES}/$login/.gitconfig"
echo "$login" >> "{SEQ}/passwd"; echo "useradd $login" >> "{CALLS}"
''',
    # The subordinate-range allocation records itself and writes the range
    # where the worker reads it back (AGENT_FABRIC_ETC), so the second run
    # finds it and allocates nothing.
    "usermod": r'''#!/usr/bin/env bash
echo "usermod $*" >> "{CALLS}"
login="${@: -1}"; r=""; while [[ $# -gt 0 ]]; do [[ "$1" == --add-subuids ]] && r="$2"; shift; done
[[ -n "$r" ]] && mkdir -p "{SANDBOX}/persist/etc" && printf '%s:%s:%s\n' "$login" "${r%-*}" "$(( ${r#*-} - ${r%-*} + 1 ))" | tee -a "{SANDBOX}/persist/etc/subuid" >> "{SANDBOX}/persist/etc/subgid"
''',
    "loginctl": '#!/usr/bin/env bash\necho "loginctl $*" >> "{CALLS}"\n',
    "getent": r'''#!/usr/bin/env bash
case "$1" in
  passwd) has_line "$2" "{SEQ}/passwd" && echo "$2:x:1000:1000::{HOMES}/$2:/bin/bash" ;;
  group) exit 2 ;;
esac
''',
    "id": r'''#!/usr/bin/env bash
[[ "$1" == -gn ]] && { echo staff; exit 0; }
[[ "$1" == -nG ]] && { echo ""; exit 0; }
exec /usr/bin/id "$@"
''',
    "curl": r'''#!/usr/bin/env bash
echo "curl $*" >> "{CALLS}"
has_line curl "{FAULT}" && exit 22
case "$*" in
  *claude-code-releases/latest*) echo "9.9.9" ;;
  *claude.ai/install.sh*) printf 'v="${1:-9.9.9}"; mkdir -p ~/.local/share/claude/versions ~/.local/bin; printf "#!/bin/sh\\necho %%s-fake\\n" "$v" > ~/.local/share/claude/versions/$v; chmod +x ~/.local/share/claude/versions/$v; ln -sf ~/.local/share/claude/versions/$v ~/.local/bin/claude\n' ;;
  *ori/install.sh*) printf 'mkdir -p ~/.local/bin; printf "#!/bin/sh\\necho ori-0.1-fake\\n" > ~/.local/bin/ori; chmod +x ~/.local/bin/ori\n' ;;
  *) exit 22 ;;
esac
''',
    "ssh-keyscan": '#!/usr/bin/env bash\necho "ssh-keyscan $*" >> "{CALLS}"; '
                   'echo "fake: ssh-keyscan must never be called (the host keys are committed)" >&2; exit 99\n',
    # `gh api -i user` answers the scopes of the operator's token: FAKE_GH_SCOPES is the header's value, NONE leaves
    # the header out, FAIL is a gh that cannot answer; unset, the token carries the signing-key scope.
    "gh": r'''#!/usr/bin/env bash
if [[ "$1" == api && "$2" == -i ]]; then
  case "${FAKE_GH_SCOPES-repo, admin:ssh_signing_key}" in
    FAIL) echo "gh: HTTP 401" >&2; exit 1 ;;
    NONE) printf 'HTTP/2.0 200 OK\r\nContent-Type: application/json\r\n\r\n{}\n' ;;
    *) printf 'HTTP/2.0 200 OK\r\nX-Oauth-Scopes: %s\r\n\r\n{"login":"x"}\n' "${FAKE_GH_SCOPES-repo, admin:ssh_signing_key}" ;;
  esac
  exit 0
fi
echo "gh auth: Logged in to github.com"
''',
    "git": r'''#!/usr/bin/env bash
[[ "$1" == clone ]] && has_line git "{FAULT}" && { echo "fake git: clone failed (injected)" >&2; exit 128; }
exec /usr/bin/git "$@"
''',
    "npm": '#!/usr/bin/env bash\n[[ "$1" == ci ]] && mkdir -p node_modules; exit 0\n',
    "gpg": "#!/usr/bin/env bash\nexit 0\n",
    # The far host is this machine behind a fake ssh.
    "ssh": r'''#!/usr/bin/env bash
printf '%s\n' "$*" >> "{SEQ}/ssh.log"; args=("$@"); PATH="{SEQ}/farbin:$PATH" exec bash -c "${args[-1]}"
''',
}
STORE_ENROLL = r'''#!/usr/bin/env bash
echo "store-enroll $*" >> "{CALLS}"
has_line "store-enroll" "{FAULT}" && { echo "store-enroll: injected failure" >&2; exit 1; }
[[ -f "{SEQ}/enrolled" ]] || echo '[]' > "{SEQ}/enrolled"
'''
# provision answers rows as the real one does: a name the store holds is
# present, any other is written and remembered.
PROVISION = r'''#!/usr/bin/env bash
echo "secrets $*" >> "{CALLS}"
# The parent's Claude templates (fabric-secrets store templates/assign): one
# with a token, one without. assign writes the token into the child's
# store, which the fakes keep in $SEQ/token for the account's sync to apply.
if [[ "$1 $2" == "store templates" ]]; then
  has_line "store templates" "{FAULT}" && { echo "store: injected failure" >&2; exit 1; }
  echo '[{"account": "acct-one", "token_sha256_12": "{FP}"}, {"account": "acct-empty", "token_sha256_12": null}]'; exit 0
fi
if [[ "$1 $2" == "store assign" ]]; then
  has_line "store assign" "{FAULT}" && { echo '[{"login": "'"$4"'", "from": "none", "status": "failed", "reason": "injected"}]'; exit 1; }
  [[ "$3" == acct-one ]] || exit 9
  st=written; [[ "$(cat "{SEQ}/token" 2>/dev/null)" == "{TOKEN}" ]] && st=unchanged
  printf '%s' "{TOKEN}" > "{SEQ}/token"
  echo '[{"login": "'"$4"'", "from": "none", "to": "acct-one", "status": "'"$st"'", "token_sha256_12": "{FP}"}]'; exit 0
fi
[[ "$1" == provision ]] || exit 9
has_line "provision $2" "{FAULT}" && { echo "provision: injected failure" >&2; exit 1; }
case "$2" in identity) names="AGENT_LOGIN AGENT_HOST" ;; share) names="GH_TOKEN SSH_PRIVATE_KEY"; [[ "$4" == --name ]] && names="$5" ;;
  issue-key) [[ "$3" == openrouter ]] && names=OPENROUTER_API_KEY || names=OPENAI_API_KEY ;; esac
python3 - "{SEQ}/enrolled" $names <<'PY'
import json, sys
f, names = sys.argv[1], sys.argv[2:]
have = json.load(open(f))
rows = [{"login": "x", "name": n, "status": "present" if n in have else "written"} for n in names]
json.dump(sorted(set(have) | set(names)), open(f, "w"))
print(json.dumps(rows))
PY
'''
SECRET_STORE = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
if a == ["export-key"]:
    sys.exit(0)
if a[:1] == ["child-bundle"]:
    open("{CALLS}", "a").write("secret_store " + " ".join(a) + "\n")
    if os.path.exists("{FAULT}") and "child-bundle" in open("{FAULT}").read().split("\n"):
        sys.exit("fake: child-bundle failed (injected)")
    print("-----BEGIN AGENT-FABRIC STORE BUNDLE-----\nAAAA\n-----END AGENT-FABRIC STORE BUNDLE-----")
    sys.exit(0)
sys.exit(9)
'''
# The account's own fabric-secrets: its sync answers 3 (a store naming
# another login) when the fault file says account-sync; its calls are kept
# in order; take-bundle must be handed an armored bundle.
ACCOUNT_SECRETS = r'''#!/usr/bin/env bash
echo "$*" >> "{SEQ}/account-calls"
# The real take-bundle reads the store's writers from the account's operator clone (trust.on_main): with none it refuses.
# A human is not seeded (ADR-044: the owner has yet to decide whether it holds an operator tree), so its fixture account is exempt.
[[ "$*" == "store take-bundle" && "$PWD" != */human-* ]] && { git -C projects/blueteam-fabric rev-parse -q --verify refs/remotes/origin/main >/dev/null 2>&1 \
  || { echo "no origin/main to read the store's writers from" >&2; exit 1; }; }
[[ "$*" == "store take-bundle" ]] && { grep -q "BEGIN AGENT-FABRIC STORE BUNDLE" || { echo "no bundle on stdin" >&2; exit 1; }; echo "taken"; exit 0; }
has_line account-sync "{FAULT}" && { echo "fabric-secrets: the store names another login" >&2; exit 3; }
# sync applies the token the store holds, as secrets.env's export line;
# account-token makes it apply another one.
if [[ "$1" == sync && -f "{SEQ}/token" ]]; then
  t="$(cat "{SEQ}/token")"; has_line account-token "{FAULT}" && t="other-token"
  for h in "{HOMES}"/*/; do mkdir -p "$h.config/agent-fabric"; printf "export CLAUDE_CODE_OAUTH_TOKEN='%s'\n" "$t" > "$h.config/agent-fabric/secrets.env"; done
fi
echo "fabric-secrets: OK"
'''


# The sections are independent (each case makes its own login and resets the fakes), so they run as GROUPS, each in a
# process of its own with its own sandbox: the cases are the same, the wall time is the longest group's. 0 is the refusals,
# the dry run and the human logins; 1 and 2 are the whole sequence on the local and on the ssh backend, 3 to 6 the failed steps and
# their re-runs on each (the first five fault points, then the last five).
NGROUPS = 7


def drive() -> int:
    return section_groups.drive(__file__, "test_new_agent_cli", NGROUPS, (1, 2, 3, 4, 5, 6, 0), "NEW_AGENT_CLI_JOBS", 1500)


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] != "--group":
        return drive()
    selected = int(sys.argv[2])
    section_groups.child_setup()

    def _want(group: int) -> bool:
        return group == selected

    fails = 0

    def ok(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    def has(pattern: str, text: str) -> bool:
        return re.search(pattern, text, re.M) is not None

    local = subprocess.run(["hostname", "-s"], stdout=subprocess.PIPE, text=True, check=True, timeout=10).stdout.strip()
    # XDG_STATE_HOME is dropped too: the cases read the state under the sandbox HOME (.local/state), and a caller that sets
    # it (the runner pins it, a session may) moved the roster row and the real account's state with it (j323).
    base = {k: v for k, v in os.environ.items()
            if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "CLAUDE_", "ANTHROPIC_")) and k not in ("GIT_DIR", "XDG_STATE_HOME")}

    with tempfile.TemporaryDirectory() as sandbox:
        def put(path: str, text: str, mode: int = 0o644) -> None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.chmod(path, mode)

        def read(path: str) -> str:
            try:
                with open(path, encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                return ""

        # A fixture fabric: its own role and registry, a fake claude to
        # copy from; a fixture copies the modules of the scripts it copies
        # (ADR-040 §5 rule 5).
        fab = f"{sandbox}/fabric"
        for d in ("runtime/provisioning/secrets", "projects", "runtime/claude-code", "tools/fabric"):
            os.makedirs(f"{fab}/{d}")
        os.makedirs(f"{sandbox}/home/.local/bin")
        # The role the cases ask for, and the registry's projects; the remotes are the fixture's.
        put(os.path.join(roots.role_dir("backend-dev", root=os.path.join(fab, "operator"), environ={}), "charter.md"), "# backend-dev\n")
        write_json(roots.projects_registry(root=os.path.join(fab, "operator"), environ={}), SECRETS_REGISTRY)
        for f in ("new-agent-worker.sh", "github-host-keys"):
            shutil.copy2(f"{HERE}/{f}", f"{fab}/runtime/provisioning/")
        shutil.copytree(f"{ROOT}/runtime/hostexec", f"{fab}/runtime/hostexec", symlinks=True)
        shutil.copytree(f"{HERE}/platform", f"{fab}/runtime/provisioning/platform", symlinks=True)
        shutil.copy(f"{ROOT}/runtime/claude-code/harness.json", f"{fab}/runtime/claude-code/")
        # gh_ledger takes the account's state directory from identity.
        shutil.copy2(f"{ROOT}/runtime/identity.py", f"{fab}/runtime/")
        # hostexec and the worker are shims for their modules (ADR-040 §5 rule 5).
        # launch_record.py (j125) records the first launch's provider with the launcher's own writer
        # (launch_provider_record.py) in the account's state directory (fabric_writes).
        # workingcopy.py: new_agent resolves --project through workingcopy.canonical_project (an old id, j206).
        for f in ("new_agent.py", "project_clone.py", "pin_entry.py", "roots.py", "hostexec.py", "hostworker.py", "fabric_writes.py", "launch_provider_record.py", "gh.py", "gh_ledger.py", "python_pin.py", "workingcopy.py"):
            shutil.copy2(f"{ROOT}/tools/fabric/{f}", f"{fab}/tools/fabric/")
        # prepare asks the host's fabric-python for this pin's build, as CI installs it (ci.yml).
        shutil.copy2(f"{ROOT}/runtime/python.json", f"{fab}/runtime/python.json")
        shutil.copytree(f"{ROOT}/tools/fabric/provisioning", f"{fab}/tools/fabric/provisioning", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(f"{ROOT}/tools/fabric/process.py", f"{fab}/tools/fabric/process.py")   # provisioning/bounded.py re-exports it
        # Step 5 carries the parent's operator origin/main to the account (operator_checkout.py bundle | seed).
        for f in ("operator_checkout.py", "git.py"):
            shutil.copy2(f"{ROOT}/tools/fabric/{f}", f"{fab}/tools/fabric/")
        # provisioning/signing.py reads policies/signing.json through the project's one reader (guards/signing_policy.py).
        os.makedirs(f"{fab}/tools/fabric/guards", exist_ok=True)
        for f in ("__init__.py", "signing_policy.py"):
            shutil.copy2(f"{ROOT}/tools/fabric/guards/{f}", f"{fab}/tools/fabric/guards/")
        # control/upgrade.py is the managed gate's home (ADR-043 rule 6). The fixture's stands in for it: the host is
        # in force unless {fab}/managed-refusal holds a refusal, which a case writes to put it out of force.
        put(f"{fab}/tools/fabric/control/__init__.py", "")
        put(f"{fab}/tools/fabric/control/upgrade.py",
            "import os\nMANAGED_FLOOR = (2, 1, 287)\n\n\ndef managed_refusal(root):\n"
            "    p = os.path.join(root, 'managed-refusal')\n"
            "    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else None\n")
        managed_off = f"{fab}/managed-refusal"
        put(f"{sandbox}/home/.local/bin/claude", "#!/bin/sh\necho fake\n", 0o755)
        # The host registry the orchestrator reads: this host (direct) and a
        # far one reached over a fake ssh that runs the same worker here.
        hosts = f"{sandbox}/hosts.json"
        put(hosts, json.dumps({"version": 1, "hosts": {
            local: {"platform": "fedora-qubes", "ssh": None, "operator": LOGIN, "fabric": fab},
            "far-host": {"platform": "debian", "ssh": "op@far.example", "operator": "op", "fabric": fab}},
            "placement": {"placed-elsewhere": "far-host", "human-here": local, "human-far": "far-host"},
            "kinds": {"human-here": "human", "human-far": "human"}}))
        base["AGENT_FABRIC_HOSTS_REGISTRY"] = hosts
        base["AGENT_FABRIC_PYTHON"] = sys.executable
        # The fixture names its operator: unexported, new_agent reads the login's clone (move-plan step D).
        base["AGENT_FABRIC_OPERATOR"] = f"{fab}/operator"
        shim = f"{fab}/tools/fabric/new_agent.py"

        # The operator's gh is the fake whatever PATH a case gives: never the real one, which would ask GitHub.
        ghbin = f"{sandbox}/ghbin"
        put(f"{ghbin}/gh", FAKES["gh"], 0o755)
        # The dry-run and refusal cases drive the worker with no SUDO of their own, so it resolved `sudo` on PATH and reached the
        # host's real one: a `sudo -n -u zz-fixture-login` line in the host journal per call (j262). This stub answers as sudo does
        # for an account it does not know, which is what the real one said, so no case changes its answer; ghbin is first on PATH,
        # $SUDO names it for the code that takes it from the environment, and the guard below fails a case that reaches another.
        refused_sudo = f"{ghbin}/sudo"
        put(refused_sudo, FAKES["refused-sudo"].replace("{SANDBOX}", sandbox), 0o755)
        base["SUDO"] = refused_sudo

        def real_sudo_reachable(env: dict[str, str]) -> str:
            """What `sudo` would run for this environment, or "" when it is the stub: PATH lookup and $SUDO both."""
            stub = os.path.realpath(refused_sudo)
            found = shutil.which("sudo", path=env.get("PATH", ""))
            for candidate in (env.get("SUDO"), found):
                if candidate and os.path.realpath(candidate) != stub:
                    return candidate
            return ""

        def run(*args: str, **extra: str) -> tuple[int, str]:
            argv = [a for a in with_account(args, ("--no-claude-account",)) if a != "--no-account-flag"]
            env = {**base, "HOME": f"{sandbox}/home", **extra}
            if "PATH" not in extra:
                env["PATH"] = f"{ghbin}:{env.get('PATH', '/usr/bin:/bin')}"
            assert not real_sudo_reachable(env), f"the real sudo is reachable: {real_sudo_reachable(env)}"
            r = subprocess.run([sys.executable, shim, *argv], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
            return r.returncode, r.stdout

        if _want(0):
            print("new-agent: refusals")
            rc, out = run()
            ok("no arguments: usage, exit 2", rc == 2 and has(r"^usage:", out), out)
            rc, out = run("some-login", "no-such-role", "--dry-run")
            ok("an unknown role is refused before anything runs", rc == 1 and "no role 'no-such-role'" in out
                                                                           and "(fabric-role list)" in out and "bin/fabric-role" not in out, out)
            rc, out = run("some-login", "backend-dev", "--project", "not-registered", "--dry-run")
            ok("an unregistered project is refused", rc == 1 and "not in projects/registry.json" in out, out)
            rc, out = run("some-login", "backend-dev", "--bogus", "--dry-run")
            ok("an unknown flag is a usage error", rc == 2, out)
            rc, out = run("placed-elsewhere", "backend-dev", "--host", local, "--dry-run")
            ok("an account placed on another host is not made again here", rc == 1 and "is placed on far-host" in out, out)
            rc, out = run("some-login", "backend-dev", "--host", "nowhere", "--dry-run")
            ok("an unregistered host is refused", rc == 1 and "unknown host 'nowhere'" in out, out)
            rc, out = run("some-login", "backend-dev", "--dry-run", "--no-account-flag")
            ok("no Claude account named: exit 2, both flags named, before anything runs",
               rc == 2 and "--claude-account <slug>" in out and "--no-claude-account" in out and "host" not in out, out)
            rc, out = run("some-login", "backend-dev", "--claude-account", "acct-one", "--no-claude-account", "--dry-run")
            ok("…both named: exit 2", rc == 2 and "--claude-account <slug>" in out, out)
            rc, out = run("some-login", "backend-dev", "--claude-account=Acct;x", "--dry-run")
            ok("…a slug that is not one: exit 2, and the refusal names fabric-accounts bare",
               rc == 2 and "is not an account slug" in out and "; fabric-accounts templates)" in out and "bin/fabric-" not in out, out)
            rc, out = run("some-login", "backend-dev", "--claude-account=", "--dry-run")
            ok("…an empty one is named, not taken for none: exit 2", rc == 2 and "is not an account slug" in out, out)

            print("new-agent: the dry run names every step and touches nothing")
            rc, out = run("zz-fixture-login", "backend-dev", "--project", "gzapp", "--project", "agent-fabric", "--dry-run")
            ok("exits 0", rc == 0, f"rc={rc}\n{out}")
            for step in ("useradd", "chmod 700", "mkdir -p", "curl -fsSL https://claude.ai/install.sh | bash -s -- ",
                         "curl -fsSL https://openrouter.ai/labs/ori/install.sh | bash", "append GitHub's published host keys",
                         "git clone -q 'https://github.com/BlueTeam-OU/agent-fabric.git'", "store_enroll.py zz-fixture-login --host",
                         " --role backend-dev --born-now;",
                         "provision identity, share, issue-key openrouter and openai",
                         "git clone -q 'git@github.com:fixture-org/gzapp.git'", "bootstrap.sh", "fabric-role bind 'backend-dev'"):
                ok(f"plans: {step}", step in out, out)
            ok("…and verifies nothing", "dry run: nothing verified" in out, out)
            ok("…and plans the GitHub signing key, sending nothing", "would: 12. register zz-fixture-login's signing subkey" in out, out)
            ok("a token carrying admin:ssh_signing_key draws no scope notice", "gh token" not in out, out)
            notice = "will NOT register this agent's signing key"
            rc, o = run("zz-fixture-login", "backend-dev", "--dry-run", FAKE_GH_SCOPES="repo, user")
            ok("a token without it: said up front, dry run too, with the fix and the store, and the run goes on",
               rc == 0 and notice in o and "gh auth refresh -h github.com -s admin:ssh_signing_key" in o
               and "as GH_TOKEN" in o and "does not last" in o, f"rc={rc}\n{o}")
            ok("…before anything else is said", o.index(notice) < o.index("host "), o)
            ok("…in one paragraph (one line)", len([l for l in o.splitlines() if "gh token" in l]) == 1, o)
            rc, o = run("zz-fixture-login", "backend-dev", "--dry-run", FAKE_GH_SCOPES="write:ssh_signing_key, repo")
            ok("…a sibling scope is not the scope", rc == 0 and notice in o, o)
            rc, o = run("zz-fixture-login", "backend-dev", "--dry-run", FAKE_GH_SCOPES="NONE")
            ok("a token that states no scopes is unknown, said so, not taken for missing or present",
               rc == 0 and "states no scopes" in o and notice not in o, o)
            rc, o = run("zz-fixture-login", "backend-dev", "--dry-run", FAKE_GH_SCOPES="FAIL")
            ok("a gh that cannot answer is said, and the run goes on", rc == 0 and "scopes could not be read" in o, o)
            rc, o = run("human-here", "--human", "--dry-run", FAKE_GH_SCOPES="repo")
            ok("a human has no step 12: no notice", rc == 0 and "gh token" not in o, o)
            ok("no account was created", subprocess.run(["getent", "passwd", "zz-fixture-login"], stdout=subprocess.DEVNULL,
                                                         timeout=30).returncode != 0)
            ok("a project clone uses the registry's SSH remote", "git@github.com" in out, out)
            ok("no binary is ever copied from another account", not re.search(r"copied|copy from", out, re.I), out)
            ok("the host audit runs first, naming the platform",
               has(r"^new-agent: 0\. [a-z-]*: host tools present", out) or has(r"^new-agent: 0\. [a-z-]*: this", out), out)
            # A PATH with everything the dry run needs except gh: the audit must
            # name gh's Debian package and apt-get.
            nogh = f"{sandbox}/nogh"
            os.makedirs(nogh)
            for tool in ("bash", "python3", "getent", "id", "sudo", "hostname", "readlink", "dirname", "basename", "cut", "grep",
                         "sed", "head", "tail", "tr", "sort", "uniq", "mktemp", "cat", "env", "cp", "mkdir", "rm", "ls", "ln",
                         "chmod", "tee", "wc", "awk", "xargs", "curl", "ssh", "git", "jq", "gpg", "node", "npm", "sha256sum",
                         "stat", "pgrep", "timeout", "flock", "useradd", "usermod", "shred", "install"):
                src = refused_sudo if tool == "sudo" else shutil.which(tool, path=base.get("PATH"))
                if src:
                    os.symlink(src, f"{nogh}/{tool}")
            rc, out_deb = run("zz-fixture-login", "backend-dev", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=nogh)
            ok("the Debian profile names the missing tool's package and apt-get",
               has(r"^new-agent: 0\. debian: this host lacks .*gh.*: sudo apt-get install", out_deb), out_deb)
            # The same PATH with gh and a python3 of 3.11: the host's own python3 is no longer asked its version
            # (ADR-040 rule 1, 2026-11-11), so the run goes on to the account.
            oldpy = f"{sandbox}/oldpy"
            os.makedirs(oldpy)
            for entry in os.listdir(nogh):
                if entry != "python3":
                    os.symlink(os.readlink(f"{nogh}/{entry}"), f"{oldpy}/{entry}")
            for tool in ("gh", "paperkey", "openssl", "bwrap"):
                src = f"{ghbin}/{tool}" if tool in ("gh", "sudo") else shutil.which(tool, path=base.get("PATH"))
                if src and not os.path.exists(f"{oldpy}/{tool}"):
                    os.symlink(src, f"{oldpy}/{tool}")
            real_py = shutil.which("python3", path=base.get("PATH"))
            with open(f"{oldpy}/python3", "w") as fh:
                fh.write("#!/bin/bash\n"
                         'if [[ "$1" == -c && "$2" == *version_info* ]]; then exit 1; fi\n'
                         'if [[ "$1" == -V ]]; then echo "Python 3.11.2"; exit 0; fi\n'
                         f'exec {real_py} "$@"\n')
            os.chmod(f"{oldpy}/python3", 0o755)
            rc, out_old = run("zz-fixture-login", "backend-dev", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=oldpy)
            ok("a host python3 of 3.11 is no floor: the run goes on to the account",
               rc == 0 and "older than" not in out_old and has(r"^new-agent: 1\. ", out_old), out_old)
            # …while the pin missing there stops it, before any account, with the install command (the positive control is above).
            rc, out_nopin = run("zz-fixture-login", "backend-dev", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=oldpy,
                                AGENT_FABRIC_PYTHON_LINK=f"{sandbox}/no-fabric-python")
            ok("fabric-python absent stops the run at the audit, with the install command",
               rc != 0 and "pinned Python is not in place" in out_nopin and "no-fabric-python is absent" in out_nopin
               and "python_pin.py install" in out_nopin and not has(r"^new-agent: 1\. ", out_nopin), out_nopin)
            ok("the host is named, and a missing placement is asked for",
               has(rf"^new-agent: host {re.escape(local)} \(this host\)", out) and 'placement: add "zz-fixture-login"' in out
               and "(fabric-status on the" in out and "bin/fabric-status" not in out,
               out)
            rc, out = run("some-login", "backend-dev", "--claude", "9.9", "--dry-run")
            ok("--claude takes stable, latest or a full version", rc == 2, out)
            rc, out = run("some-login", "backend-dev", "--claude", "1.2.3-x';id;'", "--dry-run")
            ok("--claude with shell characters in its suffix is refused", rc == 2, out)
            rc, out = run("zz-fixture-login", "backend-dev", "--claude", "2.1.282-beta.1", "--dry-run")
            ok("…while a real pre-release suffix still passes", "install.sh | bash -s -- 2.1.282-beta.1" in out, out)
            rc, out = run("zz-fixture-login", "backend-dev", "--claude", "latest", "--dry-run")
            ok("--claude latest reaches the installer", "install.sh | bash -s -- latest" in out, out)
            with open(f"{ROOT}/runtime/claude-code/harness.json", encoding="utf-8") as fh:
                pin = json.load(fh)["claude"]
            rc, out = run("zz-fixture-login", "backend-dev", "--dry-run")
            ok(f"no --claude: the fleet's pinned version ({pin}) reaches the installer",
               has(rf"install\.sh \| bash -s -- {re.escape(pin)}$", out),
               "\n".join(ln for ln in out.split("\n") if "install.sh" in ln))
            put(f"{fab}/runtime/claude-code/harness.json", '{"claude": "2.1.282\'; touch /tmp/pwned; \'"}')
            rc, out = run("zz-fixture-login", "backend-dev", "--dry-run")
            ok("a pin that is not a version is refused before it reaches the installer's command line",
               rc != 0 and "is not a version; nothing installed" in out and "install.sh | bash" not in out, f"rc={rc}\n{out}")
            os.remove(f"{fab}/runtime/claude-code/harness.json")
            rc, out = run("zz-fixture-login", "backend-dev", "--dry-run")
            ok("no pin: latest, and that is said",
               has(r"no readable pin .* the vendor's latest instead", out) and "install.sh | bash -s -- latest" in out, out)
            shutil.copy(f"{ROOT}/runtime/claude-code/harness.json", f"{fab}/runtime/claude-code/")

            print("new-agent: the dry-run cases never reach the host's real sudo")
            stub_env = {**base, "PATH": f"{ghbin}:{base['PATH']}"}
            ok("the guard: the run's environment resolves sudo to the stub", real_sudo_reachable(stub_env) == "", real_sudo_reachable(stub_env))
            real = shutil.which("sudo", path="/usr/bin:/bin")
            ok("…positive control: PATH alone reaches a real sudo, and the guard says so",
               real is None or real_sudo_reachable({**base, "PATH": "/usr/bin:/bin", "SUDO": ""}) == real, str(real))
            ok("…positive control: an absolute /usr/bin/sudo in $SUDO is caught",
               real is None or real_sudo_reachable({**stub_env, "SUDO": real}) == real, str(real))
            ok("…the stub was the sudo the worker called (it recorded its calls)", "-n" in read(f"{sandbox}/refused-sudo.log"),
               read(f"{sandbox}/refused-sudo.log"))

        # ---- the real sequence, against fakes, with a failure injected at
        # each must. useradd makes a sandbox home; getent answers for it;
        # curl "installs" claude and ori from a fixture; git clones from a
        # local bare repository (AGENT_FABRIC_CLONE_URL and a registry
        # pointing at it); a fake store_enroll.py and a fake fabric-secrets
        # record their calls, and the fake provision keeps the names a store
        # holds in $SEQ/enrolled. A fault file names one command the fakes
        # must fail.
        print("new-agent: the real sequence, then a failure at each step")
        with open(f"{ROOT}/runtime/claude-code/harness.json", encoding="utf-8") as fh:
            pin = json.load(fh)["claude"]   # the dry-run section reads it too; the sequence below names it in the closing
        seq = f"{sandbox}/seq"
        bin_, homes, fault, calls = f"{seq}/bin", f"{seq}/home", f"{seq}/fault", f"{seq}/calls"
        os.makedirs(bin_)
        os.makedirs(homes)
        fill = {"{SEQ}": seq, "{BIN}": bin_, "{HOMES}": homes, "{CALLS}": calls, "{FAULT}": fault, "{SANDBOX}": sandbox,
                "{TOKEN}": TOKEN, "{FP}": FP}

        def filled(text: str) -> str:
            for k, v in fill.items():
                text = text.replace(k, v)
            # `grep -qsxF LINE FILE` in a bash fake was one exec per call, thousands in a run: the same question asked in the shell.
            if "has_line " in text:
                # A fake with another interpreter would get "has_line: command not found" and quietly lose its fault injection.
                assert text.startswith("#!/usr/bin/env bash\n"), "has_line is a bash function"
                head, rest = text.split("\n", 1)
                text = head + "\n" + HAS_LINE + rest
            return text
        # The fake host offers the interpreter running this test as python3: /usr/bin/python3 of a CI runner may be any version.
        if not os.path.exists(f"{bin_}/python3"):
            os.symlink(sys.executable, f"{bin_}/python3")
        seq_env = {**base, "PATH": f"{bin_}:/usr/bin:/bin"}

        def sh(*argv: str, cwd: str | None = None) -> None:
            subprocess.run(list(argv), cwd=cwd, env=seq_env, check=True, timeout=60, stdout=subprocess.DEVNULL)
        bare = f"{seq}/fabric.git"
        sh("git", "init", "-q", "--bare", "-b", "main", bare)
        src = f"{seq}/fabric-src"
        put(f"{src}/runtime/claude-code/bootstrap.sh", '#!/usr/bin/env bash\necho "bootstrap: ok"\n', 0o755)
        put(f"{src}/bin/fabric-role", '#!/usr/bin/env bash\ncase "$1" in status) echo "role      (none active)";; '
            'bind) echo "bound. role $2";; esac\n', 0o755)
        put(f"{src}/bin/fabric-secrets", filled(ACCOUNT_SECRETS), 0o755)
        # The carrier steps (7c-7e) as the account's clone would run them: recorded, and the roster row valid only once
        # $SEQ/row-valid exists (the coordinator's countersignature merged).
        put(f"{src}/tools/fabric/provisioning/account_carrier.py", "#!/usr/bin/env python3\nimport sys\n"
            f'open("{seq}/account-calls", "a").write("account_carrier " + " ".join(sys.argv[1:]) + "\\n")\n'
            'print({"install": \'{"status": "installed"}\', "start": \'{"status": "started"}\'}[sys.argv[1]])\n')
        put(f"{src}/bin/gzcoord-carrier", filled('''#!/usr/bin/env bash
echo "gzcoord-carrier $1" >> "{SEQ}/account-calls"
case "$1" in
  render-config) [[ -e "{SEQ}/row-valid" ]] || exit 2;;
  roster-row) [[ -e "{SEQ}/key-unmerged" ]] && { echo "refused: the lineage and identities/keys on origin/main hold no key for agent 01a-fixture" >&2; exit 4; }
              echo '{"agent_id": "01a-fixture", "login": "seq-login", "peer_id": "12D3KooWfixture"}';;
esac
'''), 0o755)
        # systemctl --user, as the account's manager would answer it; the manager's socket is a file under the test's own run dir.
        put(f"{bin_}/systemctl", filled('''#!/usr/bin/env bash
echo "systemctl $*" >> "{SEQ}/account-calls"
'''), 0o755)
        put(f"{src}/runtime/openrouter/launch", '#!/usr/bin/env bash\necho "launch: resolved profile x"\n', 0o755)
        # The account's clone holds the real recorder: step 6b runs it from there, as the account (j125).
        for f in ("provisioning/launch_record.py", "fabric_writes.py", "launch_provider_record.py"):
            os.makedirs(os.path.dirname(f"{src}/tools/fabric/{f}"), exist_ok=True)
            shutil.copy2(f"{ROOT}/tools/fabric/{f}", f"{src}/tools/fabric/{f}")
        for f in ("operator_checkout.py", "git.py"):   # the account's own copy seeds and later fills its operator clone
            shutil.copy2(f"{ROOT}/tools/fabric/{f}", f"{src}/tools/fabric/{f}")
        os.makedirs(f"{src}/runtime", exist_ok=True)
        shutil.copy2(f"{ROOT}/runtime/identity.py", f"{src}/runtime/identity.py")  # fabric_writes.py resolves the state dir through it
        # Step 7b runs the carrier's client-unit installer from the account's clone, which reads its source beside it.
        for f in ("tools/fabric/gzcoord/carrier/install_client.py", "runtime/interweave/client"):
            os.makedirs(os.path.dirname(f"{src}/{f}"), exist_ok=True)
            shutil.copy2(f"{ROOT}/{f}", f"{src}/{f}")
        # Step 7d reads the roster library to name the coordinator's host, from the host's own checkout (the fixture's fabric).
        shutil.copytree(f"{ROOT}/tools/fabric/gzcoord", f"{fab}/tools/fabric/gzcoord", ignore=shutil.ignore_patterns("__pycache__"))
        sh("git", "-C", src, "init", "-q", "-b", "main")
        sh("git", "-C", src, "add", "-A")
        sh("git", "-C", src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-q",
           "-m", "init")
        sh("git", "-C", src, "push", "-q", bare, "HEAD:main")
        demo, demo_src = f"{seq}/demo.git", f"{seq}/demo-src"
        sh("git", "init", "-q", "--bare", "-b", "main", demo)
        put(f"{demo_src}/package-lock.json", "{}")
        sh("git", "-C", demo_src, "init", "-q", "-b", "main")
        sh("git", "-C", demo_src, "add", "-A")
        sh("git", "-C", demo_src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit",
           "-q", "-m", "init")
        sh("git", "-C", demo_src, "push", "-q", demo, "HEAD:main")
        with open(roots.projects_registry(root=os.path.join(fab, "operator"), environ={}), encoding="utf-8") as fh:
            reg = json.load(fh)
        reg["projects"]["demo"] = {"remotes": [demo], "license": "Apache-2.0"}
        # The fabric's SSH remote is the clone URL's repository under another spelling, so that a switch is visible.
        fabric_ssh = f"file://{bare}"
        reg["projects"]["agent-fabric"] = {"remotes": [fabric_ssh], "license": "Apache-2.0"}
        put(roots.projects_registry(root=os.path.join(fab, "operator"), environ={}), json.dumps(reg))
        # The parent's operator clone: a checkout whose origin/main is what step 5 carries to the account. Its origin is the
        # URL the account's seed and 6c use: GitHub's SSH one, which each account's git config maps onto this bare repository.
        operator, operator_origin = f"{fab}/operator", f"{seq}/operator-origin.git"
        sh("git", "init", "-q", "--bare", "-b", "main", operator_origin)
        sh("git", "-C", operator, "init", "-q", "-b", "main")
        sh("git", "-C", operator, "add", "-A")
        sh("git", "-C", operator, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "operator")
        sh("git", "-C", operator, "remote", "add", "origin", operator_origin)
        sh("git", "-C", operator, "push", "-q", "-u", "origin", "main")
        for name, text in FAKES.items():
            put(f"{bin_}/{name}", filled(text), 0o755)
        put(f"{seq}/farbin/hostname", '#!/usr/bin/env bash\n[[ "$1" == -s ]] && { echo far-host; exit 0; }; '
            'exec /usr/bin/hostname "$@"\n', 0o755)
        put(f"{fab}/tools/fabric/store_enroll.py", filled(STORE_ENROLL), 0o755)
        put(f"{fab}/runtime/provisioning/secrets/fabric-secrets", filled(PROVISION), 0o755)
        put(f"{seq}/tools/secret_store.py", filled(SECRET_STORE), 0o755)
        shutil.copy2(f"{seq}/tools/secret_store.py", f"{fab}/tools/fabric/")
        ssh_log = f"{seq}/ssh.log"

        def seq_run(backend: str, *args: str, signing: bool = False) -> tuple[int, str]:
            """The sequence runs have no terminal and no signing key: without --no-signing-key a run of an account that cannot
            sign ends exit 3 (ADR-057 rule 11), which is what `signing=True` reads; every other case is about the other steps."""
            if os.path.exists(calls):
                os.remove(calls)
            h = ["--host", "far-host"] if backend == "ssh" else []
            env = {**seq_env, "SUDO": f"{bin_}/sudo", "SSH": f"{bin_}/ssh", "AGENT_FABRIC_CLONE_URL": bare,
                   "HOME": f"{sandbox}/home", "AGENT_FABRIC_ACCOUNTS_SNAPSHOT": f"{sandbox}/persist/snap",
                   "AGENT_FABRIC_RC_LOCAL_D": f"{sandbox}/persist/rcd", "AGENT_FABRIC_ETC": f"{sandbox}/persist/etc",
                   "AGENT_FABRIC_LOGINCTL": f"{bin_}/loginctl", "AGENT_FABRIC_LEASES": f"{sandbox}/persist/leases",
                   "AGENT_FABRIC_TMPFILES_D": f"{sandbox}/persist/tmpfiles.d", "AGENT_FABRIC_RUN_USER": f"{seq}/run",
                   # A relay nobody answers: nothing of a new account's run may need it.
                   "CLAUDE_BRIDGE_URL": "http://127.0.0.1:9"}
            argv = with_account(args, ("--claude-account", "acct-one"))
            argv = [*argv, *([] if signing else ["--no-signing-key"])]
            r = subprocess.run([sys.executable, shim, *argv, *h], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=600)
            return r.returncode, r.stdout

        def reset_seq() -> None:
            shutil.rmtree(homes, ignore_errors=True)
            put(f"{seq}/row-valid", "")     # the coordinator has countersigned the row, unless a case removes this
            shutil.rmtree(f"{sandbox}/home/.local/state/agent-fabric/new-agent", ignore_errors=True)
            for f in (f"{seq}/passwd", f"{seq}/enrolled", fault, f"{seq}/account-calls", f"{seq}/token",
                      f"{sandbox}/persist/etc/subuid", f"{sandbox}/persist/etc/subgid"):
                if os.path.exists(f):
                    os.remove(f)
            os.makedirs(homes)
            # The account's user manager: a socket at <run user dir>/<uid>/bus, the uid the fake getent gives (1000).
            os.makedirs(f"{seq}/run/1000", exist_ok=True)
            if not os.path.exists(f"{seq}/run/1000/bus"):
                with socket.socket(socket.AF_UNIX) as srv:
                    srv.bind(f"{seq}/run/1000/bus")

        def lines(path: str) -> list[str]:
            return read(path).split("\n")

        def git_out(*args: str) -> str:
            return subprocess.run(["git", *args], env=seq_env, stdout=subprocess.PIPE, text=True, timeout=60).stdout.strip()

        h = f"{homes}/seq-login"
        for backend in ("local", "ssh"):
            seq_group, fault_groups = (1, (3, 5)) if backend == "local" else (2, (4, 6))
            if not any(_want(g) for g in (seq_group, *fault_groups)):
                continue
            put(ssh_log, "")
            reset_seq()
            if _want(seq_group):
                print(f"new-agent: the real sequence on the {backend} backend")
                rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                ok("the whole sequence exits 0", rc == 0, f"rc={rc}\n{out}")
                acc = lines(f"{seq}/account-calls")
                ok("7c-7e: the release installed, the row found valid, agentd enabled, the carrier started — in that order",
                   [ln for ln in acc if re.match(r"^(account_carrier|gzcoord-carrier|systemctl)", ln)]
                   == ["account_carrier install", "gzcoord-carrier render-config",
                       "systemctl --user enable --now agent-fabric-agentd.service", "account_carrier start"], "\n".join(acc))
                ok("…said, and nothing of the relay in the whole run",
                   "7e. agent-fabric-agentd and the carrier's units started" in out and "relay_catchup" not in read(f"{seq}/account-calls")
                   and "relay_catchup" not in read(calls), out)
                # The row is the coordinator's to countersign: not valid yet, the run does every other step, writes the row
                # for the operator, says what to sign and ends 3 — and starts nothing.
                saved_calls, saved_acc = read(calls), read(f"{seq}/account-calls")      # the checks after these runs read the first one's
                os.remove(f"{seq}/row-valid")
                put(f"{seq}/account-calls", "")
                rc3, out3 = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                row = f"{sandbox}/home/.local/state/agent-fabric/new-agent/roster-row-seq-login.json"
                acc = lines(f"{seq}/account-calls")
                ok("7d: a row that is not countersigned: exit 3, the row file written 0644, the command to sign said",
                   rc3 == 3 and os.path.isfile(row) and (os.stat(row).st_mode & 0o777) == 0o644
                   and json.load(open(row, encoding="utf-8"))["login"] == "seq-login"
                   and json.load(open(row, encoding="utf-8")).get("host") == ("far-host" if backend == "ssh" else None)
                   and f"gzcoord-carrier roster-admit {row} --port" in out3 and "open: roster row of seq-login" in out3, f"rc={rc3}\n{out3}")
                ok("…the carrier and agentd are not started, the steps after still ran and the verification passed",
                   not any(ln.startswith("systemctl") or ln == "account_carrier start" for ln in acc)
                   and "10. verification" in out3 and "7e." not in out3, "\n".join(acc) + out3)
                # A new login's first run: its key is not on origin/main yet, so roster-row refuses. The run is open (3),
                # not failed (1), and the steps after 7d, 12 and 11 still ran.
                os.remove(row)
                put(f"{seq}/key-unmerged", "")
                rc5, out5 = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                ok("7d: roster-row refusing (key not on origin/main): exit 3 with its reason, no row file, verification still ran",
                   rc5 == 3 and "roster-row refused for seq-login: refused: the lineage and identities/keys" in out5
                   and not os.path.exists(row) and "10. verification" in out5 and "7e." not in out5, f"rc={rc5}\n{out5}")
                os.remove(f"{seq}/key-unmerged")
                put(f"{seq}/row-valid", "")
                rc4, out4 = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                ok("…and the re-run after the countersignature starts them and exits 0", rc4 == 0 and "7e." in out4, f"rc={rc4}\n{out4}")
                put(calls, saved_calls)
                put(f"{seq}/account-calls", saved_acc)
                client = f"{homes}/seq-login/.local/libexec/interweave/client"
                ok("7b: the carrier's client unit program is in the account's home, executable, said once",
                   os.path.isfile(client) and (os.stat(client).st_mode & 0o777) == 0o755
                   and out.count("7b. carrier client unit program installed") == 1, out)
                ok("6: agent-fabric is no --project, yet its https clone of step 4 is pointed at the registry's remote, said in one line",
                   git_out("-C", f"{homes}/seq-login/projects/agent-fabric", "config", "--get", "remote.origin.url") == fabric_ssh
                   and out.count(f"6. agent-fabric: origin set to {fabric_ssh}") == 1, out)
                ok("step 12 is best effort: a login the lineage does not hold leaves it unregistered, said with the line to run, and the run still exits 0",
                   "12. its signing key was NOT registered on GitHub" in out and "github_signing_key.py add" in out, out)
                where = "far-host" if backend == "ssh" else local
                ok("5: the account keyed on its host, its store filled by the parent, and synced",
                   f"store-enroll seq-login --host {where} --role backend-dev --born-now" in lines(calls)
                   and has(r"^secrets provision identity seq-login --host", read(calls))
                   and has(r"^secrets provision share seq-login", read(calls))
                   and "5. its key made and certified, its store filled and synced" in out, read(calls) + out)
                ok("5: the closing names the recovery copy and the backup by the bare command",
                   f"     fabric-host {where} run --as seq-login -- projects/agent-fabric/bin/fabric-secrets store recovery-copy" in out
                   and "     fabric-secrets store backup" in out and "     bin/fabric-" not in out, out)
                # A new account has no key to pull with: its filled store reaches
                # it as a bundle, then a sync without a pull.
                acc = [ln for ln in lines(f"{seq}/account-calls") if re.match(r"^(store take-bundle|sync)", ln)]
                ok("…its store handed over as a bundle, then synced without a pull",
                   "secret_store child-bundle seq-login" in lines(calls)
                   and acc[:2] == ["store take-bundle", "sync --quiet --no-pull"], read(calls) + read(f"{seq}/account-calls"))
                op = f"{h}/projects/blueteam-fabric"
                ok("5: the operator's origin/main seeded on the account before take-bundle: main checked out, origin the clone URL, and 6c finds it current",
                   git_out("-C", op, "symbolic-ref", "--short", "HEAD") == "main"
                   and git_out("-C", op, "rev-parse", "origin/main") == git_out("-C", f"{fab}/operator", "rev-parse", "origin/main")
                   and git_out("-C", op, "rev-parse", "HEAD") == git_out("-C", op, "rev-parse", "origin/main")
                   and git_out("-C", op, "config", "--get", "remote.origin.url") == "git@github.com:BlueTeam-OU/blueteam-fabric.git"
                   and "operator checkout" in out and "left as it is" not in out, out)
                # No inbox cursor to move: nothing of the relay is asked of a new account (the cutover's W14).
                ok("…and nothing of the relay: no inbox catch-up after the sync",
                   not any("relay_catchup" in ln for ln in lines(f"{seq}/account-calls")) and "relay_catchup" not in out,
                   read(f"{seq}/account-calls"))
                # The Claude account: checked before the account is made, its token
                # written into the child's store after the keys and before the
                # bundle, applied by the first sync, and its fingerprint compared.
                c = lines(calls)
                at = {k: next((i for i, ln in enumerate(c) if ln.startswith(k)), -1) for k in
                      ("secrets store templates --json", "useradd", "secrets provision issue-key openai",
                       "secrets store assign acct-one seq-login --json", "secret_store child-bundle")}
                ok("the Claude account: templates read before useradd; assigned after the keys, before the bundle",
                   -1 not in at.values() and at["secrets store templates --json"] < at["useradd"]
                   and at["secrets provision issue-key openai"] < at["secrets store assign acct-one seq-login --json"]
                   < at["secret_store child-bundle"], f"{at}\n{read(calls)}")
                ok("…the token present in secrets.env after the first sync, its fingerprint compared, and said",
                   f"export CLAUDE_CODE_OAUTH_TOKEN='{TOKEN}'" in read(f"{h}/.config/agent-fabric/secrets.env")
                   and f"Claude account: acct-one, written (token {FP})" in out
                   and f"- Claude account: acct-one (token {FP}), applied" in out and TOKEN not in out, out)
                if backend == "local":
                    # A parent without a store of its own cannot key a child: a
                    # stop, named, before any clone.
                    os.remove(f"{fab}/tools/fabric/secret_store.py")
                    reset_seq()
                    rcns, outns = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok("no parent store: stopped at step 5, named, nothing after it",
                       rcns == 1 and "store_enroll.py --self first" in outns and not has(r"^store-enroll", read(calls))
                       and not os.path.isdir(f"{h}/projects/demo"), outns)
                    shutil.copy2(f"{seq}/tools/secret_store.py", f"{fab}/tools/fabric/")
                    for slug, said in (("no-such", "'no-such' is not a template in this store"),
                                       ("acct-empty", "template acct-empty holds no CLAUDE_CODE_OAUTH_TOKEN yet")):
                        reset_seq()
                        rcu, outu = seq_run(backend, "seq-login", "backend-dev", "--claude-account", slug, "--project", "demo")
                        ok(f"Claude account {slug}: refused before any account is made, nothing after it",
                           rcu == 1 and said in outu and lines(calls)[:-1] == ["secrets store templates --json"]
                           and not os.path.isdir(h), f"rc={rcu}\n{outu}\n{read(calls)}")
                    reset_seq()
                    put(fault, "store templates\n")
                    rcu, outu = seq_run(backend, "seq-login", "backend-dev", "--project", "demo", "--dry-run")
                    ok("…templates that cannot be read refuse, never skip the check, dry run included",
                       rcu == 1 and "templates could not be read" in outu and not has(r"^useradd", read(calls)), outu)
                    reset_seq()
                    rcu, outu = seq_run(backend, "seq-login", "backend-dev", "--project", "demo", "--dry-run")
                    ok("the dry run names the assignment and its fingerprint, and writes nothing",
                       rcu == 0 and f"would: fabric-secrets store assign acct-one seq-login (token {FP})" in outu
                       and not has(r"^secrets store assign", read(calls)), outu)
                    reset_seq()
                    rcu, outu = seq_run(backend, "seq-login", "backend-dev", "--no-claude-account", "--project", "demo")
                    ok("--no-claude-account: nothing assigned, and the closing says so",
                       rcu == 0 and not has(r"^secrets store", read(calls))
                       and "- Claude account: not assigned (--no-claude-account: the broker path only)" in outu,
                       f"rc={rcu}\n{outu}")
                    reset_seq()
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")   # the plain run the next checks read
                ok("the account is persisted: persist_accounts.py through sudo, linger enabled",
                   "persist_accounts.py seq-login" in read(calls) and has(r"^loginctl enable-linger seq-login", read(calls)),
                   "\n".join(ln for ln in lines(calls) if re.search(r"persist|linger", ln, re.I)))
                keys = [ln for ln in read(f"{HERE}/github-host-keys").split("\n") if ln]
                known = [ln for ln in lines(f"{h}/.ssh/known_hosts") if ln.startswith("github.com ")]
                ok("account, binaries, the published host keys (no keyscan), fabric and project clones, enrolment, toolchain all there",
                   os.access(f"{h}/.local/bin/claude", os.X_OK) and os.access(f"{h}/.local/bin/ori", os.X_OK)
                   and os.path.isdir(f"{h}/projects/agent-fabric/.git") and os.path.isdir(f"{h}/projects/demo/.git")
                   and os.path.isdir(f"{h}/projects/demo/node_modules") and len(known) == len(keys)
                   and not has(r"^ssh-keyscan", read(calls)) and has(r"^secrets provision issue-key openrouter seq-login", read(calls))
                   and has(r"^secrets provision issue-key openai seq-login", read(calls)), out + "\n" + read(calls))
                fps = subprocess.run(["ssh-keygen", "-lf", f"{h}/.ssh/known_hosts"], stdout=subprocess.PIPE, text=True,
                                     timeout=60).stdout
                got = sorted(f"{p[1]} {p[3].strip('()')}" for p in (ln.split() for ln in fps.split("\n") if ln) if len(p) >= 4)
                want = sorted(ln for ln in read(f"{HERE}/github-host-keys.fingerprints").split("\n") if ln)
                ok("the account's known_hosts carries exactly the committed fingerprints", got == want, fps)
                ok("chown uses the account's primary group, not the login", "chown seq-login:staff" in read(calls),
                   "\n".join(ln for ln in lines(calls) if "chown" in ln))
                ok("a subordinate uid and gid range is allocated for the new account (rootless podman)",
                   has(r"^usermod --add-subuids 524288-589823 --add-subgids 524288-589823 seq-login", read(calls))
                   and "seq-login:524288:65536" in lines(f"{sandbox}/persist/etc/subuid")
                   and "seq-login:524288:65536" in lines(f"{sandbox}/persist/etc/subgid"), read(f"{sandbox}/persist/etc/subuid"))
                ok("…and the person's list is printed", "new-agent: done" in out, out)
                if backend == "ssh":
                    log = read(ssh_log)
                    ok("ssh: host-check, prepare and finish each went to the far host's worker",
                       "new-agent-worker.sh host-check seq-login" in log and "new-agent-worker.sh prepare seq-login backend-dev" in log
                       and "new-agent-worker.sh finish seq-login backend-dev --clone demo=" in log, log)
                    ok("…and the run says so", has(r"^new-agent: host far-host \(over ssh\)", out), out)
                    ok("…while the store was filled on the coordinator, and only the hand-over and the sync ran on the host",
                       "store-enroll" not in log and "fabric-secrets provision" not in log
                       and "fabric-secrets store take-bundle" in log and "fabric-secrets sync" in log, log)
                else:
                    ok("local: ssh never called", not read(ssh_log), read(ssh_log))
                rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                ok("a second run skips every step already true",
                   "1. account seq-login exists" in out and f"2. claude {pin} present" in out and "OpenRouter key: 1 present" in out
                   and not has(r"^useradd", read(calls)) and not has(r"^usermod --add-subuids", read(calls))
                   and "subuid/subgid: 524288:65536" in out and "origin set to" not in out, out)
                put(managed_off, "the managed settings (ADR-043 rules 1-2) are drifted on this host")
                rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                os.remove(managed_off)
                ok("…also on a host not in force: a claude already present installs nothing, so nothing is gated",
                   rc == 0 and f"2. claude {pin} present" in out and "drifted" not in out, f"rc={rc}\n{out}")
                if backend == "local":
                    # Step 4: a fabric clone already there is brought to
                    # origin/main, never left old (bootstrap and the launcher run
                    # from it), and one off main is refused rather than moved.
                    sh("git", "-C", src, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit",
                       "-q", "--allow-empty", "-m", "newer")
                    sh("git", "-C", src, "push", "-q", bare, "HEAD:main")
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok("an account's fabric clone behind origin/main is fast-forwarded, and that is said",
                       rc == 0 and git_out("-C", f"{h}/projects/agent-fabric", "rev-parse", "HEAD")
                       == git_out("--git-dir", bare, "rev-parse", "main") and "4. ~/projects/agent-fabric at origin/main" in out,
                       f"rc={rc}\n{out}")
                    sh("git", "-C", f"{h}/projects/agent-fabric", "checkout", "-q", "-b", "elsewhere")
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok("…and one off main is refused, named, nothing after it",
                       rc == 1 and "agent-fabric is on elsewhere, not main" in out and "7. bootstrap run" not in out,
                       f"rc={rc}\n{out}")
                    sh("git", "-C", f"{h}/projects/agent-fabric", "checkout", "-q", "main")
                    # On main but ahead: pull --ff-only exits 0 there, so only a
                    # count of what origin/main lacks refuses it (review of #80).
                    sh("git", "-C", f"{h}/projects/agent-fabric", "-c", "user.name=t", "-c", "user.email=t@t", "-c",
                       "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "local")
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok("…and one with local commits is refused, counted, nothing after it",
                       rc == 1 and "agent-fabric has 1 commit(s) not on origin/main" in out and "7. bootstrap run" not in out,
                       f"rc={rc}\n{out}")
                    sh("git", "-C", f"{h}/projects/agent-fabric", "reset", "-q", "--hard", "origin/main")
                    # ADR-043 rule 6: a new account's install past the floor asks the managed gate, as an upgrade does.
                    reset_seq()
                    put(managed_off, "the managed settings (ADR-043 rules 1-2) are drifted on this host")
                    rcd, outd = seq_run(backend, "seq-login", "backend-dev", "--project", "demo", "--dry-run")
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    os.remove(managed_off)
                    ok("a dry run on a host not in force says the install would be refused, and plans the rest",
                       rcd == 0 and f"would refuse: claude {pin}: the managed settings" in outd and "bootstrap.sh" in outd,
                       f"rc={rcd}\n{outd}")
                    ok("…and the real run stops at step 2, named, nothing installed and nothing after it",
                       rc == 1 and f"step failed: claude {pin} for seq-login: the managed settings" in out
                       and not os.path.exists(f"{h}/.local/bin/claude") and "4. " not in out, f"rc={rc}\n{out}")

            # The fault points are independent of the sequence and of each other (each resets the fakes), so they run as groups
            # of their own, half of them in each: the wall time of a loaded host is the longest group's.
            fault_names = ("useradd", "git", "store-enroll", "provision share", "provision issue-key", "store assign",
                           "child-bundle", "account-sync", "account-token", "curl")
            for half, group in enumerate(fault_groups):
                if not _want(group):
                    continue
                print(f"new-agent: failed steps, then the re-run, on the {backend} backend ({half + 1}/2)")
                for fault_name in (fault_names[:len(fault_names) // 2], fault_names[len(fault_names) // 2:])[half]:
                    reset_seq()
                    put(fault, fault_name + "\n")
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok(f"a failed '{fault_name}' stops the script, named, before the closing list",
                       rc == 1 and "step failed" in out and "new-agent: done" not in out, f"rc={rc}\n{out}")
                    c = read(calls)
                    if fault_name == "useradd":
                        ok("…and nothing after useradd ran", not os.path.isdir(h) and not has(r"^(curl|store-enroll)", c), c)
                    elif fault_name == "curl":
                        ok("…and nothing after the installer ran", not has(r"^(store-enroll|ssh-keyscan)", c), c)
                    elif fault_name == "store-enroll":
                        ok("…and no clone, nothing provisioned after a failed enrolment",
                           not has(r"^secrets provision", c) and not os.path.isdir(f"{h}/projects/demo"), c)
                    elif fault_name == "provision share":
                        ok("…and no key minted, no clone after a failed share",
                           not has(r"^secrets provision issue-key", c) and not os.path.isdir(f"{h}/projects/demo"), c)
                    elif fault_name == "provision issue-key":
                        ok("…and no clone after a failed key", not os.path.isdir(f"{h}/projects/demo"), c)
                    elif fault_name == "child-bundle":
                        ok("…and no sync, no clone after a failed hand-over",
                           "its store did not reach seq-login as a bundle" in out
                           and not has(r"^sync", read(f"{seq}/account-calls")) and not os.path.isdir(f"{h}/projects/demo"),
                           out + read(f"{seq}/account-calls"))
                    elif fault_name == "store assign":
                        ok("…named with the store's reason, and no hand-over, no clone after a failed assignment",
                           "fabric-secrets store assign acct-one seq-login: injected" in out
                           and "secret_store child-bundle" not in c and not os.path.isdir(f"{h}/projects/demo"), out + c)
                    elif fault_name == "account-token":
                        ok("…an applied token other than the template's fails the verification, by fingerprint only",
                           f"CLAUDE_CODE_OAUTH_TOKEN not applied (expected {FP}; token " in out
                           and "is NOT applied" in out and "other-token" not in out and TOKEN not in out, out)
                    elif fault_name == "account-sync":
                        ok("…and a sync that exits 3 is named with its code, no clone after it",
                           "fabric-secrets sync as seq-login (exit 3)" in out and not os.path.isdir(f"{h}/projects/demo"), out)
                    os.remove(fault)
                    rc, out = seq_run(backend, "seq-login", "backend-dev", "--project", "demo")
                    ok(f"…and the re-run after '{fault_name}' converges",
                       rc == 0 and os.path.isdir(f"{h}/projects/demo/node_modules"), f"rc={rc}\n{out}\n{read(calls)}")

        # ---- a human login (ADR-044): the account, its key, store and relay
        # credential, its fabric clone; nothing of a session, on both backends.
        if _want(0):
            rc, out = run("human-here", "--human", "--dry-run")
            ok("a human's dry run: the account and the fabric clone, no installer, no bootstrap, no role",
               rc == 0 and "useradd" in out and "git clone -q 'https://github.com/BlueTeam-OU/agent-fabric.git'" in out
               and "install.sh" not in out and "bootstrap.sh" not in out and "fabric-role bind" not in out
               and "8. role" not in out, f"rc={rc}\n{out}")
            # The operator's tools (kitty) are a warning for the operator's login only; PATH has every tool of the
            # contract, and no kitty, so the host-tool line itself stays clean in both runs.
            full = f"{sandbox}/nokitty"
            os.makedirs(full)
            for tool in ("bash", "python3", "getent", "id", "sudo", "hostname", "readlink", "dirname", "basename", "cut", "grep",
                         "sed", "head", "tail", "tr", "sort", "uniq", "mktemp", "cat", "env", "cp", "mkdir", "rm", "ls", "ln",
                         "chmod", "tee", "wc", "awk", "xargs", "curl", "ssh", "git", "jq", "gpg", "node", "npm", "sha256sum",
                         "stat", "pgrep", "timeout", "flock", "useradd", "usermod", "shred", "install", "gh", "paperkey", "openssl", "bwrap",
                         "cmp"):
                # gh is the fake, never the host's: the role dry run runs it (github_signing_key), and a real one would ask GitHub.
                src = f"{ghbin}/{tool}" if tool in ("gh", "sudo") else shutil.which(tool, path=base.get("PATH"))
                if src:
                    os.symlink(src, f"{full}/{tool}")
                elif tool in ("paperkey", "openssl", "bwrap"):
                    # Contract tools only the audit looks for: a host without one (AlmaLinux has no paperkey package) would
                    # otherwise fail the "host tools present" control below for a reason that is not bwrap.
                    with open(f"{full}/{tool}", "w") as fh:
                        fh.write("#!/bin/sh\nexit 0\n")
                    os.chmod(f"{full}/{tool}", 0o755)
            rc_h, out_h = run("human-here", "--human", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=full)
            rc_r, out_r = run("zz-fixture-login", "backend-dev", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=full)
            ok("a missing operator tool is a warning on the operator's login, and the run goes on",
               rc_h == 0 and has(r"^new-agent: 0\. debian: warning: the operator's desktop lacks kitty", out_h)
               and has(r"^new-agent: 1\. ", out_h), f"rc={rc_h}\n{out_h}")
            ok("…and is not said to a role account (positive control: its host audit ran)",
               has(r"^new-agent: 0\. debian: ", out_r) and "operator's desktop" not in out_r, out_r)
            # review_check's sandbox needs bwrap (ADR-065 rule 3): the contract names it, and its Debian package is bubblewrap.
            # The positive control is the clean run above: the same PATH with bwrap is not told to lack anything.
            ok("with bwrap on PATH the host-tool line is clean", has(r"^new-agent: 0\. debian: host tools present", out_r), out_r)
            nobwrap = f"{sandbox}/nobwrap"
            os.makedirs(nobwrap)
            for entry in os.listdir(full):
                if entry != "bwrap":
                    os.symlink(f"{full}/{entry}", f"{nobwrap}/{entry}")
            rc, out_nb = run("zz-fixture-login", "backend-dev", "--dry-run", AGENT_FABRIC_PLATFORM="debian", PATH=nobwrap)
            ok("a host without bwrap is told at provisioning, with the package to install",
               has(r"^new-agent: 0\. debian: this host lacks .*bubblewrap.*: sudo apt-get install .*bubblewrap", out_nb), out_nb)
            rc, out = run("human-here", "backend-dev", "--no-claude-account", "--dry-run")
            ok("an agent's run on a login placed as a human is refused", rc == 1 and "human-here is a human login" in out, out)
            rc, out = run("zz-fixture-login", "--human", "--dry-run")
            ok("--human for a login not placed as one is refused, nothing made",
               rc == 1 and "is not placed as a human" in out and "useradd" not in out, out)
        for backend, login in (("local", "human-here"), ("ssh", "human-far")):
            if not _want(0):
                continue
            print(f"new-agent: a human login on the {backend} backend")
            put(ssh_log, "")
            reset_seq()
            hh = f"{homes}/{login}"
            rc, out = seq_run(backend, login, "--human")
            c, acc = read(calls), lines(f"{seq}/account-calls")
            ok("the whole sequence exits 0, said as a human's", rc == 0 and "a human (ADR-044)" in out
               and "10. verification" in out and "new-agent: done." in out, f"rc={rc}\n{out}")
            ok("…the account made, its fabric cloned; no claude, ori, ~/.claude, ~/.ssh or ~/.config/gh",
               has(rf"^useradd {login}$", c) and os.path.isdir(f"{hh}/projects/agent-fabric/.git")
               and not os.path.exists(f"{hh}/.local/bin/claude") and not os.path.exists(f"{hh}/.local/bin/ori")
               and not os.path.exists(f"{hh}/.claude") and not os.path.exists(f"{hh}/.ssh") and not os.path.exists(f"{hh}/.config/gh")
               and not has(r"^curl", c), f"{out}\n{c}")
            ok("…its key and store: identity and the relay credential only, no template, assignment or issued key",
               has(rf"^store-enroll {login} --host", c) and has(rf"^secrets provision identity {login} --host", c)
               and has(rf"^secrets provision share {login} --name CLAUDE_BRIDGE_AUTH_TOKEN$", c)
               and not has(r"^secrets (provision issue-key|store templates|store assign)", c), c)
            ok("…its store handed over and synced as itself, no inbox catch-up",
               acc[:2] == ["store take-bundle", "sync --quiet --no-pull"] and not any("relay_catchup" in ln for ln in acc), "\n".join(acc))
            ok("…no bootstrap, no role bound, no toolchain; verified as a human, its person's list named",
               "7. bootstrap run" not in out and "8. role" not in out and "9. " not in out
               and "nothing of a session" in out and "status" in acc and "Fleet Deck, run as " + login in out
               and "moveto's sudo grant" in out, out)
            if backend == "ssh":
                log = read(ssh_log)
                ok("ssh: prepare and finish went to the far host's worker with --human",
                   f"new-agent-worker.sh prepare {login} --human" in log and f"new-agent-worker.sh finish {login} --human" in log,
                   log)
            rc, out = seq_run(backend, login, "--human")
            ok("a second run converges", rc == 0 and f"1. account {login} exists" in out and not has(r"^useradd", read(calls)),
               f"rc={rc}\n{out}")
            os.makedirs(f"{hh}/.claude/agents")
            rc, out = seq_run(backend, login, "--human")
            ok("…and a human holding an agent's files fails its verification, naming them",
               rc == 1 and "a session's pieces" in out and ".claude/agents" in out and "NOT done" in out, f"rc={rc}\n{out}")
            shutil.rmtree(f"{hh}/.claude")
            put(fault, "provision share\n")
            rc, out = seq_run(backend, login, "--human")
            ok("…a failed share stops it before the hand-over, named", rc == 1 and "step failed" in out
               and "new-agent: done" not in out, f"rc={rc}\n{out}")
            os.remove(fault)

    print(f"group {selected}: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
