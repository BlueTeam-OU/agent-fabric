#!/usr/bin/env python3
"""bin/gzcoord-compose: a message skeleton with its header filled, its id
minted and the whole validated before it is written; never sent.

Run through the real command, reached by a link as bootstrap links it, in
a minimal environment: a scratch state directory whose binding names the
role and project, a scratch git repository for origin, no relay. What is
proved: each type's sections (the tool's convention) and that each, filled,
passes `gzmsg validate`; toward a role, REQUEST: is left out and a REQUEST
is refused with the validator's reason; retired and unknown types and a
bad address are refused (exit 2); a line break in a value is a usage error
(exit 1) and writes nothing; -o creates a 0600 file and never replaces or
follows one; REPOSITORY is origin's <org>/<repo>, given, or left out with
the reason; an unknown ROLE is refused, never guessed. Plain script: prints
ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import pwd
import re
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
from gzcoord import gzmsg  # noqa: E402

BIN = os.path.join(ROOT, "bin", "gzcoord-compose")
RUN_PY = os.path.join(ROOT, "tools", "fabric", "gzcoord", "run.py")
ME = pwd.getpwuid(os.geteuid()).pw_name
EN = gzmsg.en()
TABLE = {
    "INFO": ["CONTEXT", "NOTES"],
    "OBSERVATION": ["OBSERVATION", "VERIFIED", "NOT-VERIFIED", "IMPACT", "REQUEST"],
    "QUESTION": ["CONTEXT", "QUESTION"],
    "REQUEST": ["REQUEST", "ACCEPTANCE", "DELIVER-TO"],
    "REVIEW": ["CONTEXT", "REQUEST", "IMPACT"],
    "DECISION": ["DECISION", "RATIONALE"],
    "HANDOFF": ["CONTEXT", "REQUEST"],
    "REPLY": ["REPLY"],
    "X-PING": [],
}
SECTION = re.compile(r"^([A-Z][A-Z0-9-]*):$")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory() as sandbox:
        home, state, repo, bindir = (os.path.join(sandbox, n) for n in ("home", "state", "repo", "bin"))
        for d in (home, os.path.join(state, "agents", ME), repo, bindir):
            os.makedirs(d)
        with open(os.path.join(state, "agents", ME, "binding.json"), "w", encoding="utf-8") as fh:
            json.dump({"role": "fixture-only-role", "project": "agent-fabric"}, fh)
        link = os.path.join(bindir, "gzcoord-compose")
        os.symlink(BIN, link)
        # The operator's tree is a fixture (ADR-045 §5 rule 3): a catalogue of
        # the one role the cases name, which no live catalogue holds, so a
        # compose that read the live one could not resolve ROLE.
        operator = os.path.join(sandbox, "operator")
        os.makedirs(os.path.join(operator, "identities", "roles"))
        with open(os.path.join(operator, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
            json.dump({"roles": [{"id": "fixture-only-role", "title": "A role only this fixture holds"}]}, fh)
        # Where accounts are placed (the hosts registry under the operator's
        # tree): the logins the cases address, and one login that is also a
        # role slug — the positive control for the refusal of a role.
        os.makedirs(os.path.join(operator, "runtime", "hosts"))
        with open(os.path.join(operator, "runtime", "hosts", "registry.json"), "w", encoding="utf-8") as fh:
            json.dump({"hosts": {"develop-qzapp": {"operator": "user"}},
                       "placement": {"worker-01": "develop-qzapp", "fixture-only-role": "develop-qzapp"}}, fh)
        env = {"PATH": "/usr/bin:/bin", "HOME": home, "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
               "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_OPERATOR": operator, "AGENT_FABRIC_STATE_DIR": state,
               "AGENT_FABRIC_PYTHON": sys.executable}

        def git(*a: str) -> None:
            subprocess.run(["git", "-C", repo, *a], env=env, check=True, capture_output=True, timeout=30)

        git("init", "-q")

        def compose(*argv: str | bytes, cwd: str = repo, run_env: dict | None = None) -> tuple[int, str, str]:
            r = subprocess.run([link, *argv], cwd=cwd, env=run_env or env, capture_output=True,
                               timeout=60, stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout.decode("utf-8", "surrogateescape"), r.stderr.decode("utf-8", "surrogateescape")

        def sections(text: str) -> list[str]:
            return [m.group(1) for m in map(SECTION.match, text.split("\n")[1:]) if m]

        def header(text: str) -> dict[str, str]:
            return gzmsg.parse(text)["metadata"]

        def validate(text: str) -> tuple[int, str]:
            path = os.path.join(sandbox, "filled.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            r = subprocess.run([sys.executable, "-I", RUN_PY, "gzmsg", "validate", path], env=env,
                               capture_output=True, text=True, timeout=60)
            os.unlink(path)
            return r.returncode, r.stdout + r.stderr

        def filled(text: str) -> str:
            return "\n".join(line + "\nx" if SECTION.fullmatch(line) and i else line
                             for i, line in enumerate(text.split("\n")))

        print("each type: its sections, then REFERENCES:; filled, it validates")
        git("remote", "add", "origin", "https://github.com/acme-org/widgets.git")
        for mtype, names in TABLE.items():
            rc, out, err = compose(mtype, "--to", "develop-qzapp/user", "--subject", f"a {mtype}")
            check(f"{mtype}: composes", rc == 0 and out.startswith(f"[GZCOORD/1] {mtype}\n"), f"rc={rc}\n{err}")
            check(f"{mtype}: sections {' '.join(names + ['REFERENCES'])}", sections(out) == names + ["REFERENCES"],
                  out)
            vrc, vout = validate(filled(out))
            check(f"{mtype}: filled, gzmsg validate accepts it", vrc == 0, vout)

        print("the header")
        rc, out, err = compose("REPLY", "--to", "develop-qzapp/user", "--subject", "the subject",
                               "--in-reply-to", "01a114e1-1e0f-7aa3-8d0c-57b519a35533", "--reply-expected", "no")
        h = header(out)
        check("FROM is this login's address", h.get("FROM", "").endswith("/" + ME), json.dumps(h))
        check("ROLE and PROJECT are the binding's", h.get("ROLE") == "fixture-only-role" and h.get("PROJECT") == "agent-fabric",
              json.dumps(h))
        check("REPOSITORY is origin's <org>/<repo>", h.get("REPOSITORY") == "acme-org/widgets", json.dumps(h))
        check("TO, IN-REPLY-TO, REPLY-EXPECTED and SUBJECT as given",
              h.get("TO") == "develop-qzapp/user" and h.get("IN-REPLY-TO") == "01a114e1-1e0f-7aa3-8d0c-57b519a35533"
              and h.get("REPLY-EXPECTED") == "no" and h.get("SUBJECT") == "the subject", json.dumps(h))
        check("MESSAGE-ID is minted, id-shaped", gzmsg.id_complaint("MESSAGE-ID", h.get("MESSAGE-ID", "")) is None
              and bool(h.get("MESSAGE-ID")), json.dumps(h))
        _, again, _ = compose("REPLY", "--to", "develop-qzapp/user", "--subject", "the subject")
        check("…and a new one each time", header(again).get("MESSAGE-ID") != h.get("MESSAGE-ID"))
        check("nothing on stderr for a clean compose", err == "", err)
        _, out, _ = compose("INFO", "--broadcast", "--subject", "s")
        check("--broadcast is BROADCAST: true", header(out).get("BROADCAST") == "true", out)

        print("toward a role")
        for mtype in ("OBSERVATION", "REVIEW", "HANDOFF"):
            rc, out, err = compose(mtype, "--to-role", "fixture-only-role", "--subject", "s")
            want = [n for n in TABLE[mtype] if n != "REQUEST"] + ["REFERENCES"]
            check(f"{mtype}: REQUEST: left out, and it validates filled",
                  rc == 0 and sections(out) == want and validate(filled(out))[0] == 0, f"rc={rc}\n{out}{err}")
        rc, out, err = compose("REQUEST", "--to-role", "fixture-only-role", "--subject", "s")
        reason = EN("validate.request-to-role")
        check("a REQUEST toward a role: exit 2, the validator's reason, nothing on stdout",
              rc == 2 and reason in err and out == "", f"rc={rc}\nout={out}\nerr={err}\nwant={reason}")

        print("--to: a role no host places is refused; any other address no host places is said")
        role_to = "develop-qzapp/fixture-only-role"
        for stale in ("other-host/fixture-only-role", "no-slash-host/fixture-only-role"):
            gone = os.path.join(sandbox, "never.txt")
            rc, out, err = compose("INFO", "--to", stale, "--subject", "s", "-o", gone)
            want = EN("address.is-a-role", {"address": stale, "slug": "fixture-only-role"})
            check(f"{stale}: exit 2, the slug and TO-ROLE named, nothing written",
                  rc == 2 and want in err and "TO-ROLE: fixture-only-role" in err and out == "" and not os.path.exists(gone)
                  and "--force" not in err,
                  f"rc={rc}\n{err}\nwant={want}")
        rc, out, err = compose("REQUEST", "--to", "other-host/fixture-only-role", "--subject", "s")
        check("a REQUEST toward a role-named login: refused as well, with the assignment's way said",
              rc == 2 and "an assignment" in err and out == "", f"rc={rc}\n{err}")
        rc, out, err = compose("INFO", "--to", role_to, "--subject", "s")
        check("control: a placed login that equals a role slug is composed, nothing said",
              rc == 0 and header(out).get("TO") == role_to and err == "", f"rc={rc}\n{err}")
        rc, out, err = compose("INFO", "--to", "develop-qzapp/nobody", "--subject", "s")
        check("an unplaced login that is no role: composed, with a warning that it is no account",
              rc == 0 and header(out).get("TO") == "develop-qzapp/nobody"
              and EN("address.not-an-account", {"address": "develop-qzapp/nobody"}) in err, f"rc={rc}\n{err}")
        unreadable = dict(env, AGENT_FABRIC_HOSTS_REGISTRY=os.path.join(sandbox, "no-such-registry.json"))
        rc, out, err = compose("INFO", "--to", "other-host/fixture-only-role", "--subject", "s", run_env=unreadable)
        check("a registry that cannot be read is unknown, not 'nobody is placed': said, and composed",
              rc == 0 and "unknown" in err and "FileNotFoundError" in err, f"rc={rc}\n{err}")

        print("refused: the message would be invalid (exit 2)")
        for argv, key, args in ((["HELLO", "--broadcast"], "validate.retired-type", {"type": "HELLO"}),
                                (["GOODBYE", "--broadcast"], "validate.retired-type", {"type": "GOODBYE"}),
                                (["NOTICE", "--broadcast"], "validate.unknown-type", {"type": "NOTICE"}),
                                (["INFO", "--to", "no-slash"], "validate.to-shape", {}),
                                (["INFO", "--broadcast", "--reply-expected", "maybe"], "validate.reply-expected", {})):
            rc, out, err = compose(*argv, "--subject", "s")
            check(f"{' '.join(argv)}: exit 2 with the validator's reason", rc == 2 and EN(key, args) in err
                  and out == "", f"rc={rc}\nerr={err}")

        print("usage (exit 1), nothing written")
        for label, argv in (("a line break in --subject", ["INFO", "--broadcast", "--subject", "s\nFROM: x/y"]),
                            ("a carriage return in --in-reply-to", ["INFO", "--broadcast", "--subject", "s",
                                                                   "--in-reply-to", "a\rTO: x/y"]),
                            ("a line separator in TYPE", ["INFO\u2028FROM: x/y", "--broadcast", "--subject", "s"]),
                            ("no addressing", ["INFO", "--subject", "s"]),
                            ("two addressings", ["INFO", "--to", "a/b", "--broadcast", "--subject", "s"]),
                            ("no --subject", ["INFO", "--broadcast"]),
                            ("an empty --subject", ["INFO", "--broadcast", "--subject", " "]),
                            ("a --subject of nothing but U+FEFF", ["INFO", "--broadcast", "--subject", "\ufeff"]),
                            ("bytes that are not UTF-8 in --subject", ["INFO", "--broadcast", "--subject", b"caf\xe9"]),
                            ("--to given twice", ["INFO", "--to", "a/b", "--to", "c/d", "--subject", "s"]),
                            ("--subject given twice", ["INFO", "--broadcast", "--subject", "s", "--subject", "t"]),
                            ("an abbreviated option", ["INFO", "--broadcast", "--subj", "s"])):
            rc, out, err = compose(*argv)
            check(f"{label}: exit 1, stdout empty", rc == 1 and out == "" and "usage:" in err, f"rc={rc}\n{out}{err}")
        for value in ("junk", "$ID"):
            rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--in-reply-to", value)
            check(f"--in-reply-to {value}: exit 2, as send refuses it, said once",
                  rc == 2 and out == "" and err.count(gzmsg.id_complaint("IN-REPLY-TO", value, EN)) == 1,
                  f"rc={rc}\nerr={err}")
        rc, out, _ = compose("--help")
        check("--help: exit 0, the table, said to be the tool's convention",
              rc == 0 and "OBSERVATION: VERIFIED: NOT-VERIFIED: IMPACT: REQUEST:" in out
              and "not a" in out and "protocol rule" in out, out)

        print("-o FILE")
        target = os.path.join(sandbox, "msg.txt")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "-o", target)
        mode = stat.S_IMODE(os.stat(target).st_mode) if os.path.exists(target) else None
        check("written, mode 0600, stdout empty, stderr names it",
              rc == 0 and mode == 0o600 and out == "" and target in err, f"rc={rc} mode={mode}\n{err}")
        with open(target, encoding="utf-8") as fh:
            first = fh.read()
        rc, _, err = compose("INFO", "--broadcast", "--subject", "s", "-o", target)
        with open(target, encoding="utf-8") as fh:
            check("an existing file is refused (exit 1) and left as it was", rc == 1 and fh.read() == first, err)
        victim = os.path.join(sandbox, "victim")
        with open(victim, "w", encoding="utf-8") as fh:
            fh.write("keep\n")
        os.symlink(victim, os.path.join(sandbox, "via-link"))
        rc, _, err = compose("INFO", "--broadcast", "--subject", "s", "-o", os.path.join(sandbox, "via-link"))
        with open(victim, encoding="utf-8") as fh:
            check("a link there is refused, its target untouched", rc == 1 and fh.read() == "keep\n", err)
        dangling = os.path.join(sandbox, "dangling")
        os.symlink(os.path.join(sandbox, "made-through-link"), dangling)
        rc, _, err = compose("INFO", "--broadcast", "--subject", "s", "-o", dangling)
        check("a dangling link is refused, its target never created",
              rc == 1 and not os.path.exists(os.path.join(sandbox, "made-through-link")), err)
        rc, _, err = compose("REQUEST", "--to-role", "fixture-only-role", "--subject", "s",
                             "-o", os.path.join(sandbox, "refused.txt"))
        check("an invalid message writes no file", rc == 2 and not os.path.exists(os.path.join(sandbox, "refused.txt")),
              err)

        print("REPOSITORY")
        for url in ("git@github.com:acme-org/widgets.git", "ssh://git@github.com/acme-org/widgets",
                    "https://github.com/acme-org/widgets/"):
            git("remote", "set-url", "origin", url)
            _, out, _ = compose("INFO", "--broadcast", "--subject", "s")
            check(f"from {url}", header(out).get("REPOSITORY") == "acme-org/widgets", out)
        _, out, _ = compose("INFO", "--broadcast", "--subject", "s", "--repository", "other-org/thing")
        check("--repository wins over origin", header(out).get("REPOSITORY") == "other-org/thing", out)
        print("PROJECT follows a --repository given (the operator's registry is a fixture: absent first)")
        registry = os.path.join(operator, "projects", "registry.json")
        # An origin the registry will not list: a working copy of a registered repository resolves to that project
        # whatever the binding says, which would make the session's project and the registry's one.
        git("remote", "set-url", "origin", "https://github.com/acme-org/elsewhere.git")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/widgets")
        check("no registry to read: the session's PROJECT, one warning line saying why",
              rc == 0 and header(out).get("PROJECT") == "agent-fabric"
              and len([l for l in err.splitlines() if "PROJECT is this session's" in l]) == 1 and "registry cannot be read" in err,
              f"rc={rc}\n{err}\n{out}")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/widgets", "--project", "widgets")
        check("…and a --project is refused, since nothing can check it", rc == 1 and "cannot be checked" in err and out == "", f"rc={rc}\n{err}")
        os.makedirs(os.path.dirname(registry))
        with open(registry, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "projects": {
                "widgets": {"remotes": ["git@github.com:Acme-Org/widgets.git"]},
                "shared-a": {"remotes": ["https://github.com/acme-org/shared"]},
                "shared-b": {"remotes": ["https://github.com/acme-org/shared.git"]},
                "agent-fabric": {"remotes": ["https://github.com/acme-org/fabric"]}}}, fh)
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/widgets")
        check("a registered repository: PROJECT is the registry's, not the session's (case folded as GitHub reads it)",
              rc == 0 and header(out).get("PROJECT") == "widgets" and header(out).get("REPOSITORY") == "acme-org/widgets" and err == "",
              f"rc={rc}\n{err}\n{out}")
        _, out, _ = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/widgets", "--project", "widgets")
        check("…a --project that agrees changes nothing", header(out).get("PROJECT") == "widgets", out)
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/widgets", "--project", "agent-fabric")
        check("…a --project that contradicts it is refused, nothing composed",
              rc == 1 and out == "" and "contradicts the registry" in err and "widgets" in err, f"rc={rc}\n{err}\n{out}")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/nothing")
        check("a repository the registry does not know: the session's PROJECT, said in one line",
              rc == 0 and header(out).get("PROJECT") == "agent-fabric" and err.count("\n") == 1
              and "acme-org/nothing is not in projects/registry.json" in err, f"rc={rc}\n{err}\n{out}")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/nothing", "--project", "widgets")
        check("…and a --project beside it is refused, unchecked", rc == 1 and "cannot be checked" in err, f"rc={rc}\n{err}")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/shared")
        check("a repository two projects own: refused unless named", rc == 1 and "more than one" in err and "--project" in err, f"rc={rc}\n{err}")
        _, out, _ = compose("INFO", "--broadcast", "--subject", "s", "--repository", "acme-org/shared", "--project", "shared-b")
        check("…--project picks one of them", header(out).get("PROJECT") == "shared-b", out)
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", "--project", "widgets")
        check("--project without --repository: a usage error", rc == 1 and "--project is checked against --repository" in err, f"rc={rc}\n{err}")
        _, out, err = compose("INFO", "--broadcast", "--subject", "s")
        check("a REPOSITORY from origin is never mapped: the session's PROJECT stays, no registry warning",
              header(out).get("PROJECT") == "agent-fabric" and header(out).get("REPOSITORY") == "acme-org/elsewhere"
              and err == "", out + err)

        git("remote", "set-url", "origin", "https://x-access-token:s3cr3t-t0ken@gitlab.example/group/sub/widgets.git")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s")
        check("a URL that is not <org>/<repo>: left out, its user part never printed",
              rc == 0 and "REPOSITORY" not in header(out) and "s3cr3t-t0ken" not in err
              and "x-access-token" not in err and "origin's URL is not <host>/<org>/<repo>" in err, f"rc={rc}\n{err}")
        # Never echoed at all: an scp-style user part and a query-string token
        # are credentials no redaction pattern named (review of #107).
        for url in ("HTTPS://u:s3cr3t-t0ken@gitlab.example/g/s/r.git", "git+https://u:s3cr3t-t0ken@host.example/g/s/r",
                    "s3cr3t-t0ken@gitlab.example:group/sub/repo.git", "https://gitlab.example/g/s/r.git?private_token=s3cr3t-t0ken"):
            git("remote", "set-url", "origin", url)
            rc, out, err = compose("INFO", "--broadcast", "--subject", "s")
            check(f"{url.split(':')[0]}: the user part never printed",
                  rc == 0 and "s3cr3t-t0ken" not in err and "REPOSITORY left out" in err, f"rc={rc}\n{err}")
        other = os.path.join(sandbox, "other")
        subprocess.run(["git", "init", "-q", other], env=env, check=True, capture_output=True, timeout=30)
        subprocess.run(["git", "-C", other, "remote", "add", "origin", "https://github.com/wrong-org/wrong.git"],
                       env=env, check=True, capture_output=True, timeout=30)
        git("remote", "set-url", "origin", "https://github.com/acme-org/widgets.git")
        _, out, _ = compose("INFO", "--broadcast", "--subject", "s",
                            run_env={**env, "GIT_DIR": os.path.join(other, ".git")})
        check("origin is the working copy's, not a GIT_DIR the session set",
              header(out).get("REPOSITORY") == "acme-org/widgets", out)
        git("remote", "set-url", "origin", "/srv/git/widgets.git")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s")
        check("a local path: left out, stderr says why, still composed",
              rc == 0 and "REPOSITORY" not in header(out) and "REPOSITORY left out" in err
              and "/srv/git/widgets.git" not in err and "git remote get-url origin" in err, f"rc={rc}\n{err}")
        git("remote", "remove", "origin")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s")
        check("no origin: left out, stderr says why", rc == 0 and "REPOSITORY" not in header(out)
              and "REPOSITORY left out" in err, f"rc={rc}\n{err}")
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s", cwd=home)
        check("not a repository: left out, stderr says why", rc == 0 and "REPOSITORY" not in header(out)
              and "REPOSITORY left out" in err, f"rc={rc}\n{err}")

        print("an unknown ROLE is refused, never guessed")
        # A root with a catalogue this login carries no slug of and no
        # identity.py: whoami is the login plus a binding with no role.
        bare = os.path.join(sandbox, "bare-root")
        os.makedirs(os.path.join(bare, "identities", "roles"))
        with open(os.path.join(bare, "identities", "roles", "catalog.json"), "w", encoding="utf-8") as fh:
            json.dump({"roles": [{"id": "zz-only-role", "title": "Only"}]}, fh)
        bare_state = os.path.join(sandbox, "bare-state")
        os.makedirs(os.path.join(bare_state, "agents", ME))
        with open(os.path.join(bare_state, "agents", ME, "binding.json"), "w", encoding="utf-8") as fh:
            json.dump({"project": "agent-fabric"}, fh)
        rc, out, err = compose("INFO", "--broadcast", "--subject", "s",
                               run_env={**env, "AGENT_FABRIC_ROOT": bare, "AGENT_FABRIC_OPERATOR": bare,
                                        "AGENT_FABRIC_STATE_DIR": bare_state})
        check("exit 2, the validator's missing-ROLE reason, nothing on stdout",
              rc == 2 and EN("validate.missing", {"key": "ROLE"}) in err and out == "", f"rc={rc}\n{out}{err}")

        print("--authorizes: the line fabric-pr arm reads, in the header, and only what arm would read")
        sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
        from github import arm  # noqa: E402 — the grant reader itself, the function fabric-pr arm calls
        from github.arm_rules import Refused  # noqa: E402
        head = "0123abcd4567ef89"
        grant = f"acme-org/widgets#7@{head}"
        session = "develop-qzapp/worker-01"

        def arm_reads(message: str, name: str) -> str | None:
            """None when arm.verify_grant takes `message` as an authorization for #7 at `head`, else its refusal."""
            path = os.path.join(sandbox, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(message)
            replay = os.path.join(sandbox, f"{name}.replay")
            with open(replay, "w", encoding="utf-8") as fh:
                fh.write("#!%s\nimport json, sys\nsys.path.insert(0, %r)\nfrom gzcoord import gzmsg\n"
                         "m = gzmsg.parse(open(%r, encoding='utf-8').read())\n"
                         "print(json.dumps({'addressed': True, 'seq': 1, 'sender': m['metadata']['FROM'], 'type': m['type'],"
                         " 'metadata': m['metadata'], 'text': '',"
                         " 'carrier': 'interweave', 'sender_verified': True}))\n"
                         % (sys.executable, os.path.join(ROOT, "tools", "fabric"), path))
            os.chmod(replay, 0o755)

            def refuse(why: str) -> Refused:
                return Refused(why)
            was = os.environ.get("AGENT_FABRIC_GZCOORD_INBOX")
            os.environ["AGENT_FABRIC_GZCOORD_INBOX"] = replay
            try:
                arm.verify_grant("1", "7", "acme-org/widgets", head, session, "", refuse, word="authorization",
                                 field="AUTHORIZES")
            except Refused as e:
                return str(e)
            finally:
                if was is None:
                    del os.environ["AGENT_FABRIC_GZCOORD_INBOX"]
                else:
                    os.environ["AGENT_FABRIC_GZCOORD_INBOX"] = was
            return None

        for mtype in ("REPLY", "DECISION"):
            rc, out, err = compose(mtype, "--to", session, "--subject", "s", "--repository", "acme-org/widgets", "--authorizes", grant)
            check(f"{mtype}: AUTHORIZES is a header line, before the body", rc == 0 and err == ""
                  and header(out).get("AUTHORIZES") == grant and out.index("AUTHORIZES:") < out.index(f"\n{mtype}:"),
                  f"rc={rc}\n{out}{err}")
            refusal = arm_reads(out, f"granting-{mtype}.txt")
            check(f"{mtype}: arm's grant reader accepts the composed file", refusal is None, str(refusal))
            vrc, vout = validate(filled(out))
            check(f"{mtype}: filled, gzmsg validate accepts it", vrc == 0, vout)
        # Positive control: the reader does refuse the same line in a section, which is the reason for the flag.
        rc, plain, _ = compose("REPLY", "--to", session, "--subject", "s")
        in_body = plain.replace("REPLY:\n", f"REPLY:\nAUTHORIZES: {grant}\n", 1)
        refusal = arm_reads(in_body, "in-body.txt")
        check("control: the same line in a section is not read by arm", refusal is not None and "has no AUTHORIZES" in refusal,
              str(refusal))
        check("…and no flag, no line", "AUTHORIZES" not in plain, plain)
        refusal = arm_reads(plain, "none.txt")
        check("control: a composed file without it is refused by the reader", refusal is not None, str(refusal))

        print("--authorizes: refused at compose time (exit 1), nothing written")
        for label, argv in (
                ("no head", ["REPLY", "--to", session, "--authorizes", "acme-org/widgets#7"]),
                ("a head of 7 digits", ["REPLY", "--to", session, "--authorizes", "acme-org/widgets#7@0123abc"]),
                ("a head that is not hex", ["REPLY", "--to", session, "--authorizes", "acme-org/widgets#7@0123abcg"]),
                ("a head of 41 digits", ["REPLY", "--to", session, "--authorizes", "acme-org/widgets#7@" + "a" * 41]),
                ("no pull request number", ["REPLY", "--to", session, "--authorizes", "acme-org/widgets#x@" + head]),
                ("no repository", ["REPLY", "--to", session, "--authorizes", "#7@" + head]),
                ("a trailing word", ["REPLY", "--to", session, "--authorizes", grant + " ok"]),
                ("a line break forging a header", ["REPLY", "--to", session, "--authorizes", grant + "\nTO: x/y"]),
                ("an empty value", ["REPLY", "--to", session, "--authorizes", " "]),
                ("an INFO, which arm does not read", ["INFO", "--to", session, "--authorizes", grant]),
                ("a role address", ["REPLY", "--to-role", "fixture-only-role", "--authorizes", grant]),
                ("a broadcast", ["REPLY", "--broadcast", "--authorizes", grant]),
                ("twice", ["REPLY", "--to", session, "--authorizes", grant, "--authorizes", grant])):
            # One path per case: a case that wrongly composes would otherwise fail the ones after it for the file.
            gone = os.path.join(sandbox, f"never-authorizes-{label.replace(' ', '-')}.txt")
            rc, out, err = compose(*argv, "--subject", "s", "-o", gone)
            check(f"{label}: exit 1, a reason on stderr, stdout empty, no file", rc == 1 and "--authorizes" in err
                  and out == "" and not os.path.exists(gone), f"rc={rc}\n{out}{err}")
        rc, out, err = compose("REPLY", "--to", session, "--subject", "s", "--authorizes", "ACME-Org/Widgets#7@" + head.upper())
        check("control: upper case in the repository and head is what arm's pattern reads, so it is composed",
              rc == 0 and header(out).get("AUTHORIZES") == "ACME-Org/Widgets#7@" + head.upper(), f"rc={rc}\n{err}")

    print(f"\ntest_gzcoord_compose: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
