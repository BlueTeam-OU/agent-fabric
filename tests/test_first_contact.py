#!/usr/bin/env python3
"""A new account's first contact with its store (agent-fabric ADR-038): it
has no GitHub key yet, since its SSH key reaches it from that store, so its
first commit goes to its parent as a bundle (store_enroll.py --born-now,
`store bundle | store seed-child`) and the filled store comes back the same
way (`store child-bundle | store take-bundle`). python-dev-01, the first
account made after the stores replaced Doppler, stopped at that push.

Real keyrings and the real store module, as tests/test_store_enroll_cli.py drives
them: two scratch homes, each keyring OUTSIDE its home (a GNUPGHOME equal to
$HOME/.gnupg shares the real gpg-agent), the account reached only through a
fake host executor, bare repositories standing in for GitHub. The account's
git rewrites every remote to a path that does not exist: it has no key."""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import roots  # noqa: E402
ENROLL = os.path.join(HERE, "tools", "fabric", "store_enroll.py")
STORE = os.path.join(HERE, "tools", "fabric", "secret_store.py")
ACCOUNT_SECRETS = "projects/agent-fabric/bin/fabric-secrets"
OC_ACCOUNT = "projects/agent-fabric/tools/fabric/operator_checkout.py"

# Nothing of the session's or the runner's decides a case.
BASE_ENV = {k: v for k, v in os.environ.items()
            if not k.startswith(("AGENT_FABRIC_", "GITHUB_", "GIT_", "GNUPGHOME")) and k != "CLAUDECODE"}


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f"\n       {str(detail).strip()[:1500]}"))
        fails += not good

    print("first contact: a refused push is reported by git's error, not its advice")
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_secret_store_under_test", STORE)
    st = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(st)
    github = ("ERROR: Repository not found.\nfatal: Could not read from remote repository.\n\n"
              "Please make sure you have the correct access rights\nand the repository exists.\n")
    try:
        st._run(["sh", "-c", 'printf "%s" "$1" >&2; exit 128', "sh", github], label="git push")
        said = ""
    except st.StoreError as e:
        said = str(e)
    check("GitHub's not-found answer names the failure", said == "git push: fatal: Could not read from remote repository.",
          said)
    try:
        st._run(["sh", "-c", "echo 'plain last line' >&2; exit 1"], label="gpg --decrypt")
        said = ""
    except st.StoreError as e:
        said = str(e)
    check("…and a tool with no such line still gives its last one", said == "gpg --decrypt: plain last line", said)

    t = tempfile.mkdtemp(prefix="first-contact-")
    gnupg = {r: os.path.join(t, f"{r}-gnupg") for r in ("parent", "kid", "kid2")}
    try:
        fab, remotes, binp = os.path.join(t, "fabric"), os.path.join(t, "remotes"), os.path.join(t, "bin")
        for d in (roots.keys_dir(root=os.path.join(fab, "operator")), remotes, binp,
                  os.path.join(t, "parent", "projects"), os.path.join(t, "kid", "projects"),
                  os.path.join(t, "kid2", "projects")):
            os.makedirs(d)
        for g in gnupg.values():
            os.makedirs(g, mode=0o700)
        # The fabric is a checkout: a store's writers are read at its
        # origin/main (ADR-042 rule 2); what enrolment certifies counts once
        # it is published there, as a merged identities/keys/ PR is.
        fab_git = ["git", "-C", fab, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", "-b", "main", fab], check=True, env=git_env(BASE_ENV))

        def publish() -> None:
            for a in (["add", "-A"], ["commit", "-q", "--allow-empty", "-m", "identities"],
                      ["update-ref", "refs/remotes/origin/main", "HEAD"]):
                subprocess.run(fab_git + a, check=True, env=git_env(BASE_ENV), capture_output=True)
        os.symlink(HERE, os.path.join(t, "kid", "projects", "agent-fabric"))
        os.symlink(HERE, os.path.join(t, "kid2", "projects", "agent-fabric"))
        with open(os.path.join(t, "hosts.json"), "w") as f:
            json.dump({"version": 1, "hosts": {"far-host": {"ssh": "op@far", "operator": "op", "fabric": fab}},
                       "placement": {"kid": "far-host", "kid2": "far-host"}}, f)
        # The account has no key: its git sends every remote to nowhere. It
        # has an identity, as a synced account does, so a merge commit is
        # possible and only --ff-only stands in its way (re-review of #76).
        for who in ("kid", "kid2"):
            with open(os.path.join(t, who, ".gc"), "w") as f:
                f.write(f'[url "file:///nonexistent-no-key/"]\n\tinsteadOf = {remotes}/\n'
                        f'[user]\n\tname = {who}\n\temail = {who}@example.invalid\n[commit]\n\tgpgsign = false\n')
        hx = os.path.join(binp, "hostexec")
        with open(hx, "w") as f:
            f.write(f"""#!/usr/bin/env bash
[[ "$1" == far-host && "$2" == --as && ( "$3" == kid || "$3" == kid2 ) && "$4" == -- ]] || {{ echo "unexpected: $*" >&2; exit 9; }}
who="$3"; shift 4
# kid reads the fabric's operator subtree; kid2 is a new account as step 5 meets it: its operator is where its own
# home would hold the clone, and nothing is there until the seed makes it.
op="{fab}/operator"; [[ "$who" == kid2 ]] && op="{t}/kid2/projects/blueteam-fabric"
cd "{t}/$who" && env HOME="{t}/$who" GNUPGHOME="{t}/$who-gnupg" AGENT_FABRIC_ROOT="{fab}" AGENT_FABRIC_OPERATOR="$op" GIT_CONFIG_GLOBAL="{t}/$who/.gc" "$@"
""")
        gh = os.path.join(binp, "gh")
        with open(gh, "w") as f:
            f.write(f"""#!/usr/bin/env bash
name="${{3##*/}}"
case "$1 $2" in
  "repo view") [[ -d "{remotes}/$name.git" ]] ;;
  "repo create") git init -q --bare -b main "{remotes}/$name.git" ;;
  *) exit 9 ;;
esac
""")
        for p in (hx, gh):
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        penv = {**BASE_ENV, "HOME": os.path.join(t, "parent"), "GNUPGHOME": gnupg["parent"], "AGENT_FABRIC_ROOT": fab,
                "AGENT_FABRIC_OPERATOR": os.path.join(fab, "operator"),
                "GIT_CONFIG_GLOBAL": os.path.join(t, "parent", ".gc"), "AGENT_FABRIC_HOSTS_REGISTRY": os.path.join(t, "hosts.json"),
                "AGENT_FABRIC_HOSTEXEC": hx, "GH": gh, "AGENT_FABRIC_SECRETS_REMOTE_BASE": remotes,
                "AGENT_FABRIC_PYTHON": sys.executable}

        def parent(*cmd: str, stdin: str | None = None) -> subprocess.CompletedProcess:
            return subprocess.run(list(cmd), env=penv, input=stdin, capture_output=True, text=True, timeout=300, cwd=t)

        def kid(*cmd: str, stdin: str | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([hx, "far-host", "--as", "kid", "--", *cmd], env=BASE_ENV, input=stdin,
                                  capture_output=True, text=True, timeout=300)

        def kid2(*cmd: str, stdin: str | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([hx, "far-host", "--as", "kid2", "--", *cmd], env=BASE_ENV, input=stdin,
                                  capture_output=True, text=True, timeout=300)

        def lineage_id(login: str) -> str:
            with open(os.path.join(roots.keys_dir(root=os.path.join(fab, "operator")), "lineage.json")) as f:
                return next((a for a, r in json.load(f).items() if r.get("login") == login), "")

        print("first contact: the parent, then the control")
        r = parent(sys.executable, ENROLL, "--self")
        check("the parent's own store", r.returncode == 0, r.stderr)
        publish()
        pid = lineage_id(subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip())
        own_remote = os.path.join(remotes, f"fabric-agent-{pid}.git")
        r = kid("git", "ls-remote", own_remote)
        r2 = parent("git", "ls-remote", own_remote)
        check("control: the account reaches no remote, its parent does", r.returncode != 0 and r2.returncode == 0,
              (r.returncode, r2.returncode, r.stderr))

        print("first contact: enrolment")
        r = parent(sys.executable, ENROLL, "kid")
        check("without --born-now the account's own push fails, as python-dev-01's did",
              r.returncode == 1 and "kid: push failed" in r.stderr, r.stderr)
        r = parent(sys.executable, ENROLL, "kid", "--born-now")
        kid_id = lineage_id("kid")
        publish()
        check("with --born-now the enrolment completes", r.returncode == 0 and bool(kid_id), r.stderr)
        repo = os.path.join(remotes, f"fabric-agent-{kid_id}.git")
        shown = subprocess.run(["git", "--git-dir", repo, "show", "main:.agent-id"], capture_output=True, text=True, env=git_env())
        check("…its first commit reached its repository through the parent", shown.stdout.strip() == kid_id, shown.stderr)
        mirror = os.path.join(t, "parent", ".local", "share", "agent-fabric", "children", kid_id)
        check("…and the parent holds the mirror", os.path.isdir(os.path.join(mirror, ".git")))
        r = parent(sys.executable, ENROLL, "kid", "--born-now")
        check("a second run converges", r.returncode == 0, r.stderr)

        print("first contact: the filled store comes back as a bundle")
        r = parent("python3", STORE, "put", "kid", "GH_TOKEN", stdin="fixture-not-a-token\n")
        check("the parent writes into the child's store", r.returncode == 0, r.stderr)
        # The sync's own check: the store must name the login running it.
        me = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
        r = parent("python3", STORE, "put", "kid", "AGENT_LOGIN", stdin=f"{me}\n")
        check("…and names the login that will sync it", r.returncode == 0, r.stderr)
        before = kid(ACCOUNT_SECRETS, "store", "names").stdout.split()
        bundle = parent("python3", STORE, "child-bundle", "kid")
        r = kid(ACCOUNT_SECRETS, "store", "take-bundle", stdin=bundle.stdout)
        after = kid(ACCOUNT_SECRETS, "store", "names").stdout.split()
        check("the account takes it with no remote reachable, and holds the entry",
              bundle.returncode == 0 and r.returncode == 0 and "GH_TOKEN" not in before and "GH_TOKEN" in after,
              (bundle.stderr, r.stdout, r.stderr, before, after))
        check("…and the bundle is ciphertext: the value is nowhere in it",
              "fixture-not-a-token" not in bundle.stdout and "BEGIN AGENT-FABRIC STORE BUNDLE" in bundle.stdout)
        r = kid(ACCOUNT_SECRETS, "sync", "--quiet")
        r2 = kid(ACCOUNT_SECRETS, "sync", "--quiet", "--no-pull")
        check("its first sync applies the copy without a pull; a sync that pulls fails here (the control)",
              r.returncode == 1 and r2.returncode in (0, 2), (r.returncode, r.stderr, r2.returncode, r2.stderr))

        print("first contact: what is refused")
        foreign = parent("python3", STORE, "bundle")
        r = kid(ACCOUNT_SECRETS, "store", "take-bundle", stdin=foreign.stdout)
        check("another agent's store is not taken", r.returncode != 0 and "nothing taken" in r.stderr, r.stderr)
        r = kid(ACCOUNT_SECRETS, "store", "take-bundle", stdin="not a bundle\n")
        check("text that is not a bundle is not taken", r.returncode != 0 and "no armour" in r.stderr, r.stderr)
        # Bundles made by hand, as an attacker would: a scratch copy of the
        # mirror, each shape armoured the way the store armours its own.
        genv = {**BASE_ENV, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

        def g(repo: str, *a: str) -> str:
            return subprocess.run(["git", "-C", repo, *a], env=genv, check=True, capture_output=True, text=True).stdout

        def armour(repo: str, *refs: str) -> str:
            path = os.path.join(t, "hand.bundle")
            g(repo, "bundle", "create", path, *refs)
            with open(path, "rb") as f:
                import base64
                return f"{st.BUNDLE_BEGIN}\n{base64.encodebytes(f.read()).decode()}{st.BUNDLE_END}\n"

        hand = os.path.join(t, "hand")
        subprocess.run(["git", "clone", "-q", mirror, hand], env=genv, check=True, capture_output=True)
        g(hand, "tag", "main", "HEAD")
        r = parent("python3", STORE, "seed-child", kid_id, "--remote", repo, stdin=armour(hand, "refs/heads/main", "refs/tags/main"))
        check("a bundle holding a tag main beside the branch is refused (an abbreviated main reads the tag)",
              r.returncode != 0 and "refs/heads/main and nothing else" in r.stderr, r.stderr)
        g(hand, "tag", "-d", "main")
        with open(os.path.join(hand, ".gpg-id"), "w") as f:
            f.write("0" * 40 + "\n")
        g(hand, "commit", "-qam", "another key")
        head_before = kid("git", "-C", ".local/share/agent-fabric/secrets", "rev-parse", "HEAD").stdout
        r = kid(ACCOUNT_SECRETS, "store", "take-bundle", stdin=armour(hand, "refs/heads/main"))
        check("the right agent id with another key is not taken", r.returncode != 0 and "nothing taken" in r.stderr, r.stderr)
        # Diverged from a common base, not unrelated (a plain merge refuses
        # unrelated histories on its own), and with no remote-tracking ref in
        # the store, as at a new account's first take-bundle: the fetch then
        # has nothing to refuse, and --ff-only is the one guard (re-reviews
        # of #76).
        fork = os.path.join(t, "fork")
        subprocess.run(["git", "clone", "-q", mirror, fork], env=genv, check=True, capture_output=True)
        g(fork, "reset", "-q", "--hard", "HEAD~1")
        with open(os.path.join(fork, "env", "FORKED.gpg"), "w") as f:
            f.write("not ciphertext\n")
        g(fork, "add", "-A")
        # Signed by a writer (the parent), so it passes ADR-042's verification
        # and meets the guard this case is about: --ff-only.
        with open(os.path.join(t, "parent", ".local", "share", "agent-fabric", "secrets", ".gpg-id")) as f:
            parent_fpr = f.read().split()[0]
        subprocess.run(["git", "-C", fork, "-c", "commit.gpgsign=true", "-c", f"user.signingkey={parent_fpr}",
                        "commit", "-qm", "the right id and key, a history beside the store's"],
                       env={**genv, "GNUPGHOME": gnupg["parent"]}, check=True, capture_output=True)
        kid("git", "-C", ".local/share/agent-fabric/secrets", "update-ref", "-d", "refs/remotes/origin/main")
        r = kid(ACCOUNT_SECRETS, "store", "take-bundle", stdin=armour(fork, "refs/heads/main"))
        head_after = kid("git", "-C", ".local/share/agent-fabric/secrets", "rev-parse", "HEAD").stdout
        check("…nor a history diverged from the store's, which is left as it was",
              r.returncode != 0 and "git merge" in r.stderr and head_after == head_before and head_before.strip(),
              (r.stderr, head_before, head_after))
        mine = kid(ACCOUNT_SECRETS, "store", "bundle")
        other = "01a0f782-7e06-7dee-811f-0a860ed93bf3"
        r = parent("python3", STORE, "seed-child", other, "--remote", os.path.join(remotes, "x.git"), stdin=mine.stdout)
        check("a parent refuses a bundle naming another agent than it minted",
              r.returncode != 0 and f"not {other}" in r.stderr and not os.path.exists(os.path.join(remotes, "x.git")), r.stderr)

        print("first contact: a clone the tree check refuses keeps its refusal record, or says it could not")
        # A stray file is no path of a store: require_tree refuses the fresh clone and removes the mirror.
        stray = os.path.join(t, "stray")
        subprocess.run(["git", "clone", "-q", mirror, stray], env=genv, check=True, capture_output=True)
        with open(os.path.join(stray, "stray.txt"), "w") as f:
            f.write("not a store path\n")
        g(stray, "add", "-A")
        g(stray, "commit", "-qm", "a file no store holds")
        bad_bundle = armour(stray, "refs/heads/main")
        kept_record = mirror + ".refusal.json"
        os.rename(mirror, mirror_aside := os.path.join(t, "mirror-aside"))   # the next section needs it back
        # Off the fabric's main the bundle is first contact and the mirror is cloned, not rebuilt: main is
        # taken back to a commit that does not know the child, and restored after.
        main_now = g(fab, "rev-parse", "refs/remotes/origin/main").strip()
        g(fab, "update-ref", "refs/remotes/origin/main", g(fab, "rev-list", "--max-parents=0", "HEAD").split()[0])
        r = parent("python3", STORE, "seed-child", kid_id, "--remote", repo, stdin=bad_bundle)
        check("control: a working move keeps the record beside the mirror, and the refusal says no loss",
              r.returncode != 0 and "stray.txt" in r.stderr and "could not be kept" not in r.stderr
              and os.path.isfile(kept_record) and not os.path.exists(mirror), (r.stderr, os.path.exists(kept_record)))
        os.remove(kept_record)
        # A non-empty directory at the record's place makes os.replace(file, dir) fail.
        os.makedirs(os.path.join(kept_record, "in-the-way"))
        r = parent("python3", STORE, "seed-child", kid_id, "--remote", repo, stdin=bad_bundle)
        check("a record that cannot be moved is named as lost, with where it was to be kept, and the mirror is gone",
              r.returncode != 0 and "stray.txt" in r.stderr and f"could not be kept at {kept_record}" in r.stderr
              and not os.path.exists(mirror), r.stderr)
        shutil.rmtree(kept_record)
        # A directory with something in it where the record goes, planted in the clone by git's template:
        # the record's replace fails with an OSError, and the clone must go all the same.
        template = os.path.join(t, "git-template")
        os.makedirs(os.path.join(template, "agent-fabric-refusal.json", "in-the-way"))
        r = subprocess.run(["python3", STORE, "seed-child", kid_id, "--remote", repo], env={**penv, "GIT_TEMPLATE_DIR": template},
                           input=bad_bundle, capture_output=True, text=True, timeout=300, cwd=t)
        check("a refusal whose record cannot be written still removes the fresh clone, and says so",
              r.returncode != 0 and "stray.txt" in r.stderr and "refusal record could not be written" in r.stderr
              and "Traceback" not in r.stderr and not os.path.exists(mirror), (r.stderr, os.path.exists(mirror)))
        shutil.rmtree(kept_record, ignore_errors=True)   # _keep_refusal moved the planted directory beside the mirror
        g(fab, "update-ref", "refs/remotes/origin/main", main_now)
        # Back on main the mirror is rebuilt from the remote, and this remote holds a commit its writers did not sign.
        bad_remote = os.path.join(t, "bad-remote.git")
        g(t, "clone", "-q", "--bare", stray, bad_remote)
        r = parent("python3", STORE, "seed-child", kid_id, "--remote", bad_remote, stdin=bad_bundle)
        check("control: a rebuild's refusal record is kept beside the mirror, with no loss said",
              r.returncode != 0 and "not signed" in r.stderr and "no mirror is kept" in r.stderr
              and "could not be kept" not in r.stderr and os.path.isfile(kept_record) and not os.path.exists(mirror), (r.stderr, os.path.exists(kept_record)))
        os.remove(kept_record)
        os.makedirs(os.path.join(kept_record, "in-the-way"))
        r = parent("python3", STORE, "seed-child", kid_id, "--remote", bad_remote, stdin=bad_bundle)
        check("a rebuild's record that cannot be moved is named as lost, with where it was to be kept",
              r.returncode != 0 and "not signed" in r.stderr and "no mirror is kept" in r.stderr
              and f"could not be kept at {kept_record}" in r.stderr and not os.path.exists(mirror), r.stderr)
        shutil.rmtree(kept_record)
        os.rename(mirror_aside, mirror)

        print("first contact: a mirror deleted by hand")
        # The remote holds a put the account has not taken; a mirror cloned
        # again from the account's bundle alone is behind it, and pushing
        # that head was refused as non-fast-forward.
        r = parent("python3", STORE, "put", "kid", "AFTER_TAKE", stdin="fixture\n")
        check("…a put the account has not taken yet", r.returncode == 0, r.stderr)
        remote_head = subprocess.run(["git", "--git-dir", repo, "rev-parse", "main"], capture_output=True, text=True, env=git_env()).stdout
        shutil.rmtree(mirror)
        r = parent(sys.executable, ENROLL, "kid", "--born-now")
        r2 = parent(sys.executable, ENROLL, "kid", "--born-now")
        heads = (subprocess.run(["git", "--git-dir", repo, "rev-parse", "main"], capture_output=True, text=True, env=git_env()).stdout,
                 subprocess.run(["git", "-C", mirror, "rev-parse", "HEAD"], capture_output=True, text=True, env=git_env()).stdout)
        check("a re-run rebuilds the mirror at the remote's head, the parent's puts kept, and converges",
              r.returncode == 0 and r2.returncode == 0 and heads == (remote_head, remote_head) and remote_head.strip(),
              (r.stderr, r2.stderr, remote_head, heads))

        print("first contact: the parent's operator origin/main seeds the account before take-bundle (new_agent step 5)")
        oc = os.path.join(HERE, "tools", "fabric", "operator_checkout.py")
        # The parent's operator clone as the merged fabric has it: what enrolment of kid2 writes is not on its main yet.
        parent_op, operator_origin = os.path.join(t, "parent-operator"), os.path.join(t, "operator-origin.git")
        shutil.copytree(os.path.join(fab, "operator"), parent_op)
        for a in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "operator"],
                  ["remote", "add", "origin", operator_origin]):
            subprocess.run(["git", "-C", parent_op, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                           check=True, env=git_env(BASE_ENV), capture_output=True)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", operator_origin], check=True, env=git_env(BASE_ENV))
        subprocess.run(["git", "-C", parent_op, "push", "-q", "-u", "origin", "main"], check=True, env=git_env(BASE_ENV), capture_output=True)
        r = parent(sys.executable, ENROLL, "kid2", "--born-now")
        check("a second new account is enrolled, and is not on the operator's main", r.returncode == 0, r.stderr)
        for name, value in (("GH_TOKEN", "fixture-not-a-token\n"), ("AGENT_LOGIN", f"{me}\n")):
            r = parent("python3", STORE, "put", "kid2", name, stdin=value)
            check(f"the parent writes {name} into its store", r.returncode == 0, r.stderr)
        bundle2 = parent("python3", STORE, "child-bundle", "kid2")
        r = kid2(ACCOUNT_SECRETS, "store", "take-bundle", stdin=bundle2.stdout)
        check("control, as main stands today: no operator clone on the account, and take-bundle refuses",
              bundle2.returncode == 0 and r.returncode != 0 and "no origin/main to read the store's writers from" in r.stderr,
              (bundle2.stderr, r.returncode, r.stderr))
        carried = parent("python3", "-I", oc, "bundle", "--operator", parent_op)
        seeded = kid2("python3", "-I", OC_ACCOUNT, "seed", "--projects", "projects", stdin=carried.stdout)
        clone = os.path.join(t, "kid2", "projects", "blueteam-fabric")
        check("the parent's bundle seeds the account's operator clone, and says so",
              carried.returncode == 0 and seeded.returncode == 0 and "seeded" in seeded.stderr, (carried.stderr, seeded.stderr))
        check("…on main, origin/main the parent's, origin the operator's SSH URL, the tree filled",
              g(clone, "symbolic-ref", "--short", "HEAD").strip() == "main"
              and g(clone, "rev-parse", "origin/main") == g(parent_op, "rev-parse", "origin/main")
              and g(clone, "rev-parse", "HEAD") == g(clone, "rev-parse", "origin/main")
              and g(clone, "config", "--get", "remote.origin.url").strip() == "git@github.com:BlueTeam-OU/blueteam-fabric.git"
              and os.path.isfile(os.path.join(clone, "identities", "keys", "lineage.json")),
              g(clone, "status", "-sb"))
        r = kid2(ACCOUNT_SECRETS, "store", "take-bundle", stdin=bundle2.stdout)
        check("with the seed in place the real take-bundle succeeds with no operator clone but the seeded one",
              r.returncode == 0 and "GH_TOKEN" in kid2(ACCOUNT_SECRETS, "store", "names").stdout.split(), (r.returncode, r.stderr))
        head = g(clone, "rev-parse", "HEAD")
        again = kid2("python3", "-I", OC_ACCOUNT, "seed", "--projects", "projects", stdin=carried.stdout)
        check("a rerun does nothing to the clone, says so, and reads its whole input so the writer is not cut off",
              again.returncode == 0 and "already exists; not seeded" in again.stderr and g(clone, "rev-parse", "HEAD") == head,
              (again.returncode, again.stderr))
        # Over a real pipe and past its buffer: a seed that stops reading at an existing path breaks the writer (EPIPE).
        proc = subprocess.Popen([sys.executable, oc, "seed", "--projects", os.path.join(t, "kid2", "projects")], env=BASE_ENV,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        epipe = False
        try:
            proc.stdin.write(b"A" * (4 << 20))
            proc.stdin.close()
        except BrokenPipeError:
            epipe = True
        # communicate() would swallow an EPIPE and flush a closed file: the writer's verdict is the one above.
        proc.stdin = None
        out_, err_ = proc.communicate(timeout=120)
        check("a rerun at an existing path reads a 4 MiB input to its end: the writer is never cut off",
              not epipe and proc.returncode == 0 and b"already exists; not seeded" in err_, (epipe, proc.returncode, err_))
        for label, where in (("a file", "file"), ("a symlink to nowhere", "link"), ("an empty directory", "dir")):
            d = tempfile.mkdtemp(prefix="seed-path-", dir=t)
            target = os.path.join(d, "blueteam-fabric")
            {"file": lambda: open(target, "w").close(), "link": lambda: os.symlink("/nonexistent", target),
             "dir": lambda: os.mkdir(target)}[where]()
            r = subprocess.run([sys.executable, oc, "seed", "--projects", d], input=carried.stdout, env=BASE_ENV,
                               capture_output=True, text=True, timeout=300)
            check(f"{label} at the path is never replaced", r.returncode == 0 and "already exists; not seeded" in r.stderr
                  and (os.path.islink(target) if where == "link" else os.path.isfile(target) if where == "file"
                       else os.listdir(target) == []) and os.listdir(d) == ["blueteam-fabric"], (r.stderr, os.listdir(d)))
        lines = carried.stdout.splitlines()
        two_refs = os.path.join(t, "two-refs.bundle")
        g(parent_op, "tag", "extra")
        g(parent_op, "bundle", "create", two_refs, "refs/remotes/origin/main", "refs/tags/extra")
        import base64
        with open(two_refs, "rb") as f:
            armoured_two = ("-----BEGIN AGENT-FABRIC OPERATOR BUNDLE-----\n" + base64.encodebytes(f.read()).decode()
                            + "-----END AGENT-FABRIC OPERATOR BUNDLE-----\n")
        for label, text in (("text with no armour", "not a bundle\n"), ("armour round bytes that are no bundle",
                            lines[0] + "\nAAAA\n" + lines[-1] + "\n"), ("a bundle holding another ref beside origin/main", armoured_two),
                            ("input that is not ASCII", "\u00e9\n")):
            d = tempfile.mkdtemp(prefix="seed-refuse-", dir=t)
            r = subprocess.run([sys.executable, oc, "seed", "--projects", d], input=text, env=BASE_ENV,
                               capture_output=True, text=True, timeout=300)
            check(f"{label} is refused, exit 1, and leaves nothing behind", r.returncode == 1 and "not seeded" in r.stderr
                  and os.listdir(d) == [] and "Traceback" not in r.stderr, (r.returncode, r.stderr, os.listdir(d)))
        d = tempfile.mkdtemp(prefix="seed-stale-", dir=t)
        git_dir_gone = subprocess.run([sys.executable, oc, "bundle", "--operator", d], env=BASE_ENV, capture_output=True, text=True, timeout=300)
        check("the parent bundles only a checkout it can fetch: a directory that is none is refused, nothing on stdout",
              git_dir_gone.returncode == 1 and git_dir_gone.stdout == "" and "operator checkout" in git_dir_gone.stderr, git_dir_gone.stderr)
        shutil.rmtree(operator_origin)
        unreachable = subprocess.run([sys.executable, oc, "bundle", "--operator", parent_op], env=BASE_ENV, capture_output=True, text=True, timeout=300)
        check("…and so is one whose remote cannot be reached: a stale origin/main is never carried",
              unreachable.returncode == 1 and unreachable.stdout == "" and "not refreshed" in unreachable.stderr, unreachable.stderr)
    finally:
        for g in gnupg.values():
            subprocess.run(["gpgconf", "--homedir", g, "--kill", "all"], capture_output=True)
        shutil.rmtree(t, ignore_errors=True)

    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
