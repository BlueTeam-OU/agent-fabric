#!/usr/bin/env python3
"""policies/signing.json `imported`: a history brought in with its signatures
stripped (ADR-045 step C, git-filter-repo) is admitted by the unsigned-commit
guard when the policy names its tip for the pushed repository -- through the
pre-push hook (a real `git push`), the CI entry point, and rule 5's range
(githooks_prepush._added). Fixture policies only; the real entry is the
operator's.

The imported history T is two unsigned commits on a root of their own. The
branch under test has a signed main as first parent and a signed merge of T,
the shape the import takes. What is admitted is what T reaches: the merge, and
anything built on T, is judged as before.

Exit codes: 0 all checks passed, 1 one or more failed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from instance_fixtures import own_instance_tree, write_json, write_registry  # noqa: E402
from signing_fixture import drop_key, make_key  # noqa: E402
own_instance_tree()

GUARD = os.path.join(HERE, "tools", "fabric", "guards", "ban_unsigned_commits.py")
HOOKS = os.path.join(HERE, "policies", "githooks")
T = tempfile.mkdtemp(prefix="test_signing_imported.")
REPO, REMOTE, OPERATOR = f"{T}/repo", f"{T}/remote.git", f"{T}/operator"
SLUG, OTHER = "acme/widget", "acme/other"
fails = 0
GNUPG = KEY = ""


def check(label: str, good: bool, detail: str = "") -> None:
    global fails
    if good:
        print(f"  ok   {label}")
        return
    fails += 1
    print(f"  FAIL {label}: {detail}")


def env() -> dict:
    e = {k: v for k, v in os.environ.items()
         if not k.startswith(("AGENT_FABRIC_", "GITHUB_", "CLAUDE_", "GIT_", "XDG_"))}
    e.update(HOME=f"{T}/home", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GNUPGHOME=GNUPG,
             AGENT_FABRIC_STATE_DIR=f"{T}/state", AGENT_FABRIC_OPERATOR=OPERATOR,
             AGENT_FABRIC_SIGNING_REPOSITORY=SLUG)
    return e


def git(*args: str, sign: bool = True, hooks: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", REPO, "-c", f"commit.gpgsign={'true' if sign else 'false'}",
                           "-c", f"user.signingkey={KEY}", "-c", f"core.hooksPath={HOOKS if hooks else os.devnull}",
                           "-c", "user.name=t", "-c", "user.email=t@e", *args],
                          env=env(), capture_output=True, text=True)


def commit(name: str, sign: bool) -> str:
    with open(f"{REPO}/{name}", "w", encoding="utf-8") as f:
        f.write(name)
    git("add", name)
    r = git("commit", "-qm", f"add {name}", sign=sign)
    assert r.returncode == 0, r.stderr
    return git("rev-parse", "HEAD").stdout.strip()


def policy(imported: dict | None, since: str | None = None) -> None:
    doc = {"default": {"format": "openpgp", "since": None},
           "repositories": {SLUG: {"format": "openpgp", "since": since}}}
    if imported is not None:
        doc["imported"] = imported
    write_json(f"{OPERATOR}/policies/signing.json", doc)


def entry(tip: str, slug: str = SLUG) -> dict:
    return {slug: [{"tip": tip, "source": f"{OTHER}@{'a' * 40}", "note": "fixture import"}]}


def push(branch: str) -> subprocess.CompletedProcess:
    return git("push", "-q", "origin", branch, hooks=True)


def guard(base: str = "origin/main") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, GUARD], cwd=REPO, env={**env(), "AGENT_FABRIC_SIGNATURES_BASE": base},
                          capture_output=True, text=True)


def both(label: str, want_ok: bool, branch: str, *needles: str) -> None:
    """The hook and CI judge the same branch the same way."""
    for what, r in (("hook", push(branch)), ("CI", guard())):
        ok = r.returncode == 0
        text = r.stderr + r.stdout
        check(f"{label} [{what}]", ok == want_ok and all(n in text for n in needles), f"rc={r.returncode} {text}")
        if what == "hook" and ok:
            git("push", "-q", "origin", f":{branch}")      # the next probe pushes it as a new branch again


def run() -> None:
    os.makedirs(f"{T}/home")
    subprocess.run(["git", "init", "-q", "-b", "main", "--bare", REMOTE], env=env(), check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", REPO], env=env(), check=True)
    git("remote", "add", "origin", REMOTE)
    write_registry(f"{OPERATOR}/projects", {"projects": {
        "widget": {"remotes": [f"git@github.com:{SLUG}.git"], "default_branch": "main"}}})
    policy(None)
    commit("base", sign=True)
    git("push", "-q", "origin", "main")

    # T: unsigned, on a root of its own, as filter-repo leaves it.
    git("checkout", "-q", "--orphan", "imp")
    git("rm", "-rqf", "--ignore-unmatch", ".")
    t1 = commit("imp1", sign=False)
    tip = commit("imp2", sign=False)
    short = {t1: t1[:10], tip: tip[:10]}

    def merged(branch: str, *, sign: bool = True, onto: str = "imp") -> None:
        git("checkout", "-q", "-b", branch, "main")
        r = git("merge", "--no-ff", "--allow-unrelated-histories", "--no-edit", "-m", f"bring in {onto}", onto, sign=sign)
        assert r.returncode == 0, r.stderr

    merged("feat")
    print("the imported history named by the policy")
    policy(entry(tip))
    both("a signed merge bringing in the unsigned tip is admitted", True, "feat")
    policy(None)
    both("the same branch without the entry is refused", False, "feat", short[t1], short[tip], "unsigned")
    policy({})
    both("an empty imported object admits nothing", False, "feat", short[tip])

    print("what the tip does not reach stays judged")
    policy(entry(tip))
    git("checkout", "-q", "feat")
    top = commit("on-top", sign=False)
    both("an unsigned commit built on the tip is refused, T itself is not named", False, "feat", top[:10])
    r = guard()
    check("  ... and the refusal does not name T's commits", short[tip] not in r.stderr and short[t1] not in r.stderr, r.stderr)
    git("checkout", "-q", "main")
    git("branch", "-D", "feat")
    merged("feat-unsigned-merge", sign=False)
    both("an unsigned merge that brings the tip in is refused", False, "feat-unsigned-merge", "bring in imp")
    git("checkout", "-q", "main")
    git("branch", "-D", "feat-unsigned-merge")

    print("a tip listed for another repository admits nothing here")
    merged("feat")
    policy(entry(tip, OTHER))
    both("refused, naming the commits", False, "feat", short[tip])

    print("a malformed or absent tip refuses with the reason, never a pass")
    policy(entry("not-a-sha"))
    both("a tip that is not 40 hex", False, "feat", "tip", "40-hex")
    policy(entry("c" * 40))
    both("a tip absent from the clone", False, "feat", "not a commit in this clone")
    policy(entry(tip.upper()))
    both("an upper-case tip", False, "feat", "40-hex")
    policy({SLUG: [{"tip": tip, "source": "no-at-sign", "note": "x"}]})
    both("a source that is not owner/name@sha", False, "feat", "source")
    policy({SLUG: [{"tip": tip, "source": f"{OTHER}@{'a' * 40}", "note": " "}]})
    both("an empty note", False, "feat", "note")
    # A tip absent from the clone must refuse even when the push has nothing unsigned in it.
    git("checkout", "-q", "-b", "clean", "main")
    commit("clean", sign=True)
    policy(entry("c" * 40))
    both("an absent tip refuses a push with only signed commits too", False, "clean", "not a commit in this clone")
    git("checkout", "-q", "feat")

    print("rule 5's range excludes the same commits")
    # The fixture key is in no lineage, so the merge is refused under rule 5 either way: what shows the range
    # is the count of commits it judged.
    base_sha = git("rev-parse", "main").stdout.strip()
    policy(entry(tip), since=base_sha)
    r = push("feat")
    check("the hook judges the merge alone under rule 5", r.returncode != 0 and "1 of 1 pushed commit(s) refused" in r.stderr, r.stderr)
    policy(None, since=base_sha)
    r = push("feat")
    check("  ... positive control: without the entry the hook stops at the unsigned commits", r.returncode != 0 and "unsigned commit(s)" in r.stderr, r.stderr)
    # CI's main() wiring, not only its helper: a main() that stops passing the tips to rule 5 judges 3, not 1.
    policy(entry(tip), since=base_sha)
    r = guard()
    check("CI judges the merge alone under rule 5", r.returncode != 0 and "1 of 1 commit(s) refused" in r.stderr, r.stderr)
    policy(None, since=base_sha)
    r = guard()
    check("  ... positive control: without the entry CI stops at the unsigned commits",
          r.returncode != 0 and "unsigned" in r.stderr and "commit(s) refused under" not in r.stderr, r.stderr)
    import githooks_prepush
    saved, saved_env = os.getcwd(), dict(os.environ)
    os.chdir(REPO)
    os.environ.clear()
    os.environ.update(env())
    try:
        base = git("rev-parse", "main").stdout.strip()
        since = base
        feat = git("rev-parse", "feat").stdout.strip()
        zero = "0" * 40
        plain = githooks_prepush._added("feat", zero, base, since)
        imported = githooks_prepush._added("feat", zero, base, since, [f"^{tip}"])
        check("without the tip the range holds T's commits and the merge", {t1, tip, feat} == set(plain), plain)
        check("with the tip only the merge is judged", imported == [feat], imported)
        sys.path.insert(0, os.path.join(HERE, "tools", "fabric", "guards"))
        import ban_unsigned_commits as guard_mod
        check("CI's range, without the tip: T's commits and the merge",
              {t1, tip, feat} == set(guard_mod.judged_commits("main", "feat", since)), "")
        check("CI's range, with the tip: the merge only", guard_mod.judged_commits("main", "feat", since, (tip,)) == [feat], "")
    finally:
        os.chdir(saved)
        os.environ.clear()
        os.environ.update(saved_env)


GNUPG, KEY = make_key(T)
try:
    run()
finally:
    drop_key(GNUPG)
    shutil.rmtree(T, ignore_errors=True)
print(f"{fails} failed" if fails else "all passed")
sys.exit(1 if fails else 0)
