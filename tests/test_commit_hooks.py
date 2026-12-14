#!/usr/bin/env python3
"""tools/fabric/guards/commit_hooks.py: the internals tests/test_githooks_cli.py and tests/test_githook_*.py cannot reach, because they
drive the hooks with the pin present and a message that exists (Wave 9 batch 4; ADR-040 rule 5). Each case names the one-line mutation
it catches.

Forwarders (the hook files):
  a commit hook without the pin refuses the commit: 127 and the install line   - `exit 127` to `exit 0` in pre-commit or commit-msg
  post-commit without the pin says so and still exits 0                        - `exit 0` to `exit 127` in post-commit
Module, driven through the hooks as git runs them:
  a message file that cannot be read refuses the commit                        - the OSError branch of commit_msg returning 0
  post-commit never fails the commit: fabric-sign failing is said, exit 0      - `return 0` to `return 1` after the say in post_commit
  post-commit files the note for either signing program, by basename           - `rsplit("/", 1)[-1]` dropped, or gpg.ssh.program not read
  a repository neither git nor its layout can place is refused, not a project  - same_repository returning False there
Module, called directly:
  a locale path is the whole path (not found inside a longer one)              - `fullmatch` to `search`
  lines_of is mapfile's: no phantom line for empty output, no split on U+2028  - `.split("\\n")` to `.splitlines()`
  the typed Fabric-Role is the value up to the next colon, last trailer wins   - `re.split(": *"` to `partition(":")`
  a login holds a locale by the suffix after a hyphen or by being it           - `endswith("-" + suffix)` to `endswith(suffix)`
  a worktree's common directory is its clone's .git                            - the gitdir returned without reading `commondir`
"""
from __future__ import annotations

import json
import os
import stat
import sys

# No bytecode in the tree: the modules imported below would leave __pycache__ beside them (review of #329, F7).
sys.dont_write_bytecode = True
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric", "guards"))
from githook_fixtures import Fabric, Repo  # noqa: E402
import commit_hooks as ch  # noqa: E402

NO_PIN = "/nonexistent/fabric-python"


class Hooks(unittest.TestCase):
    def setUp(self):
        self.fabric = Fabric()
        self.addCleanup(self.fabric.cleanup)
        self.repo = self.fabric.project()

    def stub(self, name: str, body: str) -> str:
        path = os.path.join(self.fabric.stubs, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\n" + body)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        return path


class Forwarders(Hooks):
    def test_a_commit_hook_without_the_pin_refuses_and_prints_the_install_command(self):
        for hook, args in (("pre-commit", ()), ("commit-msg", ("MSG",))):
            with self.subTest(hook=hook):
                r = self.fabric.hook(hook, self.repo, *args, AGENT_FABRIC_PYTHON=NO_PIN)
                self.assertEqual(r.returncode, 127, r.stderr)
                self.assertIn(f"{hook}: the fleet's pinned Python is not installed at {NO_PIN}, so this commit is refused", r.stderr)
                self.assertIn("python_pin.py install", r.stderr)

    def test_post_commit_without_the_pin_says_so_and_exits_zero(self):
        r = self.fabric.hook("post-commit", self.repo, AGENT_FABRIC_PYTHON=NO_PIN)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("post-commit: the fleet's pinned Python is not installed", r.stderr)


class Module(Hooks):
    def test_a_message_file_that_cannot_be_read_refuses_the_commit(self):
        r = self.fabric.hook("commit-msg", self.repo, os.path.join(self.fabric.root, "no-such-message"))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("commit-msg: cannot read the message file", r.stderr)

    def sign_with(self, key: str, value: str, note_exit: int):
        self.repo.git("config", key, value)
        self.stub("fabric-sign", f'echo "$@" >> "{self.fabric.root}/calls"\nexit {note_exit}\n')
        return self.fabric.hook("post-commit", self.repo)

    def calls(self) -> str:
        try:
            with open(os.path.join(self.fabric.root, "calls"), encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return ""

    def test_post_commit_never_fails_the_commit_when_the_note_cannot_be_filed(self):
        r = self.sign_with("gpg.program", "/opt/x/fabric-sign", 3)
        self.assertEqual((r.returncode, self.calls()), (0, "note HEAD\n"))
        self.assertIn("post-commit: no proof note yet for HEAD; the pre-push hook attaches it", r.stderr)

    def test_post_commit_files_the_note_for_the_ssh_signing_program_too_and_is_silent_when_it_works(self):
        r = self.sign_with("gpg.ssh.program", "fabric-sign", 0)
        self.assertEqual((r.returncode, r.stderr, self.calls()), (0, "", "note HEAD\n"))

    def test_post_commit_leaves_another_signing_program_alone(self):
        r = self.sign_with("gpg.program", "/usr/bin/gpg", 0)
        self.assertEqual((r.returncode, r.stderr, self.calls()), (0, "", ""))

    def test_a_commit_whose_repository_cannot_be_told_from_the_fabrics_is_refused_not_taken_for_a_project(self):
        # mutation: same_repository returning False when neither git nor the toplevel's layout names a common directory
        self.fabric.itself()
        nowhere = os.path.join(self.fabric.root, "no-checkout")
        os.makedirs(nowhere)
        self.stub("git", f'[ "$1" = rev-parse ] && [ "$2" = --git-common-dir ] && exit 128\n'
                         f'[ "$1" = rev-parse ] && [ "$2" = --show-toplevel ] && {{ echo "{nowhere}"; exit 0; }}\nexec /usr/bin/git "$@"\n')
        self.repo.stage("src/a.txt")
        self.fabric.bind("backend-dev")
        r = self.fabric.hook("pre-commit", self.repo)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("commit hooks: cannot tell whether this commit is made in agent-fabric", r.stderr)


class BranchSize(Hooks):
    """The commit-msg hook's Owner-Word rule (ADR-019 §5 rule 4) through the real `git commit`, with the fleet's thresholds
    at advice_over 1 and refuse_over 2. Each case names the mutation of commit_msg it catches."""
    WORD = 'Owner-Word: 2026-11-24 "go on"'

    def setUp(self):
        super().setUp()
        # The fleet's thresholds are the operator tree's: a scratch one, never the checkout's own numbers.
        self.operator = os.path.join(self.fabric.root, "operator")
        os.makedirs(os.path.join(self.operator, "policies"))
        with open(os.path.join(self.operator, "policies", "arming.json"), "w", encoding="utf-8") as fh:
            json.dump({"commits": {"advice_over": 1, "refuse_over": 2}}, fh)
        self.repo.git("update-ref", "refs/remotes/origin/main", "main")
        self.repo.git("switch", "-q", "-c", "feat")

    def work(self, name: str, *trailers: str, flags: tuple = ()):
        return self.fabric.commit(self.repo, "\n\n".join([name, "\n".join(("Kind: work", *trailers))]), "--allow-empty", *flags,
                                  AGENT_FABRIC_OPERATOR=self.operator)

    def test_a_commit_past_refuse_over_without_the_trailer_is_refused_and_with_it_admitted(self):
        # mutation: `if refused: return 1` deleted in commit_msg, which said the refusal and let the commit through
        first = self.work("w1")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("at or over commits.advice_over 1", first.stderr)
        # The advice is an instruction, and says the branch still arms and how much is left (the owner, 2026-11-30).
        self.assertIn("STOP ADDING WORK", first.stderr)
        self.assertIn("it still arms, up to commits.refuse_over 2", first.stderr)
        self.assertIn("1 work commit(s) left before each one is refused", first.stderr)
        self.assertEqual(self.work("w2").returncode, 0)
        head = self.repo.git("rev-parse", "HEAD").stdout
        refused = self.work("w3")
        self.assertEqual(refused.returncode, 1, refused.stderr)
        self.assertIn("over commits.refuse_over 2", refused.stderr)
        self.assertEqual(self.repo.git("rev-parse", "HEAD").stdout, head, "the refused commit was made")
        admitted = self.work("w3", self.WORD)
        self.assertEqual(admitted.returncode, 0, admitted.stderr)
        # Past refuse_over (3 over 2) no count is left to give: the advice says each commit needs its word and that
        # the branch still arms on them, never a negative count or "up to" a limit it is past (review of #742, F2/F3).
        self.assertIn("Past 2: each further work commit is refused without an Owner-Word: trailer", admitted.stderr)
        self.assertIn("every commit past commits.refuse_over 2 carrying its own Owner-Word", admitted.stderr)
        self.assertNotIn("work commit(s) left", admitted.stderr)
        self.assertNotIn("up to commits.refuse_over", admitted.stderr)

    def test_an_amend_of_the_last_commit_is_not_counted_twice(self):
        # mutation: amend always False in commit_msg, which counts the commit being replaced beside its replacement
        self.assertEqual(self.work("w1").returncode, 0)
        self.assertEqual(self.work("w2").returncode, 0)
        amended = self.work("w2 again", flags=("--amend",))
        self.assertEqual(amended.returncode, 0, amended.stderr)
        self.assertEqual(self.repo.git("rev-list", "--count", "origin/main..HEAD").stdout.strip(), "2")
        self.assertEqual(self.work("w3").returncode, 1, "control: a third commit is still past refuse_over")


class Direct(unittest.TestCase):
    def test_a_unicode_space_does_not_hide_an_attribution(self):
        # mutation: an ASCII-only whitespace class, which admitted an em-spaced trailer and footer the bash refused (#329 F2)
        self.assertTrue(ch._banned_attribution("x\n\n\u2003Co-authored-by: a <a@b>\n"))
        self.assertTrue(ch._banned_attribution("x\n\nGenerated with\u2003[Claude Code](https://x)\n"))
        self.assertFalse(ch._banned_attribution("x\n\nKind: work\n"))

    def test_the_role_stamp_sees_a_trailer_where_grep_space_did_and_only_there(self):
        # mutation: the ban's wider class used for the stamp, so an NBSP-led line skipped the stamp the bash wrote (#329 r2)
        self.assertTrue(ch.FABRIC_ROLE_RE.match("\u2003Fabric-Role: x"))
        for lead in ("\u00a0", "\u2007", "\u202f", "\x1c", "\x85"):
            self.assertFalse(ch.FABRIC_ROLE_RE.match(lead + "Fabric-Role: x"), repr(lead))

    def test_the_role_stamp_is_the_name_in_ascii_case_after_grep_space_for_every_code_point(self):
        # mutation: re.I alone, which folds U+0130 and U+0131 into the "i" of the name; the trailer rule is the ASCII name
        # in any ASCII case (#329 round 3, decided by fabric-coordinator 2026-10-22), not what any one grep -i folds. Each
        # code point stands in the lead and in the place of each character of the name, one line apiece.
        name = "Fabric-Role:"
        space = {*"\t\v\f\r \u1680\u2028\u2029\u205f\u3000", *map(chr, range(0x2000, 0x2007)), *map(chr, range(0x2008, 0x200B))}
        for cp in range(0x110000):
            if cp == 0x0A or 0xD800 <= cp <= 0xDFFF:    # a newline ends the line; a lone surrogate has no UTF-8 spelling
                continue
            c = chr(cp)
            self.assertEqual(bool(ch.FABRIC_ROLE_RE.match(c + name + " x")), c in space, repr(c))
            for place, letter in enumerate(name):
                line = name[:place] + c + name[place:][1:] + " x"
                self.assertEqual(bool(ch.FABRIC_ROLE_RE.match(line)), c in (letter.lower(), letter.upper()), repr(line))

    def test_a_locale_path_is_the_whole_path(self):
        ok = "identities/roles/language-culture/locale/ge/a.md"
        self.assertEqual(ch.locale_role([ok]), ("language-culture", "ge"))
        self.assertIsNone(ch.locale_role(["vendor/" + ok]))
        self.assertIsNone(ch.locale_role([ok + "/deeper.md"]))
        self.assertIsNone(ch.locale_role([]))

    def test_a_role_locale_at_the_operators_tree_is_a_locale_path_and_the_prompt_pieces_are_not_moved(self):
        # mutation: the `operator/` prefix dropped from LOCALE_PATH, so moved translations lose the carve-out; or widened to the prompt
        self.assertEqual(ch.locale_role(["operator/identities/roles/language-culture/locale/ge/a.md"]), ("language-culture", "ge"))
        self.assertIsNone(ch.locale_role(["operator/identities/prompt/locale/ge/x.md"]))

    def test_the_owner_role_is_the_clone_beside_the_checkout_whatever_operator_is_exported(self):
        # mutation: owner_role reads roots.policy() with the environment, so an exported operator names the owner; or
        # it reads the checkout's own operator/, which the engine keeps no more after move-plan step D.
        fabric = Fabric(owner_role="own-owner")
        nested = os.path.join(fabric.fabric, "operator", "policies", "authority.json")
        with open(nested, "w", encoding="utf-8") as fh:
            fh.write('{"role_definitions": {"role": "nested-owner"}}')
        foreign = os.path.join(fabric.root, "foreign")
        os.makedirs(os.path.join(foreign, "policies"))
        with open(os.path.join(foreign, "policies", "authority.json"), "w", encoding="utf-8") as fh:
            fh.write('{"role_definitions": {"role": "foreign-owner"}}')
        self.addCleanup(fabric.cleanup)
        old = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = foreign
        self.addCleanup(lambda: os.environ.pop("AGENT_FABRIC_OPERATOR", None) if old is None
                        else os.environ.__setitem__("AGENT_FABRIC_OPERATOR", old))
        self.assertEqual(ch.owner_role(fabric.fabric), "own-owner")

    def test_the_shared_prompt_pieces_belong_to_language_culture_and_one_suffix_only(self):
        self.assertEqual(ch.locale_role(["identities/prompt/locale/ge/x.md"]), ("language-culture", "ge"))
        self.assertIsNone(ch.locale_role(["identities/prompt/locale/ge/x.md", "identities/prompt/locale/de/x.md"]))
        self.assertIsNone(ch.locale_role(["identities/prompt/locale/ge/x.md", "identities/roles/web-dev/locale/ge/x.md"]))

    def test_lines_of_is_mapfiles(self):
        self.assertEqual(ch.lines_of(""), [])
        self.assertEqual(ch.lines_of("a\nb\n"), ["a", "b"])
        self.assertEqual(ch.lines_of("a b\x0bc\n"), ["a b\x0bc"])

    def test_the_typed_role_is_the_value_up_to_the_next_colon_and_the_last_trailer_wins(self):
        import tempfile
        import shutil
        scratch = tempfile.mkdtemp(prefix="commit-hooks-test-")
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        msg = os.path.join(scratch, "MSG")
        with open(msg, "w", encoding="utf-8") as fh:
            fh.write("s\n\nfabric-ROLE: first\nFabric-Role: second: tail\n")
        self.assertEqual(ch._typed_role(msg), "second")

    def test_a_checkouts_common_directory_is_its_clones_whether_it_is_the_clone_or_a_worktree_of_it(self):
        # mutation: a worktree's gitdir taken as its common directory (`commondir` not read), so a fabric root that is itself a
        # worktree stopped being the repository its clone's commits are made in
        repo = Repo()
        self.addCleanup(repo.cleanup)
        wt = repo.worktree("feat")
        clone = os.path.realpath(os.path.join(repo.path, ".git"))
        self.assertEqual((ch._common_dir_of(repo.path), ch._common_dir_of(wt.path)), (clone, clone))
        self.assertEqual(ch._common_dir_of(repo.root), "")

    def test_a_login_holds_a_locale_by_the_suffix_after_a_hyphen_or_by_being_it(self):
        self.assertTrue(ch._holds_locale("language-culture-ge", "ge"))
        self.assertTrue(ch._holds_locale("ge", "ge"))
        self.assertFalse(ch._holds_locale("language-culturege", "ge"))


if __name__ == "__main__":
    unittest.main()
