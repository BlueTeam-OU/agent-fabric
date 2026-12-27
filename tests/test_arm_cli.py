#!/usr/bin/env python3
"""fabric-pr arm with gh, pr-gate and pr-review-status mocked. The decision
logic — each gate has a case that trips it and one that passes; the arming
path posts the basis (on stdin) and runs gh pr merge --auto exactly once, and
a dry run posts and runs nothing — is asserted IN PROCESS: arm.main() with
gh.run and the readers replaced by the same mock functions the subprocess
shims serve, over gzapp's arm.json (tests/fixtures/gzapp-gh/), then
InterWeave's, which has no classes, and a project with none. Ported from
gzapp's tools/gh/test_arm.sh, case for case. The CLI layer is one smoke case
per command and outcome, through bin/fabric-pr with the mocks on PATH: usage
refusal, --help, a refusal (exit 1, stderr, no gh write), a question gh could
not answer (exit 2), GH_REPO, the arming and the dry run, a PR merged on the
arming, a waiver read by the relay and fabric-ctl programs, an arm.json read
from disk, rules found from the clone's remote, and --repo arming one
repository's PR from a clone of another. Plain script: prints
ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import contextlib
import io
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
from unittest import mock
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
scrub_process_env()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# gzapp's and InterWeave's files as the projects hold them, frozen (tests/fixtures/gzapp-gh/README.md):
# a project's integration directory is the operator's instance data.
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
GZAPP_CONFIG = os.path.join(FIXTURES, "gzapp-gh", "arm.json")
SHIM = os.path.join(ROOT, "bin", "fabric-pr")
IW_CONFIG = os.path.join(FIXTURES, "interweave-gh", "arm.json")

# The mocks, shared with the stand-in scripts on the CLI layer's PATH (tests/arm_mocks.py): the in-process run calls them in
# place of gh and the readers, the stand-ins as programs, so the two layers answer alike.
from arm_mocks import MOCKS, SHIM_TEXT, _log, gh_mock  # noqa: E402


HEAD = "abcdef0123456789abcdef0123456789abcdef01"


def real_state_roots() -> list[str]:
    """The account's own state roots, read before anything is pinned: the passwd home's, and the one this script's
    XDG_STATE_HOME names unless it lies under TMPDIR. Under tests/run.py that variable is the RUN's root (under its scratch,
    which is TMPDIR), shared by every other suite of the pool: a concurrent suite's ledger row there is no write of this one
    (review of #891, F1)."""
    roots = [os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".local", "state", "agent-fabric")]
    xdg = os.environ.get("XDG_STATE_HOME")
    tmp = os.path.realpath(os.environ.get("TMPDIR") or tempfile.gettempdir())
    if xdg and not os.path.realpath(xdg).startswith(tmp + os.sep):
        roots.append(os.path.join(xdg, "agent-fabric"))
    return sorted(set(roots))


def arming_footprint(roots: list[str]) -> dict[str, tuple[int, int]]:
    """(mtime_ns, size) of every arming-cache file under the roots: what arm_policy.load replaces."""
    found: dict[str, tuple[int, int]] = {}
    for root in roots:
        for top, _dirs, names in os.walk(root):
            if "arming-cache" not in top.split(os.sep):
                continue
            for name in names:
                path = os.path.join(top, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                found[path] = (st.st_mtime_ns, st.st_size)
    return found


def ledger_sizes(roots: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for root in roots:
        for top, _dirs, names in os.walk(root):
            if "gh-ledger.jsonl" in names:
                path = os.path.join(top, "gh-ledger.jsonl")
                try:
                    found[path] = os.stat(path).st_size
                except OSError:
                    continue
    return found


def ledger_rows_after(before: dict[str, int], roots: list[str], needle: str) -> list[str]:
    """The ledger bytes appended since `before` that name `needle`: a ledger the account's other sessions append to
    during the run grows without being this script's write, so only a row naming its own fixture counts."""
    hits: list[str] = []
    for path, size in ledger_sizes(roots).items():
        start = before.get(path, 0) if size >= before.get(path, 0) else 0
        with open(path, "rb") as fh:
            fh.seek(start)
            hits += [ln.decode("utf-8", "replace") for ln in fh.read().splitlines() if needle.encode() in ln]
    return hits


def own_footprint(root: str) -> tuple[bool, bool]:
    """(an arming-cache file, a gh ledger) exist under the sandbox's state root: the positive control."""
    return bool(arming_footprint([root])), bool(ledger_sizes([root]))


def main() -> int:
    fails = 0
    real_roots = real_state_roots()
    real_ledgers = ledger_sizes(real_roots)

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import gh
    from github import arm, arm_policy, repo_policy, review_coverage as rcov, review_posters

    base_env = {k: v for k, v in os.environ.items()
                if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "CLAUDE_", "ANTHROPIC_", "GZAPP_")) and k != "GIT_DIR"}
    # The repository the mock serves (gh.this_repo never reads gh's default).
    base_env["GH_REPO"] = "gzapi-org/gzapp"
    # The role catalogue a waiver is checked against is the operator's instance file: a fixture one.
    base_env["AGENT_FABRIC_OPERATOR"] = os.path.join(FIXTURES, "gzcoord-operator")

    with tempfile.TemporaryDirectory() as sandbox:
        # The AGENT_FABRIC_* variables are stripped above, so the state root is found from XDG_STATE_HOME: left to the
        # session's, the arm path replaced the account's arming-cache and appended to its gh ledger (j323).
        sandbox_state = f"{sandbox}/xdg-state"
        base_env["XDG_STATE_HOME"] = sandbox_state
        state, bindir = f"{sandbox}/state", f"{sandbox}/bin"
        os.makedirs(state)
        os.makedirs(bindir)
        for name in MOCKS:
            with open(f"{bindir}/{name}", "w") as fh:
                fh.write(SHIM_TEXT.format(name=name))
            os.chmod(f"{bindir}/{name}", 0o755)

        def put(name: str, text: str) -> None:
            with open(f"{state}/{name}", "w") as fh:
                fh.write(text)

        def reset(reviewed: bool = True) -> None:
            """A clean slate; `reviewed` (the default) a review-class review of the head, which every PR needs under
            claude_only (gate 4b): a case about a missing review says reviewed=False."""
            for n in ("calls", "armed", "queued", "merged", "closed", "noarm", "nohead", "pushed", "viewfail", "blind", "independent", "unresolved", "no_blind_field", "unavailable",
                      "mergefail", "cleanrefuse", "directfail", "direct_idle", "inbase", "unasked", "moved", "statusfail", "reviews.json", "reviews_fail", "viewer", "viewer_fail", "jobs.json", "jobs_fail", "shows.json",
                      "waiver.out", "waiver_rc", "presence.out", "ctl_rc", "gh_repos", "modes.json", "trees_fail",
                      "whoami.json", "armed_status", "status_read_fail", "sticky",
                      "mutationfail", "commentfail", "merges_on_disarm", "direct_reads_armed"):
                if os.path.exists(f"{state}/{n}"):
                    os.remove(f"{state}/{n}")
            put("review_rc", "0" if reviewed else "1")
            # arm.main() runs in this process, and the push account is read once per process.
            review_posters.push_account.cache_clear()

        def set_pr(branch: str, body: str, files: list[str], st: str = "OPEN", draft: bool = False) -> None:
            put("pr.json", json.dumps({"number": 7, "state": st, "isDraft": draft, "headRefName": branch,
                                       "headRefOid": HEAD, "baseRefName": "main", "body": body, "files": files,
                                       "title": "the pr", "author": {"login": "gzbot"}}))

        def set_gate(n: int | None, known: bool | None = True, head: str | None = HEAD[:8], no_word: object = ()) -> None:
            row: dict = {"number": 7, "checks": "green", "branch_work_commits": n if isinstance(n, int) else 0, "no_owner_word": no_word if isinstance(no_word, str) else list(no_word)}
            if head is not None:
                row["head"] = head
            if n is not None or known is not None:
                row["work_commits"] = n
            if known is not None:
                row["commits_known"] = known
            put("gate.json", json.dumps([row]))

        def calls() -> str:
            p = f"{state}/calls"
            return open(p).read() if os.path.exists(p) else ""

        def environment(fixture_rules: bool, env: dict | None) -> dict:
            # the sandbox holds the bytecode the stand-ins write (a cached import, ~4x faster start), never the checkout
            e = dict(base_env, MOCK_STATE=state, ARM_ROOT=ROOT, PYTHONPYCACHEPREFIX=f"{sandbox}/pyc", PATH=f"{bindir}:{base_env.get('PATH', '')}",
                     AGENT_FABRIC_PR_GATE=f"{bindir}/pr-gate", AGENT_FABRIC_PR_REVIEW_STATUS=f"{bindir}/pr-review-status",
                     AGENT_FABRIC_PR_SESSION="develop-qzapp/me", AGENT_FABRIC_GZCOORD_INBOX=f"{bindir}/gzcoord-inbox",
                     AGENT_FABRIC_CTL=f"{bindir}/fabric-ctl", AGENT_FABRIC_JOBS=f"{bindir}/fabric-jobs")
            if fixture_rules:
                # Rules named, not found from the clone's remote; the legacy marker is the one the reader counts.
                e.update(AGENT_FABRIC_ARM_CONFIG=GZAPP_CONFIG,
                         AGENT_FABRIC_LEGACY_REVIEW_MARKERS="<!-- gzapp-substitute-review v1 -->")
            e.update(env or {})
            return e

        def cli(*args: str, fixture_rules: bool = True, env: dict | None = None, cwd: str = sandbox,
                split: bool = False, unset: tuple[str, ...] = ()) -> tuple:
            """bin/fabric-pr arm as a process, the mocks on its PATH: (exit, stdout and stderr), or with `split`
            (exit, stdout, stderr); `unset` names variables the process does not get."""
            e = {k: v for k, v in environment(fixture_rules, env).items() if k not in unset}
            r = subprocess.run([SHIM, "arm", *args], env=e, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE if split else subprocess.STDOUT, stdin=subprocess.DEVNULL,
                               text=True, timeout=120, cwd=cwd)
            return (r.returncode, r.stdout, r.stderr) if split else (r.returncode, r.stdout)

        def gh_run(args: list[str], *, input: str | None = None, timeout: float = 0, what: str | None = None) -> str:
            rc, out, err = gh_mock(state, list(args), input or "")
            if rc:
                raise gh.GhError(what or "gh " + " ".join(args[:2]), err.strip() or "failed")
            return out

        def in_base(repo: str, head: str, base: str, cwd: str = ".", note=lambda _: None) -> bool | None:
            """landed.head_in_base in process: the `inbase` state file is git's yes, `unasked` a git it could not
            ask (said through `note`); each question is a call."""
            _log(state, f"landed {repo} {head} {base}\n")
            if os.path.exists(f"{state}/unasked"):
                note("could not ask git: the fake's reason")
                return None
            return os.path.exists(f"{state}/inbase")

        def reader(head: list[str], args: list[str], timeout: int = 600) -> tuple[int, str]:
            rc, out, _ = MOCKS[os.path.basename(head[0])](state, list(args), "")
            return rc, out

        # The fleet default with the review class's review alone required and no additional engine: the mocks
        # simulate that one review of the head, and the cases outside the engines' section are about the gates. That
        # section names its engines.
        claude_only = dict(arm_policy.default(), reviews=["claude"], boundary_reviews=["claude"], additional_reviews=[])

        def run(*args: str, fixture_rules: bool = True, env: dict | None = None, policy: dict | None = None) -> tuple[int, str]:
            """arm.main() in this process, the same environment as the CLI's: gh and the readers are the mocks'
            functions, and the arming policy and GitHub's side (read by the CLI layer) are claude_only with no
            drift. (exit, stdout and stderr in the order written.)"""
            buf = io.StringIO()
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.dict(os.environ, environment(fixture_rules, env), clear=True))
                st.enter_context(mock.patch.object(arm.common, "apply_project_env"))
                st.enter_context(mock.patch.object(gh, "run", gh_run))
                st.enter_context(mock.patch.object(arm, "run_reader", reader))
                st.enter_context(mock.patch.object(arm.landed, "head_in_base", in_base))
                st.enter_context(mock.patch.object(arm_policy, "load", lambda repo, **kw: policy or claude_only))
                st.enter_context(mock.patch.object(repo_policy, "check", lambda repo, policy, api=None: []))
                st.enter_context(contextlib.redirect_stdout(buf))
                st.enter_context(contextlib.redirect_stderr(buf))
                rc = arm.main(list(args))
            return rc, buf.getvalue()

        me = "develop-qzapp/me/feat/x"
        owner = "reviewed; the owner's word given"
        mig = ["infra/db/migrations/0053_x.sql"]

        print("arm: usage")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7"); check("no --basis: exit 2, says so", rc == 2 and "--basis" in out, out)
        rc, out = run("--basis", "x"); check("no number: exit 2", rc == 2, out)
        rc, out = run("7", "--basis", "x", "--boundary", "--no-boundary", "why")
        check("--boundary with --no-boundary: exit 2", rc == 2, out)
        rc, out = run("--help"); check("--help prints the gates, exit 0", rc == 0 and "SECURITY-BOUNDARY" in out, out)
        check("…and the merge command as the run issues it", "--merge --auto\n--match-head-commit <head>" in out, out)
        check("…and the boundary sentence the comment carries at 8 or more",
              "a security boundary armed at 8 or more\nwithout the owner's word adds a sentence saying so" in out, out)

        print("arm: gate 1 — open and not a draft")
        reset(); set_pr(me, "plain", ["docs/a.md"], "MERGED"); set_gate(9)
        rc, out = run("7", "--basis", "b"); check("a merged PR is refused", rc == 1 and "MERGED, not open" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"], "OPEN", True)
        rc, out = run("7", "--basis", "b"); check("a draft is refused", rc == 1 and "draft" in out, out)

        print("arm: gate 2 — another session's PR")
        reset(); set_pr("develop-qzapp/other/feat/x", "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b"); check("refused by branch prefix", rc == 1 and "not this session's" in out, out)
        check("nothing armed on a refusal", "pr merge" not in calls(), calls())
        rc, out = run("7", "--basis", "b", "--any-owner"); check("--any-owner overrides", rc == 0 and "ARMED #7" in out, out)

        print("arm: gate 3 — AWAITING-SUPPLY without its range line")
        reset(); set_pr(me, "AWAITING-SUPPLY: develop-qzapp/db-admin\nAWAITING-SUPPLY: web-dev-01\n\n"
                            "aaaaaaa1..bbbbbbb2: web-dev-01 (web-dev)", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        check("the unmet login is named", rc == 1 and "AWAITING-SUPPLY db-admin with no range line" in out, out)
        check("the login with a range line passes", "web-dev-01 with no range" not in out, out)
        reset(); set_pr(me, "AWAITING-SUPPLY: db-admin\n\n3ebdb83a..9f00aa11: db-admin (db-admin)", ["docs/a.md"])
        rc, out = run("7", "--basis", "b"); check("with its range line the PR arms", rc == 0, out)

        print("arm: gate 4 — the security boundary needs a review of the head")
        reset(reviewed=False); set_pr(me, "plain", mig + ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        check("a migration with no review: refused", rc == 1 and "no review-class review of the current head" in out, out)
        check("asked pr-review-status for the PR as --json", "7 -q --json" in calls().splitlines(), calls())
        reset(); set_pr(me, "plain", ["apps/backend_dotnet/src/Gzapp.Infrastructure/Auth/DriverIdentity.cs"]); put("review_rc", "0")
        rc, out = run("7", "--basis", "b")
        check("an Auth/ change reviewed, 9 work commits, no owner's word: armed",
              rc == 0 and "has the review class's review, and no unresolved thread" in out and "ARMED #7" in out, out)
        marked = "armed on the count rule (8 or more work commits) without the owner's word."
        check("…and the comment says it is a boundary armed without the owner's word",
              f"pr comment 7 --body Arming basis: b — 9 work commits, head abcdef01. Security boundary, {marked}"
              in calls(), calls())
        set_gate(17); rc, out = run("7", "--basis", "b")
        check("…at 17, no owner's word: armed", rc == 0 and "ARMED #7" in out, out)
        set_gate(8); reset(); put("review_rc", "0"); rc, out = run("7", "--basis", "b")
        check("…at 8, no owner's word: armed, and marked", rc == 0 and "ARMED #7" in out and marked in calls(), calls())
        reset(); put("review_rc", "0"); rc, out = run("7", "--basis", owner)
        check("…at 8 WITH the owner's word: armed, not marked as without it",
              rc == 0 and "ARMED #7" in out and "Security boundary" not in calls(), calls())
        set_gate(7); reset(); put("review_rc", "0"); rc, out = run("7", "--basis", "b")
        check("…at 7, no owner's word: refused, the count named",
              rc == 1 and "7 work commits — a security-boundary change under 8 arms only on the owner's word" in out, out)
        check("…and nothing armed", "pr merge" not in calls(), calls())
        rc, out = run("7", "--basis", owner)
        check("…at 7 with the review AND the owner's word: armed",
              rc == 0 and "has the review class's review, and no unresolved thread" in out and "ARMED #7" in out, out)
        check("…and not marked as armed without it", "Security boundary" not in calls(), calls())
        for n in (3, 20):
            reset(reviewed=False); set_gate(n); rc, out = run("7", "--basis", owner)
            check(f"…at {n} with the owner's word but no review: refused",
                  rc == 1 and "no review-class review of the current head" in out, out)
            reset(); set_gate(n); put("review_rc", "0"); put("unresolved", "1"); rc, out = run("7", "--basis", owner)
            check(f"…at {n} with the owner's word, reviewed, one thread open: refused",
                  rc == 1 and "with 1 unresolved review thread(s)" in out, out)
        set_gate(9)
        for path, label in (("apps/backend_dotnet/src/Gzapp.Admin/Drivers/AdminDriverDirectoryRepository.cs", "Drivers/"),
                            ("packages/web-shared/src/auth/refresh.ts", "a lowercase client auth/ (case-insensitive)"),
                            ("apps/backend_dotnet/src/Gzapp.Persistence/Consent/ConsentRepository.cs", "Consent/")):
            reset(reviewed=False); set_pr(me, "plain", [path])
            rc, out = run("7", "--basis", "b")
            check(f"{label} with no review: refused", rc == 1 and "no review-class review of the current head" in out, out)
        reset(); set_pr(me, "plain", ["apps/backend_dotnet/src/Gzapp.Persistence/DriverPositions/Store.cs"]); put("review_rc", "5")
        rc, out = run("7", "--basis", "b"); check("Regime 3 positions with no review coming (exit 5): refused", rc == 1, out)
        reset(); set_pr(me, "plain", mig); put("review_rc", "0"); put("blind", ""); put("independent", "abcdef01")
        rc, out = run("7", "--basis", owner)
        check("an independent review of the head, reader exit 0: not the boundary's review",
              rc == 1 and "no review-class review of the current head" in out, out)
        reset(); set_pr(me, "plain", mig); put("review_rc", "0"); put("blind", "1234abcd")
        rc, out = run("7", "--basis", owner)
        check("a blind review of an EARLIER commit: refused", rc == 1 and "no review-class review of the current head" in out, out)
        reset(); set_pr(me, "plain", mig); put("review_rc", "0"); put("unresolved", "2")
        rc, out = run("7", "--basis", owner)
        check("2 threads open: refused, the count named", rc == 1 and "with 2 unresolved review thread(s)" in out, out)
        reset(); set_pr(me, "plain", mig); put("review_rc", "0"); put("unresolved", "null")
        rc, out = run("7", "--basis", owner)
        check("unresolved_threads null: exit 2, never read as zero", rc == 2 and "no unresolved_threads count" in out, out)
        reset(); set_pr(me, "plain", mig); put("review_rc", "0"); put("no_blind_field", "")
        rc, out = run("7", "--basis", owner)
        check("no blind.rows: exit 2", rc == 2 and "carried no blind.rows" in out, out)
        reset(); put("review_rc", "2")
        rc, out = run("7", "--basis", "b"); check("pr-review-status exit 2: exit 2", rc == 2, out)
        # Outside the boundary the review-class gate is not applied; gate 4b still asks the policy's engines (claude).
        reset(); set_pr(me, "plain", ["docs/adr/ADR-054-privacy-regime-separation-four-regimes.md",
                                      "infra/local/grafana/provisioning/dashboards/x.json", "docs/devices/eye-beacon.md"])
        rc, out = run("7", "--basis", "b")
        check("docs and local-infra paths matching a boundary word still pass", rc == 0 and "not a security-boundary change" in out
              and "has the review class's review" not in out and "review=head reviewed: claude ✓ (head abcdef01)" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md", "product/i18n/ka-GE.json"])
        rc, out = run("7", "--basis", "b")
        check("docs + i18n pass on the engines' review alone", rc == 0 and "not a security-boundary change" in out
              and "has the review class's review" not in out and "review=head reviewed: claude ✓ (head abcdef01)" in out, out)
        check("…and the review status was asked once, by gate 4b", calls().splitlines().count("7 -q --json") == 1, calls())
        reset(reviewed=False); set_pr(me, "plain", ["docs/a.md"])
        rc, out = run("7", "--basis", "b", "--boundary")
        check("--boundary forces the gate on a docs PR", rc == 1 and "no review-class review" in out, out)
        reset(reviewed=False); set_pr(me, "plain", ["apps/backend_dotnet/src/Gzapp.Infrastructure/Auth/Tokens.cs->docs/tokens.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        check("a file renamed OUT of a boundary directory is judged by its old name too",
              rc == 1 and "no review-class review" in out, out)

        print("arm: gate 4 — a waiver, read from the relay and checked against the fabric")
        cto, mid = "develop-qzapp/architect-cto-01", "01a10593-0000-7000-8000-00000000c7f0"
        with open(os.path.join(FIXTURES, "gzapp-gh", "arm.json")) as fh:
            rules = json.load(fh)
        rules["waiver_role"] = "architect-cto"
        put("waiver-rules.json", json.dumps(rules))
        rules.pop("waiver_role")
        put("no-waiver-rules.json", json.dumps(rules))
        wenv = {"AGENT_FABRIC_ARM_CONFIG": f"{state}/waiver-rules.json"}

        waives = f"gzapi-org/gzapp#7@{HEAD[:8]}"
        verified_row = {"carrier": "interweave", "sender_verified": True}

        def set_waiver(addressed: bool = True, typ: str = "DECISION", sender: str = cto, frm: str | None = None,
                       role_line: str = "architect-cto", text: str = "Waived for #7: comment-only DDL.",
                       line: str | None = waives, to: str | None = "develop-qzapp/me", extra: dict | None = None,
                       message_id: str | None = mid, replay: dict | None = None) -> None:
            """The replay's JSON; `replay` is its carrier fields (W3's journal answer), by default a carrier's verified row."""
            if not addressed:
                put("waiver.out", json.dumps({"addressed": False, "seq": 4242}) + "\n"); put("waiver_rc", "2"); return
            meta = {"FROM": frm if frm is not None else sender, "ROLE": role_line, "PROJECT": "gzapp"}
            if to is not None:
                meta["TO"] = to
            if message_id is not None:
                meta["MESSAGE-ID"] = message_id
            if line is not None:
                meta["WAIVES"] = line
            meta.update(extra or {})
            put("waiver.out", json.dumps({"addressed": True, "seq": 4242, "sender": sender, "when": "t", "type": typ,
                                          "metadata": meta, "text": f"[GZCOORD/1] {typ}\n" + text,
                                          **(replay if replay is not None else verified_row)}) + "\n")
            put("waiver_rc", "0")

        def set_presence(role: str | None = "architect-cto", account: str = "architect-cto-01",
                         host: str = "develop-qzapp", status: str = "ok", pstatus: str = "ok") -> None:
            put("presence.out", json.dumps({"account": account, "host": host, "status": status, "op": "presence",
                                            "presence": {"status": pstatus, "online": True, "role": role}}) + "\n")

        why = "comment-only DDL"

        def waive(*extra: str, basis: str = "nine at the gate", env: dict | None = None) -> tuple[int, str]:
            return run("7", "--basis", basis, "--no-boundary", why, "--waiver", mid, *extra, env=env or wenv)

        reset(); set_pr(me, "plain", mig); set_gate(9)
        rc, out = run("7", "--basis", "the owner's word", "--no-boundary", why, env=wenv)
        check("--no-boundary without --waiver: exit 2, nothing armed", rc == 2 and "come together" in out
              and "pr merge" not in calls(), out)
        rc, out = run("7", "--basis", "b", "--waiver", mid, env=wenv)
        check("--waiver without --no-boundary: exit 2", rc == 2 and "come together" in out, out)
        rc, out = run("7", "--basis", "b", "--no-boundary", why, "--waiver", env=wenv)
        check("--waiver with no value: exit 2", rc == 2 and "--waiver needs" in out, out)

        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
        rc, out = waive()
        check("a waiver from the role's holder, addressed here, naming the PR: armed",
              rc == 0 and "boundary gate WAIVED by architect-cto-01" in out and "ARMED #7" in out, out)
        check("…the comment records the login, the message and the reason",
              f"Boundary gate waived by architect-cto-01 ({mid}): {why}." in calls(), calls())
        check("…and a waived boundary is not marked as armed without the owner's word",
              "Security boundary" not in calls(), calls())
        check("…the replay asked by the id given, the role asked of fabric-ctl for the sender's login",
              f"replay --replay {mid} --json" in calls() and "ctl architect-cto-01 presence --json" in calls(), calls())
        check("…the review class's gate lifted (only gate 4b's engines asked) and no owner's word needed",
              calls().splitlines().count("7 -q --json") == 1 and "has the review class's review" not in out
              and "owner's word" not in out, calls())
        reset(reviewed=False); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
        rc, out = waive()
        check("…but a waived boundary with no review at all: refused, naming claude (the waiver lifts gate 4, not 4b)",
              rc == 1 and "boundary gate WAIVED" in out and "by the claude engine" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
        rc, out = run("7", "--basis", "b", "--no-boundary", why, "--waiver", "4242", env=wenv)
        check("a waiver named by relay seq: the comment records its MESSAGE-ID", rc == 0
              and f"waived by architect-cto-01 ({mid})" in calls(), calls())
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(line=f"GZAPI-ORG/GZAPP#7@{HEAD[:16].upper()}"); set_presence()
        rc, out = waive(); check("WAIVES: the repository case-insensitive, a longer head prefix in capitals", rc == 0, out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
        rc, out = waive("--dry-run")
        check("a dry run checks the waiver and posts nothing", rc == 0 and "WAIVED" in out and "pr comment" not in calls()
              and "replay --replay" in calls(), out)

        for label, setup, said in (
                ("not addressed to this session", lambda: set_waiver(addressed=False), "not addressed to this session"),
                ("an INFO, not a DECISION or REPLY", lambda: set_waiver(typ="INFO"), "not a DECISION or REPLY"),
                ("a REQUEST", lambda: set_waiver(typ="REQUEST"), "not a DECISION or REPLY"),
                ("a FROM other than the verified sender's", lambda: set_waiver(frm="develop-qzapp/me"), "says FROM"),
                ("declining #7, with no WAIVES line", lambda: set_waiver(text="I do NOT waive #7.", line=None), "has no WAIVES"),
                ("whose WAIVES line names another PR", lambda: set_waiver(line=f"gzapi-org/gzapp#70@{HEAD[:8]}"),
                 "WAIVES gzapi-org/gzapp#70, not gzapi-org/gzapp#7"),
                ("whose WAIVES line names another repository", lambda: set_waiver(line=f"gzapi-org/other#7@{HEAD[:8]}"),
                 "WAIVES gzapi-org/other#7, not"),
                ("for an earlier head", lambda: set_waiver(line="gzapi-org/gzapp#7@12345678"),
                 "WAIVES head 12345678, and #7's head is now abcdef012345"),
                ("whose head is under 8 hex", lambda: set_waiver(line=f"gzapi-org/gzapp#7@{HEAD[:7]}"), "has no WAIVES"),
                ("with the WAIVES text in its body only", lambda: set_waiver(text=f"WAIVES: {waives}", line=None), "has no WAIVES"),
                ("sent to the role, not to this login", lambda: set_waiver(to=None, extra={"TO-ROLE": "python-dev"}),
                 "not sent TO develop-qzapp/me (a broadcast or a role address)"),
                ("broadcast", lambda: set_waiver(to=None, extra={"BROADCAST": "true"}), "a broadcast or a role address"),
                ("sent TO another login", lambda: set_waiver(to="develop-qzapp/other"), "(TO develop-qzapp/other)"),
                ("from the arming session itself", lambda: set_waiver(sender="develop-qzapp/me"), "the login arming"),
                ("from the arming login on another host", lambda: set_waiver(sender="far-host/me"), "the login arming")):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_presence(); setup()
            rc, out = waive()
            check(f"a waiver {label}: refused, nothing armed", rc == 1 and said in out and "pr merge" not in calls()
                  and "pr comment" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(sender="develop-qzapp/backend-dev-01")
        set_presence(role="backend-dev", account="backend-dev-01")
        rc, out = waive()
        check("a sender holding another role, its ROLE line claiming architect-cto: refused — the fabric's record wins",
              rc == 1 and "who holds backend-dev, not architect-cto" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence(role=None)
        rc, out = waive(); check("a sender holding no role: refused", rc == 1 and "holds no role" in out, out)

        # W4 of the InterWeave-only cutover (the owner's D4, 2026-11-13): the replay answers from the journal first, and
        # every row counts only with the sender that carrier verified, equal to FROM.
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(replay=verified_row); set_presence()
        rc, out = waive()
        check("a waiver the carrier brought, its sender verified and equal to FROM: armed",
              rc == 0 and "boundary gate WAIVED by architect-cto-01" in out and "ARMED #7" in out, out)
        for label, setup, said in (
                ("its sender not verified", lambda: set_waiver(replay=dict(verified_row, sender_verified=False)),
                 f"was carried by interweave from {cto}, a sender it did not verify"),
                ("verified true but no carrier named", lambda: set_waiver(replay={"carrier": None, "sender_verified": True}),
                 "was carried by no carrier"),
                ("sender_verified absent", lambda: set_waiver(replay={"carrier": "interweave"}), "a sender it did not verify"),
                ("sender_verified a string, not true", lambda: set_waiver(replay=dict(verified_row, sender_verified="true")),
                 "a sender it did not verify"),
                ("no carrier yet (null), unverified", lambda: set_waiver(replay={"carrier": None, "sender_verified": False}),
                 "was carried by no carrier"),
                ("a verified sender other than FROM", lambda: set_waiver(replay=verified_row, frm="develop-qzapp/other-01"),
                 f"was carried by interweave from the verified sender {cto} but says FROM develop-qzapp/other-01")):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_presence(); setup()
            rc, out = waive()
            check(f"a carrier's waiver, {label}: refused, naming which, nothing armed", rc == 1 and said in out
                  and "pr merge" not in calls() and "pr comment" not in calls(), out)
        # W15: the relay vouched for no sender, so a row it brought is refused like any unverified row; a row whose
        # sender a carrier verified is judged by that sender whichever carrier was first. The positive control is the
        # interweave row above, armed.
        relay = {"carrier": "claude-bridge", "sender_verified": False}
        for label, setup, said in (
                ("a relay row, unverified", lambda: set_waiver(replay=relay),
                 f"was carried by claude-bridge from {cto}, a sender it did not verify"),
                ("a replay that names no carrier (pre-W3)", lambda: set_waiver(replay={}), "was carried by no carrier"),
                ("a relay row, FROM other than its sender", lambda: set_waiver(replay=relay, frm="develop-qzapp/me"),
                 "a sender it did not verify")):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_presence(); setup()
            rc, out = waive()
            check(f"{label}: refused, nothing armed", rc == 1 and said in out
                  and "pr merge" not in calls() and "pr comment" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(replay=dict(relay, sender_verified=True)); set_presence()
        rc, out = waive()
        check("a relay row a carrier later verified: judged by the verified sender, as any carrier's: armed",
              rc == 0 and "ARMED #7" in out, out)
        check("arm no longer carries the relay's name", not hasattr(arm, "RELAY_CARRIER"))

        for label, setup in (
                ("the replay finds no message (exit 1, no JSON)", lambda: (put("waiver.out", ""), put("waiver_rc", "1"))),
                ("the relay is down (exit 0, no JSON)", lambda: (put("waiver.out", "gzcoord: relay unreachable\n"), put("waiver_rc", "0"))),
                ("a refused token (exit 4)", lambda: (put("waiver.out", ""), put("waiver_rc", "4"))),
                ("JSON with no addressed field", lambda: (put("waiver.out", '{"seq": 1}'), put("waiver_rc", "0"))),
                ("addressed, with a failing exit", lambda: (set_waiver(), put("waiver_rc", "1"))),
                ("not addressed, with exit 0", lambda: (set_waiver(addressed=False), put("waiver_rc", "0")))):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_presence(); setup()
            rc, out = waive()
            check(f"{label}: exit 2, nothing posted", rc == 2 and "could not be read from the journal or the relay" in out
                  and "pr comment" not in calls() and "pr merge" not in calls(), out)
        for label, setup in (
                ("fabric-ctl fails", lambda: (set_presence(), put("ctl_rc", "3"))),
                ("fabric-ctl says no answer", lambda: set_presence(status="no answer")),
                ("presence could not be read", lambda: set_presence(pstatus="error")),
                ("presence for another account", lambda: set_presence(account="architect-cto-02")),
                ("fabric-ctl prints nothing", lambda: put("presence.out", ""))):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); setup()
            rc, out = waive()
            check(f"{label}: exit 2, the role unread is not a refusal nor a pass", rc == 2
                  and "could not say which role" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence(host="far-host")
        rc, out = waive()
        check("presence for another host: exit 2, the host it named said, not a silent presence", rc == 2
              and "presence places architect-cto-01 on far-host" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
        rc, out = waive(env={"AGENT_FABRIC_ARM_CONFIG": f"{state}/no-waiver-rules.json"})
        check("an arm.json with no waiver_role: exit 2, and the relay not asked", rc == 2 and "names no waiver_role" in out
              and "replay" not in calls() and "pr merge" not in calls(), out)
        put("bad-role.json", json.dumps(dict(rules, waiver_role="")))
        rc, out = waive(env={"AGENT_FABRIC_ARM_CONFIG": f"{state}/bad-role.json"})
        check("a waiver_role that is not a slug: exit 2", rc == 2 and "not a usable arm.json" in out, out)
        for bad in (" architect-cto", "Architect CTO", "ghost-role"):
            reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
            put("bad-role.json", json.dumps(dict(rules, waiver_role=bad)))
            rc, out = waive(env={"AGENT_FABRIC_ARM_CONFIG": f"{state}/bad-role.json"})
            check(f"waiver_role {bad!r}, not a catalogue slug: exit 2, the relay not asked",
                  rc == 2 and "is not a role of identities/roles/catalog.json" in out and "replay" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(message_id=None); set_presence()
        rc, out = run("7", "--basis", "b", "--no-boundary", why, "--waiver", "4242", env=wenv)
        check("a waiver with no MESSAGE-ID: exit 2, never recorded under the seq typed",
              rc == 2 and "carries no MESSAGE-ID" in out and "pr comment" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(message_id=""); set_presence()
        rc, out = run("7", "--basis", "b", "--no-boundary", why, "--waiver", "4242", env=wenv)
        check("a waiver whose MESSAGE-ID is empty: exit 2 too, nothing posted",
              rc == 2 and "carries no MESSAGE-ID" in out and "pr comment" not in calls(), out)

        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); set_waiver(addressed=False)
        rc, out = waive()
        check("a waiver on a PR that matched no boundary: armed, said, not read", rc == 0
              and "the waiver " + mid + " is not needed, not read, and not recorded" in out
              and "replay" not in calls() and "ctl " not in calls(), out)
        check("…and the comment carries no waiver", "pr comment 7 --body Arming basis: nine at the gate — 9 work commits,"
              " head abcdef01.\n" in calls() and "waived" not in calls(), calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); set_waiver(); set_presence()
        rc, out = run("7", "--basis", "b", "--boundary", "--no-boundary", why, "--waiver", mid, env=wenv)
        check("--boundary with a waiver still contradicts: exit 2", rc == 2 and "contradict" in out, out)

        # A waived boundary is judged as no boundary at the count rule too:
        # under 8, a class the files confirm arms it without the owner's word,
        # where the same PR reviewed but unwaived needs that word.
        put("ddl-rules.json", json.dumps(dict(rules, waiver_role="architect-cto",
                                              classes=dict(rules.get("classes") or {}, ddl="^infra/db/migrations/"))))
        denv = {"AGENT_FABRIC_ARM_CONFIG": f"{state}/ddl-rules.json"}
        reset(); set_pr(me, "Class: ddl", mig); set_gate(2); set_waiver(); set_presence()
        rc, out = waive(basis="two commits", env=denv)
        check("a waived boundary at 2 under a confirmed class: armed at the gate as the class",
              rc == 0 and "under 8, arms at the gate as ddl" in out and "ARMED #7" in out, out)
        reset(); set_pr(me, "Class: ddl", mig); set_gate(2); put("review_rc", "0")
        rc, out = run("7", "--basis", "two commits", env=denv)
        check("…the same PR reviewed but not waived: refused without the owner's word",
              rc == 1 and "whatever class is stated" in out, out)

        print("arm: the policy's reviews — each required engine has reviewed the current head (ADR-053 rule 6)")
        d = arm_policy.default()
        check("the built-in default requires claude and asks codex as an additional review",
              (d["reviews"], d["boundary_reviews"], d["additional_reviews"]) == (["claude"], ["claude"], ["codex"]), str(d))
        both = dict(claude_only, reviews=["claude", "codex"], boundary_reviews=["claude", "codex"])
        # Gate 4 asks a review only of a boundary or a direct repository; a plain PR's review is gate 4b's, whatever
        # engines the policy names (#235, Codex finding 1: ["claude"] alone once skipped it and armed with none).
        reset(reviewed=False); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        check("a claude-only policy, a plain PR with no review: refused, naming claude",
              rc == 1 and "by the claude engine" in out and "engines required: claude)" in out and "pr merge" not in calls(), out)
        check("…naming the post with the PR", "then `fabric-pr post-review 7` with its report" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        check("…with the claude review of the head: armed", rc == 0 and "ARMED #7" in out
              and "review=head reviewed: claude ✓ (head abcdef01)" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0")
        rc, out = run("7", "--basis", "b", policy=both)
        check("a policy requiring claude and codex, only the claude review of the head: refused, naming codex",
              rc == 1 and "by the codex engine" in out and "review=claude ✓ codex ✗ (head abcdef01)" in out
              and "pr merge" not in calls(), out)
        check("…naming the codex command as it runs: the PR, a request ending at the head",
              "`fabric-review --engine codex 7 REQUEST` with a ranged request ending at abcdef01" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01:codex")
        rc, out = run("7", "--basis", "b", policy=both)
        check("codex required, only the codex review: refused, naming claude", rc == 1 and "by the claude engine" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01 abcdef01:codex")
        rc, out = run("7", "--basis", "b", policy=both)
        check("both engines reviewed the head: armed", rc == 0 and "ARMED #7" in out
              and "review=head reviewed: claude ✓ codex ✓ (head abcdef01)" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01 12345678:codex")
        rc, out = run("7", "--basis", "b", policy=both)
        check("a codex review of an older head does not count", rc == 1 and "by the codex engine" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01 abcdef01:codex")
        put("unresolved", "1")
        rc, out = run("7", "--basis", "b", policy=both)
        check("both reviewed but a thread (a P1 or P2 of either engine) is open: refused",
              rc == 1 and "unresolved review thread" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01:codex")
        rc, out = run("7", "--basis", "b", policy=dict(claude_only, reviews=["codex"]))
        check("a policy naming only codex needs only codex", rc == 0 and "ARMED #7" in out, out)
        bnd = dict(claude_only, boundary_reviews=["claude", "codex"])
        reset(); set_pr(me, "plain", mig); set_gate(9); put("review_rc", "0")
        rc, out = run("7", "--basis", "b", policy=bnd)
        check("boundary_reviews: a boundary change reviewed by claude alone is refused for codex", rc == 1 and "by the codex engine" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b", policy=bnd)
        check("…and a PR outside the boundary is not asked for it", rc == 0 and "ARMED #7" in out, out)
        reset(); set_pr(me, "plain", mig); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01:codex")
        rc, out = run("7", "--basis", "b")
        check("a claude-only policy: a codex review of the head is not the boundary's review-class review (review of #220, F1)",
              rc == 1 and "no review-class review" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01:codex")
        rc, out = run("7", "--basis", "b", policy=dict(claude_only, mode="direct"))
        check("…nor a direct repository's", rc == 1 and "no review-class review" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", mig); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01 abcdef01:codex")
        rc, out = run("7", "--basis", "b")
        check("…while the review class's own review of the head, beside a codex one, still arms", rc == 0 and "ARMED #7" in out, out)

        print("arm: gate 4d — a change to the review machinery is reviewed by main's (agent-fabric ADR-065 §5 rule 8)")
        # The clone the engine is checked in: e0 on origin's main, e1 a local commit origin does not have.
        eng = f"{sandbox}/engine-clone"
        eg = lambda *a: subprocess.run(["git", "-C", eng, *a], env=git_env(), check=True, capture_output=True,
                                       text=True).stdout.strip()
        os.makedirs(eng)
        eg("init", "-q", "-b", "main")
        eg("commit", "-q", "--allow-empty", "-m", "e0")
        e0 = eg("rev-parse", "HEAD")
        eg("update-ref", "refs/remotes/origin/main", e0)
        eg("commit", "-q", "--allow-empty", "-m", "e1")
        e1 = eg("rev-parse", "HEAD")
        machinery = ["tools/fabric/github/arm.py", "docs/a.md"]
        # The rule judges only the engine's own repository, its root's origin: engine roots whose origin is the
        # repository the mocks serve (this clone doubles as one), another repository, and none.
        eg("remote", "add", "origin", "git@github.com:gzapi-org/gzapp.git")
        engine_roots = {"same": eng}
        # "unfetched": the engine's repository as origin, but no origin/main to read the engine against.
        for name, url in (("other", "https://github.com/BlueTeam-OU/agent-fabric.git"), ("no-origin", None),
                          ("unfetched", "git@github.com:gzapi-org/gzapp.git")):
            engine_roots[name] = f"{sandbox}/engine-{name}"
            subprocess.run(["git", "init", "-q", engine_roots[name]], env=git_env(), check=True, capture_output=True)
            if url:
                subprocess.run(["git", "-C", engine_roots[name], "remote", "add", "origin", url], env=git_env(),
                               check=True, capture_output=True)

        def run4d(*args: str, policy: dict | None = None, clone: str | None = eng, engine_root: str = "same") -> tuple[int, str]:
            with mock.patch.dict(os.environ, git_env(), clear=False), \
                    mock.patch.object(arm.review_coverage, "clone_for", lambda repo, cwd=None: clone), \
                    mock.patch.object(arm.review_brief, "FABRIC_ROOT", engine_roots[engine_root]):
                return run(*args, policy=policy)

        for label, blind, refused, says in (
            ("a machinery PR whose review's engine is a clean commit on origin/main: armed, gate 4d passed",
             f"abcdef01:claude:{e0}", False, "gate 4d: the review-machinery change has each engine's review (claude)"),
            ("a dirty engine: not counted, refused", f"abcdef01:claude:{e0}-dirty", True, "was dirty"),
            ("an engine not on origin/main: refused", f"abcdef01:claude:{e1}", True, "is not an ancestor of origin/main"),
            ("an unknown engine: refused", "abcdef01:claude:unknown", True, "engine is unknown"),
            ("a review with no engine (a marker from before the rule): refused", "abcdef01", True, "names no engine"),
            ("a clean engine on an older head's review only: refused", f"12345678:claude:{e0} abcdef01", True,
             "names no engine"),
        ):
            reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", blind)
            rc, out = run4d("7", "--basis", "b")
            if refused:
                check(label, rc == 1 and "gate 4d" in out and says in out and "ADR-065 §5 rule 8" in out
                      and "tools/fabric/github/arm.py" in out and "pr merge" not in calls(), out)
            else:
                check(label, rc == 0 and "ARMED #7" in out and says in out, out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", "abcdef01")
        rc, out = run4d("7", "--basis", owner)
        check("…the review with no engine, the owner's word in the basis: armed, said, and the comment records it",
              rc == 0 and "ARMED #7" in out and "gate 4d: NOT MET" in out and "arming on the owner's word" in out
              and "Gate 4d (agent-fabric ADR-065 §5 rule 8) armed on the owner's word" in calls(), out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0}-dirty")
        rc, out = run4d("7", "--basis", "b", "--authorization", "01a2")
        check("…an --authorization is no owner's word: refused at gate 4d before it is read",
              rc == 1 and "gate 4d" in out and "replay" not in calls(), out)
        reset(); set_pr(me, "plain", [*mig, *machinery]); set_gate(9); set_waiver(); set_presence()
        put("blind", f"abcdef01:claude:{e0}-dirty")
        with mock.patch.object(arm.review_brief, "FABRIC_ROOT", eng):
            rc, out = waive()
        check("…a boundary waiver lifts gate 4 and not 4d: a machinery PR's dirty-engine review is refused",
              rc == 1 and "boundary gate WAIVED" in out and "gate 4d" in out and "was dirty" in out
              and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0}")
        rc, out = run4d("7", "--basis", "b", clone=None)
        check("…no clone of the PR's repository at hand: the engine root answers, armed",
              rc == 0 and "ARMED #7" in out, out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0}")
        rc, out = run4d("7", "--basis", "b", clone=engine_roots["no-origin"])
        check("…a PR clone that lacks the engine's commit: the engine root answers, armed",
              rc == 0 and "ARMED #7" in out, out)
        for label, blind, clone, refused, says in (
            ("an engine root with no origin/main: the PR's clone answers, a clean engine on its main armed",
             f"abcdef01:claude:{e0}", eng, False, "gate 4d: the review-machinery change"),
            ("…an engine off its main: refused, naming the clone that answered", f"abcdef01:claude:{e1}", eng, True,
             f"is not an ancestor of origin/main in {eng}"),
            ("…and no clone at hand either: the engine cannot be checked, refused", f"abcdef01:claude:{e0}", None, True,
             "cannot be found in the engine root"),
        ):
            reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", blind)
            rc, out = run4d("7", "--basis", "b", clone=clone, engine_root="unfetched")
            check(label, (rc == 1 and "gate 4d" in out and "pr merge" not in calls()) if refused
                  else (rc == 0 and "ARMED #7" in out), out)
            check(f"{label}: says {says!r}", says in out, out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0} abcdef01:codex:{e0}-dirty")
        rc, out = run4d("7", "--basis", "b", policy=both)
        check("claude and codex required, codex's review rendered dirty: refused, naming codex",
              rc == 1 and "gate 4d" in out and "codex: its engine" in out and "claude:" not in out.split("gate 4d", 1)[1], out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0} abcdef01:codex:{e0}")
        rc, out = run4d("7", "--basis", "b", policy=both)
        check("…both engines clean on main: armed", rc == 0 and "ARMED #7" in out and "(claude, codex)" in out, out)
        # Gate 4d asks pr-review-status again after 4b; an answer that changed between the two calls is what reaches
        # its own refusals. Only the call made from check_review_machinery is rewritten: 4b reads the mock's answer.
        real_status = arm.review_status

        def status_changed_at_4d(rewrite):
            def status(num):
                rs = real_status(num)
                return rewrite(rs) if sys._getframe(1).f_code.co_name == "check_review_machinery" else rs
            return mock.patch.object(arm, "review_status", status)

        for label, rewrite, says in (
            ("gate 4d's answer carries no blind.rows: cannot judge, refused",
             lambda rs: {**rs, "blind": {"count": 0}}, "carried no blind.rows for #7 — cannot judge gate 4d"),
            ("gate 4d's answer has no review of the head: refused, saying so",
             lambda rs: {**rs, "blind": {"count": 1, "rows": [dict(rs["blind"]["rows"][0], commit_sha8="12345678")]}},
             "claude: no review of abcdef01"),
        ):
            reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0}")
            with status_changed_at_4d(rewrite):
                rc, out = run4d("7", "--basis", "b")
            check(label, rc != 0 and says in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", f"abcdef01:claude:{e0} abcdef01:codex:{e0}-dirty")
        rc, out = run4d("7", "--basis", "b", policy=dict(claude_only, additional_reviews=["codex"]))
        check("…an additional engine's dirty review is never required: armed on claude's",
              rc == 0 and "ARMED #7" in out, out)
        for label, blind in (("a PR outside the set, no engine on its review: armed, gate 4d not asked", "abcdef01"),
                             ("…a dirty engine: armed the same", f"abcdef01:claude:{e0}-dirty")):
            reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("blind", blind)
            rc, out = run4d("7", "--basis", "b")
            check(label, rc == 0 and "ARMED #7" in out and "gate 4d: no review-machinery path changed" in out, out)
        for label, blind in (("another repository's machinery-path PR, no engine on its review: armed, gate 4d not asked",
                              "abcdef01"),
                             ("…a dirty engine: armed the same", f"abcdef01:claude:{e0}-dirty")):
            reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", blind)
            rc, out = run4d("7", "--basis", "b", engine_root="other")
            check(label, rc == 0 and "ARMED #7" in out and "gate 4d: gzapi-org/gzapp is not the engine's repository" in out
                  and "Gate 4d" not in calls(), out)
        reset(); set_pr(me, "plain", machinery); set_gate(9); put("blind", "abcdef01")
        rc, out = run4d("7", "--basis", "b", engine_root="no-origin")
        check("an engine root whose origin cannot be read: the rule applies, a review with no engine refused",
              rc == 1 and "gate 4d" in out and "names no engine" in out and "pr merge" not in calls(), out)

        print("arm: a direct repository — the waiver lifts the boundary's gate only; the merge is read back as a merge")
        rules = json.load(open(GZAPP_CONFIG))
        rules["waiver_role"] = "architect-cto"
        put("direct-waiver-rules.json", json.dumps(rules))
        dwenv = {"AGENT_FABRIC_ARM_CONFIG": f"{state}/direct-waiver-rules.json"}
        direct_policy = dict(claude_only, mode="direct")
        for reviewed in (False, True):
            reset(reviewed=reviewed); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence()
            rc, out = run("7", "--basis", "b", "--no-boundary", why, "--waiver", mid, env=dwenv, policy=direct_policy)
            check("a waived boundary change on a direct repository " + ("with the review of its head: merged" if reviewed
                  else "with no review of its head: refused (the waiver lifts gate 4, not 4b), nothing merged"),
                  (rc == 0 and "MERGED #7" in out) if reviewed else
                  (rc == 1 and "no review-class review" in out and "pr merge" not in calls()), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b", policy=direct_policy)
        check("a direct repository's merge that reads merged: exit 0", rc == 0 and "MERGED #7" in out
              and "pr merge 7 --merge --match-head-commit" in calls() and "--auto" not in calls(), out + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("direct_reads_armed", "")
        rc, out = run("7", "--basis", "b", policy=direct_policy)
        check("…one that reads armed after the merge is not a merge: exit 2, said",
              rc == 2 and "reads 'armed' after gh pr merge on a direct repository, not merged" in out and "ARMED" not in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("direct_reads_armed", ""); put("inbase", "")
        rc, out = run("7", "--basis", "b", policy=direct_policy)
        check("…unless the head is in the base: GitHub merged it and the API lags — exit 0, git asked (a direct repository"
              " never reads armed as success, so it asks)",
              rc == 0 and "is in origin/main: GitHub merged it" in out and "landed gzapi-org/gzapp" in calls(), out + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("direct_reads_armed", ""); put("queued", "")
        rc, out = run("7", "--basis", "b", policy=direct_policy)
        check("…and one that reads queued: exit 2 too", rc == 2 and "reads 'queued at 2' after gh pr merge on a direct" in out, out)

        print("arm: the record path — a decision record on a direct repository arms on the owner's word, no review (ADR-019 A 2026-11-05)")
        rules = json.load(open(GZAPP_CONFIG))
        rules["direct"] = {"roles": ["brand-comms"], "pr_paths": "(^|/)secrets?([/._-]|$)|\\.sh$",
                           "record_paths": "^records/[^/]+\\.md$"}
        put("record-rules.json", json.dumps(rules))
        renv = {"AGENT_FABRIC_ARM_CONFIG": f"{state}/record-rules.json"}
        direct = dict(claude_only, mode="direct")
        rec = ["records/0009-no-capture-yet.md"]
        note = "Record path: no review-class review (agent-fabric ADR-019 rule 1, A 2026-11-05)."

        def record_run(files: list[str], basis: str = owner, policy: dict = direct, *extra: str, work: int = 1,
                       modes: dict | None = None, reviewed: bool = False, trees_fail: bool = False,
                       bad_rules: bool = False) -> tuple[int, str]:
            """A dry run of #7 on the record rules: no review of the head unless `reviewed`; `trees_fail` fails
            GitHub's tree read, `bad_rules` gives record_paths that do not compile."""
            reset(reviewed=reviewed); set_pr(me, "plain", files); set_gate(work)
            if modes:
                put("modes.json", json.dumps(modes))
            if trees_fail:
                put("trees_fail", "")
            env = renv
            if bad_rules:
                put("bad-rules.json", json.dumps(dict(rules, direct=dict(rules["direct"], record_paths="^records/(["))))
                env = {"AGENT_FABRIC_ARM_CONFIG": f"{state}/bad-rules.json"}
            return run("7", "--basis", basis, "--dry-run", *extra, env=env, policy=policy)

        rc, out = record_run(rec)
        check("a record PR with the owner's word and no review: would arm on the record path",
              rc == 0 and "record path: every changed file is a record" in out and f"would post: Arming basis: {owner}"
              " — 1 work commits, head abcdef01. " + note in out and "would run: gh pr merge 7 --merge --match-head-commit" in out, out)
        check("…its threads read (the review-status call), no engine asked",
              "record path: the policy's review engines are not asked" in out and "7 -q --json" in calls(), out + calls())
        check("…its mode read from the head's tree", f"api repos/gzapi-org/gzapp/git/trees/{HEAD}" in calls(), calls())
        rc, out = record_run(rec, "the ruling is in")
        check("the same without the owner's word: refused, naming the record path",
              rc == 1 and "a record PR (records/0009-no-capture-yet.md ) takes the record path" in out
              and "arms only on the owner's word" in out, out)
        rc, out = record_run(rec, "the ruling is in", work=12)
        check("…at 12 work commits too: the record path asks the word at any count", rc == 1 and "takes the record path" in out, out)
        rc, out = record_run(rec, "brand-comms's word", dict(direct, commits=dict(direct["commits"], below_min_authority="brand-comms")))
        check("…and a below_min_authority's word does not stand in for it",
              rc == 1 and "takes the record path" in out and "whatever role or authority asks" in out, out)
        rc, out = record_run(rec, owner, dict(direct, commits=dict(direct["commits"], below_min="refuse")))
        check("commits.below_min refuse still stands on a record PR",
              rc == 1 and "commits.below_min: refuse" in out, out)
        put("unresolved", "1"); rc, out = run("7", "--basis", owner, "--dry-run", env=renv, policy=direct)
        check("an unresolved thread on a record PR: refused", rc == 1 and "a record PR with 1 unresolved review thread" in out, out)
        for label, files, modes in (("one extra non-record file", rec + ["docs/a.md"], None),
                                    ("a pr_paths file under record_paths", ["records/secret.md"], None),
                                    ("a boundary file under record_paths", ["records/0003-jwt-rotation.md"], None),
                                    ("an executable record", rec, {rec[0]: "100755"}),
                                    ("a record renamed from a non-record", ["notes/x.md->records/0010-x.md"], None)):
            rc, out = record_run(files, modes=modes)
            check(f"{label}: no record path, the review gate refuses",
                  rc == 1 and "with no review-class review of the current head" in out
                  and "record path:" not in out, out)
            rc, out = record_run(files, modes=modes, reviewed=True)
            check(f"…and with the review of the head it arms as any PR, no record note",
                  rc == 0 and "DRY RUN" in out and "Record path" not in out, out)
        no_ci = dict(direct, required_checks=[])
        for reviewed, files, approval in ((False, rec, "the owner's ruling"), (True, ["docs/a.md"], "the review of its head")):
            reset(reviewed=reviewed); set_pr(me, "plain", files)
            put("gate.json", json.dumps([{"number": 7, "checks": "none-yet", "head": HEAD[:8], "work_commits": 1, "branch_work_commits": 1, "commits_known": True, "no_owner_word": []}]))
            rc, out = run("7", "--basis", owner, "--dry-run", env=renv, policy=no_ci)
            check(f"no check on the head of a {'reviewed PR' if reviewed else 'record PR'} on a direct repository with no CI:"
                  f" it merges on {approval} alone (#488 round 1 F2)",
                  rc == 0 and f"direct repository with no check on the head: it merges on {approval} alone" in out, out)
        rc, out = record_run(rec, modes={rec[0]: "100755"})
        check("the executable's mode is said", "records/0009-no-capture-yet.md has mode 100755 at the head" in out, out)
        for label, knob, why in (("a head tree that cannot be read", "trees_fail", f"cannot read the tree {HEAD[:8]}"),
                                 ("record_paths that cannot be compiled", "bad_rules", "direct.record_paths cannot be read")):
            for reviewed in (False, True):
                rc, out = record_run(rec, reviewed=reviewed, **{knob: True})
                said = "whether it is a record PR could not be read" in out and why in out and "judged as any other" in out
                check(f"{label}: said, and judged as any other PR — refused with no review of the head (pr-gate's verdict)"
                      if not reviewed else "…and with the review of the head it arms as any PR, no record note",
                      said and (rc == 1 and "with no review-class review of the current head" in out if not reviewed
                                else rc == 0 and "DRY RUN" in out and "Record path" not in out), out)
        rc, out = record_run(rec, owner, claude_only)
        check("a non-direct repository ignores record_paths: the engines' review is asked",
              rc == 1 and "by the claude engine" in out and "record path" not in out, out)
        rc, out = record_run(rec, owner, direct, "--boundary")
        check("--boundary forces the gates on a record PR", rc == 1 and "no review-class review" in out, out)
        authz = f"gzapi-org/gzapp#7@{HEAD[:8]}"
        reset(); set_waiver(line=None, extra={"AUTHORIZES": authz})
        set_pr(me, "plain", rec); set_gate(1); put("review_rc", "1")
        rc, out = run("7", "--basis", owner, "--dry-run", "--authorization", mid, env=renv, policy=direct)
        check("an --authorization beside the owner's word is read as the word relayed",
              rc == 0 and "the owner's word, as architect-cto-01 relayed it" in out
              and f"The owner's word relayed by architect-cto-01 ({mid})." in out and "ctl " not in calls(), out + calls())
        set_waiver(line=None, extra={"AUTHORIZES": "gzapi-org/gzapp#7@01234567"})
        rc, out = run("7", "--basis", owner, "--dry-run", "--authorization", mid, env=renv, policy=direct)
        check("…and one naming another head refuses", rc == 1 and "an approval of one head arms no other" in out, out)
        set_waiver(line=None, extra={"AUTHORIZES": authz}, replay={"carrier": "interweave", "sender_verified": False})
        rc, out = run("7", "--basis", owner, "--dry-run", "--authorization", mid, env=renv, policy=direct)
        check("…and an authorization a carrier brought from an unverified sender refuses (W4)",
              rc == 1 and "a sender it did not verify" in out, out)

        print("arm: an additional engine (additional_reviews) — its review, its unavailable marker, or absent: never blocking")
        extra = dict(claude_only, reviews=["claude"], boundary_reviews=["claude"], additional_reviews=["codex"])
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", "abcdef01 abcdef01:codex")
        rc, out = run("7", "--basis", "b", policy=extra)
        check("codex ✓: armed, and the basis says nothing of an engine that ran", rc == 0 and "ARMED #7" in out
              and "review=head reviewed: claude ✓ codex ✓ (head abcdef01)" in out and "could not run" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = run("7", "--basis", "b", policy=extra)
        check("codex unavailable for the head: armed on claude alone, said in the output and in the basis", rc == 0 and "ARMED #7" in out
              and "review=head reviewed: claude ✓ codex unavailable (allowance) (head abcdef01)" in out
              and "the codex engine could not run on abcdef01 (allowance)" in out
              and "pr comment 7 --body Arming basis: b — 9 work commits, head abcdef01. The codex engine could not run on head"
                  " abcdef01 (allowance): armed on the claude review alone." in calls(), out + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0")
        rc, out = run("7", "--basis", "b", policy=extra)
        absent = ("pr comment 7 --body Arming basis: b — 9 work commits, head abcdef01. codex: absent, no review or marker on"
                  " abcdef01: armed on the claude review alone.")
        check("codex with neither review nor marker: absent, armed on claude alone, said in the output and in the basis",
              rc == 0 and "ARMED #7" in out and "review=head reviewed: claude ✓ codex absent (head abcdef01)" in out
              and "codex: absent, no review or marker on abcdef01" in out and absent in calls()
              and calls().count(f"pr merge 7 --merge --auto --match-head-commit {HEAD}") == 1, out + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0")
        put("blind", "abcdef01 abcdef01:codex"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = run("7", "--basis", "b", policy=extra)
        check("codex with a review AND an unavailable marker on the head: it ran, the basis records no could-not-run",
              rc == 0 and "review=head reviewed: claude ✓ codex ✓ (head abcdef01)" in out
              and "could not run" not in out and "could not run" not in calls() and "unavailable (" not in out, out + calls())
        other = "0123456789abcdef0123456789abcdef01234567"
        for mark, what in ((f"{other}@01234567:allowance", "a marker for another head"),
                           (f"{other}@abcdef01:allowance", "…one naming another head on a review of this one"),
                           (f"{HEAD}@01234567:allowance", "…one naming this head on a review of another commit")):
            reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("unavailable", mark)
            rc, out = run("7", "--basis", "b", policy=extra)
            check(f"{what} is no marker of this head: codex absent, armed", rc == 0 and "codex absent (head" in out
                  and "could not run" not in out and absent in calls(), out + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("blind", ""); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = run("7", "--basis", "b", policy=extra)
        check("the required engine is still required: codex unavailable, no claude review, refused naming claude",
              rc == 1 and "by the claude engine" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        put("unresolved", "1")
        rc, out = run("7", "--basis", "b", policy=extra)
        check("an open thread (codex's P1 or P2 of an earlier head included) still blocks", rc == 1 and "unresolved review thread" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = run("7", "--basis", "b", policy=both)
        check("where codex is required its marker stands in for nothing", rc == 1 and "by the codex engine" in out, out)
        bnd_extra = dict(extra, boundary_reviews=["claude", "codex"])
        reset(); set_pr(me, "plain", mig); set_gate(9); put("review_rc", "0"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = run("7", "--basis", "b", policy=bnd_extra)
        check("…as on a boundary that requires it", rc == 1 and "by the codex engine" in out and "pr merge" not in calls(), out)

        print("arm: gate 4c — a finding open in any review chain (#425: F5 open in the first, the second clean at head)")
        h1, h2, b2 = "1026be28" + "1" * 32, "ecaf9eb7" + "2" * 32, "8cd787c6" + "3" * 32
        f5 = "Finding: F5 | P3 | likely | tools/fabric/lease.py:722 | the lease file is left behind on a timeout"

        def review(rid: int, base: str, head: str, lines: str | None, login: str = "gzbot", at: str = "") -> dict:
            body = None if lines is None else (f"<!-- agent-fabric-review v2 base={base} head={head} card={'c' * 40}"
                                               f" config={'d' * 64} -->\n\n## Report\n\n{lines}\n")
            return {"id": rid, "user": {"login": login}, "body": body, "commit_id": head,
                    "submitted_at": at or f"2026-10-30T0{rid % 10}:00:00Z"}

        first = review(5709892041, h1, h2, f5)
        fresh = review(5710450122, b2, HEAD, "Finding: none")

        def reviews(*rs: dict) -> None:
            put("reviews.json", json.dumps(list(rs)))

        def plain() -> None:
            reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)

        plain(); reviews(first, fresh)
        rc, out = run("7", "--basis", "b")
        check("F5 open in the first chain, the second clean at head: refused, F5 and its review named",
              rc == 1 and "1 finding(s) open in a review chain" in out and "F5 | P3 | tools/fabric/lease.py:722" in out
              and "review 5709892041" in out and "raised on head ecaf9eb7" in out and "pr merge" not in calls(), out)
        check("…the remedy named: a re-review on that chain, or --defer", "a re-review on that chain" in out
              and "--defer" in out, out)
        rc, out = run("7", "--basis", "b", "--dry-run")
        check("…the dry run evaluates it too", rc == 1 and "finding(s) open" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("control: a later review on that chain judges F5 fixed: armed",
              rc == 0 and "no finding open across 3 review(s) in 2 chain(s)" in out and "ARMED #7" in out, out)
        cover = "\n```agent-fabric-coverage v1\n" + json.dumps({"paths": {"tools/fabric/lease.py": {"status": "not read", "reason": "big"}},
                                                           "lenses": {}}) + "\n```"
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none" + cover))
        rc, out = run("7", "--basis", "b")
        check("a fixed judgement from a review that did not read the path closes nothing: refused, NOT_REVIEWED names it and the review",
              rc == 1 and "NOT_REVIEWED: review 5710450123" in out and "pr merge" not in calls(), out)
        plain(); reviews(first, fresh)
        rc, out = run("7", "--basis", "b")
        check("…an unjudged finding is not named NOT_REVIEWED", rc == 1 and "NOT_REVIEWED" not in out, out)
        dflt = "\n```agent-fabric-coverage v1\n" + json.dumps({"paths": {}, "default": {"status": "not read", "reason": "big"},
                                                           "lenses": {}}) + "\n```"

        def ranged(records) -> tuple:
            """arm with a clone that has the commits and whose diff of the judging range is `records` (an exception
            instance: git failing)."""
            def diff(clone, base, head):
                if isinstance(records, Exception):
                    raise records
                return records
            with mock.patch.object(arm.review_coverage, "clone_for", lambda repo, cwd=None: "/clone"), \
                    mock.patch.object(arm.review_coverage, "diff_records", diff):
                return run("7", "--basis", "b")

        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none" + dflt))
        rc, out = ranged([("M", None, "docs/other.md")])
        check("a default not read, the finding's path outside the judging range (read from the clone's diff): the judgement closes: armed",
              rc == 0 and "ARMED #7" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none" + dflt))
        rc, out = ranged([("M", None, "docs/other.md"), ("M", None, "tools/fabric/lease.py")])
        check("…the path in the range: refused, NOT_REVIEWED names the path not read",
              rc == 1 and "NOT_REVIEWED: review 5710450123" in out and "did not read tools/fabric/lease.py" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none" + dflt))
        rc, out = ranged(arm.review_coverage.CoverageError("git failed"))
        check("…a range git cannot read: refused, saying the range was unreadable and from where to run arm",
              rc == 1 and "could not read that review's range" in out and "from a clone of" in out, out)
        plain(); reviews(review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none"), fresh, first)
        rc, out = run("7", "--basis", "b")
        check("…listed newest first by the API: read oldest first, the same answer", rc == 0 and "ARMED #7" in out, out)
        # agent-fabric-fleetdeck#57: GitHub served a submitted_at in the future, out of the order the reviews were
        # posted in. Ordered by it, F5's review read as after the judgement that fixed it, and F5 as open.
        future = {**first, "submitted_at": "2099-01-01T00:00:00Z"}
        plain(); reviews(future, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | the lease is removed\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("F5's review dated in the future by GitHub: read in posting order (the id), judged fixed after it: armed",
              rc == 0 and "no finding open across 3 review(s) in 2 chain(s)" in out and "ARMED #7" in out, out)
        plain(); reviews(future, fresh)
        rc, out = run("7", "--basis", "b")
        check("…control: the same future-dated F5 unjudged is still open: refused",
              rc == 1 and "review 5709892041" in out and "pr merge" not in calls(), out)
        plain(); reviews(first, fresh, {**review(0, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none"), "id": None})
        rc, out = run("7", "--basis", "b")
        check("a review with no id from the API: its place unknown, refused naming it, never read as fixing F5",
              rc == 1 and "the API returned no id" in out and "pr merge" not in calls(), out)
        check("…named by its marker's head, which a person can find it by, never \"review ?\"",
              f"review marked for head {HEAD[:8]} (the API returned no id" in out and "review ?" not in out, out)
        plain(); reviews(first, fresh, {**review(0, h2, HEAD, None), "id": None})
        rc, out = run("7", "--basis", "b")
        check("…with no body either: refused, named by the commit GitHub says it reviewed",
              rc == 1 and f"review of commit {HEAD[:8]} (the API returned no body)" in out and "pr merge" not in calls(), out)
        plain(); reviews(first, fresh, review(5710450123, HEAD, HEAD, "Judgement: F5 | not-real | not on the change\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("a not-real judgement in a later chain clears the earlier chain's F5: armed", rc == 0 and "ARMED #7" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none"),
                         review(5710450124, HEAD, HEAD, "Judgement: F5 | not-fixed | the timeout path still leaks\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("the latest judgement wins: fixed, then not-fixed, is open", rc == 1 and "review 5709892041" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | partly | half of it\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("a partly judgement keeps it open", rc == 1 and "F5 | P3" in out, out)
        plain(); reviews(review(5709892041, h1, h2, f5 + "\nJudgement: F5 | fixed | judged by its own review"), fresh)
        rc, out = run("7", "--basis", "b")
        check("a judgement judges only an EARLIER review's finding, never its own", rc == 1 and "F5 | P3" in out, out)
        plain(); reviews(first, review(5710450122, b2, HEAD, "Finding: F2 | P1 | certain | a.py:3 | breaks"))
        rc, out = run("7", "--basis", "b")
        check("two open findings in two chains: both named", rc == 1 and "2 finding(s) open" in out and "F2 | P1 | a.py:3" in out, out)
        # #437 F1: a repeated `F1 | fixed` in chain B found no OPEN F1 of its own and closed chain A's.
        ha, hb1, hb2 = "aaaa0001" + "4" * 32, "bbbb0001" + "5" * 32, "bbbb0002" + "6" * 32
        f1 = "Finding: F1 | P1 | certain | x.py:1 | the first chain's F1"
        chain_a = review(5720000001, "a" * 40, ha, f1)
        chain_b = [review(5720000002, b2, hb1, "Finding: F1 | P2 | likely | y.py:2 | the second chain's F1"),
                   review(5720000003, hb1, hb2, "Judgement: F1 | fixed | done\nFinding: none"),
                   review(5720000004, hb2, HEAD, "Judgement: F1 | fixed | still done\nFinding: none")]
        plain(); reviews(chain_a, *chain_b)
        rc, out = run("7", "--basis", "b")
        check("a repeated fixed in chain B re-closes B's own F1, never chain A's: A's F1 open, refused",
              rc == 1 and "1 finding(s) open" in out and "review 5720000001" in out and "x.py:1" in out
              and "pr merge" not in calls(), out)
        plain(); reviews(*chain_b)
        rc, out = run("7", "--basis", "b")
        check("control: chain B alone, its F1 judged fixed twice: armed", rc == 0 and "ARMED #7" in out, out)
        # F08 (mutation): one chain raising F5 twice, the newest closed by a first `fixed`: the second `fixed` closes the
        # one still open, not the closed newest again.
        hc = ["dddd000%d" % i + str(i) * 32 for i in range(1, 4)]
        twice = [review(5730000001, "d" * 40, hc[0], "Finding: F5 | P2 | likely | z.py:1 | the first F5"),
                 review(5730000002, hc[0], hc[1], "Finding: F5 | P2 | likely | z.py:2 | the F5 raised again"),
                 review(5730000003, hc[1], hc[2], "Judgement: F5 | fixed | the newest is gone\nFinding: none")]
        plain(); reviews(*twice, review(5730000004, hc[2], HEAD, "Judgement: F5 | fixed | and the first\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("F5 raised twice in a chain, judged fixed twice: the second verdict closes the one still open — armed",
              rc == 0 and "ARMED #7" in out, out)
        plain(); reviews(*twice)
        rc, out = run("7", "--basis", "b")
        check("…control: judged fixed once, the older F5 is still open (the first verdict closed the newest)",
              rc == 1 and "1 finding(s) open" in out and "z.py:1" in out and "z.py:2" not in out, out)
        plain(); reviews(chain_a, chain_b[0], review(5720000003, ha, hb2, "Judgement: F1 | fixed | done\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("control: a judgement in chain A's own chain closes A's F1, B's stays open",
              rc == 1 and "review 5720000002" in out and "review 5720000001" not in out, out)
        # #437 round 3 F5: Codex and Claude both review HEAD on base B, two chains begun after chain A at H0. Claude's
        # F1/F2 fixed judges A's, never Codex's F1/F2 raised on its own head, whichever of the two was posted first.
        h0 = "cccc0001" + "7" * 32
        a12 = review(5721000000, "a" * 40, h0, "Finding: F1 | P2 | likely | x.py:1 | A's F1\n"
                                                "Finding: F2 | P3 | likely | x.py:2 | A's F2", at="2026-10-30T01:00:00Z")
        codex = review(5721000002, b2, HEAD, "Finding: F1 | P1 | certain | z.py:1 | codex's F1\n"
                                              "Finding: F2 | P2 | likely | z.py:2 | codex's F2", at="2026-10-30T02:00:00Z")
        judged = "Judgement: F1 | fixed | done\nJudgement: F2 | fixed | done\nFinding: none"
        for when, rid, at in (("posted after codex", 5721000003, "2026-10-30T03:00:00Z"),
                              ("posted before codex", 5721000001, "2026-10-30T01:30:00Z")):
            plain(); reviews(a12, codex, review(rid, b2, HEAD, judged, at=at))
            rc, out = run("7", "--basis", "b")
            check(f"a judgement {when} on its own head closes chain A's F1/F2, never codex's F1/F2 of that head: refused",
                  rc == 1 and "2 finding(s) open" in out and "z.py:1" in out and "z.py:2" in out
                  and "review 5721000000" not in out and "pr merge" not in calls(), out)
        # #437 round 4 F8: Codex and Claude both review base h0 (chain A's head), head HEAD: one chain, A's. Codex raises
        # its own F1 on HEAD; Claude's F1 fixed judges A's F1 raised on h0, never Codex's, whichever was posted first.
        a1 = review(5722000000, "a" * 40, h0, "Finding: F1 | P2 | likely | x.py:1 | A's F1", at="2026-10-30T01:00:00Z")
        codex1 = review(5722000002, h0, HEAD, "Finding: F1 | P1 | certain | z.py:1 | codex's F1", at="2026-10-30T02:00:00Z")
        for when, rid, at in (("posted after codex", 5722000003, "2026-10-30T03:00:00Z"),
                              ("posted before codex", 5722000001, "2026-10-30T01:30:00Z")):
            plain(); reviews(a1, codex1, review(rid, h0, HEAD, "Judgement: F1 | fixed | done\nFinding: none", at=at))
            rc, out = run("7", "--basis", "b")
            check(f"one chain, a judgement {when} on head HEAD closes h0's F1, never codex's F1 of HEAD: refused",
                  rc == 1 and "1 finding(s) open" in out and "z.py:1" in out and "review 5722000002" in out
                  and "review 5722000000" not in out and "pr merge" not in calls(), out)
        plain(); reviews(a1, codex1, review(5722000003, h0, HEAD, "Judgement: F1 | fixed | done\nFinding: none",
                                            at="2026-10-30T03:00:00Z"),
                         review(5722000004, HEAD, HEAD, "Judgement: F1 | fixed | adjudicated\nFinding: none",
                                at="2026-10-30T04:00:00Z"))
        rc, out = run("7", "--basis", "b")
        check("control: a review with base HEAD, head HEAD judges the F1 raised on HEAD: armed",
              rc == 0 and "no finding open across 4 review(s) in 1 chain(s)" in out and "ARMED #7" in out, out)
        # REQUEST 01a1cf77 (gzapp#1246): three rounds, each a full review starting its own chain, the third clean at
        # HEAD; round 1's F1 and F2 and round 2's F1 open. An adjudication (post-review's, its second line the
        # adjudication line) based on round 1's head judges round 1's findings and nothing else.
        r1h, r2h = "dddd0001" + "8" * 32, "dddd0002" + "9" * 32
        round1 = review(5723000001, "a" * 40, r1h, "Finding: F1 | P3 | likely | r1.py:1 | round 1's F1\n"
                                                    "Finding: F2 | P3 | likely | r1.py:2 | round 1's F2")
        round2 = review(5723000002, "b" * 40, r2h, "Finding: F1 | P3 | likely | r2.py:1 | round 2's F1")
        round3 = review(5723000003, "e" * 40, HEAD, "Finding: none")

        def adjudication(rid: int, base: str, lines: str) -> dict:
            r = review(rid, base, HEAD, lines)
            first, rest = r["body"].split("\n", 1)
            return {**r, "body": f"{first}\n{rcov.ADJUDICATION_LINE}\n{rest}"}

        plain(); reviews(round1, round2, round3)
        rc, out = run("7", "--basis", "b")
        check("three rounds, round 1's F1/F2 and round 2's F1 open: refused, the remedy naming an adjudication",
              rc == 1 and "3 finding(s) open" in out and "an adjudication (base = the head it was raised on" in out, out)
        plain(); reviews(round1, round2, round3,
                         adjudication(5723000004, r1h, "Judgement: F1 | fixed | gone\nJudgement: F2 | not-fixed | there\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("an adjudication of round 1 of 3 closes round 1's F1 only: its not-fixed F2 and round 2's F1 stay open",
              rc == 1 and "2 finding(s) open" in out and "r1.py:2" in out and "r2.py:1" in out and "r1.py:1" not in out
              and "pr merge" not in calls(), out)
        plain(); reviews(round1, round2, round3,
                         adjudication(5723000004, r1h, "Judgement: F1 | fixed | gone\nJudgement: F2 | not-real | moot\nFinding: none"),
                         adjudication(5723000005, r2h, "Judgement: F1 | fixed | gone\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("…each round adjudicated from its own head: armed, and no adjudication counted as a chain",
              rc == 0 and "no finding open across 5 review(s) in 3 chain(s)" in out and "ARMED #7" in out, out)
        plain(); reviews(round1, round2, round3,
                         review(5723000004, r1h, HEAD, "Judgement: F1 | fixed | gone\nJudgement: F2 | not-real | moot\n"
                                                       "Finding: none"),
                         adjudication(5723000005, r2h, "Judgement: F1 | fixed | gone\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("control: the same r1h..HEAD body unmarked is a re-review of round 1's chain, read as before: armed",
              rc == 0 and "in 3 chain(s)" in out, out)
        # One chain whose rounds 1 and 2 both raise an F1: the chain alone cannot tell them apart (its newest open F1
        # is round 2's); the head the adjudication is based on can.
        same1 = review(5724000001, "a" * 40, r1h, "Finding: F1 | P3 | likely | s1.py:1 | round 1's F1")
        same2 = review(5724000002, r1h, r2h, "Finding: F1 | P3 | likely | s2.py:1 | round 2's own F1")
        same3 = review(5724000003, r2h, HEAD, "Finding: none")
        plain(); reviews(same1, same2, same3, adjudication(5724000004, r1h, "Judgement: F1 | fixed | gone\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("one chain, two rounds each with an F1: an adjudication of round 1's head closes round 1's, never round 2's",
              rc == 1 and "1 finding(s) open" in out and "s2.py:1" in out and "s1.py:1" not in out, out)
        plain(); reviews(round1, round3,
                         adjudication(5723000004, r1h, "Judgement: F1 | fixed | gone\nJudgement: F2 | fixed | gone\n"
                                                       "Finding: F9 | P1 | certain | new.py:1 | raised by the adjudication"))
        rc, out = run("7", "--basis", "b")
        check("an adjudication that raises a finding is unknown, never read: refused, naming it",
              rc == 1 and "review 5723000004 (an adjudication: it raises findings" in out and "pr merge" not in calls(), out)
        codex_head = review(5723000006, "e" * 40, HEAD, "Finding: F1 | P2 | likely | head.py:1 | codex's F1 of HEAD")
        plain(); reviews(round1, round3, codex_head,
                         adjudication(5723000007, r1h, "Judgement: F1 | fixed | gone\nJudgement: F2 | fixed | gone\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("an adjudication never closes a finding raised on its own head: codex's F1 of HEAD stays open",
              rc == 1 and "1 finding(s) open" in out and "head.py:1" in out and "r1.py" not in out, out)
        plain(); reviews(round1, round3,
                         adjudication(5723000004, r1h, "Judgement: F1 | fixed | gone\nJudgement: F2 | fixed | gone\nFinding: none"),
                         review(5723000008, HEAD, HEAD, "Finding: F1 | P2 | likely | late.py:1 | a later round's F1"))
        rc, out = run("7", "--basis", "b")
        check("a later round after an adjudication reads as before: its F1 open, round 1's stay closed",
              rc == 1 and "1 finding(s) open" in out and "late.py:1" in out and "r1.py" not in out, out)

        plain(); reviews(first, fresh)
        why = "a P3 on a path this PR does not touch; j470 takes it"
        rc, out = run("7", "--basis", "b", "--defer", "ecaf9eb7:F5", why)
        check("--defer ecaf9eb7:F5 arms, said on an arm: line", rc == 0 and "ARMED #7" in out
              and f"finding ecaf9eb7:F5 (P3, review 5709892041) DEFERRED: {why}" in out and "1 deferred" in out, out)
        check("…and the comment carries the deferral and its reason",
              f"Deferred ecaf9eb7:F5 (P3, review 5709892041): {why}." in calls(), calls())
        plain(); reviews(first, fresh)
        rc, out = run("7", "--basis", "b", "--defer", "ecaf9eb7:F6", why)
        check("--defer of a label not open: refused, the open ones named",
              rc == 1 and "--defer ecaf9eb7:F6 names no open finding (open: ecaf9eb7:F5)" in out and "pr merge" not in calls(), out)
        plain(); reviews(first, fresh)
        rc, out = run("7", "--basis", "b", "--defer", "abcdef01:F5", why)
        check("--defer of F5 on another review's head: refused", rc == 1 and "names no open finding" in out, out)
        plain(); reviews(first, fresh, review(5710450123, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none"))
        rc, out = run("7", "--basis", "b", "--defer", "ecaf9eb7:F5", why)
        check("--defer of a finding already judged fixed: refused (open: none)",
              rc == 1 and "names no open finding (open: none)" in out, out)
        for bad in (("--defer", "F5", why), ("--defer", "ecaf9eb7:F5"), ("--defer", "ecaf:F5", why), ("--defer", "ecaf9eb7:X5", why)):
            plain(); rc, out = run("7", "--basis", "b", *bad)
            check(f"{' '.join(bad[:2])}{' (no reason)' if len(bad) == 2 else ''}: usage, exit 2", rc == 2 and "--defer" in out, out)

        for what, broken in (("a malformed machine line", review(5710450122, b2, HEAD, "Finding: F1 | P9 | sure | a.py | x")),
                             ("no machine lines at all (an older report)", review(5710450122, b2, HEAD, "looks fine")),
                             ("a body the API did not return", review(5710450122, b2, HEAD, None))):
            plain(); reviews(first, review(5709892043, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none"), broken)
            rc, out = run("7", "--basis", "b")
            check(f"{what}: refused as unknown, the review named", rc == 1 and "cannot be read" in out
                  and "review 5710450122" in out and "pr merge" not in calls(), out)
        # Gate 4c supersede: an unparsed report cannot be edited and post-review only creates, so a later trusted review
        # carrying `Supersedes: <id>` lifts it. Positive control first: the very same chain without the line is refused.
        judged5 = review(5709892043, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none")
        for what, bad in (("no machine lines", "looks fine"), ("a malformed line", "Finding: F1 | P9 | sure | a.py | x")):
            unread = review(5710450122, b2, HEAD, bad)
            plain(); reviews(first, judged5, unread)
            rc, out = run("7", "--basis", "b")
            check(f"supersede ({what}): refused, the text names Supersedes and the id to put in it", rc == 1
                  and "Supersedes: <review-id>" in out and "ids that can be named: 5710450122" in out, out)
            plain(); reviews(first, judged5, unread, review(5710450130, HEAD, HEAD, "Supersedes: 5710450122\nJudgement: F5 | fixed | done\nFinding: none"))
            rc, out = run("7", "--basis", "b")
            check(f"supersede ({what}): a later trusted review naming it arms", rc == 0 and "ARMED #7" in out, out)
            for why, sup in (("an untrusted author's", review(5710450130, HEAD, HEAD, "Supersedes: 5710450122\nFinding: none", login="drive-by")),
                             ("naming an id not on the PR", review(5710450130, HEAD, HEAD, "Supersedes: 5710450111\nFinding: none")),
                             ("a non-v2 trusted review's", dict(review(5710450130, HEAD, HEAD, "x"), body="Supersedes: 5710450122")),
                             ("an EARLIER review's", review(5710450100, HEAD, HEAD, "Supersedes: 5710450122\nFinding: none")),
                             ("not alone on its line", review(5710450130, HEAD, HEAD, "see Supersedes: 5710450122 above\nFinding: none")),
                             ("its own", None)):
                if sup is None:
                    sup = review(5710450122, b2, HEAD, bad + "\nSupersedes: 5710450122")
                    plain(); reviews(first, judged5, sup)
                else:
                    plain(); reviews(first, judged5, unread, sup)
                rc, out = run("7", "--basis", "b")
                check(f"supersede ({what}): {why} Supersedes line skips nothing: refused", rc == 1 and "cannot be read" in out
                      and "pr merge" not in calls(), out)
        plain(); reviews(first, judged5, review(5710450110, b2, HEAD, "looks fine"), review(5710450122, b2, HEAD, "looks fine"),
                         review(5710450130, HEAD, HEAD, "Supersedes: 5710450122\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("supersede: only the named unparsed review is lifted, the other is still refused",
              rc == 1 and "review 5710450110" in out and "review 5710450122 (" not in out, out)
        plain(); reviews(first, judged5, review(5710450122, b2, HEAD, "Finding: F7 | P2 | certain | a.py:1 | real"),
                         review(5710450130, HEAD, HEAD, "Supersedes: 5710450122\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("supersede: a review that parses keeps its findings, naming it lifts nothing", rc == 1 and "F7 | P2" in out, out)
        plain(); reviews(first, judged5, review(5710450122, b2, HEAD, None), review(5710450130, HEAD, HEAD, "Supersedes: 5710450122\nFinding: none"))
        rc, out = run("7", "--basis", "b")
        check("supersede: a body the API did not return stays unknown", rc == 1 and "cannot be read" in out, out)
        # With nothing supersedable to name, advice to add a Supersedes line would send the author to a dead end.
        check("…and its refusal says to ask again, and names no Supersedes line (nothing it could name)",
              "a body or id the API did not return is its answer to ask again" in out and "Supersedes: <review-id>" not in out
              and "ids that can be named" not in out, out)
        plain(); reviews(first, review(5709892043, h2, HEAD, "Judgement: F5 | fixed | done\nFinding: none"), fresh)
        rc, out = run("7", "--basis", "b")
        check("control: the same chains, every body read: armed", rc == 0 and "ARMED #7" in out, out)
        unmarked = dict(review(5710450122, b2, HEAD, None), body="a comment-like review\nFinding: F9 | P1 | certain | a.py | x")
        plain(); reviews(first, unmarked)
        rc, out = run("7", "--basis", "b")
        check("a review whose first line is not the v2 marker is not read", rc == 1 and "F9" not in out and "F5" in out, out)
        plain(); reviews(review(5709892041, h1, h2, f5, login="drive-by"), fresh)
        rc, out = run("7", "--basis", "b")
        check("a review from an account the blind review does not count from is not read: armed", rc == 0 and "ARMED #7" in out, out)
        plain(); reviews(review(5709892041, h1, h2, f5, login="poster"), fresh)
        rc, out = run("7", "--basis", "b", env={"AGENT_FABRIC_REVIEW_POSTERS": '["poster"]'})
        check("…one from a login in AGENT_FABRIC_REVIEW_POSTERS is: refused", rc == 1 and "F5 | P3" in out, out)
        def dependabot() -> None:
            plain(); pr = json.load(open(f"{state}/pr.json"))
            put("pr.json", json.dumps(dict(pr, author={"login": "app/dependabot", "is_bot": True})))
        dependabot(); reviews(review(5709892041, h1, h2, f5, login="pusher"), fresh)
        rc, out = run("7", "--basis", "b")
        check("on a Dependabot PR the push account's review is read, nothing configured: refused on its F5",
              rc == 1 and "F5 | P3" in out and "api user" in calls(), out)
        dependabot(); reviews(review(5709892041, h1, h2, f5, login="drive-by"), fresh)
        rc, out = run("7", "--basis", "b")
        check("…another account's on that PR is still not read: armed", rc == 0 and "ARMED #7" in out, out)
        # Q02: each spelling of an app alone, and the shapes that are a person's.
        for shape, bot in (({"login": "app/dependabot"}, True), ({"login": "dependabot[bot]"}, True),
                           ({"login": "x", "is_bot": True}, True), ({"login": "x", "type": "Bot"}, True),
                           ({"login": "dependabot", "__typename": "Bot"}, True), ({"login": "dependabot"}, False),
                           ({"login": "bot[x]"}, False), ({"login": "x", "is_bot": "true"}, False), (None, False), ("app/x", False)):
            check(f"is_bot({shape!r}) is {bot}", review_posters.is_bot(shape) is bot)
        plain(); pr = json.load(open(f"{state}/pr.json"))
        put("pr.json", json.dumps(dict(pr, author={"login": "dependabot[bot]"}))); reviews(review(5709892041, h1, h2, f5, login="pusher"), fresh)
        rc, out = run("7", "--basis", "b")
        check("a PR authored by a login ending [bot], with no type given, is an app's: the push account's review is read",
              rc == 1 and "F5 | P3" in out and "api user" in calls(), out)
        plain(); reviews(review(5709892041, h1, h2, f5, login="pusher"), fresh)
        rc, out = run("7", "--basis", "b")
        check("…a person's PR asks nobody whom gh acts as, and the push account's review is not read there",
              rc == 0 and "ARMED #7" in out and "api user" not in calls(), out)
        dependabot(); reviews(review(5709892041, h1, h2, f5, login="pusher"), fresh); put("viewer_fail", "")
        rc, out = run("7", "--basis", "b")
        check("…on the Dependabot PR a push account GitHub cannot name: exit 2, nothing armed",
              rc == 2 and "cannot read the account this session posts as" in out and "pr merge" not in calls(), out)
        plain(); rc, out = run("7", "--basis", "b", env={"AGENT_FABRIC_REVIEW_POSTERS": "poster"})
        check("AGENT_FABRIC_REVIEW_POSTERS not a JSON array: exit 2, never fewer posters", rc == 2 and "REVIEW_POSTERS" in out, out)
        plain(); put("reviews_fail", "")
        rc, out = run("7", "--basis", "b")
        check("the reviews cannot be listed: exit 2, nothing armed", rc == 2 and "cannot list #7's reviews" in out
              and "pr merge" not in calls(), out)

        print("arm: gate 4c — a blocked job on the PR's branch")
        blocked = {"id": "j9", "state": "blocked", "branch": me, "blocked_on": "python-dev supply, REQUEST 01a1"}
        plain(); put("jobs.json", json.dumps([blocked]))
        rc, out = run("7", "--basis", "b")
        check("a blocked job on the head branch: refused, the job and its blocker named",
              rc == 1 and f"job j9 on {me} is blocked — python-dev supply, REQUEST 01a1" in out and "pr merge" not in calls(), out)
        check("…the list read as the login's whole list", "jobs list --all --json" in calls(), calls())
        plain(); put("jobs.json", json.dumps([dict(blocked, state="done")]))
        rc, out = run("7", "--basis", "b")
        check("control: the same job done: armed", rc == 0 and f"jobs: none blocked on {me}" in out and "ARMED #7" in out, out)
        plain(); put("jobs.json", json.dumps([dict(blocked, branch="develop-qzapp/me/feat/other")]))
        rc, out = run("7", "--basis", "b")
        check("control: a blocked job on another branch: armed", rc == 0 and "ARMED #7" in out, out)
        nobranch = {k: v for k, v in blocked.items() if k != "branch"}
        plain(); put("jobs.json", json.dumps([nobranch])); put("shows.json", json.dumps({"j9": blocked}))
        rc, out = run("7", "--basis", "b")
        check("a blocked job the list gives no branch: show read, refused",
              rc == 1 and "job j9" in out and "jobs show j9 --json" in calls(), out + calls())
        plain(); put("jobs.json", json.dumps([nobranch])); put("shows.json", json.dumps({"j9": nobranch}))
        rc, out = run("7", "--basis", "b")
        check("control: show says it has no branch: armed", rc == 0 and "ARMED #7" in out, out)
        plain(); put("jobs_fail", "")
        rc, out = run("7", "--basis", "b")
        check("fabric-jobs cannot answer: exit 2, nothing armed", rc == 2 and "fabric-jobs list" in out and "pr merge" not in calls(), out)
        reset(); set_pr("develop-qzapp/other/feat/x", "plain", ["docs/a.md"]); set_gate(9); put("jobs.json", json.dumps([blocked]))
        rc, out = run("7", "--basis", "b", "--any-owner")
        check("another login's PR (--any-owner): its jobs said not read, not refused, never asked",
              rc == 0 and "jobs: not read" in out and "ARMED #7" in out and "jobs list" not in calls(), out)
        reset(); set_pr("develop-qzapp/other/feat/x", "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b", "--any-owner", "--defer-job", "j9", "x")
        check("…a --defer-job there has nothing to lift: refused", rc == 1 and "--defer-job j9 names no blocked job" in out, out)

        # The cleared rule: fabric-jobs list --json's `cleared` is true once every checkable blocker has cleared.
        spec = [{"spec": "pr:BlueTeam-OU/agent-fabric#438", "state": "cleared", "detail": "merged", "checked_at": "t"}]
        plain(); put("jobs.json", json.dumps([dict(blocked, blockers=spec, cleared=True)]))
        rc, out = run("7", "--basis", "b")
        check("a blocked job whose blockers have all cleared waits on nothing: armed, said",
              rc == 0 and "j9" in out and "every blocker has cleared" in out and "ARMED #7" in out, out)
        for still, label in ((False, "false"), (None, "null: none told yet")):
            plain(); put("jobs.json", json.dumps([dict(blocked, blockers=[dict(spec[0], state="waiting")], cleared=still)]))
            rc, out = run("7", "--basis", "b")
            check(f"control: cleared {label}: still waiting, refused", rc == 1 and "job j9" in out and "pr merge" not in calls(), out)

        # A wait that is not this PR's: a parked job keeps the branch it started on (#437, j410 on #438).
        print("arm: gate 4c — --defer-job")
        other = dict(blocked, id="j410", blocked_on="pr:BlueTeam-OU/agent-fabric#438 merging")
        plain(); put("jobs.json", json.dumps([other]))
        rc, out = run("7", "--basis", "b")
        check("the refusal names --defer-job and the job", rc == 1 and "--defer-job j410" in out, out)
        why = "j410 waits on #438, no work of this PR"
        plain(); put("jobs.json", json.dumps([other]))
        rc, out = run("7", "--basis", "b", "--defer-job", "j410", why)
        check("--defer-job j410 lifts it: armed, said", rc == 0 and f"job j410 on {me} DEFERRED: {why}" in out
              and "1 deferred" in out and "ARMED #7" in out, out)
        check("…and the comment carries it and its reason",
              f"Deferred job j410 (pr:BlueTeam-OU/agent-fabric#438 merging): {why}." in calls(), calls())
        plain(); put("jobs.json", json.dumps([other, blocked]))
        rc, out = run("7", "--basis", "b", "--defer-job", "j410", why)
        check("control: one of two lifted, the other still refuses", rc == 1 and "job j9" in out and "pr merge" not in calls(), out)
        plain(); put("jobs.json", json.dumps([other, blocked]))
        rc, out = run("7", "--basis", "b", "--defer-job", "j410", why, "--defer-job", "j9", "a supply already in")
        check("…both lifted (repeatable): armed", rc == 0 and "2 deferred" in out and "ARMED #7" in out, out)
        for jobs_now, what in (([other], "a job not blocked on the branch"),
                               ([dict(other, branch="develop-qzapp/me/feat/other")], "a job blocked on another branch"),
                               ([dict(other, cleared=True)], "a job whose blockers have cleared"),
                               ([], "no job at all")):
            plain(); put("jobs.json", json.dumps(jobs_now))
            rc, out = run("7", "--basis", "b", "--defer-job", "j411", why)
            check(f"--defer-job naming no blocked job on the branch ({what}): refused",
                  rc == 1 and "--defer-job j411 names no blocked job" in out and "pr merge" not in calls(), out)
        plain(); put("jobs.json", json.dumps([dict(other, cleared=True)]))
        rc, out = run("7", "--basis", "b", "--defer-job", "j410", why)
        check("…a cleared job named is not a blocking one: refused", rc == 1 and "names no blocked job" in out, out)
        for bad in (("--defer-job", "410", why), ("--defer-job", "j410"), ("--defer-job", "j410", "--dry-run")):
            plain(); rc, out = run("7", "--basis", "b", *bad)
            check(f"{' '.join(bad)}: usage, exit 2", rc == 2 and "--defer-job" in out, out)

        print("arm: gate 5 — the classes that arm under 8 without asking")
        reset(); set_pr("develop-qzapp/me/docs/x", "Wording.\n\nClass: docs-only",
                        ["docs/adr/ADR-054-x.md", ".claude/skills/pr-gate/SKILL.md", "apps/backend_dotnet/CLAUDE.md"]); set_gate(2)
        rc, out = run("7", "--basis", "two wording commits")
        check("docs-only stated and true: 2 work commits arm", rc == 0 and "arms at the gate as docs-only" in out, out)
        check("…and the comment records the class",
              "pr comment 7 --body Arming basis: two wording commits — 2 work commits, class: docs-only, head" in calls(), calls())
        reset(); set_pr("develop-qzapp/me/docs/x", "- **Class: single-check tooling** fix\n",
                        ["tools/gh/arm.sh", "tools/gh/test_arm.sh", ".github/workflows/_ban-checks.yml"]); set_gate(1)
        rc, out = run("7", "--basis", "one check")
        check("single-check tooling stated (bold, in a list) and true: arms",
              rc == 0 and "arms at the gate as single-check tooling" in out, out)
        for files, named, label in ((["docs/a.md", "product/i18n/ka-GE.json"], "product/i18n/ka-GE.json", "an i18n dictionary"),
                                    (["docs/a.md", ".claude/settings.json"], ".claude/settings.json", ".claude/settings.json")):
            reset(); set_pr("develop-qzapp/me/docs/x", "Class: docs-only", files); set_gate(2)
            rc, out = run("7", "--basis", "b"); check(f"{label} is NOT docs-only: refused, named", rc == 1 and named in out, out)
        reset(); set_pr("develop-qzapp/me/docs/x", "Class: single-check tooling", [".claude/settings.json", "tools/gh/arm.sh"]); set_gate(1)
        rc, out = run("7", "--basis", "b"); check("…but settings.json IS tooling: arms", rc == 0, out)
        reset(); set_pr("develop-qzapp/me/docs/x", "Class: docs-only", ["docs/a.md", "apps/backend_dotnet/src/Gzapp.Core/Thing.cs"]); set_gate(2)
        rc, out = run("7", "--basis", "b")
        check("a stated class the files contradict is refused",
              rc == 1 and "states Class: docs-only but the changed files are not that class" in out, out)
        check("…naming the file outside the class", "Gzapp.Core/Thing.cs" in out, out)
        reset(); set_pr("develop-qzapp/me/docs/x", "Class: docs-only", ["docs/a.md"]); set_gate(20)
        rc, out = run("7", "--basis", "b")
        check("over 16 under a class: armed with the advice said", rc == 0 and "at or over commits.advice_over 16: it should have landed" in out, out)
        reset(); set_pr(me, "Class: docs-only", ["apps/backend_dotnet/src/Gzapp.Infrastructure/Auth/DriverIdentity.cs"]); set_gate(2)
        put("review_rc", "0")
        rc, out = run("7", "--basis", "b"); check("a boundary file under a stated docs-only class: refused", rc == 1, out)
        reset(); set_pr(me, "Class: docs-only", ["docs/a.md"]); set_gate(2); put("review_rc", "0")
        rc, out = run("7", "--basis", "b", "--boundary")
        check("a boundary under 8 whose files ARE the stated class: refused without the owner's word",
              rc == 1 and "whatever class is stated" in out, out)
        rc, out = run("7", "--basis", owner, "--boundary")
        check("…and armed on it, said as the owner's word, not the class",
              rc == 0 and "under 8, on the owner's word" in out, out)

        print("arm: gate 5 — the count rule")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(17)
        rc, out = run("7", "--basis", "b")
        check("17 work commits: armed with the advice said",
              rc == 0 and "the branch holds 17 work commits — at or over commits.advice_over 16: it should have landed before more was added; arming on the basis given" in out, out)
        check("…and the comment carries the count", "pr comment 7 --body Arming basis: b — 17 work commits, head" in calls(), calls())
        reset(); set_gate(5)
        rc, out = run("7", "--basis", "five commits, all docs")
        check("5 work commits with no owner's word: refused", rc == 1 and "owner's word" in out, out)
        rc, out = run("7", "--basis", "the owner has not been asked yet")
        check("a basis that merely mentions the owner is not the owner's word", rc == 1, out)
        rc, out = run("7", "--basis", "on the owner’s word (curly apostrophe)")
        check("the phrase with a curly apostrophe counts", rc == 0, out)
        rc, out = run("7", "--basis", "five commits; the owner's word given today")
        check("5 work commits on the owner's word: armed", rc == 0 and "under 8, on the owner's word" in out, out)
        reset(); put("gate.json", '[{"number":7}]')
        rc, out = run("7", "--basis", "b"); check("no commit count from pr-gate: exit 2", rc == 2, out)
        reset(); set_gate(None, False)
        rc, out = run("7", "--basis", "on the owner's word")
        check("commits_known false: exit 2, never 'under 8'", rc == 2 and "could not count" in out, out)
        check("…and nothing was armed", "pr merge" not in calls(), calls())
        reset(); set_gate(0, None)
        rc, out = run("7", "--basis", "on the owner's word")
        check("a row with no commits_known field is not trusted either", rc == 2, out)

        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(40, no_word=["f" * 40])
        rc, out = run("7", "--basis", "the owner's word, arm it")
        check("a commit past refuse_over with no Owner-Word trailer: exit 1 whatever the basis, the sha and refuse_over named",
              rc == 1 and "ffffffffffff" in out and "commits.refuse_over 32" in out and "no basis lifts it" in out, out)
        check("…and nothing was armed", "pr merge" not in calls(), calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(40, no_word="git log: bad")
        rc, out = run("7", "--basis", "b")
        check("a branch the gate could not walk: exit 2, not armed on a guess", rc == 2 and "could not walk" in out, out)

        print("arm: the arming path and the dry run")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "nine work commits at the review gate")
        check("exits 0", rc == 0, out)
        check("gh pr merge --auto ran once, pinned to the head the gates read",
              calls().count(f"pr merge 7 --merge --auto --match-head-commit {HEAD}") == 1, calls())
        check("the basis comment carries the count and the head, on stdin",
              "pr comment 7 --body Arming basis: nine work commits at the review gate — 9 work commits, head abcdef01." in calls(), calls())
        check("prints the watcher line for the session", "fabric-pr wait-merged 7 &" in out, out)
        reset(); put("queued", "")
        rc, out = run("7", "--basis", "b")
        check("a PR that went straight into the queue reads as armed", rc == 0 and "queued at 2" in out, out)
        # On GitHub a merged PR reads autoMergeRequest and mergeQueueEntry
        # null, as an unarmed one does (agent-fabric #118, checks green).
        reset(); put("merged", "")
        rc, out = run("7", "--basis", "b")
        check("a PR merged on the arming, on the head the gates read: exit 0, said merged",
              rc == 0 and "MERGED #7" in out and "merged on head abcdef01" in out, out)
        check("…with no watcher line, since nothing is left to wait for", "wait-merged" not in out, out)
        reset(); put("merged", "0123456789abcdef0123456789abcdef01234567")
        rc, out = run("7", "--basis", "b")
        check("merged on another head: exit 2, the two heads named",
              rc == 2 and "merged at 01234567, not abcdef01" in out and "MERGED #7" not in out, out)
        reset(); put("closed", "")
        rc, out = run("7", "--basis", "b"); check("closed after the arming: exit 2, said closed", rc == 2 and "reads 'state CLOSED'" in out, out)
        reset(); put("merged", ""); put("nohead", "")
        rc, out = run("7", "--basis", "b")
        check("merged with no head in the answer: exit 2, 'unknown', never merged",
              rc == 2 and "reads 'unknown'" in out and "MERGED #7" not in out, out)
        for flag in ("armed", "queued"):
            reset(); put("pushed", "")
            if flag == "queued": put("queued", "")
            rc, out = run("7", "--basis", "b")
            check(f"{flag} on another head than the gates read: exit 2, the two heads named",
                  rc == 2 and "open at 01234567, not abcdef01" in out and "ARMED #7" not in out, out)
        reset(); put("noarm", "")
        rc, out = run("7", "--basis", "b")
        check("open, neither armed nor queued after gh pr merge --auto: exit 2, 'idle'",
              rc == 2 and "reads 'idle'" in out, out)
        check("…its head asked of git first, on the base the PR names", f"landed gzapi-org/gzapp {HEAD} main" in calls(),
              calls())
        reset()
        rc, out = run("7", "--basis", "b")
        check("an armed read-back asks git nothing: the common path costs no fetch", rc == 0 and "landed" not in calls(),
              calls())

        # The status is what the ruleset requires (arming policy armed_status), so it is the tie of the arming to ONE
        # head: the head every gate read, posted before auto-merge is on. Audit F02.
        print("arm: the armed status — posted on the head the gates read, before the arming")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b")
        posted = [ln for ln in calls().splitlines() if ln.startswith("status ")]
        body = json.loads(posted[0].split(" ", 2)[2]) if posted else {}
        # Mutation: the status posted on the branch (or any ref but the gates' sha) fails this.
        check("armed, one fabric/armed success posted on the gates' sha",
              rc == 0 and len(posted) == 1 and posted[0].split(" ")[1] == HEAD
              and (body.get("context"), body.get("state")) == ("fabric/armed", "success"), out + calls())
        check("…its description says it was armed through the gate", "fabric-pr arm" in body.get("description", "")
              and len(body.get("description", "")) <= 140, body)
        lines = calls().splitlines()
        merge_at = next((i for i, ln in enumerate(lines) if ln.startswith("pr merge ")), -1)
        status_at = next((i for i, ln in enumerate(lines) if ln.startswith("api repos/gzapi-org/gzapp/statuses/")), -1)
        # Mutation: the status posted after gh pr merge fails this — a green PR merges on the call itself.
        check("…before gh pr merge --auto", 0 <= status_at < merge_at, calls())
        check("…and said", f"fabric/armed posted on {HEAD[:8]}" in out, out)
        # Mutation: the head not read again (or not compared) fails this.
        reset(); put("moved", "")
        rc, out = run("7", "--basis", "b")
        check("the head moved after the gates read it: refused, both heads named",
              rc == 1 and "fedcba98" in out and "abcdef01" in out and "the head the gates read" in out, out)
        check("…no status posted, no comment, nothing armed",
              "statuses" not in calls() and "pr comment" not in calls() and "pr merge" not in calls(), calls())
        # pr-gate reads the PR on its own: a count of another head is no count of this one. Mutation: the gate row's
        # head not compared fails this.
        reset(); set_gate(9, head="12345678")
        rc, out = run("7", "--basis", "b")
        check("pr-gate counted another head: refused, nothing armed",
              rc == 1 and "12345678" in out and "pr merge" not in calls() and "statuses" not in calls(), out + calls())
        reset(); set_gate(9, head=None)
        rc, out = run("7", "--basis", "b")
        check("pr-gate named no head: exit 2, nothing armed", rc == 2 and "pr merge" not in calls(), out + calls())
        set_gate(9)
        reset(); put("statusfail", "")
        rc, out = run("7", "--basis", "b")
        check("the status could not be posted: exit 2, nothing armed", rc == 2 and "fabric/armed" in out
              and "pr merge" not in calls(), out + calls())
        reset()
        rc, out = run("7", "--basis", "b", policy=dict(claude_only, armed_status=None))
        check("a repository with armed_status null: armed, no status posted", rc == 0 and "statuses" not in calls(), out + calls())
        reset()
        rc, out = run("7", "--basis", "b", "--dry-run")
        check("a dry run posts no status and says it would", rc == 0 and "statuses" not in calls()
              and f"DRY RUN — would post fabric/armed on {HEAD[:8]}" in out, out + calls())
        rc, out = run("--help")
        check("--help names the status and the refusal of a moved head", "fabric/armed" in out and "armed_status" in out, out)

        print("arm: a merge call that fails on a PR GitHub merges (agent-fabric #237)")
        reset(); put("mergefail", ""); put("merged", "")
        rc, out = run("7", "--basis", "b")
        check("gh pr merge fails and the read-back is MERGED on the head: exit 0, said MERGED",
              rc == 0 and "MERGED #7" in out and "merged on head abcdef01" in out, out)
        check("…the failure said, not hidden", "gh pr merge failed on #7 (GraphQL: Merge already in progress" in out, out)
        reset(); put("mergefail", ""); put("armed", "")
        rc, out = run("7", "--basis", "b")
        check("gh pr merge fails and the PR reads armed on the head: exit 0, armed", rc == 0 and "ARMED #7" in out, out)
        reset(); put("mergefail", ""); put("inbase", "")
        rc, out = run("7", "--basis", "b")
        check("gh pr merge fails, the PR reads open and idle, its head is in the base: exit 0, merged, the API lagging",
              rc == 0 and "MERGED #7" in out and "is in origin/main" in out and "PR API is lagging" in out
              and "reads 'idle'" in out, out)
        check("…with no watcher line", "wait-merged" not in out, out)
        reset(); put("noarm", ""); put("inbase", "")
        rc, out = run("7", "--basis", "b")
        check("a merge call that succeeded, read back open while the head is in the base: exit 0, merged",
              rc == 0 and "MERGED #7" in out and "PR API is lagging" in out, out)
        reset(); put("mergefail", "")
        rc, out = run("7", "--basis", "b")
        check("gh pr merge fails, idle, the head not in the base: exit 2, the failure named",
              rc == 2 and "reads 'idle'" in out and "failed: GraphQL: Merge already in progress" in out
              and "MERGED #7" not in out, out)
        print("arm: --auto refused as already clean (#696, 2026-11-24)")
        reset(); put("cleanrefuse", "")
        rc, out = run("7", "--basis", "b")
        check("--auto refused for clean status, idle on the head: merged directly, pinned, exit 0",
              rc == 0 and "MERGED #7" in out and calls().count(f"pr merge 7 --merge --auto --match-head-commit {HEAD}") == 1
              and calls().count(f"pr merge 7 --merge --match-head-commit {HEAD}") == 1, out + calls())
        reset(); put("cleanrefuse", ""); put("directfail", "")
        rc, out = run("7", "--basis", "b")
        check("…a direct merge that fails too: exit 2, both failures named",
              rc == 2 and any(ln.startswith("arm: #7 reads 'idle'") and "is in clean status" in ln
                              and "the direct gh pr merge failed too" in ln for ln in out.splitlines()), out)
        reset(); put("cleanrefuse", ""); put("direct_reads_armed", "")
        rc, out = run("7", "--basis", "b")
        check("…a direct merge that exits 0 but reads armed-not-merged: exit 0 armed, no claim of a merge",
              rc == 0 and "ARMED #7" in out and "MERGED #7" not in out and "exited 0 — reading the PR back" in out, out)
        reset(); put("cleanrefuse", ""); put("direct_idle", "")
        rc, out = run("7", "--basis", "b")
        check("…a direct merge that exits 0 and still reads idle: exit 2, the refusal and the exit 0 both named",
              rc == 2 and any(ln.startswith("arm: #7 reads 'idle'") and "is in clean status" in ln
                              and "the direct gh pr merge exited 0" in ln for ln in out.splitlines()), out)
        reset(); put("cleanrefuse", "")
        rc, out = run("7", "--basis", "b", policy=dict(claude_only, mode="queue"))
        check("…a queue repository: no direct merge, exit 2",
              rc == 2 and f"pr merge 7 --merge --match-head-commit {HEAD}" not in calls(), out + calls())
        reset(); put("mergefail", "")
        rc, out = run("7", "--basis", "b")
        check("control: another --auto failure does not trigger the direct merge",
              rc == 2 and f"pr merge 7 --merge --match-head-commit {HEAD}" not in calls(), out + calls())
        reset(); put("cleanrefuse", ""); put("armed", "")
        rc, out = run("7", "--basis", "b")
        check("…nor does the clean refusal on a PR already reading armed",
              rc == 0 and "ARMED #7" in out and f"pr merge 7 --merge --match-head-commit {HEAD}" not in calls(), out + calls())
        reset(); put("mergefail", ""); put("unasked", "")
        rc, out = run("7", "--basis", "b")
        check("…and when git could not be asked, that is said beside the exit 2",
              rc == 2 and "arm: could not ask git: the fake's reason" in out, out)
        reset(); put("mergefail", ""); put("nohead", "")
        rc, out = run("7", "--basis", "b")
        check("…a read-back that fails is asked of git too", rc == 2 and "landed" in calls(), calls())
        reset(); put("mergefail", ""); put("nohead", ""); put("inbase", "")
        rc, out = run("7", "--basis", "b")
        check("…and is merged when git says so", rc == 0 and "MERGED #7" in out and "reads 'unknown'" in out, out)
        reset(); put("inbase", ""); put("merged", "0123456789abcdef0123456789abcdef01234567")
        rc, out = run("7", "--basis", "b")
        check("merged on another head is not a lag: exit 2 whatever git says, git not asked",
              rc == 2 and "merged at 01234567" in out and "landed" not in calls(), out + calls())
        reset(); put("inbase", ""); put("closed", "")
        rc, out = run("7", "--basis", "b")
        check("closed is not a lag either", rc == 2 and "state CLOSED" in out and "landed" not in calls(), out + calls())
        reset(); put("inbase", ""); put("pushed", "")
        rc, out = run("7", "--basis", "b")
        check("…nor open on another head", rc == 2 and "open at 01234567" in out and "landed" not in calls(), out + calls())
        reset()
        rc, out = run("7", "--basis", "b", "--dry-run")
        check("dry run exits 0", rc == 0 and "DRY RUN" in out, out)
        check("…and names the command the run issues, pinned to the head",
              f"would run: gh pr merge 7 --merge --auto --match-head-commit {HEAD}" in out, out)
        check("dry run posts and arms nothing", "pr merge" not in calls() and "pr comment" not in calls(), calls())
        reset(); put("viewfail", "")
        rc, out = run("7", "--basis", "b"); check("unreadable PR: exit 2", rc == 2, out)
        print("arm: landed.head_in_base, on real git")
        from github import landed
        origin, clone = f"{sandbox}/origin.git", f"{sandbox}/clone"
        g = lambda repo, *a: subprocess.run(["git", "-C", repo, *a], env=git_env(), check=True, capture_output=True,
                                           text=True).stdout.strip()
        os.makedirs(clone)
        g(sandbox, "init", "-q", "--bare", "-b", "main", origin)
        g(clone, "init", "-q", "-b", "main")
        # origin says github.com, as a real clone's does; the bytes come from the bare repository beside it.
        g(clone, "remote", "add", "origin", "https://github.com/o/r.git")
        g(clone, "config", f"url.{origin}.insteadOf", "https://github.com/o/r.git")
        g(clone, "commit", "-q", "--allow-empty", "-m", "base")
        g(clone, "checkout", "-q", "-b", "feat")
        g(clone, "commit", "-q", "--allow-empty", "-m", "the pr's head")
        pr_head = g(clone, "rev-parse", "HEAD")
        g(clone, "commit", "-q", "--allow-empty", "-m", "never merged")
        unmerged = g(clone, "rev-parse", "HEAD")
        g(clone, "push", "-q", "origin", "main")
        with mock.patch.dict(os.environ, git_env(), clear=True):
            check("a head not yet in the base: False", landed.head_in_base("o/r", pr_head, "main", clone) is False)
            # GitHub's merge, made behind the clone's back: the clone learns of it only by the fetch.
            other = f"{sandbox}/other"
            g(sandbox, "clone", "-q", "-b", "main", origin, other)
            g(other, "fetch", "-q", clone, f"{pr_head}:refs/heads/feat")
            g(other, "merge", "-q", "--no-ff", "-m", "Merge pull request #7", "feat")
            g(other, "push", "-q", "origin", "main")
            check("the head merged on origin, the clone's origin/main stale: fetched, True",
                  landed.head_in_base("o/r", pr_head, "main", clone) is True)
            check("…the remote-tracking branch moved, FETCH_HEAD left alone",
                  g(clone, "rev-parse", "origin/main") == g(other, "rev-parse", "HEAD")
                  and not os.path.exists(f"{clone}/.git/FETCH_HEAD"))
            check("a later commit of the branch, never merged: False",
                  landed.head_in_base("o/r", unmerged, "main", clone) is False)
            check("a head this clone has never seen: False",
                  landed.head_in_base("o/r", "0" * 40, "main", clone) is False)
            check("the case of the repository's name does not matter", landed.head_in_base("O/R", pr_head, "main", clone) is True)
            said: list[str] = []
            check("origin is another repository (GH_REPO named this one): None, never asked",
                  landed.head_in_base("o/other", pr_head, "main", clone, note=said.append) is None)
            check("…and said, without the URL", said == [f"could not ask git whether {pr_head[:8]} is in origin/main:"
                                                         " this directory's origin is not o/other on github.com"], str(said))
            check("a base the remote does not have: None", landed.head_in_base("o/r", pr_head, "nope", clone) is None)
            check("an abbreviated head: None", landed.head_in_base("o/r", pr_head[:8], "main", clone) is None)
            check("a base that reads as an option: None", landed.head_in_base("o/r", pr_head, "--all", clone) is None)
            check("not a clone: None", landed.head_in_base("o/r", pr_head, "main", sandbox) is None)
            g(clone, "config", f"url.{sandbox}/gone.git.insteadOf", "https://github.com/o/r.git")
            g(clone, "config", "--unset", f"url.{origin}.insteadOf")
            said = []
            check("a fetch that fails: None, never the stale answer",
                  landed.head_in_base("o/r", pr_head, "main", clone, note=said.append) is None)
            check("…and said", said == [f"could not ask git whether {pr_head[:8]} is in origin/main: git fetch origin"
                                        " main failed"], str(said))
            said = []
            landed.head_in_base("o/r", pr_head, "main", sandbox, note=said.append)
            check("not a clone: said too", len(said) == 1 and said[0].startswith("could not ask git"), str(said))
            said = []
            landed.head_in_base("o/r", "", "main", clone, note=said.append)
            check("an unread head: said", said == ["could not ask git whether ? is in origin/main: the PR's head or"
                                                   " base was not read"], str(said))
        shutil.rmtree(clone); shutil.rmtree(other); shutil.rmtree(origin)

        print("arm: another project's rules — InterWeave's arm.json, through the shim")
        iw = {"AGENT_FABRIC_ARM_CONFIG": IW_CONFIG}
        for path in ("crates/identity/profile-identity/src/lib.rs", "crates/human/store/src/lib.rs",
                     "architecture/contracts/schemas/human-chat/envelope.schema.json",
                     "crates/transport/libp2p/src/dialing.rs", "apps/transportctl/src/phrase.rs",
                     "crates/discovery/kademlia/src/budgets.rs", "crates/discovery/cache/src/record.rs",
                     "crates/human/core/src/retention.rs", "architecture/config/config.schema.yaml",
                     "architecture/config/examples/kademlia-enabled.yaml",
                     "fixtures/identity/ed25519-bip39-entropy-v1.json", "Cargo.toml", ".cargo/config.toml",
                     ".cargo/config", "crates/human/ui-slint/.cargo/config.toml",
                     "tools/foo/.cargo/config.toml", "xtask/.cargo/config", "tools/foo/.Cargo/config.toml",
                     "deny.toml", "crates/claude/channel-core/src/lib.rs", "apps/claude-channel/src/main.rs",
                     "apps/human-desktop/src/recovery_seed.rs"):
            reset(reviewed=False); set_pr(me, "plain", [path]); set_gate(9)
            rc, out = run("7", "--basis", "b", fixture_rules=False, env=iw)
            check(f"InterWeave: {path} is a boundary", rc == 1 and "no review-class review" in out, out)
        reset(); set_pr(me, "plain", ["infra/db/migrations/0053_x.sql", "architecture/adr/0050-x.md",
                                      "crates/identity/profile-identity/README.md", "tools/checks/check_x.sh",
                                      "crates/human/ui-slint/Cargo.toml", "Cargo.lock", "fixtures/README.md", "crates/human/client-api/src/lib.rs",
                                      "crates/human/ui-slint/src/lib.rs"]); set_gate(9)
        rc, out = run("7", "--basis", "b", fixture_rules=False, env=iw)
        check("InterWeave: gzapp's migrations, prose, a crate README, tooling, the UI, a crate manifest, the lockfile and the fixtures' README are not",
              rc == 0 and "not a security-boundary change" in out, out)
        reset(); set_pr(me, "Class: docs-only", ["architecture/adr/0050-x.md"]); set_gate(2)
        rc, out = run("7", "--basis", "b", fixture_rules=False, env=iw)
        check("InterWeave has no classes: a stated docs-only under 8 still asks the owner",
              rc == 1 and "none in this project" in out, out)

        print("arm: a project whose arm.json cannot be used")
        reset(); put("narrowed.json", json.dumps({"boundary": {"paths": "^src/", "cases": ["src/a.rs", "keys/k.rs"]}}))
        set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = run("7", "--basis", "b", fixture_rules=False, env={"AGENT_FABRIC_ARM_CONFIG": f"{state}/narrowed.json"})
        check("a boundary case its own patterns miss: exit 2, nothing armed, the case named",
              rc == 2 and "keys/k.rs" in out and "pr merge" not in calls(), out)
        reset(); put("bad.json", '{"boundary": {"paths": "("}}')
        rc, out = run("7", "--basis", "b", fixture_rules=False, env={"AGENT_FABRIC_ARM_CONFIG": f"{state}/bad.json"})
        check("an arm.json whose pattern does not compile: exit 2", rc == 2 and "not a usable arm.json" in out, out)
        reset(); set_pr("develop-qzapp/other/feat/x", "plain", ["docs/a.md"])
        rc, out = run("7", "--basis", "b", fixture_rules=False, env={"AGENT_FABRIC_ARM_CONFIG": f"{sandbox}/none.json"})
        check("…but gates 1–3 refuse without one", rc == 1 and "not this session's" in out, out)

        # ── the CLI layer: one smoke case per command and outcome ──────────
        # What the process adds to arm.main(): the exit status and the stream, the PATH lookup, the environment, the
        # working directory, the files read from disk, the arming policy and GitHub's settings as the process reads them,
        # and the readers run as programs. Which gate refuses, and why, is asserted above, in process.

        print("arm (CLI): usage and --help")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out, err = cli("7", split=True)
        check("usage: exit 2, on stderr", rc == 2 and "--basis" in err and out == "", err)
        rc, out, err = cli("--help", split=True)
        check("--help: exit 0, on stdout", rc == 0 and "SECURITY-BOUNDARY" in out and err == "", out)

        print("arm (CLI): a refusal, and a question gh could not answer")
        reset(reviewed=False); set_pr(me, "plain", mig); set_gate(9)
        rc, out, err = cli("7", "--basis", "b", split=True)
        check("a refusal: exit 1, on stderr, nothing armed or posted",
              rc == 1 and "arm: REFUSED #7 — a security-boundary change with no review-class review" in err and "REFUSED" not in out
              and "pr merge" not in calls() and "pr comment" not in calls(), err)
        check("…the review reader run as a program, asked for the PR as --json", "7 -q --json" in calls().splitlines(), calls())
        reset(); put("viewfail", "")
        rc, out, err = cli("7", "--basis", "b", split=True)
        check("unreadable PR: exit 2, on stderr", rc == 2 and "cannot read #7" in err and out == "" and "pr merge" not in calls(), err)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = cli("7", "--basis", "b", env={"GH_REPO": "noslash"})
        check("GH_REPO with no owner: exit 2, never 1, nothing armed",
              rc == 2 and "cannot read the repository" in out and "pr merge" not in calls(), out)

        # The process reads the fleet policy file itself (no repository file in the settings repository), which
        # requires claude and asks codex as an additional review: the PRs it arms carry the claude review, and codex's
        # review, its unavailable marker for the head, or a basis saying it is absent.
        def both_reviewed() -> None:
            put("review_rc", "0"); put("blind", "abcdef01 abcdef01:codex")

        print("arm (CLI): the fleet policy file, read by the process")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0")
        rc, out, err = cli("7", "--basis", "b", split=True)
        check("only the claude review of the head: codex absent, armed on claude alone, the basis says so",
              rc == 0 and "codex: absent, no review or marker on abcdef01" in out and err == ""
              and calls().count(f"pr merge 7 --merge --auto --match-head-commit {HEAD}") == 1
              and "codex: absent, no review or marker on abcdef01: armed on the claude review alone." in calls(), out + err + calls())
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); put("review_rc", "0"); put("unavailable", f"{HEAD}@abcdef01:allowance")
        rc, out = cli("7", "--basis", "b", "--dry-run")
        check("…with codex's unavailable marker for the head: the claude review alone arms (dry run)",
              rc == 0 and "DRY RUN" in out and "codex unavailable (allowance)" in out and "pr merge" not in calls(), out + calls())

        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); both_reviewed(); reviews(first, fresh)
        rc, out, err = cli("7", "--basis", "b", split=True)
        check("a finding open in an earlier chain, read through gh as a program: exit 1, on stderr, nothing armed",
              rc == 1 and "F5 | P3" in err and "review 5709892041" in err and "pr merge" not in calls(), out + err)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); both_reviewed()
        put("jobs.json", json.dumps([{"id": "j9", "state": "blocked", "branch": me, "blocked_on": "a supply"}]))
        rc, out, err = cli("7", "--basis", "b", split=True)
        check("a blocked job, read through fabric-jobs as a program: exit 1, on stderr", rc == 1 and "job j9" in err, out + err)

        print("arm (CLI): the arming path, the dry run, a merge on the arming")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9); both_reviewed()
        rc, out, err = cli("7", "--basis", "nine work commits at the review gate", split=True)
        check("exits 0, on stdout", rc == 0 and "ARMED #7" in out and err == "", out + err)
        check("gh pr merge --auto ran once, pinned to the head the gates read",
              calls().count(f"pr merge 7 --merge --auto --match-head-commit {HEAD}") == 1, calls())
        check("the basis comment carries the count and the head, on stdin",
              "pr comment 7 --body Arming basis: nine work commits at the review gate — 9 work commits, head abcdef01." in calls(), calls())
        check("prints the watcher line for the session", "fabric-pr wait-merged 7 &" in out, out)
        reset(); both_reviewed()
        rc, out = cli("7", "--basis", "b", "--dry-run")
        check("dry run: exit 0, names the command the run issues, posts and arms nothing",
              rc == 0 and "DRY RUN" in out and f"would run: gh pr merge 7 --merge --auto --match-head-commit {HEAD}" in out
              and "pr merge" not in calls() and "pr comment" not in calls(), out + calls())
        reset(); put("merged", ""); both_reviewed()
        rc, out = cli("7", "--basis", "b")
        check("a PR merged on the arming: exit 0, said merged, with no watcher line",
              rc == 0 and "MERGED #7" in out and "wait-merged" not in out, out)

        print("arm (CLI): a waiver, read by the relay and fabric-ctl as programs")
        reset(); set_pr(me, "plain", mig); set_gate(9); set_waiver(); set_presence(); both_reviewed()
        rc, out = cli("7", "--basis", "nine at the gate", "--no-boundary", why, "--waiver", mid, env=wenv)
        check("a waiver from the role's holder: armed, the comment records it, the readers run with their argv",
              rc == 0 and "boundary gate WAIVED by architect-cto-01" in out and "ARMED #7" in out
              and f"Boundary gate waived by architect-cto-01 ({mid}): {why}." in calls()
              and f"replay --replay {mid} --json" in calls() and "ctl architect-cto-01 presence --json" in calls(), out + calls())

        print("arm (CLI): a waiver the carrier alone delivered, read from the journal by the real gzcoord-inbox, no carrier running")
        import episodic
        import test_gzcoord_protocol as P
        me_address = P.MY_ADDRESS
        # An account of its own with no carrier running: the grant is read from the journal by the real inbox (--replay).
        wenv_account = P.inbox_env(None, AGENT_FABRIC_SECRET_STORE=P.id_store())
        try:
            mid2 = "01a10593-0000-7000-8000-00000000c7f1"

            def grant(message_id: str) -> str:
                return (f"[GZCOORD/1] DECISION\nFROM: {cto}\nROLE: architect-cto\nPROJECT: gzapp\nTO: {me_address}\n"
                        f"MESSAGE-ID: {message_id}\nSUBJECT: waiver\nWAIVES: {waives}\n\nDECISION:\nWaived for #7.\n")
            saved = dict(os.environ)
            os.environ.update(wenv_account)
            try:
                conn = episodic.connect()
                try:
                    # The carrier journals with the sender it verified; a record with none is the sender's claim.
                    journaled = episodic.inbound(conn, [{"content": grant(mid), "ts": "2026-11-13T09:00:00Z", "seq": None, "sender": cto},
                                                        {"content": grant(mid2), "ts": "2026-11-13T09:00:01Z", "seq": None, "sender": None}],
                                                 carrier="interweave")
                finally:
                    conn.close()
            finally:
                os.environ.clear()
                os.environ.update(saved)
            check("setup: the carrier alone journaled both grants", journaled.get("written") == 2, str(journaled))
            account = {k: wenv_account[k] for k in ("HOME", "AGENT_FABRIC_SECRET_STORE", "AGENT_FABRIC_STATE_DIR", "AGENT_FABRIC_ROOT",
                                                    "XDG_RUNTIME_DIR")}
            live = dict(wenv, AGENT_FABRIC_GZCOORD_INBOX=P.INBOX_CMD, AGENT_FABRIC_PR_SESSION=me_address, **account)
            reset(); set_pr(f"{me_address}/feat/x", "plain", mig); set_gate(9); set_presence(); both_reviewed()
            rc, out = cli("7", "--basis", "nine at the gate", "--no-boundary", why, "--waiver", mid, env=live)
            check("a grant the carrier alone delivered, its sender verified: armed with no carrier running, the comment records it",
                  rc == 0 and "boundary gate WAIVED by architect-cto-01" in out and "ARMED #7" in out
                  and f"Boundary gate waived by architect-cto-01 ({mid}): {why}." in calls(), out + calls())
            reset(); set_pr(f"{me_address}/feat/x", "plain", mig); set_gate(9); set_presence(); both_reviewed()
            rc, out = cli("7", "--basis", "nine at the gate", "--no-boundary", why, "--waiver", mid2, env=live)
            check("…and the same grant journaled with its sender unverified: refused, naming it, nothing armed",
                  rc == 1 and "a sender it did not verify" in out and "pr merge" not in calls(), out + calls())
        finally:
            for d in P.SCRATCH:
                shutil.rmtree(d, ignore_errors=True)

        # ── fabric-pr disarm (REQUEST 01a1c27c): your own PR, or another's on the owner's or the authority's word, and the basis stays on the PR ──
        from github import disarm
        whoami = {"AGENT_FABRIC_WHOAMI": f"{bindir}/fabric-whoami"}

        def drun(*args: str, policy: dict | None = None) -> tuple[int, str]:
            """disarm.main() in this process, gh and fabric-whoami the mocks', the policy claude_only or `policy`."""
            buf = io.StringIO()
            with contextlib.ExitStack() as st:
                st.enter_context(mock.patch.dict(os.environ, environment(True, whoami), clear=True))
                st.enter_context(mock.patch.object(disarm.common, "apply_project_env"))
                st.enter_context(mock.patch.object(gh, "run", gh_run))
                st.enter_context(mock.patch.object(arm, "run_reader", reader))
                st.enter_context(mock.patch.object(arm_policy, "load", lambda repo, **kw: policy or claude_only))
                st.enter_context(contextlib.redirect_stdout(buf))
                st.enter_context(contextlib.redirect_stderr(buf))
                rc = disarm.main(list(args))
            return rc, buf.getvalue()

        def written() -> list[str]:
            """Every write disarm made: a status, a mutation, a comment."""
            return [c for c in calls().splitlines() if c.startswith(("status ", "mutation ", "pr comment 7 --body "))]

        def armed_pr(branch: str = me, auto: bool = True, queued: bool = False, status: str | None = "success") -> None:
            reset(); set_pr(branch, "plain", ["docs/a.md"])
            if auto:
                put("armed", "")
            if queued:
                put("queued", "")
            if status:
                put("armed_status", status)

        print("disarm: usage")
        armed_pr()
        rc, out = drun("7"); check("no --basis: exit 2, says so, nothing written", rc == 2 and "--basis" in out and not written(), out)
        rc, out = drun("--basis", "x"); check("no number: exit 2", rc == 2, out)
        rc, out = drun("--help"); check("--help says who may and what it takes off, exit 0",
                                         rc == 0 and "Disarming basis" in out and "--any-owner" in out, out)

        print("disarm: an armed head")
        armed_pr()
        rc, out = drun("7", "--basis", "withdrawn: the migration needs a second look")
        check("this session's armed PR: disarmed, exit 0", rc == 0 and "DISARMED #7" in out, out)
        check("…fabric/armed on the head set to pending, before the arming is taken off",
              written()[:1] == [f'status {HEAD} {{"state": "pending", "context": "fabric/armed", "description": '
                                f'"{disarm.DISARMED_DESCRIPTION}"}}'], str(written()))
        check("…auto-merge taken off on the PR's node", "mutation disablePullRequestAutoMerge {'id': 'PR_node7'}" in written(), str(written()))
        check("…and the basis posted, with the session's role and the head",
              written()[-1:] == ["pr comment 7 --body Disarming basis: withdrawn: the migration needs a second look"
                                 " — devex-tooling, head abcdef01."], str(written()))
        armed_pr(auto=False, queued=True)
        rc, out = drun("7", "--basis", "b")
        check("a queued PR: taken out of the queue, auto-merge left alone",
              rc == 0 and "mutation dequeuePullRequest {'id': 'PR_node7'}" in written()
              and not any("disablePullRequestAutoMerge" in c for c in written()), str(written()))
        armed_pr(auto=False)
        rc, out = drun("7", "--basis", "b")
        check("only fabric/armed on the head: set to pending, no mutation, the basis posted",
              rc == 0 and [c.split()[0] for c in written()] == ["status", "pr"], str(written()))
        armed_pr(status=None)
        rc, out = drun("7", "--basis", "b")
        check("auto-merge on with no fabric/armed: no status written, auto-merge taken off",
              rc == 0 and [c.split()[0] for c in written()] == ["mutation", "pr"], str(written()))
        armed_pr(); put("sticky", "")
        rc, out = drun("7", "--basis", "b")
        check("auto-merge still on at the read-back: exit 2, said", rc == 2 and "still reads armed" in out, out)
        armed_pr(auto=False, queued=True); put("sticky", "")
        rc, out = drun("7", "--basis", "b")
        check("still in the merge queue at the read-back (auto-merge off): exit 2, said",
              rc == 2 and "still reads armed or queued" in out and "DISARMED" not in out, out)

        # Part-way failures (#545 round 1 F3): each exit 2 with no DISARMED line, and stderr says what is already off.
        def partway(label: str, want: list[str], said: str, rc: int, out: str) -> None:
            check(label, rc == 2 and "DISARMED" not in out and said in out and [c.split()[0] for c in written()] == want,
                  out + str(written()))

        armed_pr(queued=True); put("statusfail", "")
        partway("the status POST refused: exit 2, nothing taken off, nothing posted", [],
                "could not set fabric/armed on abcdef01 to pending", *drun("7", "--basis", "b"))
        armed_pr(queued=True); put("mutationfail", "dequeuePullRequest")
        partway("the dequeue refused: exit 2, the status named as already off, no comment", ["status"],
                "already taken off: fabric/armed on abcdef01; read gh pr view 7", *drun("7", "--basis", "b"))
        armed_pr(); put("mutationfail", "disablePullRequestAutoMerge")
        partway("auto-merge's mutation refused: exit 2, the status named as already off, no comment", ["status"],
                "already taken off: fabric/armed on abcdef01; read gh pr view 7", *drun("7", "--basis", "b"))
        armed_pr(status=None); put("mutationfail", "disablePullRequestAutoMerge")
        partway("…with nothing taken off before it: says nothing", [], "already taken off: nothing;",
                *drun("7", "--basis", "b"))
        armed_pr(); put("commentfail", "")
        partway("the comment refused: exit 2, disarmed, the comment handed over to post by hand", ["status", "mutation"],
                "the basis comment could not be posted: post it by hand — Disarming basis: b — devex-tooling, head abcdef01.",
                *drun("7", "--basis", "b"))
        armed_pr(); put("merges_on_disarm", "")
        partway("the read-back MERGED: exit 2, said, the comment posted", ["status", "mutation", "pr"],
                "#7 reads MERGED after the disarming", *drun("7", "--basis", "b"))
        armed_pr(); put("status_read_fail", "")
        rc, out = drun("7", "--basis", "b")
        check("the head's status unreadable: exit 2, nothing written", rc == 2 and not written(), out + str(written()))
        armed_pr()
        rc, out = drun("7", "--basis", "b", "--dry-run")
        check("--dry-run: says what it would take off and post, writes nothing",
              rc == 0 and "would take off: fabric/armed on abcdef01, auto-merge" in out and not written(), out)

        print("disarm: an unarmed PR")
        armed_pr(auto=False, status=None)
        rc, out = drun("7", "--basis", "b")
        check("no auto-merge, no queue entry, no fabric/armed: says so, exit 0, nothing written",
              rc == 0 and "#7 is not armed" in out and "nothing changed, nothing posted" in out and not written(), out)
        armed_pr(auto=False, status="pending")
        rc, out = drun("7", "--basis", "b")
        check("fabric/armed already pending (a disarmed head) is not armed", rc == 0 and "is not armed" in out and not written(), out)
        armed_pr(); set_pr(me, "plain", ["docs/a.md"], "CLOSED")
        put("closed", "")
        rc, out = drun("7", "--basis", "b")
        check("a closed PR: refused, nothing written", rc == 1 and "CLOSED, not open" in out and not written(), out)

        print("disarm: another session's PR on the owner's or the authority's word, never --any-owner alone")
        other = "develop-qzapp/other/feat/x"
        cto = dict(claude_only, commits=dict(claude_only["commits"], below_min_authority="architect-cto"))
        armed_pr(other)
        rc, out = drun("7", "--basis", "b")
        check("another session's PR without --any-owner: refused, nothing written",
              rc == 1 and "never disarm another session's PR" in out and not written(), out)
        rc, out = drun("7", "--basis", "b", "--any-owner")
        check("…with --any-owner and neither the owner's word nor an authority's: refused, nothing written",
              rc == 1 and "the basis gives neither" in out and not written(), out)
        rc, out = drun("7", "--basis", "the owner's word: hold it", "--any-owner")
        check("…on the owner's word: disarmed", rc == 0 and "DISARMED #7" in out, out)
        armed_pr(other)
        rc, out = drun("7", "--basis", "architect-cto's word: hold it", "--any-owner", policy=cto)
        check("an authority this session does not hold by its binding: refused, nothing written",
              rc == 1 and "this session holds devex-tooling by its binding, not architect-cto" in out
              and "an authority that may not arm may not disarm" in out and not written(), out)
        rc, out = drun("7", "--basis", "devex-tooling's word", "--any-owner", policy=cto)
        check("a role the policy does not name to arm: refused, the policy's roles named",
              rc == 1 and "(architect-cto)" in out and not written(), out)
        put("whoami.json", json.dumps({"address": "develop-qzapp/me", "role": "architect-cto"}))
        rc, out = drun("7", "--basis", "architect-cto's word: hold it", "--any-owner", policy=cto)
        check("the policy's authority, held by this session's binding: disarmed, the role in the comment",
              rc == 0 and "pr comment 7 --body Disarming basis: architect-cto's word: hold it — architect-cto, head abcdef01."
              in written(), out + str(written()))
        armed_pr()
        rc, out = drun("7", "--basis", "b", policy=dict(claude_only, mode="owner-only"))
        check("an owner-only repository: refused, as arm refuses it", rc == 1 and "owner-only" in out and not written(), out)
        armed_pr(); put("whoami.json", json.dumps({"address": "develop-qzapp/someone-else", "role": "devex-tooling"}))
        rc, out = drun("7", "--basis", "b")
        check("fabric-whoami answering for another session: exit 2, nothing written", rc == 2 and not written(), out)

        print("disarm (CLI): through bin/fabric-pr")
        armed_pr()
        r = subprocess.run([SHIM, "disarm", "7", "--basis", "withdrawn"], env=environment(True, whoami), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, timeout=120, cwd=sandbox)
        check("an armed PR, the fleet policy read through gh: disarmed, exit 0, the basis posted",
              r.returncode == 0 and "DISARMED #7" in r.stdout
              and "pr comment 7 --body Disarming basis: withdrawn — devex-tooling, head abcdef01." in written(), r.stdout)
        armed_pr("develop-qzapp/other/feat/x")
        r = subprocess.run([SHIM, "disarm", "7", "--basis", "b"], env=environment(True, whoami), capture_output=True,
                           stdin=subprocess.DEVNULL, text=True, timeout=120, cwd=sandbox)
        check("another session's PR: exit 1, REFUSED on stderr, nothing written",
              r.returncode == 1 and r.stderr.startswith("disarm: REFUSED #7") and not written(), r.stderr)

        print("arm (CLI): the rules read from disk, and found from the clone's remote")
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = cli("7", "--basis", "b", fixture_rules=False, env={"AGENT_FABRIC_ARM_CONFIG": f"{sandbox}/none.json"})
        check("no arm.json on disk: exit 2, the boundary never judged absent",
              rc == 2 and "declares no arm.json" in out and "pr merge" not in calls(), out)
        # The operator the tool finds a clone's project in: a fixture registry and
        # InterWeave's arm.json at their places in a tree of its own.
        operator = f"{sandbox}/operator"
        os.makedirs(f"{operator}/projects/interweave/integration/gh")
        iw_remote = "git@github.com:fixture-org/interweave.git"
        # A registered project with no arm.json of its own: found, then refused, never judged by another's rules.
        bare_remote = "git@github.com:fixture-org/bare.git"
        # gzapp, the repository the mocks serve, registered with its client's settings repository (which has no
        # file for it, so the fleet policy): the PR `--repo gzapp` arms from another project's clone.
        with open(f"{operator}/projects/registry.json", "w") as fh:
            json.dump({"projects": {"interweave": {"remotes": [iw_remote]}, "bare": {"remotes": [bare_remote]},
                                    "gzapp": {"remotes": ["git@github.com:gzapi-org/gzapp.git"], "client": "gz"}}}, fh)
        with open(f"{operator}/projects/clients.json", "w") as fh:
            json.dump({"clients": {"gz": {"settings_repo": "gzapi-org/agent-fabric-settings"}}}, fh)
        shutil.copy(IW_CONFIG, f"{operator}/projects/interweave/integration/gh/arm.json")
        os.makedirs(f"{operator}/projects/gzapp/integration/gh")
        shutil.copy(GZAPP_CONFIG, f"{operator}/projects/gzapp/integration/gh/arm.json")
        os.makedirs(f"{operator}/identities/roles")
        shutil.copy(os.path.join(FIXTURES, "gzcoord-operator", "identities", "roles", "catalog.json"), f"{operator}/identities/roles/catalog.json")
        by_remote = {"AGENT_FABRIC_OPERATOR": operator}
        clones = {}
        for name, url in (("iw", iw_remote), ("bare", bare_remote), ("stranger", "git@github.com:nobody/unregistered.git")):
            d = f"{sandbox}/{name}"
            subprocess.run(["git", "init", "-q", d], env=git_env(base_env), check=True, timeout=30)
            subprocess.run(["git", "-C", d, "remote", "add", "origin", url], env=git_env(base_env), check=True, timeout=30)
            clones[name] = d
        reset(reviewed=False); set_pr(me, "plain", ["crates/transport/libp2p/src/dialing.rs"]); set_gate(9)
        rc, out = cli("7", "--basis", "b", fixture_rules=False, cwd=clones["iw"], env=by_remote)
        check("a clone of InterWeave is judged by InterWeave's rules (transport is a boundary there, not in gzapp's)",
              rc == 1 and "no review-class review" in out, out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = cli("7", "--basis", "b", fixture_rules=False, cwd=clones["stranger"], env=by_remote)
        check("a clone of an unregistered remote: exit 2, nothing armed",
              rc == 2 and "no project found" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = cli("7", "--basis", "b", fixture_rules=False, cwd=clones["bare"], env=by_remote)
        check("a clone of a registered project with no arm.json: exit 2, the file named, nothing armed",
              rc == 2 and "declares no arm.json" in out and "projects/bare/integration/gh/arm.json" in out
              and "pr merge" not in calls(), out)

        # j146: `--repo` arms a PR of one repository from a checkout of another. GH_REPO is unset, so nothing but
        # --repo names gzapp; the cwd is an InterWeave clone, whose rules would judge the transport path a boundary.
        def gh_repos() -> set[str]:
            p = f"{state}/gh_repos"
            return set(open(p).read().splitlines()) if os.path.exists(p) else set()

        print("arm (CLI): --repo, from a checkout of another repository")
        for flag in (("--repo", "gzapp"), ("--repo=gzapi-org/gzapp",)):
            reset(); set_pr(me, "plain", ["crates/transport/libp2p/src/dialing.rs"]); set_gate(9); both_reviewed()
            rc, out = cli("7", *flag, "--basis", "b", "--dry-run", fixture_rules=False, cwd=clones["iw"], env=by_remote,
                          unset=("GH_REPO",))
            check(f"{' '.join(flag)} from an InterWeave clone: the dry run arms gzapp's #7, by gzapp's rules",
                  rc == 0 and "DRY RUN" in out and "pr merge" not in calls() and "pr comment" not in calls(), out + calls())
            check("…every gh call pinned to gzapp, never the clone's origin", gh_repos() == {"gzapi-org/gzapp"}, str(gh_repos()))
            check("…and gzapp's client's settings repository asked for its policy",
                  "api repos/gzapi-org/agent-fabric-settings/contents/" in calls(), calls())
        reset(reviewed=False); set_pr(me, "plain", mig); set_gate(9)
        rc, out = cli("7", "--repo", "gzapp", "--basis", "b", fixture_rules=False, cwd=clones["iw"], env=by_remote,
                      unset=("GH_REPO",))
        check("…a migration, a boundary in gzapp's arm.json (not InterWeave's), unreviewed: refused, nothing armed",
              rc == 1 and "no review-class review" in out and "pr merge" not in calls(), out)
        reset(); set_pr(me, "plain", ["docs/a.md"]); set_gate(9)
        rc, out = cli("7", "--repo", "nobody/unregistered", "--basis", "b", fixture_rules=False, cwd=clones["iw"],
                      env=by_remote, unset=("GH_REPO",))
        check("an owner/name no project registers: no project, never the clone's: exit 2, nothing armed",
              rc == 2 and "no project found" in out and "pr merge" not in calls(), out)
        reset(); put("viewfail", "")
        rc, out, err = cli("7", "--repo", "gzapp", "--basis", "b", fixture_rules=False, cwd=clones["iw"], env=by_remote,
                           unset=("GH_REPO",), split=True)
        check("a number the repository has not got: exit 2, the refusal names the repository it looked in",
              rc == 2 and "cannot read #7 in gzapi-org/gzapp" in err, err)
        # The real gate, not the mock: commits are counted from git, and the InterWeave clone cannot count gzapp's
        # (review F3 on #300). The remedy names the clone, never "git fetch origin", which fetches InterWeave again.
        reset(); set_pr(me, "plain", ["docs/a.md"]); both_reviewed()
        rc, out = cli("7", "--repo", "gzapp", "--basis", "b", "--dry-run", fixture_rules=False, cwd=clones["iw"],
                      env={**by_remote, "AGENT_FABRIC_PR_GATE": ""}, unset=("GH_REPO",))
        check("the real gate, --repo gzapp from an InterWeave clone: exit 2, the clone named as the reason, nothing armed",
              rc == 2 and "this clone's origin is not gzapi-org/gzapp" in out and "run from a clone of gzapi-org/gzapp" in out
              and "git fetch origin, then retry" not in out and "pr merge" not in calls(), out)
        check("…the gate's gh calls pinned to gzapp too", gh_repos() == {"gzapi-org/gzapp"}, str(gh_repos()))
        # A verb's nested fabric-pr verbs carry --repo on: the dispatcher drops an inherited project when given none,
        # and the nested reader would read the cwd's project's pr-tools.json for gzapp's PR (review F2 on #300).
        from github import common, pr_gate
        saved = {k: os.environ.get(k) for k in ("GH_REPO", common.PR_PROJECT_SETTING, "AGENT_FABRIC_PR_GATE",
                                               "AGENT_FABRIC_PR_REVIEW_STATUS")}
        try:
            for k in saved:
                os.environ.pop(k, None)
            plain = (arm.fabric_pr("AGENT_FABRIC_PR_GATE", "gate"), pr_gate.review_reader())
            os.environ.update({"GH_REPO": "gzapi-org/gzapp", common.PR_PROJECT_SETTING: "gzapp"})
            named = (arm.fabric_pr("AGENT_FABRIC_PR_GATE", "gate"),
                     arm.fabric_pr("AGENT_FABRIC_PR_REVIEW_STATUS", "review-status"), pr_gate.review_reader())
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        check("under --repo, arm's gate and review-status and the gate's review-status pass --repo on",
              all(h[-2:] == ["--repo", "gzapi-org/gzapp"] and h[0].endswith("/bin/fabric-pr") for h in named), str(named))
        check("…and without --repo, none is added", all("--repo" not in h for h in plain), str(plain))
        for bad, said in ((("--repo", "nosuch"), "'nosuch' is no project id"), (("--repo",), "needs <owner>/<name>"),
                          (("--repo", "a/b", "--repo", "c/d"), "given twice"), (("--repo", "a/b/c"), "is not <owner>/<name>")):
            reset()
            rc, out, err = cli("7", *bad, "--basis", "b", fixture_rules=False, cwd=clones["iw"], env=by_remote, split=True)
            check(f"{' '.join(bad)}: exit 2, said by fabric-pr, gh never run",
                  rc == 2 and err.startswith("fabric-pr: --repo: ") and said in err and calls() == "", err)

        print("state: the run wrote its own state root, and the account's was left alone")
        # The positive control: the arm path's writes are somewhere, and it is here; without it an empty real footprint
        # proves nothing about a run that wrote elsewhere.
        mine = own_footprint(os.path.join(sandbox_state, "agent-fabric"))
        # The needle is searched in the account's ledger below; a ledger format or a fixture that no longer produces it would
        # blind that check while this control still passed (review of #891, F3).
        needle = "statuses/" + re.sub(r"\d+", "N", HEAD)
        seen_here = ledger_rows_after({}, [os.path.join(sandbox_state, "agent-fabric")], needle)
        check("the arming cache and the gh ledger are under the sandbox's state root, the ledger holding the rows searched for below",
              mine == (True, True) and bool(seen_here), f"{mine}, {len(seen_here)} rows named {needle}")
        # One root decides where the arm path writes the arming cache and the ledger, and the ledger names this script's
        # calls; the cache does not (its content is the account's own to refresh at any time, as `fabric-pr gate` does, so a
        # before/after of it fails on a session's legitimate refresh).
        # The ledger writes each run of digits in a call as N; the status POSTs name the mocks' PR head, which no row of the account's own
        # sessions does.
        leaked = ledger_rows_after(real_ledgers, real_roots, needle)
        check("…and no row this run's arm path wrote (so no arming cache either) is in the account's own state", not leaked, "\n".join(leaked[:3]))

    print("test_arm_cli: " + ("OK" if not fails else f"FAILED — {fails}"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
