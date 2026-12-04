#!/usr/bin/env python3
"""tools/fabric/tools_check.py — the tools a managed project needs, checked
on this account, behind bin/fabric-tools.

    fabric-tools [--project P | --all] [--role R] [--json]
    fabric-tools --install TOOL [--json]

Each project in projects/registry.json may list `tools`: a name, the
command that proves the tool is there (`proof`), the version it expects,
why the project needs it, where it lives (`host` or `account`), and,
for a tool only some roles need, `roles`. A tool marked `optional` is
reported but never makes the check fail.

The fabric took the Doppler CLI from every account once, believing it
was only the fabric's own, when a project still used it (the owner,
2026-10-07). A project's tools are declared here so that nothing the
fabric does can take one away unsaid, and so an account can be told
what it lacks before a session finds out.

The project is the working copy's (`--project` names one, `--all` every
project); the role is the account's bound role (`--role` names one).
Each proof runs with a timeout, its first output line kept as what was
found; nothing it prints is otherwise reported.

`--install TOOL` installs an `account` tool whose registry entry carries
an `install` pin into this account's ~/.local/bin (a tree pin: its tree
under ~/.local/lib/agent-fabric-tools/<tool>/<version>/, with
~/.local/bin/<tool> a link into it), only on an account with
a working copy of a project that declares it for the bound role (tools_install.py has the
whole account; a `rustup-target` tool is proved by its target being listed, not by its proof's exit status). Its exit codes: 0 current, installed or skipped; 1 failed;
2 refused.

Exit codes: 0 every required tool is there; 1 a required tool is
missing or its proof failed; 2 a bad argument or registry.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FABRIC = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(FABRIC, "runtime"))
import workingcopy  # noqa: E402

PROOF_TIMEOUT_S = 15
WHERE = ("host", "account")


def registry() -> dict:
    return workingcopy.load_registry()


def bound_role() -> str | None:
    try:
        import identity
        return identity.binding_record(identity.current_agent()).role
    except (Exception, SystemExit):  # noqa: BLE001 - no binding (or another host's) is no role, not a failure
        return None


def prove(proof: str, env: dict[str, str] | None = None) -> tuple[str, str]:
    """('ok', first line), ('missing', why), ('timeout', why) or ('failed', why).
    A timeout is its own state: a proof that is slow under load (every account
    proving at once after a reboot) says nothing about the tool, and a session
    that read "failed" reported the tool missing. The status says to rerun the check; it is not a
    verdict on the tool (fabric-tools --install still treats any status but ok as absent)."""
    status, said, _ = prove_output(proof, env)
    return status, said


def prove_output(proof: str, env: dict[str, str] | None = None) -> tuple[str, str, str]:
    """prove(), and the proof's whole stdout as a third value ('' unless the status is ok): a proof that
    must find a line in a list (a rustup target) cannot be judged from the first line."""
    try:
        argv = shlex.split(proof)
    except ValueError as e:
        return "failed", f"proof is not a command line ({e})", ""
    # A proof that names a toolchain the account lacks (`cargo +1.98.1 ndk --version`) would make rustup
    # download it, and the bound below would kill that halfway: a toolchain directory with no manifest, which
    # then fails the install itself (found on the first live run of a cargo pin). Off, the proof just fails.
    run_env = {**(os.environ if env is None else env), "RUSTUP_AUTO_INSTALL": "0"}
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=PROOF_TIMEOUT_S, stdin=subprocess.DEVNULL,
                           env=run_env)
    except FileNotFoundError:
        return "missing", f"{argv[0]} not found", ""
    except subprocess.TimeoutExpired:
        return "timeout", f"not answered in {PROOF_TIMEOUT_S} s, rerun fabric-tools", ""
    except OSError as e:
        return "failed", f"{argv[0]}: {e.strerror or e}", ""
    first = next((ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.strip()), "")
    if r.returncode != 0:
        return "failed", f"exit {r.returncode}" + (f": {first[:120]}" if first else ""), ""
    return "ok", first[:120], r.stdout


def is_target_pin(tool: dict) -> bool:
    pin = tool.get("install")
    return tool.get("where") == "account" and isinstance(pin, dict) and pin.get("kind") == "rustup-target"


def target_verdict(tool: dict, home: str) -> tuple[str, str]:
    """A rustup-target tool is there when its target is a line of `rustup target list --installed --toolchain
    <t>`: that command exits 0 for a toolchain with no such target, so the exit status alone would report an
    account that cannot build as complete. The list is run by tools_install.target_proves, as --install runs it
    (the account's own rustup and homes), so the check and the install cannot disagree about one account; a
    registry proof that is not that list, or a pin that names no plain target, proves nothing and is not "ok"."""
    import tools_install  # here, not at the top: tools_install imports this module
    pin = tool["install"]
    bad = tools_install.check_pin(pin)
    if bad:
        return "failed", bad
    if tool.get("proof") != tools_install.target_proof(pin):
        return "failed", f"the proof is not {tools_install.target_proof(pin)!r}, the list the pin is proved by"
    return tools_install.target_proves(pin, home)


def tree_incomplete(tool: dict, home: str) -> bool:
    """A tool pinned as a tree whose ~/.local/bin entry is not that whole tree.
    Its proof alone cannot tell: the single-file Codex 0.162.1 printed the
    pinned version and ran no command (2026-10-12)."""
    import tools_install  # here, not at the top: tools_install imports this module
    pin = tool.get("install")
    if tool.get("where") != "account" or not isinstance(pin, dict) or not tools_install.is_tree(pin):
        return False
    if tools_install.check_pin(pin) is not None:
        return False  # a pin that cannot be acted on is --install's to refuse, not the check's to judge
    return not tools_install.tree_in_place(home, tool["name"], pin)


def check(projects: list[str], role: str | None, reg: dict, home: str | None = None) -> list[dict]:
    home = os.path.expanduser("~") if home is None else home
    rows = []
    for pid in projects:
        for tool in (reg.get("projects", {}).get(pid, {}).get("tools") or []):
            roles = tool.get("roles")
            if roles and role not in roles:
                continue
            if is_target_pin(tool):
                # The same proof, run the same way, as --install's: not the registry's proof in the caller's environment.
                status, found = target_verdict(tool, home)
            else:
                status, found = prove(tool["proof"])
            if status == "ok" and tree_incomplete(tool, home):
                status = "incomplete"
                found = (f"{found} — ~/.local/bin/{tool['name']} is not the pinned tree; "
                         f"fabric-tools --install {tool['name']}")
            rows.append({"project": pid, "name": tool["name"], "status": status, "found": found,
                         "version": tool.get("version", ""), "where": tool.get("where", ""),
                         "optional": bool(tool.get("optional")), "why": tool.get("why", "")})
    return rows


def main(argv: list[str]) -> int:
    project, every, role, as_json, install_tool = None, False, None, False, None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--project" and args:
            project = args.pop(0)
        elif a == "--all":
            every = True
        elif a == "--role" and args:
            role = args.pop(0)
        elif a == "--json":
            as_json = True
        elif a == "--install" and args:
            install_tool = args.pop(0)
        elif a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        else:
            print(f"fabric-tools: unexpected argument: {a}", file=sys.stderr)
            return 2
    reg = registry()
    if install_tool is not None:
        if project or every or role:
            print("fabric-tools: --install goes with --json only", file=sys.stderr)
            return 2
        import tools_install
        try:
            # Armed inside the try, and the verdict printed inside it: a
            # SIGTERM in the gaps around install() is still exit 143.
            tools_install.exit_on_sigterm()
            verdict = tools_install.install(install_tool, reg=reg, home=os.path.expanduser("~"), role=bound_role())
            if as_json:
                print(json.dumps(verdict, indent=2))
            else:
                print(f"fabric-tools: {install_tool} {verdict['status']}"
                      + "".join(f"  {verdict[k]}" for k in ("version", "path", "reason") if verdict.get(k)))
        except tools_install.Terminated as t:
            print(f"fabric-tools: {install_tool} install stopped by SIGTERM", file=sys.stderr)
            return t.code
        return {"failed": 1, "refused": 2}.get(verdict["status"], 0)
    known = reg.get("projects", {})
    if every:
        projects = sorted(known)
    elif project:
        project = workingcopy.canonical_project(project, reg) or project
        if project not in known:
            print(f"fabric-tools: {project} is not a project of projects/registry.json", file=sys.stderr)
            return 2
        projects = [project]
    else:
        here = workingcopy.resolve(os.getcwd(), reg).get("project")
        if not here:
            print("fabric-tools: this directory is no managed project's working copy (--project or --all)",
                  file=sys.stderr)
            return 2
        projects = [here]
    rows = check(projects, role if role is not None else bound_role(), reg)
    bad = [r for r in rows if r["status"] != "ok" and not r["optional"]]
    if as_json:
        print(json.dumps({"projects": projects, "tools": rows, "ok": not bad}, indent=2))
    else:
        if not rows:
            print(f"fabric-tools: {', '.join(projects)} declares no tools")
        for r in rows:
            mark = "ok" if r["status"] == "ok" else ("optional, " if r["optional"] else "") + r["status"]
            print(f"  {r['project']:<14} {r['name']:<16} {mark:<18} {r['found'] or ''}"
                  + ("" if r["status"] == "ok" else f"  (needs {r['version']}, {r['where']}: {r['why']})"))
    return 1 if bad else 0


def entry(argv: list[str]) -> int:
    """main(), with the one SIGTERM that lands outside its own try (on its
    return path, say) still the exit status 143. Later signals are ignored
    by the handler, so none can reach here."""
    import tools_install
    try:
        return main(argv)
    except tools_install.Terminated as t:
        return t.code


if __name__ == "__main__":
    sys.exit(entry(sys.argv[1:]))
