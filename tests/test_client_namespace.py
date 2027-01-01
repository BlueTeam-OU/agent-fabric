#!/usr/bin/env python3
"""ADR-038 rule 10's client namespace on the agent-store side (docs/split/company-stores.md §Terms "Client names", §Sync,
§Use; agent-fabric ADR-076 slice 1): the parent's `store put --client` writes client/<client>/<NAME>.gpg beside env/,
the child takes it verified, sync writes it to ~/.config/agent-fabric/clients/<client>.env (0600) and never to
secrets.env or env.sh, status lists it by client and reports by path what it does not recognise, and fabric-secret-run
gives it only in a working copy that resolves to that client.

A parent and a child, each a scratch home with its own keyring (never $HOME/.gnupg: tests/test_secret_store.py says
why), a bare remote and a scratch operator repository whose origin/main stands for the merged identities/ and
projects/clients.json. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "fabric", "secret_store.py")
SYNC = os.path.join(ROOT, "tools", "fabric", "secrets_sync.py")
RUN = os.path.join(ROOT, "bin", "fabric-secret-run")
sys.path.insert(0, os.path.dirname(TOOL))
import secret_store  # noqa: E402 — the id helpers, beside the CLI under test
from git_env import scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import FIXTURE_CLIENT, write_secrets_instance  # noqa: E402
scrub_process_env()

CANARY = "canary-client-91c\nsecond line, 'quoted' $NOT `x`"
CLIENT = FIXTURE_CLIENT     # the one client projects/clients.json lists in the fixture


def main() -> int:
    fails = 0
    seen: list[str] = []    # every stream and argv the suite touched, searched for the canary at the end

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    tmp = tempfile.mkdtemp(prefix="client-namespace-")
    gnupgs = []
    try:
        fabric = os.path.join(tmp, "fabric")
        os.makedirs(os.path.join(fabric, "identities", "keys"))
        os.makedirs(os.path.join(fabric, "projects"))
        write_secrets_instance(fabric)

        def role(name: str) -> dict:
            h, g = os.path.join(tmp, name), os.path.join(tmp, f"{name}-gnupg")
            os.makedirs(h)
            os.makedirs(g, mode=0o700)
            gnupgs.append(g)
            return {**{k: v for k, v in os.environ.items() if not k.startswith(("AGENT_FABRIC_", "GITHUB_", "CLAUDE", "GIT_"))},
                    "HOME": h, "GNUPGHOME": g, "AGENT_FABRIC_ROOT": fabric, "AGENT_FABRIC_OPERATOR": fabric,
                    "AGENT_FABRIC_SECRET_STORE": os.path.join(h, "store"), "GIT_CONFIG_GLOBAL": os.path.join(h, ".gitconfig"),
                    "GIT_CONFIG_NOSYSTEM": "1", "AGENT_FABRIC_PYTHON": sys.executable}

        fixture = role("fixture")
        fab_git = ["git", "-C", fabric, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", "-b", "main", fabric], check=True, env=fixture)

        def publish() -> None:
            for a in (["add", "-A"], ["commit", "-q", "--allow-empty", "-m", "operator"],
                      ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(fab_git + a, check=True, capture_output=True, env=fixture)
        remote = os.path.join(tmp, "child-remote.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True, env=fixture)
        parent, child = role("parent"), role("child")

        def run(env: dict, *args: str, stdin: str | None = None, cmd: list[str] | None = None,
                cwd: str | None = None) -> subprocess.CompletedProcess:
            p = subprocess.run([*(cmd or [sys.executable, TOOL]), *args], env=env, input=stdin, cwd=cwd or tmp,
                               capture_output=True, text=True)
            seen.extend([p.stdout, p.stderr, " ".join(args)])
            return p

        def git(env: dict, repo: str, *args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", repo, *args], env=env, capture_output=True, text=True)

        def sync(env: dict, *args: str) -> subprocess.CompletedProcess:
            p = subprocess.run([sys.executable, SYNC, "sync", *args], env=env, capture_output=True, text=True)
            seen.extend([p.stdout, p.stderr])
            return p

        def status(env: dict, *args: str) -> subprocess.CompletedProcess:
            p = subprocess.run([sys.executable, SYNC, "status", *args], env=env, capture_output=True, text=True)
            seen.extend([p.stdout, p.stderr])
            return p

        PID = secret_store.mint_agent_id(secret_store.born_ms_of("2026-01-14 21:27:33 +0100"))
        KID = secret_store.mint_agent_id(secret_store.born_ms_of("now"))
        cstore = child["AGENT_FABRIC_SECRET_STORE"]
        mirror = os.path.join(tmp, "parent", ".local", "share", "agent-fabric", "children", KID)
        cfg = os.path.join(tmp, "child", ".config", "agent-fabric")
        me = pwd.getpwuid(os.getuid()).pw_name

        run(parent, "init", "--agent-id", PID)
        run(parent, "certify", "--root")
        publish()
        run(child, "init", "--agent-id", KID, "--remote", remote)
        cfpr = open(os.path.join(cstore, ".gpg-id")).read().split()[0]
        git(child, cstore, "push", "-q", "origin", "HEAD:main")
        exported = os.path.join(tmp, "child.asc")
        with open(exported, "w") as fh:
            subprocess.run(["gpg", "--armor", "--export", cfpr], env=child, check=True, stdout=fh)
        run(parent, "certify", "kid", exported)
        publish()
        subprocess.run(["git", "clone", "-q", remote, mirror], check=True, env=parent, capture_output=True)
        run(parent, "trust-base", "--store", mirror)
        for name, value in (("AGENT_LOGIN", me), ("AGENT_HOST", "h"), ("OPENROUTER_API_KEY", "k"),
                            ("CLAUDE_BRIDGE_AUTH_TOKEN", "b"), ("GH_TOKEN", "g"), ("GIT_USER_NAME", "n"), ("GIT_USER_EMAIL", "e@x"),
                            ("GIT_SIGNING_KEY", cfpr), ("GIT_GPG_PROGRAM", "gpg"),
                            ("SSH_PRIVATE_KEY", "private"), ("SSH_PUBLIC_KEY", "public")):
            run(child, "set", name, "--managed", stdin=value)
        p = sync(child)
        check("control: a complete store syncs, and with no client entry writes no clients/ directory",
              p.returncode == 0 and not os.path.exists(os.path.join(cfg, "clients")), p.stdout + p.stderr)

        print("put --client: the parent writes a client's credential beside env/")
        p = run(parent, "put", "kid", "ACME_TOKEN", "--client", CLIENT, stdin=CANARY)
        check("put --client: written, named by its store path, no value", p.returncode == 0
              and f"kid client/{CLIENT}/ACME_TOKEN: written" in p.stdout, p.stdout + p.stderr)
        entry = os.path.join(mirror, "client", CLIENT, "ACME_TOKEN.gpg")
        check("…as client/<client>/<NAME>.gpg in the child's mirror, in one commit whose message names the path, never env/",
              os.path.isfile(entry) and not os.path.exists(os.path.join(mirror, "env", "ACME_TOKEN.gpg"))
              and git(parent, mirror, "log", "-1", "--format=%s").stdout.strip() == f"parent {me}: put client/{CLIENT}/ACME_TOKEN"
              and git(parent, mirror, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").stdout.split()
              == [f"client/{CLIENT}/ACME_TOKEN.gpg"],
              (os.path.exists(entry), git(parent, mirror, "log", "-1", "--format=%s").stdout))
        check("…and the entry is ciphertext, not the value", CANARY.encode() not in open(entry, "rb").read())
        mhead = git(parent, mirror, "rev-parse", "HEAD").stdout.strip()
        for label, args, said in (
                ("a client that clients.json does not list", ["ACME_TOKEN", "--client", "nobody"], "is no key of projects/clients.json"),
                ("a client name that is malformed", ["ACME_TOKEN", "--client", "Not A Client"], "is no key of projects/clients.json"),
                ("a reserved name in a client's form", ["GH_TOKEN", "--client", CLIENT], "GH_TOKEN is managed by"),
                ("a CLAUDE_ name in a client's form", ["CLAUDE_X", "--client", CLIENT], "CLAUDE_X is managed by"),
                ("a name that is no name", ["lower", "--client", CLIENT], "is not a secret name")):
            p = run(parent, "put", "kid", *args, stdin="v")
            check(f"{label}: exit 1, said, nothing written",
                  p.returncode == 1 and said in p.stderr and git(parent, mirror, "rev-parse", "HEAD").stdout.strip() == mhead
                  and not git(parent, mirror, "status", "--porcelain").stdout.strip(), (p.returncode, p.stderr))
        print("take: the child's next write applies it, verified; names stays env/ only")
        p = run(child, "set", "OWN_A", stdin="o")
        check("the child takes the parent's commit (the path set admits it)",
              p.returncode == 0 and os.path.isfile(os.path.join(cstore, "client", CLIENT, "ACME_TOKEN.gpg")), p.stderr)
        p = run(child, "names")
        check("`store names` lists env/ only: the client's entry is no env/ name",
              "ACME_TOKEN" not in p.stdout and "OWN_A" in p.stdout, p.stdout)

        print("sync: the client's file, never secrets.env")
        p = sync(child)
        cfile = os.path.join(cfg, "clients", f"{CLIENT}.env")
        check("sync: exit 0, and the entry is applied by its store path", p.returncode == 0, p.stdout + p.stderr)
        check("…to clients/<client>.env, 0600, in a directory 0700",
              os.path.isfile(cfile) and stat.S_IMODE(os.stat(cfile).st_mode) == 0o600
              and stat.S_IMODE(os.stat(os.path.dirname(cfile)).st_mode) == 0o700,
              (os.path.exists(cfile), oct(os.stat(cfile).st_mode) if os.path.exists(cfile) else ""))
        shown = subprocess.run(["bash", "-c", f'. "{cfile}"; printf %s "$ACME_TOKEN"'], capture_output=True, text=True).stdout
        check("…holding the value exactly, multi-line and quoted as the shell reads it back", shown == CANARY, repr(shown))
        secrets_env = open(os.path.join(cfg, "secrets.env")).read()
        env_sh = open(os.path.join(cfg, "env.sh")).read()
        check("…and never in secrets.env or env.sh: neither the name nor the value",
              "ACME_TOKEN" not in secrets_env + env_sh and "canary-client" not in secrets_env + env_sh)
        p = sync(child, "--json")
        doc = json.loads(p.stdout)
        check("sync --json: the client's names, and its entry among `applied`, never a value",
              doc.get("clients") == {CLIENT: ["ACME_TOKEN"]} and f"client/{CLIENT}/ACME_TOKEN" in doc["applied"]
              and "canary" not in p.stdout, p.stdout[:600])

        print("status: by client, and what it does not recognise by path")
        p = status(child)
        check("status lists each client's names", f"client {CLIENT}: ACME_TOKEN" in p.stdout and p.returncode == 0, p.stdout)
        ghost = os.path.join(cstore, "client", "ghost")
        os.makedirs(ghost)
        shutil.copy(entry, os.path.join(ghost, "OLD.gpg"))
        with open(os.path.join(cstore, "client", CLIENT, "notes.txt"), "w") as fh:
            fh.write("x")
        os.symlink("/etc/passwd", os.path.join(cstore, "client", CLIENT, "LINKED.gpg"))
        os.symlink(tmp, os.path.join(cstore, "client", "linked"))
        os.mkfifo(os.path.join(cstore, "client", CLIENT, "PIPE.gpg"))
        p = status(child, "--json")
        doc = json.loads(p.stdout)
        check("a client clients.json does not list, a stray file, a FIFO and two links: reported by path, none applied",
              doc.get("unrecognised") == [f"client/{CLIENT}/LINKED.gpg", f"client/{CLIENT}/PIPE.gpg", f"client/{CLIENT}/notes.txt",
                                            "client/ghost/OLD.gpg",
                                            "client/linked"]
              and doc.get("clients") == {CLIENT: ["ACME_TOKEN"]}, doc.get("unrecognised"))
        check("…and status stays OK: a report, not a failure", p.returncode == 0, p.stdout[:300])
        p = sync(child, "--json")
        check("…sync reports them alike and writes no file for the ghost client",
              json.loads(p.stdout).get("unrecognised") == doc["unrecognised"]
              and not os.path.exists(os.path.join(cfg, "clients", "ghost.env")), p.stdout[:400])
        shutil.rmtree(ghost)
        os.remove(os.path.join(cstore, "client", CLIENT, "notes.txt"))
        os.remove(os.path.join(cstore, "client", CLIENT, "LINKED.gpg"))
        os.remove(os.path.join(cstore, "client", "linked"))
        os.remove(os.path.join(cstore, "client", CLIENT, "PIPE.gpg"))

        print("sync: a file of a client the store no longer holds is removed; unknown is unknown")
        cdir = os.path.join(cfg, "clients")
        for f, mode in (("gone.env", 0o600), ("notes.txt", 0o644), ("Not_A_Client.env", 0o600)):
            with open(os.path.join(cdir, f), "w") as fh:
                fh.write("export X=1\n")
            os.chmod(os.path.join(cdir, f), mode)
        p = sync(child)
        check("a clients/<client>.env of a client the store holds nothing of is removed; the held client's stays",
              p.returncode == 0 and not os.path.exists(os.path.join(cdir, "gone.env")) and os.path.exists(cfile), p.stdout + p.stderr)
        check("…and a file that is no client's (a note, a name that is no client) is left alone",
              os.path.exists(os.path.join(cdir, "notes.txt")) and os.path.exists(os.path.join(cdir, "Not_A_Client.env")))
        with open(os.path.join(cdir, "gone.env"), "w") as fh:
            fh.write("export X=1\n")
        def variant(name: str, main_clients: dict | None, checkout_clients: dict | None) -> str:
            """A copy of the operator whose origin/main holds `main_clients` as projects/clients.json (None: no such
            file) and whose checkout holds `checkout_clients` there, uncommitted (None: as main has it)."""
            path = os.path.join(tmp, name)
            shutil.copytree(fabric, path)
            vgit = ["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
            target = os.path.join(path, "projects", "clients.json")
            if main_clients is None:
                os.remove(target)
            else:
                with open(target, "w") as fh:
                    json.dump({"version": 1, "clients": main_clients}, fh)
            for a in (["add", "-A"], ["commit", "-q", "--allow-empty", "-m", "main"],
                      ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(vgit + a, check=True, capture_output=True, env=fixture)
            if checkout_clients is not None:
                with open(target, "w") as fh:
                    json.dump({"version": 1, "clients": checkout_clients}, fh)
            return path

        print("sync: the client list is the operator's main, the verifier's source, never the checkout's")
        before = open(cfile).read()
        blind = variant("blind-operator", None, {CLIENT: {}})
        p = sync({**child, "AGENT_FABRIC_OPERATOR": blind}, "--json")
        err = json.loads(p.stdout).get("error", "")
        check("main holds no projects/clients.json (the checkout's file says otherwise) while the store holds client "
              "entries: exit 1, said, and no client file written or removed (unknown is not 'no clients')",
              p.returncode == 1 and "clients.json" in err and open(cfile).read() == before
              and os.path.exists(os.path.join(cdir, "gone.env")), (p.returncode, err))
        lagging = variant("lagging-checkout", {CLIENT: {}}, {"someone-else": {}})
        p = sync({**child, "AGENT_FABRIC_OPERATOR": lagging}, "--json")
        doc = json.loads(p.stdout)
        check("a checkout that lags main (its list omits the client main lists): the entry that verified is applied, "
              "not reported unrecognised, its file kept",
              p.returncode == 0 and doc.get("clients") == {CLIENT: ["ACME_TOKEN"]} and not doc.get("unrecognised")
              and open(cfile).read().splitlines()[1:] == before.splitlines()[1:], (p.returncode, doc.get("unrecognised"), doc.get("error")))
        ahead = variant("ahead-checkout", {"someone-else": {}}, {CLIENT: {}})
        p = sync({**child, "AGENT_FABRIC_OPERATOR": ahead}, "--json")
        doc = json.loads(p.stdout)
        check("a checkout ahead of main (its list has the client main lacks): main decides, the entry is unrecognised "
              "and no file is written for it",
              doc.get("unrecognised") == [f"client/{CLIENT}/ACME_TOKEN.gpg"] and doc.get("clients") == {}
              and not os.path.exists(cfile), (p.returncode, doc.get("unrecognised"), doc.get("clients")))
        p = sync(child)
        check("control: against the operator's own main the file is written again", p.returncode == 0 and os.path.exists(cfile),
              p.stdout + p.stderr)

        print("sync: an entry that does not decrypt is reported by its path and stops no other step")
        before = open(cfile).read()
        with open(os.path.join(cstore, "client", CLIENT, "BAD.gpg"), "wb") as fh:
            fh.write(b"not a gpg message")
        with open(os.path.join(cdir, "gone.env"), "w") as fh:
            fh.write("export X=1\n")
        p = sync(child, "--json", "--force")
        doc = json.loads(p.stdout)
        check("sync: exit non-zero, the error names the entry's path, and the steps after the client files still ran",
              p.returncode != 0 and f"client/{CLIENT}/BAD" in (doc.get("error") or "") and "SSH_PRIVATE_KEY" in doc["applied"], (p.returncode, doc.get("error"), doc["applied"]))
        check("…and the client's file is as it was, never half-written; the stale file of a client not held still goes; "
              "no value in any stream",
              open(cfile).read() == before and not os.path.exists(os.path.join(cdir, "gone.env"))
              and "canary" not in p.stdout + p.stderr)
        os.remove(os.path.join(cstore, "client", CLIENT, "BAD.gpg"))
        print("fabric-secret-run: a client's credential only in that client's working copy")
        marker = os.path.join(tmp, "ran")
        touch = [sys.executable, "-c", f"open({marker!r}, 'w').close()"]
        digests = ("import hashlib, os, sys\nfor n in sys.argv[1:]:\n    v = os.environb.get(n.encode())\n"
                   "    print(n, hashlib.sha256(v).hexdigest() if v is not None else 'unset')\n")

        def working_copy(name: str, remote_url: str | None) -> str:
            path = os.path.join(tmp, name)
            subprocess.run(["git", "init", "-q", "-b", "main", path], check=True, env=child, capture_output=True)
            if remote_url:
                subprocess.run(["git", "-C", path, "remote", "add", "origin", remote_url], check=True, env=child)
            return path
        mine = working_copy("wc-mine", "git@github.com:fixture-org/gzapp.git")    # fixture registry: a project of CLIENT
        nobody = working_copy("wc-nobody", "git@github.com:fixture-org/unknown.git")
        import hashlib
        want = f"ACME_TOKEN {hashlib.sha256(CANARY.encode()).hexdigest()}"
        p = run(child, f"client/{CLIENT}/ACME_TOKEN", "--", sys.executable, "-c", digests, "ACME_TOKEN", cmd=[RUN], cwd=mine)
        check("in a working copy that resolves to the client: the entry reaches the command as NAME, exactly",
              p.returncode == 0 and p.stdout.strip() == want, (p.returncode, p.stdout, p.stderr))
        for label, cwd, entry_name, said in (
                ("another client's name, in this client's working copy", mine, "client/other/ACME_TOKEN",
                 f"client/other/ACME_TOKEN: this working copy is client {CLIENT}'s, not other's"),
                ("the client's name, in a working copy that resolves to no client", nobody, f"client/{CLIENT}/ACME_TOKEN",
                 f"client/{CLIENT}/ACME_TOKEN: this working copy is no client's"),
                ("the client's name, outside any working copy", tmp, f"client/{CLIENT}/ACME_TOKEN",
                 f"client/{CLIENT}/ACME_TOKEN: this working copy is no client's")):
            p = run(child, entry_name, "--", *touch, cmd=[RUN], cwd=cwd)
            check(f"{label}: exit 2, named, nothing run",
                  p.returncode == 2 and said in p.stderr and not os.path.exists(marker), (p.returncode, p.stderr))
        p = run(child, f"OWN_A,client/{CLIENT}/ACME_TOKEN", "--", sys.executable, "-c", digests, "OWN_A", "ACME_TOKEN", cmd=[RUN], cwd=mine)
        check("env/ and client names together, each as itself", p.returncode == 0 and p.stdout.count("\n") == 2
              and "unset" not in p.stdout, (p.stdout, p.stderr))
        p = run(child, f"client/{CLIENT}/GH_TOKEN", "--", *touch, cmd=[RUN], cwd=mine)
        check("a reserved name in a client's form: refused as managed, nothing run",
              p.returncode == 2 and "GH_TOKEN is managed by" in p.stderr and not os.path.exists(marker), p.stderr)
        run(child, "set", "ACME_TOKEN", stdin="own")
        p = run(child, f"ACME_TOKEN,client/{CLIENT}/ACME_TOKEN", "--", *touch, cmd=[RUN], cwd=mine)
        check("an env/ entry and a client's of one name: refused, one variable one value, nothing run",
              p.returncode == 2 and "ACME_TOKEN is named twice" in p.stderr and not os.path.exists(marker), p.stderr)
        p = run(child, f"client/{CLIENT}/ABSENT", "--", *touch, cmd=[RUN], cwd=mine)
        check("a client's entry the store does not hold: refused as absent, by its path",
              p.returncode == 2 and f"client/{CLIENT}/ABSENT: absent from this login's store" in p.stderr, p.stderr)
        p = run(child, "client/Bad/ACME_TOKEN", "--", *touch, cmd=[RUN], cwd=mine)
        check("a malformed client form: refused as no secret name", p.returncode == 2 and "is not a secret name" in p.stderr, p.stderr)

        print("no value anywhere")
        check("the canary appears in no stdout, stderr or argv of any run here",
              not any("canary-client" in s for s in seen), [s[:80] for s in seen if "canary-client" in s][:2])
    finally:
        for g in gnupgs:
            subprocess.run(["gpgconf", "--homedir", g, "--kill", "all"], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    print("test_client_namespace: " + ("OK" if not fails else f"FAILED — {fails}"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
