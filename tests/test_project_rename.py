#!/usr/bin/env python3
"""A project's id renamed (`renamed_from` in projects/registry.json): the one resolver (workingcopy.canonical_project) and the
readers that take an id as input, the lint rules for the field and for a project's `programs`, which the generic-file rule
(agent-fabric ADR-004 §5 rule 2) does not count as naming the project. The old id is stored where nobody rewrites it (job
rows, anchors, slices' origin, a marker), so it must keep resolving; nothing emits it."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "tests"))
import jobs_world  # noqa: E402
from git_env import git_env, scrub_process_env  # noqa: E402
from instance_fixtures import write_registry  # noqa: E402

scrub_process_env()
import anchors  # noqa: E402
import layout  # noqa: E402
import workingcopy as wc  # noqa: E402
import memory_index  # noqa: E402

JOBS = os.path.join(HERE, "bin", "fabric-jobs")
LINT = os.path.join(HERE, "tools", "fabric", "lint.py")
REMOTE = "git@example.org:o/deck.git"
REGISTRY = {"projects": {"deck": {"remotes": [REMOTE], "renamed_from": ["old-deck", "older-deck"], "programs": ["deck-bin"]},
                         "other": {"remotes": ["git@example.org:o/other.git"]}}}


def load_lint():
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Resolver(unittest.TestCase):
    def test_an_old_id_is_the_current_one_and_unknown_stays_unknown(self):
        for given, want in (("deck", "deck"), ("old-deck", "deck"), ("older-deck", "deck"), ("other", "other"),
                            ("never", None), ("", None), (None, None)):
            self.assertEqual(wc.canonical_project(given, REGISTRY), want, given)

    def test_a_current_id_is_never_shadowed_and_a_twice_listed_old_id_resolves_to_neither(self):
        reg = {"projects": {"a": {"renamed_from": ["b", "dup"]}, "b": {}, "c": {"renamed_from": ["dup"]}}}
        self.assertEqual(wc.canonical_project("b", reg), "b")
        self.assertIsNone(wc.canonical_project("dup", reg))
        self.assertEqual(wc.renamed_ids(reg), {}, "a current id is no project's old id, a twice-listed one nobody's")

    def test_a_marker_that_names_an_old_id_is_the_current_project_and_a_typo_still_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            subprocess.run(["git", "init", "-q", repo], check=True, env=git_env())
            marker = os.path.join(repo, wc.MARKER)
            for text, want in (("old-deck\n", "deck"), ("deck\n", "deck")):
                with open(marker, "w") as fh:
                    fh.write(text)
                got = wc.resolve(repo, REGISTRY)
                self.assertEqual((got["project"], got["project_source"]), (want, "marker"), text)
            with open(marker, "w") as fh:
                fh.write("typo\n")
            with self.assertRaises(SystemExit):
                wc.resolve(repo, REGISTRY)


class Readers(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="project-rename-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.operator = os.path.join(self.dir, "operator")
        write_registry(os.path.join(self.operator, "projects"), REGISTRY)
        saved = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = self.operator
        self.addCleanup(lambda: os.environ.__setitem__("AGENT_FABRIC_OPERATOR", saved) if saved is not None
                        else os.environ.pop("AGENT_FABRIC_OPERATOR", None))

    def test_layout_resolves_an_old_id_and_lists_every_id_an_anchor_may_still_carry(self):
        self.assertEqual(layout.current_project("old-deck"), "deck")
        self.assertEqual(layout.current_project("never"), "never", "an id the registry does not hold is the caller's to judge")
        self.assertEqual(layout.project_aliases("older-deck"), ["deck", "old-deck", "older-deck"])
        self.assertEqual(layout.project_ids(), ["deck", "other"], "the current ids alone: nothing is written under an old one")
        self.assertEqual(layout.known_project_ids(), ["deck", "old-deck", "older-deck", "other"])

    def test_a_current_id_listed_as_another_projects_old_id_is_no_alias_of_it(self):
        write_registry(os.path.join(self.operator, "projects"), {"projects": {"a": {"renamed_from": ["b", "c"]}, "b": {}}})
        self.assertEqual(layout.project_aliases("a"), ["a", "c"])
        self.assertEqual(layout.project_aliases("b"), ["b"])
        self.assertEqual(layout.known_project_ids(), ["a", "b", "c"])

    def test_an_anchor_naming_an_old_id_names_a_project_and_one_naming_nothing_held_does_not(self):
        known = frozenset(layout.known_project_ids())
        self.assertIsNone(anchors.registry_problem("old-deck:src/x.py::lit", known))
        self.assertIn("which projects/registry.json does not", anchors.registry_problem("never:src/x.py", known))

    def test_a_slice_whose_origin_names_an_old_id_is_the_asked_projects_and_the_filter_takes_either_id(self):
        def slice_text(project: str) -> bytes:
            # The front matter as the drain writes it; the loader the memory server uses reads it (memory_index._load_root).
            return (f"---\nrole: \"r\"\nclass: solution\ntopic: \"t\"\ndescription: \"c\"\norigin:\n  - agent: \"a\"\n"
                    f"    host: \"h\"\n    project: \"{project}\"\n---\n\n## h\n\ndeck widget\n").encode()
        corpus = memory_index.Index()
        memory_index._load_root(corpus, {"r/solution/a.md": slice_text("other"), "r/solution/b.md": slice_text("old-deck")}, "p")
        self.assertEqual(sorted(s.projects for s in corpus.sections), [("deck",), ("other",)])
        for asked in ("deck", "old-deck"):
            hits = corpus.find("widget", None, asked)
            self.assertEqual(hits[0].section.projects, ("deck",), asked)
        keys = memory_index.path_keys(corpus.sections[0], "old-deck", "src/x.py")
        self.assertEqual(keys, {"path:deck:src/x.py"})

    def test_a_memory_server_row_stamped_with_an_old_id_is_read_by_the_drain_of_the_current_one(self):
        import memory_use
        state = os.path.join(self.dir, "state")
        os.makedirs(state)
        mark = {"id": "p:a/b/c#1", "verdict": "stale", "note": ""}
        with open(os.path.join(state, memory_use.MARKS), "w") as fh:
            for t, project in (("2026-10-10T07:00:00Z", "old-deck"), ("2026-10-10T07:00:01Z", "deck"),
                               ("2026-10-10T07:00:02Z", "other"), ("2026-10-10T07:00:03Z", ["old-deck"])):
                fh.write(json.dumps({"t": t, **mark, "project": project}) + "\n")
        with open(os.path.join(state, memory_use.CALLS), "w") as fh:
            fh.write(json.dumps({"t": "2026-10-10T07:00:00Z", "tool": "memory_find", "hits": 0, "ids": [], "project": "older-deck"}) + "\n")
        for asked in ("deck", "old-deck"):
            marks, use = memory_use.read(state, 0, project=asked)
            self.assertEqual([m["t"] for m in marks], ["2026-10-10T07:00:00Z", "2026-10-10T07:00:01Z"], asked)
            self.assertEqual(use["calls"], {"memory_find": 1}, asked)
        marks, _ = memory_use.read(state, 0, project="other")
        self.assertEqual([m["t"] for m in marks], ["2026-10-10T07:00:02Z"])

    def test_an_origin_or_anchor_naming_an_old_id_of_the_trees_own_project_is_the_tree_not_a_sibling(self):
        import memory_check
        tree = os.path.join(self.dir, "projects", "deck-checkout")
        os.makedirs(tree)
        meta = {"origin": [{"project": "old-deck", "working_copy": "old-deck"}]}
        self.assertEqual(memory_check.origin_trees(meta, tree, "deck"), ([tree], []))
        self.assertEqual(memory_check.origin_trees({"origin": [{"project": "deck", "working_copy": "x"}]}, tree, "old-deck"), ([tree], []))
        self.assertEqual(memory_check.named_trees("old-deck", meta, tree, "deck"), ([tree], []))
        self.assertEqual(memory_check.named_trees("deck", {}, tree, "older-deck"), ([tree], []))
        self.assertEqual(memory_check.own_project_of(tree, "old-deck"), "deck")
        # Another project's anchor under an old id is that project's checkout beside the tree, found by its id or the old one.
        sibling = os.path.join(self.dir, "projects", "old-deck")
        os.makedirs(sibling)
        self.assertEqual(memory_check.named_trees("old-deck", {}, tree, "other"), ([sibling], []))
        self.assertEqual(memory_check.named_trees("old-deck", {}, tree, "other", {"deck": tree}), ([tree], []))
        self.assertEqual(memory_check.named_trees("deck", {}, tree, "other", {"old-deck": tree}), ([tree], []))

    def test_a_binding_that_names_an_old_id_is_the_current_project_and_its_working_copy(self):
        import importlib.util
        state = os.path.join(self.dir, "state")
        clone = os.path.join(self.dir, "deck-clone")
        nowhere = os.path.join(self.dir, "nowhere")             # outside any repository: the binding decides the project
        os.makedirs(nowhere)
        # identity.py loads workingcopy.py from its FABRIC_ROOT, which must be this tree, not the session's checkout.
        for name, value in (("AGENT_FABRIC_STATE_DIR", state), ("AGENT_FABRIC_ROOT", HERE)):
            self.addCleanup(lambda n=name, v=os.environ.get(name): os.environ.__setitem__(n, v) if v is not None
                            else os.environ.pop(n, None))
            os.environ[name] = value
        spec = importlib.util.spec_from_file_location("fabric_identity_rename", os.path.join(HERE, "runtime", "identity.py"))
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)
        path = identity.binding_path()
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as fh:
            json.dump({"role": "python-dev", "project": "old-deck", "working_copy": clone}, fh)
        ctx = identity.resolve_context(cwd=nowhere)
        self.assertEqual((ctx.project.project, ctx.project.source), ("deck", "binding"))
        self.assertEqual(ctx.binding.project, "old-deck", "the record is the file as written")
        self.assertEqual(layout._binding_working_copy("deck"), clone)
        # The readers that stamp or report the bound project (the memory server, gzmsg.whoami) take it current.
        self.assertEqual(identity.current_project("old-deck"), "deck")
        self.assertEqual(identity.current_project("nobody-held"), "nobody-held")
        self.assertEqual(identity.current_project(None), None)
        from memory_mcp import server
        self.assertEqual(server.session_of_binding(state).project, "deck", "marks and calls are stamped with the current id")
        # A registry that cannot be read keeps the binding's project as bound.
        with open(os.path.join(self.operator, "projects", "registry.json"), "w") as fh:
            fh.write("{not json")
        self.assertEqual(identity.resolve_context(cwd=nowhere).project.project, "old-deck")

    def _old_id_binding(self, project: str = "old-deck") -> str:
        """A login state whose binding names `project`, with identity loading this tree; returns the binding file."""
        state = os.path.join(self.dir, "state")
        for name, value in (("AGENT_FABRIC_STATE_DIR", state), ("AGENT_FABRIC_ROOT", HERE)):
            self.addCleanup(lambda n=name, v=os.environ.get(name): os.environ.__setitem__(n, v) if v is not None
                            else os.environ.pop(n, None))
            os.environ[name] = value
        spec = importlib.util.spec_from_file_location("fabric_identity_binding", os.path.join(HERE, "runtime", "identity.py"))
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)
        path = identity.binding_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump({"role": "python-dev", "project": project, "working_copy": os.path.join(self.dir, "deck-clone")}, fh)
        return path

    def _session_start(self, wrap=None) -> None:
        """Run the session-start hook's main in this process from a directory outside any checkout; `wrap(identity)`
        may wrap the identity module the hook loads, after it is loaded and before the hook uses it."""
        nowhere = os.path.join(self.dir, "nowhere")
        os.makedirs(nowhere, exist_ok=True)
        hook_spec = importlib.util.spec_from_file_location(
            "fabric_session_start_rename", os.path.join(HERE, "runtime", "claude-code", "hooks", "session-start.py"))
        hook = importlib.util.module_from_spec(hook_spec)
        hook_spec.loader.exec_module(hook)
        real = importlib.util

        class Loader:
            def __init__(self, inner):
                self.inner = inner

            def create_module(self, spec):
                return None                       # the default module, as the inner loader makes it

            def exec_module(self, module):
                self.inner.exec_module(module)
                if wrap and getattr(module, "resolve_context", None):
                    wrap(module)

        class Util:
            module_from_spec = staticmethod(real.module_from_spec)

            @staticmethod
            def spec_from_file_location(name, path, *a, **k):
                spec = real.spec_from_file_location(name, path, *a, **k)
                if path.endswith(os.path.join("runtime", "identity.py")):
                    spec.loader = Loader(spec.loader)
                return spec

        hook.importlib = type("Importlib", (), {"util": Util})
        # Its own home and no env file: the hook appends to $CLAUDE_ENV_FILE and seals ~, never a live session's.
        home = os.path.join(self.dir, "home")
        os.makedirs(home, exist_ok=True)
        for name, value in (("HOME", home), ("CLAUDE_ENV_FILE", None)):
            self.addCleanup(lambda n=name, v=os.environ.get(name): os.environ.__setitem__(n, v) if v is not None
                            else os.environ.pop(n, None))
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s", "source": "startup", "cwd": nowhere})
        import contextlib
        import io
        saved_stdin = sys.stdin
        sys.stdin = io.StringIO(payload)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                hook.main()
        finally:
            sys.stdin = saved_stdin

    def test_whoami_reports_a_bound_old_id_as_the_current_project(self):
        self._old_id_binding()
        from gzcoord import gzmsg
        self.assertEqual(gzmsg.whoami().get("bound_project"), "deck")

    def test_whoamis_fallback_reports_a_bound_old_id_as_the_current_project(self):
        self._old_id_binding()
        from gzcoord import gzmsg, paths
        missing = os.path.join(self.dir, "no-fabric")         # the main path's identity.py cannot load: the fallback answers
        saved = paths.fabric_root
        paths.fabric_root = lambda: missing
        self.addCleanup(setattr, paths, "fabric_root", saved)
        me = gzmsg.whoami()
        self.assertEqual((me.get("fallback"), me.get("project"), me.get("bound_project")), (True, "deck", "deck"))

    def test_an_identity_module_without_the_resolver_keeps_the_id_as_bound(self):
        from gzcoord import gzmsg
        self.assertEqual(gzmsg._current_project(object(), "old-deck"), "old-deck")

    def test_resolving_a_bound_id_again_and_again_does_not_grow_sys_path(self):
        self._old_id_binding()
        spec = importlib.util.spec_from_file_location("fabric_identity_loop", os.path.join(HERE, "runtime", "identity.py"))
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)
        identity.current_project("old-deck")
        before = len(sys.path)
        for _ in range(20):                       # agentd asks every 2 s through control/sessions._bound
            self.assertEqual(identity.current_project("old-deck"), "deck")
        self.assertEqual(len(sys.path), before)

    def test_the_account_state_reports_a_bound_old_id_as_the_current_project(self):
        self._old_id_binding()
        from control import sessions
        import getpass
        self.assertEqual(sessions._bound(getpass.getuser(), None).get("project"), "deck")

    def test_session_start_writes_the_current_id_back_to_a_binding_that_names_an_old_one(self):
        path = self._old_id_binding()
        self._session_start()
        with open(path) as fh:
            self.assertEqual(json.load(fh).get("project"), "deck")

    def test_session_start_with_an_identity_module_from_before_the_resolver_still_updates_the_binding(self):
        path = self._old_id_binding()

        def before_the_resolver(identity):
            del identity.current_project          # AGENT_FABRIC_ROOT names a tree behind this one, mid-rollout

        self._session_start(before_the_resolver)
        with open(path) as fh:
            written = json.load(fh)
        self.assertEqual((written.get("session"), written.get("project")), ("s", "old-deck"), "updated, the id kept as bound")

    def test_session_start_keeps_a_rebind_that_lands_between_its_read_and_its_write(self):
        path = self._old_id_binding("deck")

        def rebind_after_read(identity):
            resolve = identity.resolve_context

            def racing(*a, **k):
                ctx = resolve(*a, **k)            # the hook read the binding: deck
                with open(path, "w") as fh:       # a rebind from the shell lands before the hook takes the lock
                    json.dump({"role": "db-admin", "project": "other",
                               "working_copy": os.path.join(self.dir, "deck-clone")}, fh)
                return ctx
            identity.resolve_context = racing

        self._session_start(rebind_after_read)
        with open(path) as fh:
            written = json.load(fh)
        self.assertEqual((written.get("role"), written.get("project")), ("db-admin", "other"))

    def test_a_job_made_by_any_route_is_stored_under_the_current_id(self):
        # new_job is the one maker (add, a REQUEST's intake, the CI job of scheduled_red, the pool's claim): the id is resolved there.
        saved = os.environ.pop("AGENT_FABRIC_ROOT", None)       # outranks the operator tree the fixture exports
        self.addCleanup(lambda: saved is None or os.environ.__setitem__("AGENT_FABRIC_ROOT", saved))
        import jobs
        self.assertEqual(jobs.new_job({"jobs": [], "next": 1}, "t", project="old-deck").get("project"), "deck")

    def test_fabric_jobs_add_stores_the_current_id_for_an_old_one_and_refuses_what_nobody_held(self):
        origins = os.path.join(self.dir, "origins")
        repo = jobs_world.seeded(os.path.join(self.dir, "alpha"), origins)
        store = os.path.join(self.dir, "store")
        os.makedirs(store)
        env = {**os.environ, "AGENT_FABRIC_STATE_DIR": os.path.join(self.dir, "state"), "AGENT_FABRIC_ROOT": HERE,
               "HOME": os.path.join(self.dir, "home"), "AGENT_FABRIC_SECRET_STORE": store,
               "AGENT_FABRIC_HOSTS_REGISTRY": os.path.join(self.dir, "none.json"), **jobs_world.identity_env()}
        os.makedirs(env["HOME"])

        def run(*argv):
            return subprocess.run([JOBS, *argv], cwd=repo, env=env, capture_output=True, text=True, timeout=120)
        added = run("add", "a job", "--project", "old-deck")
        self.assertEqual(added.returncode, 0, added.stderr)
        rows = json.loads(run("list", "--all", "--json").stdout)
        self.assertEqual([r["project"] for r in rows], ["deck"])
        refused = run("add", "another job", "--project", "never-held")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("not a project id in the registry", refused.stderr)


class Lint(unittest.TestCase):
    def tree(self, projects: dict) -> str:
        root = tempfile.mkdtemp(prefix="project-rename-lint-")
        self.addCleanup(shutil.rmtree, root, True)
        write_registry(os.path.join(os.path.join(root, "operator"), "projects"), {"projects": projects})
        self.use(root)
        return root

    def use(self, root: str) -> None:
        """lint reads the registry from the exported operator, so a case that built several trees points it at one."""
        patch = unittest.mock.patch.dict(os.environ, {"AGENT_FABRIC_OPERATOR": os.path.join(root, "operator")})
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_renamed_from_that_collides_is_refused_and_a_clean_one_is_not(self):
        lint = load_lint()
        clean = self.tree({"deck": {"renamed_from": ["old-deck"]}, "other": {}})
        self.assertEqual(lint.project_rename_findings(clean), [])
        for label, projects, needle in (
                ("a current id", {"deck": {"renamed_from": ["other"]}, "other": {}}, "current id of another project"),
                ("its own id", {"deck": {"renamed_from": ["deck"]}}, "its own id"),
                ("two projects", {"deck": {"renamed_from": ["x"]}, "other": {"renamed_from": ["x"]}}, "listed by"),
                ("twice", {"deck": {"renamed_from": ["x", "x"]}}, "twice"),
                ("not an id", {"deck": {"renamed_from": ["Not An Id"]}}, "is not a project id"),
                ("not a list", {"deck": {"renamed_from": "x"}}, "not a list")):
            got = lint.project_rename_findings(self.tree(projects))
            self.assertTrue(any(needle in f for f in got), (label, got))

    def test_a_program_that_is_another_projects_id_or_old_id_is_refused(self):
        lint = load_lint()
        for projects in ({"deck": {"programs": ["other"]}, "other": {}},
                         {"deck": {"programs": ["gone"]}, "other": {"renamed_from": ["gone"]}},
                         {"deck": {"programs": ["a b"]}}, {"deck": {"programs": "deck"}}, {"deck": {"programs": ["x", "x"]}}):
            self.assertTrue(lint.project_rename_findings(self.tree(projects)), projects)
        self.assertEqual(lint.project_rename_findings(self.tree({"deck": {"programs": ["deck", "deck-bin"]}, "other": {}})), [])
        # The project's own old id is its name too: a binary that kept it is no other project's.
        self.assertEqual(lint.project_rename_findings(self.tree({"deck": {"renamed_from": ["old-deck"], "programs": ["old-deck"]},
                                                                 "other": {}})), [])

    def write(self, root: str, text: str) -> None:
        path = os.path.join(root, "tools", "fabric", "uses.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)

    def test_a_generic_file_naming_a_declared_program_passes_and_an_undeclared_project_id_still_fails(self):
        lint = load_lint()
        root = self.tree({"agent-fabric": {}, "deck": {"programs": ["deck", "deck-bin"]}, "other": {}})
        self.write(root, "BIN = 'deck'\nUNIT = 'deck-bin.service'\n")
        self.assertEqual(lint.project_name_findings(root), [])
        # The program with a suffix is the program, and the id inside it is exempt by it, not by another program.
        only_bin = self.tree({"agent-fabric": {}, "deck": {"programs": ["deck-bin"]}, "other": {}})
        self.write(only_bin, "UNIT = 'deck-bin.service'\nENV = 'deck-bin_x'\n")
        self.assertEqual(lint.project_name_findings(only_bin), [])
        self.write(only_bin, "UNIT = 'deck-bin.service'\nBIN = 'deck'\n")
        got = lint.project_name_findings(only_bin)
        self.assertEqual(len(got), 1, got)
        self.assertIn("uses.py:2:", got[0])
        # An exempt match first on a line hides no later one.
        self.write(only_bin, "UNIT = 'deck-bin'; BIN = 'deck'\n")
        self.assertEqual(len(lint.project_name_findings(only_bin)), 1)
        self.use(root)
        self.write(root, "BIN = 'deck'\nNAMED = 'other'\n")
        got = lint.project_name_findings(root)
        self.assertEqual(len(got), 1, got)
        self.assertIn("uses.py:2: names a managed project ('other')", got[0])
        # The control: with nothing declared the same program name is the project's id and is refused.
        undeclared = self.tree({"agent-fabric": {}, "deck": {}, "other": {}})
        self.write(undeclared, "BIN = 'deck'\n")
        self.assertEqual(len(lint.project_name_findings(undeclared)), 1)

    def test_a_declared_program_does_not_hide_a_longer_id_that_continues_it(self):
        lint = load_lint()
        for other, line in (("gz.decks", "B = 'gz.decks'"), ("gz-decks", "B = 'gz-decks'"), ("gz_decks", "B = 'gz_decks'")):
            root = self.tree({"agent-fabric": {}, "gz": {"programs": ["gz"]}, other: {}})
            self.write(root, f"A = 'gz'\n{line}\n")
            got = lint.project_name_findings(root)
            self.assertEqual(len(got), 1, (other, got))
            self.assertIn("uses.py:2:", got[0])

    def test_a_name_that_continues_a_program_and_is_no_id_passes(self):
        lint = load_lint()
        root = self.tree({"agent-fabric": {}, "gz": {"programs": ["gz"]}, "gz-decks": {}})
        self.write(root, "A = 'gz_decks'\nB = 'gz.service'\n")
        self.assertEqual(lint.project_name_findings(root), [])
        self.write(root, "B = 'gz-decks'\n")
        got = lint.project_name_findings(root)
        self.assertEqual(len(got), 1, got)
        self.assertIn("names a managed project ('gz-decks')", got[0])


if __name__ == "__main__":
    unittest.main()
