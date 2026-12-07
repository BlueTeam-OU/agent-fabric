#!/usr/bin/env python3
"""Tests for tools/fabric/github/review_checkpoint.py: last_checkpoint, where the next review of a PR starts (agent-fabric
ADR-065 §5 rule 5). A real git repository in a scratch directory for the ancestry; gh scripted, no network. One case per
doubt that must read as "a full review" (None), with the positive control it departs from."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from unittest import mock

from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import gh  # noqa: E402
from github import common  # noqa: E402
from github import review_checkpoint as cp  # noqa: E402
from github import review_coverage as rcov  # noqa: E402
from github import review_posters  # noqa: E402

CARD, CONFIG = "5" * 40, "6" * 64


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        env = git_env()

        def git(*args: str) -> str:
            r = subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                               capture_output=True, text=True, env=env, timeout=60)
            if r.returncode:
                raise RuntimeError(f"git {args}: {r.stderr}")
            return r.stdout.strip()

        def commit(name: str) -> str:
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                f.write(name)
            git("add", "-A")
            git("commit", "-q", "-m", name)
            return git("rev-parse", "HEAD")

        git("init", "-q", "-b", "main")
        c0 = commit("c0")
        c1 = commit("c1")
        c2 = commit("c2")
        git("checkout", "-q", "-b", "forced", c0)
        forced = commit("forced")
        git("checkout", "-q", "main")
        elsewhere = tempfile.mkdtemp(dir=tmp)
        subprocess.run(["git", "-C", elsewhere, "init", "-q"], check=True, env=env, timeout=30)

        def body(base: str = c0, head: str = c1, statuses=("read",), marker: str | None = None, blocks: int = 1) -> str:
            m = marker or f"<!-- agent-fabric-review v2 base={base} head={head} card={CARD} config={CONFIG} -->"
            paths = {f"p{i}": ({"status": s} if s == "read" else {"status": s, "reason": "r"}) for i, s in enumerate(statuses)}
            block = f"```{rcov.BLOCK_INFO}\n{json.dumps({'paths': paths, 'lenses': {}})}\n```\n" * blocks
            return f"{m}\n**Blind review**\n\n{block}"

        ids = iter(range(5727000000, 5728000000))

        def rv(text: str, *, login: str = "me", commit_id: str = c1, at: str | None = "2026-10-23T10:00:00Z",
               rid: int | None = None) -> dict:
            # The id grows in the order the case lists its reviews: GitHub's posting order, which decides.
            return {"id": next(ids) if rid is None else rid, "user": {"login": login}, "commit_id": commit_id,
                    "submitted_at": at, "body": text}

        seen: list[str] = []
        asked: list[str] = []
        bodies: list[str | None] = []

        def config_for(card: str) -> str:
            seen.append(card)
            return CONFIG

        def ask(reviews, *, current=c2, listed=None, cfg=config_for, author="me", cwd=tmp, environ=None, pr_error=None,
                list_error=None, commits_error=None, over_cap=False, exclude_head=None, push_account=None, compares=None, base="main"):
            commits = [{"sha": c} for c in (listed if listed is not None else (c1, c2))]

            def api_list(path, **kw):
                if "/commits" in path:
                    if commits_error:
                        raise commits_error
                    return commits
                if list_error:
                    raise list_error
                return reviews

            def pr_view(number, fields, **kw):
                if pr_error:
                    raise pr_error
                return {"author": author if isinstance(author, dict) else {"login": author}, "baseRefName": base}

            def run(args, **kw):
                # GitHub's compare, answered per spec from `compares` ("status ahead_by" or an error): the two asks of a cut list.
                spec = args[1].split("/compare/")[1].split("?")[0]
                asked.append(spec)
                answer = (compares or {}).get(spec.split("...")[0] if spec.startswith(c1) else "base")
                if answer is None or isinstance(answer, Exception):
                    raise answer or gh.GhError("gh api", "HTTP 502", 502, True)
                return answer

            def api(path, **kw):
                # `gh api user`, whom gh acts as: the push account an app's PR reads, or GitHub cannot say.
                if path == "user" and push_account:
                    return {"login": push_account}
                raise gh.GhError("gh api", "HTTP 502", 502, True)

            review_posters.push_account.cache_clear()
            with mock.patch.object(cp.gh, "api_list", api_list), mock.patch.object(cp.gh, "pr_view", pr_view), \
                    mock.patch.object(cp.gh, "api", api), mock.patch.object(cp.gh, "run", run):
                kw = dict(repo="o/r", cwd=cwd, environ={} if environ is None else environ, exclude_head=exclude_head)
                found = cp.last_checkpoint(7, current, cfg, **kw)
                with_body = cp.last_checkpoint_review(7, current, cfg, **kw)
            # The two answer from the same checks: every case below is also a case of last_checkpoint_review.
            check("…last_checkpoint_review agrees: None where it is None, else the same three and a body",
                  (with_body is None) if found is None or over_cap else (with_body is not None and with_body[:3] == found),
                  (found, with_body))
            bodies.append(with_body[3] if with_body else None)
            return found

        print("last_checkpoint: the newest complete v2 review of the author, whose head the PR still holds")
        check("the control: (base, head, card) of the review", ask([rv(body())]) == (c0, c1, CARD))
        text = body()
        ask([rv(text)])
        check("last_checkpoint_review: the review's body as posted, byte for byte, marker line included",
              bodies[-1] == text and text.startswith("<!-- agent-fabric-review v2 "), bodies[-1])
        newer = body(c1, c2) + "a newer report\n"
        ask([rv(text, at="2026-10-23T09:00:00Z"), rv(newer, commit_id=c2, at="2026-10-23T11:00:00Z")], listed=(c1, c2))
        check("…the newest trusted review's, not an older one's", bodies[-1] == newer, bodies[-1])
        at_cap = text + "x" * (rcov.MAX_REVIEW_CHARS - len(text))
        ask([rv(at_cap)])
        check("…a body of exactly the cap is returned whole", bodies[-1] == at_cap and len(at_cap) == rcov.MAX_REVIEW_CHARS)
        over = at_cap + "x"
        check("…a body over the cap is None, never cut", ask([rv(over)], over_cap=True) == (c0, c1, CARD) and bodies[-1] is None,
              (len(over), bodies[-1] and len(bodies[-1])))
        check("config_for is asked with the marker's own card", seen[-1] == CARD, seen)
        check("a review of the current head is a checkpoint too", ask([rv(body())], current=c1) == (c0, c1, CARD))
        check("the newest of several decides", ask([rv(body(c0, c1), at="2026-10-23T09:00:00Z"),
                                                    rv(body(c1, c2), commit_id=c2, at="2026-10-23T11:00:00Z")], listed=(c1, c2)) == (c1, c2, CARD))
        # agent-fabric-fleetdeck#57: GitHub served a submitted_at in the future, out of the order the reviews were posted in.
        check("the newest is the one posted last (the id), not one GitHub dated in the future",
              ask([rv(body(c0, c1), at="2099-01-01T00:00:00Z"), rv(body(c1, c2), commit_id=c2, at="2026-10-23T11:00:00Z")],
                  listed=(c1, c2)) == (c1, c2, CARD))
        check("…listed in any order by the API, the same answer",
              ask([rv(body(c1, c2), commit_id=c2, rid=5727999999), rv(body(c0, c1), at="2099-01-01T00:00:00Z", rid=5727000001)],
                  listed=(c1, c2)) == (c1, c2, CARD))
        check("a named poster counts", ask([rv(body(), login="ci")], environ={"AGENT_FABRIC_REVIEW_POSTERS": '["ci"]'}) == (c0, c1, CARD))
        dependabot = {"login": "app/dependabot", "is_bot": True}
        check("on an app's PR the push account's review counts, nothing configured",
              ask([rv(body(), login="ci")], author=dependabot, push_account="ci") == (c0, c1, CARD))
        check("…a person's PR does not take it from whom gh acts as",
              ask([rv(body(), login="ci")], author="me", push_account="ci") is None)
        check("…another login's review on the app's PR is still not read",
              ask([rv(body(), login="rando")], author=dependabot, push_account="ci") is None)

        print("last_checkpoint: an adjudication is set aside before the newest decides (REQUEST 01a1cf77)")
        rounds = [rv(body(c0, c1), at="2026-10-23T09:00:00Z"), rv(body(c1, c2), commit_id=c2, at="2026-10-23T11:00:00Z")]
        adj = body(c0, c2).replace("\n", "\n" + rcov.ADJUDICATION_LINE + "\n", 1)
        check("the adjudication reads as one", rcov.is_adjudication(adj) and not rcov.is_adjudication(body(c0, c2)))
        check("an adjudication of c0's round posted last: the checkpoint is still the last round's (c1, c2), its body",
              ask([*rounds, rv(adj, commit_id=c2, at="2026-10-23T12:00:00Z")], listed=(c1, c2)) == (c1, c2, CARD)
              and bodies[-1] == rounds[1]["body"], bodies[-1])
        check("…control: the same body unmarked, posted last, is the checkpoint (c0, c2)",
              ask([*rounds, rv(body(c0, c2), commit_id=c2, at="2026-10-23T12:00:00Z")], listed=(c1, c2)) == (c0, c2, CARD))
        check("…an adjudication alone is no checkpoint: None, a full review",
              ask([rv(adj, commit_id=c2)], listed=(c1, c2)) is None)

        print("last_checkpoint: exclude_head sets a head's reviews aside before the newest decides")
        round1, round2 = (body(c0, c1), "2026-10-23T09:00:00Z"), (body(c1, c2), "2026-10-23T11:00:00Z")
        pair = [rv(round1[0], at=round1[1]), rv(round2[0], commit_id=c2, at=round2[1])]
        check("the control: without it the second engine's same-round review is the checkpoint",
              ask(pair, listed=(c1, c2)) == (c1, c2, CARD))
        check("with it the checkpoint is the one before: (H0, H1) and its own body",
              ask(pair, listed=(c1, c2), exclude_head=c2) == (c0, c1, CARD) and bodies[-1] == round1[0], bodies[-1])
        check("…a head nothing was reviewed at changes nothing", ask(pair, listed=(c1, c2), exclude_head=c0) == (c1, c2, CARD))
        check("…and with nothing left it is None, a full review", ask([rv(round2[0], commit_id=c2)], listed=(c1, c2), exclude_head=c2) is None)
        check("…every other check stays: the older one is partial, so None",
              ask([rv(body(c0, c1, ("not read",)), at=round1[1]), rv(round2[0], commit_id=c2, at=round2[1])],
                  listed=(c1, c2), exclude_head=c2) is None)

        print("last_checkpoint: a review counted through an imported history (ADR-065 §5 rule 4) is a checkpoint")
        git("checkout", "-q", "--orphan", "src")
        git("rm", "-rqf", ".")
        with open(os.path.join(tmp, "lib.py"), "w", encoding="utf-8") as f:
            f.write("lib")
        git("add", "lib.py")
        git("commit", "-q", "-m", "lib.py")
        tip = git("rev-parse", "HEAD")
        git("checkout", "-q", "-B", "importing", c2)
        git("merge", "-q", "--allow-unrelated-histories", "--no-commit", tip)
        with open(os.path.join(tmp, "notes.md"), "w", encoding="utf-8") as f:
            f.write("n")
        git("add", "notes.md")
        git("commit", "-q", "-m", "import")
        imp = git("rev-parse", "HEAD")
        git("remote", "add", "origin", "https://github.com/o/r.git")
        op = os.path.join(tmp, "operator-root")
        os.makedirs(os.path.join(op, "policies"))
        os.makedirs(os.path.join(op, "projects"))
        with open(os.path.join(op, "projects", "registry.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "projects": {}}, f)

        def policy(tips: list[str]) -> dict:
            doc = {"default": {"format": "ssh", "since": None}, "repositories": {},
                   "imported": {"o/r": [{"tip": t, "source": "a/b@" + "c" * 40, "note": "n"} for t in tips]} if tips else {}}
            with open(os.path.join(op, "policies", "signing.json"), "w", encoding="utf-8") as f:
                json.dump(doc, f)
            return {"AGENT_FABRIC_OPERATOR": op}

        block_imp = (f"```{rcov.BLOCK_INFO}\n" + json.dumps({"paths": {"notes.md": {"status": "read"}}, "lenses": {},
                     "default": {"status": "not read", "reason": "imported"}}) + "\n```\n")
        imp_body = f"<!-- agent-fabric-review v2 base={c2} head={imp} card={CARD} config={CONFIG} -->\n**Blind review**\n\n{block_imp}"
        got = ask([rv(imp_body, commit_id=imp)], current=imp, listed=(c1, c2, imp), environ=policy([tip]))
        check("a tip the policy lists: the review is the checkpoint", got == (c2, imp, CARD), got)
        got = ask([rv(imp_body, commit_id=imp)], current=imp, listed=(c1, c2, imp), environ=policy([]))
        check("(control) no tip listed: not a checkpoint, a full review", got is None, got)
        got = ask([rv(imp_body, commit_id=imp)], current=imp, listed=(c1, c2, imp), environ=policy([tip]), cwd=elsewhere)
        check("(control) a clone that is not the repository's: not a checkpoint", got is None, got)
        git("remote", "remove", "origin")
        git("checkout", "-q", "main")

        print("last_checkpoint: any doubt is a full review")
        check("no review at all", ask([]) is None)
        check("a v1 review is never a checkpoint", ask([rv("<!-- agent-fabric-review v1 -->\nx")]) is None)
        check("a v2 marker from another account is not read", ask([rv(body(), login="rando")]) is None)
        check("…and does not hide the author's older one", ask([rv(body(), at="2026-10-23T09:00:00Z"),
                                                                rv(body(c1, c2), login="rando", commit_id=c2, at="2026-10-23T11:00:00Z")]) == (c0, c1, CARD))
        check("the marker is read only as the first line", ask([rv("findings\n" + body())]) is None)
        check("a partial review is no checkpoint", ask([rv(body(statuses=("read", "not read")))]) is None)
        check("…and the newest being partial does not fall back to an older complete one",
              ask([rv(body(c0, c1), at="2026-10-23T09:00:00Z"),
                   rv(body(c1, c2, ("not read",)), commit_id=c2, at="2026-10-23T11:00:00Z")], listed=(c1, c2)) is None)
        check("an unreadable marker", ask([rv(body(marker=f"<!-- agent-fabric-review v2 base={c0} head={c1} -->"))]) is None)
        check("two coverage blocks", ask([rv(body(blocks=2))]) is None)
        check("no coverage block", ask([rv(body().split("```")[0])]) is None)
        check("a marker naming another head than the review is on", ask([rv(body(), commit_id=c2)]) is None)
        check("a head that is not a commit of the PR", ask([rv(body())], listed=(c2,)) is None)
        check("a commit list GitHub cut that lists the head: listed is listed (evidence.has_commit's rule)",
              ask([rv(body())], listed=[c1] + [f"{i:040x}" for i in range(common.PR_COMMIT_LIST_CAP)]) == (c0, c1, CARD))
        check("a force-push: the head is no ancestor of the PR's head now", ask([rv(body())], current=forced) is None)
        check("a base that is not an ancestor of the head", ask([rv(body(base=forced))]) is None)
        check("a config that changed since", ask([rv(body())], cfg=lambda card: "7" * 64) is None)
        check("a review without a submission time", ask([rv(body(), at=None)]) is None)
        check("two reviews at the same time: the id still orders them, the later posted decides",
              ask([rv(body(c0, c1)), rv(body(c1, c2), commit_id=c2)], listed=(c1, c2)) == (c1, c2, CARD))
        check("two reviews with the same id: which is newest is unknown",
              ask([rv(body(c0, c1), rid=9), rv(body(c1, c2), commit_id=c2, rid=9)], listed=(c1, c2)) is None)
        check("a review without an id: its place is unknown, even an older one's",
              ask([{**rv(body(c0, c1)), "id": None}, rv(body(c1, c2), commit_id=c2)], listed=(c1, c2)) is None)
        # A commit list GitHub cut (250 entries) that does not show the head: ancestry decides, as post_review's own check does.
        cut = [f"{n:040x}" for n in range(250)]
        up, down = {c1: "ahead 1"}, {"base": "ahead 2"}
        beyond = dict(listed=cut, compares={**up, **down})
        asked.clear()
        check("a cut list, the head beyond it, an ancestor of the PR's head and off the base: the checkpoint",
              ask([rv(body())], **beyond) == (c0, c1, CARD))
        check("…asked c1...head, then main...c1", asked[:2] == [f"{c1}...{c2}", f"main...{c1}"], asked)
        check("…identical to the head is an ancestor too", ask([rv(body())], listed=cut, compares={c1: "identical 0", **down}) == (c0, c1, CARD))
        check("a cut list, the head already on the base: None", ask([rv(body())], listed=cut, compares={**up, "base": "ahead 0"}) is None)
        check("a cut list, the head not an ancestor (diverged): None", ask([rv(body())], listed=cut, compares={c1: "diverged 3", **down}) is None)
        check("a cut list, the head behind the PR's head: None", ask([rv(body())], listed=cut, compares={c1: "behind 3", **down}) is None)
        check("a cut list, the ancestor compare failing: None", ask([rv(body())], listed=cut, compares={c1: gh.GhError("gh api", "HTTP 502", 502, True), **down}) is None)
        check("a cut list, the base compare failing: None", ask([rv(body())], listed=cut, compares={**up, "base": gh.GhError("gh api", "HTTP 502", 502, True)}) is None)
        check("a cut list, an unreadable compare answer: None", ask([rv(body())], listed=cut, compares={**up, "base": "ahead x"}) is None)
        check("a cut list, the PR's base branch unnamed: None", ask([rv(body())], base="", **beyond) is None)
        asked.clear()
        check("a cut list that does show the head: the checkpoint without a compare", ask([rv(body())], listed=cut[:-2] + [c1, c2]) == (c0, c1, CARD) and not asked, asked)
        asked.clear()
        check("a whole list without the head: None, and no compare asked", ask([rv(body())], listed=(c2,)) is None and not asked, asked)
        check("a clone that lacks the commits", ask([rv(body())], cwd=elsewhere) is None)
        check("a bad poster list in the environment", ask([rv(body())], environ={"AGENT_FABRIC_REVIEW_POSTERS": "nope"}) is None)
        err = gh.GhError("gh api", "HTTP 502", 502, True)
        check("an API error reading the PR", ask([rv(body())], pr_error=err) is None)
        check("an API error reading the reviews", ask([rv(body())], list_error=err) is None)
        check("an API error reading the commits", ask([rv(body())], commits_error=err) is None)
        check("a PR with no author login", ask([rv(body())], author="") is None)
        # A failed `gh api user` is a doubt about the whole list, not a list without the push account: the configured
        # poster's review would be a checkpoint if the failure were read as "no push account".
        check("an app's PR whose push account GitHub cannot name (gh api user fails): None, not the configured list's",
              ask([rv(body(), login="ops")], author={"login": "app/dependabot", "is_bot": True},
                  environ={"AGENT_FABRIC_REVIEW_POSTERS": '["ops"]'}) is None)
        check("a review list that is not reviews", ask(["x", None, 3]) is None)

    print(f"\ntest_review_checkpoint: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
