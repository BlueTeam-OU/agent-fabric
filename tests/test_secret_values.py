#!/usr/bin/env python3
"""tools/fabric/guards/secret_values.py and the hooks that run it (agent-fabric ADR-012 §5 rule 9): a commit or a push that holds a
value of the committing account's own secrets.env is refused, the variable named and never the value.

The value is a fixture, never a real secret (ADR-012 §5 rule 7), written into the scratch HOME the githook fixture gives every hook
run; every refusal case asserts that the output lacks it. The pre-push leg is in tests/test_githooks_prepush.py (secret_values_push),
which already pushes to a bare remote through the installed hook.

Mutations each case fails on: _check_secret_values removed from pre_commit (staged cases) or from commit_msg (message cases), or
placed after the owner's return (the owner case); a needle form dropped from needles() (the form cases); _base64_runs at one
alignment only (the base64 offsets); a value under MIN_CHARS searched (the short case); IGNORE ignored (the ignored case); the path
printed with a name hit (the name case); a missing file raising (no-file case); a value read line by line (the multi-line case), or an unclosed quote
swallowing the entries after it (the unclosed case), the line-wise reading dropped (the apostrophe case), or any but the first value of one
name (the same case and the three-values case); an unreadable one admitting (unreadable case); the
scissors' tail searched or comment lines dropped (the message cases); scan_objects reading blobs only (the history message case); a
gitlink read (the submodule case); the history capped at twenty (the many-findings case); _cat joining its feeder before it ends
git (the hang case, which then hangs), or the feeder's broken pipe uncaught (the same case, by its stderr); the unread count
left off the clean outcome (the clean partial-clone case)."""
from __future__ import annotations

import base64
import importlib.util
import json
import os
import shlex
import subprocess
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from githook_fixtures import GIT_ENV, ROOT, Fabric, Repo  # noqa: E402

_spec = importlib.util.spec_from_file_location("secret_values", os.path.join(ROOT, "tools", "fabric", "guards", "secret_values.py"))
sv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sv)

VALUE = "fixture-not-a-secret-0123456789"
PASS = 'fixture "pass"/word+0123'   # a value whose percent-encoded and JSON forms differ from it as written


def write_secrets(home: str, text: str) -> str:
    d = os.path.join(home, ".config", "agent-fabric")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "secrets.env")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


class Needles(unittest.TestCase):
    def setUp(self):
        self.ns = sv.needles({"FAKE_TOKEN": VALUE})

    def test_each_form_is_found_and_named(self):
        ns = sv.needles({"FAKE_PASS": PASS})
        cases = {
            "as written": f"key = {PASS}\n".encode(),
            "percent-encoded": ("u=" + urllib.parse.quote("a b/" + PASS + "?", safe="")).encode(),
            "JSON-escaped": json.dumps({"k": PASS + "\\"}).encode(),
        }
        for how, data in cases.items():
            with self.subTest(how=how):
                self.assertEqual(sv.find(data, ns), [("FAKE_PASS", how)])

    def test_base64_is_found_at_every_alignment_inside_a_longer_run(self):
        for prefix in ("", "a", "ab", "abc", "abcd"):
            for alt in (False, True):
                with self.subTest(prefix=prefix, urlsafe=alt):
                    enc = (base64.urlsafe_b64encode if alt else base64.b64encode)((prefix + VALUE + "tail").encode())
                    self.assertEqual(sv.find(b"x" + enc + b"y", self.ns), [("FAKE_TOKEN", "base64")])

    def test_a_near_miss_is_not_found(self):
        self.assertEqual(sv.find(VALUE[:-1].encode() + b" " + VALUE[1:].encode(), self.ns), [])

    def test_a_name_with_several_forms_is_reported_once(self):
        self.assertEqual(sv.find(VALUE.encode() + b" " + base64.b64encode(VALUE.encode()), self.ns), [("FAKE_TOKEN", "as written")])


def write_client(home: str, client: str, text: str) -> str:
    d = os.path.join(home, ".config", "agent-fabric", "clients")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{client}.env")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(path, 0o600)
    return path


class Load(unittest.TestCase):
    def setUp(self):
        self.fabric = Fabric()
        self.addCleanup(self.fabric.cleanup)

    def test_short_and_ignored_values_are_not_searched_and_a_bad_line_is_skipped(self):
        write_secrets(self.fabric.home, f"export FAKE_TOKEN={VALUE}\nexport SHORT=abcdefg\nexport AGENT_LOGIN=python-dev-01\n"
                                        "export BROKEN='unterminated\n# comment\nPLAIN=not-exported-value\n")
        self.assertEqual(sv.load(self.fabric.home), {"FAKE_TOKEN": VALUE})

    def test_no_file_is_nothing_to_search(self):
        self.assertEqual(sv.load(self.fabric.home), {})

    def test_an_unreadable_file_cannot_judge(self):
        path = write_secrets(self.fabric.home, f"export FAKE_TOKEN={VALUE}\n")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("running as a user who reads a mode-0 file")
        with self.assertRaises(sv.CannotJudge):
            sv.load(self.fabric.home)

    def test_a_client_files_values_are_searched_under_the_clients_name(self):
        write_secrets(self.fabric.home, f"export FAKE_TOKEN={VALUE}\n")
        write_client(self.fabric.home, "acme", f"export ACME_KEY='{PASS}'\nexport SHORT=abc\n")
        got = sv.load(self.fabric.home)
        self.assertEqual(got, {"FAKE_TOKEN": VALUE, "client/acme/ACME_KEY": PASS})
        self.assertEqual(sv.find(PASS.encode(), sv.needles(got)), [("client/acme/ACME_KEY", "as written")])

    def test_a_quoted_value_over_several_lines_is_searched_whole(self):
        # A line inside the value that reads as an entry is searched too: a needle cut from the secret, never a missed one.
        pem = f"-----BEGIN FIXTURE KEY-----\n{VALUE}\nexport INSIDE_THE_KEY={VALUE}x\n-----END FIXTURE KEY-----"
        write_client(self.fabric.home, "acme", f"export ACME_PEM={shlex.quote(pem)}\nexport ACME_KEY='{PASS}'\n")
        got = sv.load(self.fabric.home)
        self.assertEqual(got, {"client/acme/ACME_PEM": pem, "client/acme/INSIDE_THE_KEY": VALUE + "x", "client/acme/ACME_KEY": PASS})
        self.assertIn(("client/acme/ACME_PEM", "as written"), sv.find(pem.encode(), sv.needles(got)))

    def test_an_unclosed_quote_closed_by_a_later_apostrophe_swallows_no_entry(self):
        # The shell's reading closes BROKEN's quote at the comment's apostrophe and takes every line between as its value.
        other = "fixture-other-value-9876543210"
        write_secrets(self.fabric.home, f"export BROKEN='oops\nexport FAKE_TOKEN={VALUE}\n# don't\nexport BROKEN={other}\n")
        got = sv.load(self.fabric.home)
        self.assertEqual(got["FAKE_TOKEN"], VALUE)
        self.assertEqual(got["BROKEN"], f"oops\nexport FAKE_TOKEN={VALUE}\n# dont")
        self.assertEqual(got["BROKEN #2"], other)
        self.assertEqual(sv.find(VALUE.encode(), sv.needles(got)), [("FAKE_TOKEN", "as written")])

    def test_an_unclosed_quote_skips_its_entry_alone(self):
        write_client(self.fabric.home, "acme", f"export BROKEN='unterminated\nexport ACME_KEY={VALUE}\n")
        self.assertEqual(sv.load(self.fabric.home), {"client/acme/ACME_KEY": VALUE})

    def test_every_value_of_a_name_exported_more_than_once_is_searched(self):
        # The shell keeps the last: the live value is the third here, and the one a commit would carry.
        values = [f"{VALUE}-first", f"{VALUE}-second", f"{VALUE}-third"]
        write_secrets(self.fabric.home, "".join(f"export FAKE_TOKEN={v}\n" for v in values) + f"export FAKE_TOKEN={values[0]}\n")
        got = sv.load(self.fabric.home)
        self.assertEqual(got, {"FAKE_TOKEN": values[0], "FAKE_TOKEN #2": values[1], "FAKE_TOKEN #3": values[2]})
        self.assertEqual(sv.find(values[2].encode(), sv.needles(got)), [("FAKE_TOKEN #3", "as written")])

    def test_no_clients_directory_is_nothing_to_search(self):
        write_secrets(self.fabric.home, f"export FAKE_TOKEN={VALUE}\n")
        self.assertEqual(sv.load(self.fabric.home), {"FAKE_TOKEN": VALUE})

    def test_only_regular_env_files_directly_in_the_directory_are_read(self):
        write_client(self.fabric.home, "acme", f"export ACME_KEY={VALUE}\n")
        d = os.path.join(self.fabric.home, ".config", "agent-fabric", "clients")
        with open(os.path.join(d, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("export OTHER_KEY=not-an-env-file-value\n")
        os.makedirs(os.path.join(d, "sub.env"))
        self.assertEqual(sv.load(self.fabric.home), {"client/acme/ACME_KEY": VALUE})

    def test_an_unreadable_client_file_cannot_judge_and_names_its_path(self):
        path = write_client(self.fabric.home, "acme", f"export ACME_KEY={VALUE}\n")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("running as a user who reads a mode-0 file")
        with self.assertRaises(sv.CannotJudge) as cm:
            sv.load(self.fabric.home)
        self.assertIn(path, str(cm.exception))
        self.assertNotIn(VALUE, str(cm.exception))

    def test_one_name_with_different_values_in_two_clients_finds_both(self):
        other = "fixture-other-value-9876543210"
        write_client(self.fabric.home, "acme", f"export SHARED_KEY={VALUE}\n")
        write_client(self.fabric.home, "globex", f"export SHARED_KEY={other}\n")
        ns = sv.needles(sv.load(self.fabric.home))
        self.assertEqual(sv.find(VALUE.encode(), ns), [("client/acme/SHARED_KEY", "as written")])
        self.assertEqual(sv.find(other.encode(), ns), [("client/globex/SHARED_KEY", "as written")])

    def test_a_comment_line_is_searched_and_the_scissors_tail_is_not(self):
        # git keeps a `#` line for -m and -F (review of #433, F1); the tail under the scissors is commit -v's diff, which also shows
        # a value being removed.
        ns = sv.needles({"FAKE_TOKEN": VALUE})
        self.assertEqual(sv.scan_message(f"subject\n\n#ref {VALUE}\n", ns), ["the commit message: FAKE_TOKEN"])
        self.assertEqual(sv.scan_message(f"subject\n{sv.SCISSORS}\n-old {VALUE}\n", ns), [])


class Hooks(unittest.TestCase):
    def setUp(self):
        self.fabric = Fabric()
        self.addCleanup(self.fabric.cleanup)
        write_secrets(self.fabric.home, f"export FAKE_TOKEN={VALUE}\nexport FAKE_PASS='{PASS}'\n")
        self.repo = self.fabric.project()

    def assertRefusedNaming(self, r, *words):
        self.assertEqual(r.returncode, 1, r.stderr)
        for w in words or ("FAKE_TOKEN",):
            self.assertIn(w, r.stderr)
        for v in (VALUE, PASS, urllib.parse.quote(PASS, safe="")):
            self.assertNotIn(v, r.stderr + r.stdout)
        self.assertNotIn(base64.b64encode(VALUE.encode()).decode()[:12], r.stderr + r.stdout)

    def test_a_staged_value_is_refused_for_every_role_in_a_project_and_in_the_fabric(self):
        for repo in (self.repo, self.fabric.itself()):
            repo.stage("src/config.txt", f"token={VALUE}\n")
            for role in (None, "fabric-coordinator"):
                with self.subTest(repo=repo.path, role=role):
                    self.fabric.bind(role)
                    self.assertRefusedNaming(self.fabric.hook("pre-commit", repo), "FAKE_TOKEN", "src/config.txt", "ADR-012")

    def test_a_base64_value_in_a_binary_file_is_refused(self):
        self.repo.stage("img.bin", "\0\1" + base64.b64encode(VALUE.encode()).decode() + "\0")
        self.assertRefusedNaming(self.fabric.hook("pre-commit", self.repo), "FAKE_TOKEN", "img.bin", "(base64)")

    def test_a_value_in_a_file_name_is_refused_without_printing_the_name(self):
        self.repo.stage(f"notes/{VALUE}.txt", "harmless\n")
        self.assertRefusedNaming(self.fabric.hook("pre-commit", self.repo), "a file's name holds FAKE_TOKEN")

    def test_the_staged_blob_is_judged_not_the_work_tree(self):
        self.repo.stage("src/config.txt", f"token={VALUE}\n")
        self.repo.write("src/config.txt", "clean\n")
        self.assertRefusedNaming(self.fabric.hook("pre-commit", self.repo), "FAKE_TOKEN", "src/config.txt")

    def test_a_json_escaped_value_is_refused(self):
        self.repo.stage("cfg.json", json.dumps({"p": PASS}) + "\n")
        self.assertRefusedNaming(self.fabric.hook("pre-commit", self.repo), "cfg.json: FAKE_PASS (JSON-escaped)")

    def test_a_hash_line_given_with_m_is_refused_by_commit_msg(self):
        self.repo.stage("src/config.txt", "clean\n")
        r = self.fabric.commit(self.repo, f"subject\n\n#ref {VALUE}\n\nKind: work")
        self.assertRefusedNaming(r, "commit-msg", "the commit message: FAKE_TOKEN")

    def test_a_staged_submodule_is_admitted(self):
        # A gitlink names a commit of another repository, which cat-file here answers missing (review of #433, F2).
        sub = Repo({"s.txt": "sub\n"}, name="sub")
        self.addCleanup(sub.cleanup)
        head = sub.git("rev-parse", "HEAD").stdout.strip()
        self.repo.stage("src/config.txt", "clean\n")   # before the gitlink: stage()'s `add -A` drops an index entry with no work tree
        self.repo.git("update-index", "--add", "--cacheinfo", f"160000,{head},vendor/sub")
        self.assertIn("vendor/sub", self.repo.git("diff", "--cached", "--name-only").stdout)
        r = self.fabric.hook("pre-commit", self.repo)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_many_objects_after_a_missing_one_refuse_without_hanging(self):
        # _cat ends git before it waits for its feeder: a feeder blocked on a full pipe must not hang the hook.
        # In a process of its own, so what the feeder thread prints is seen: the refusal is the whole of it (review of #433, F7).
        oids = ["0" * 40] + [self.repo.git("rev-parse", "HEAD:src/a.txt").stdout.strip()] * 20000
        script = ("import sys; sys.path.insert(0, sys.argv[1]); import secret_values as sv\n"
                  "try:\n    list(sv._cat(sys.stdin.read().split()))\nexcept sv.CannotJudge:\n    sys.exit(3)\n")
        r = subprocess.run([sys.executable, "-c", script, os.path.join(ROOT, "tools", "fabric", "guards")], cwd=self.repo.path,
                           input="\n".join(oids), capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stderr), (3, ""))

    def test_a_clean_commit_and_an_account_without_secrets_are_admitted(self):
        self.repo.stage("src/config.txt", "token=from-the-environment\n")
        r = self.fabric.hook("pre-commit", self.repo)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        os.remove(os.path.join(self.fabric.home, ".config", "agent-fabric", "secrets.env"))
        self.repo.stage("src/other.txt", f"token={VALUE}\n")
        r = self.fabric.hook("pre-commit", self.repo)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_a_value_in_the_commit_message_is_refused_by_commit_msg(self):
        self.repo.stage("src/config.txt", "clean\n")
        r = self.fabric.commit(self.repo, f"set the key\n\nkey {urllib.parse.quote(PASS, safe='')}\n\nKind: work")
        self.assertRefusedNaming(r, "commit-msg", "the commit message: FAKE_PASS (percent-encoded)")
        r = self.fabric.commit(self.repo, "set the key from the environment\n\nKind: work")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_history_names_a_message_and_a_blob_and_exits_1(self):
        clean = Repo({"a.txt": "clean\n"}, name="history")
        self.addCleanup(clean.cleanup)
        env = {**os.environ, "HOME": self.fabric.home}
        cmd = [sys.executable, os.path.join(ROOT, "tools", "fabric", "guards", "secret_values.py"), "history"]
        r = subprocess.run(cmd, cwd=clean.path, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        clean.commit("b.txt", "ok\n", message=f"message {VALUE}")
        clean.commit("c.json", json.dumps({"k": VALUE}) + "\n")
        clean.commit("c.json", "removed\n")
        r = subprocess.run(cmd, cwd=clean.path, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"commit [0-9a-f]{12}: FAKE_TOKEN")
        self.assertRegex(r.stdout, r"c\.json \(blob [0-9a-f]{12}\): FAKE_TOKEN")
        self.assertNotIn(VALUE, r.stdout + r.stderr)

    def test_history_names_every_finding_past_twenty(self):
        # A hook shows twenty; the audit shows all, or a leaked variable after the twentieth goes unnamed (review of #433, F3).
        repo = Repo({"a.txt": "clean\n"}, name="many")
        self.addCleanup(repo.cleanup)
        for i in range(21):
            repo.write(f"f{i:02}.txt", f"{i} {VALUE}\n")
        repo.write("z.txt", f"{PASS}\n")
        repo.git("add", "-A")
        repo.git("commit", "-qm", "many")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fabric", "guards", "secret_values.py"), "history"], cwd=repo.path,
                           env={**os.environ, "HOME": self.fabric.home}, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(r.stdout.count(": FAKE_TOKEN"), 21, r.stdout)
        self.assertIn("z.txt (blob", r.stdout)
        self.assertIn(": FAKE_PASS", r.stdout)

    def partial_clone_history(self, remote_text: str, message: str) -> subprocess.CompletedProcess:
        """`history` in a blob:none clone of a one-blob origin, after a local commit of `message`. The clone's remote is
        then pointed at nowhere, so a lazy fetch fails the scan instead of passing unseen. Its git runs under GIT_ENV, as
        Repo's does, so the account's global config (commit signing) is not what the commit depends on."""
        origin = Repo({"old.txt": remote_text}, name="origin")
        self.addCleanup(origin.cleanup)
        origin.git("config", "uploadpack.allowFilter", "true")
        clone = os.path.join(origin.root, "clone")
        env = {**GIT_ENV, "HOME": origin.root}
        subprocess.run(["git", "clone", "-q", "--no-checkout", "--filter=blob:none", f"file://{origin.path}", clone],
                       check=True, capture_output=True, timeout=60, env=env)
        subprocess.run(["git", "-C", clone, "remote", "set-url", "origin", os.path.join(origin.root, "gone")], check=True,
                       timeout=60, env=env)
        subprocess.run(["git", "-C", clone, "commit", "-q", "--allow-empty", "-m", message], check=True, timeout=60, env=env)
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fabric", "guards", "secret_values.py"), "history"],
                              cwd=clone, env={**os.environ, "HOME": self.fabric.home}, capture_output=True, text=True,
                              timeout=60)

    def test_a_partial_clone_is_scanned_without_fetching_and_the_audit_says_what_it_did_not_read(self):
        # j22: on fabric-h2 each absent blob was fetched over ssh, ~2.2 s apiece, and a push outran the 120 s budget.
        r = self.partial_clone_history(f"held by the remote {VALUE}\n", f"local {VALUE}")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"commit [0-9a-f]{12}: FAKE_TOKEN")
        self.assertNotIn("old.txt", r.stdout)
        self.assertIn("history: 1 objects are held only by the promisor remote and were not read", r.stdout)

    def test_a_clean_partial_clone_exits_0_and_says_what_it_did_not_read(self):
        # Exit 0 is "none among what was read": the count is what keeps it from reading as the whole history (ADR-012
        # §5 rule 9; review of #778, F4).
        r = self.partial_clone_history("clean\n", "local")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("history: none of 2 values found", r.stdout)
        self.assertIn("history: 1 objects are held only by the promisor remote and were not read", r.stdout)


if __name__ == "__main__":
    unittest.main()
