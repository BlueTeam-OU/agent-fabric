#!/usr/bin/env python3
"""The fence's own cases for tools/fabric/lint.py: what CONTRIBUTOR_NEVER holds, the closure of what fenced code
imports or loads (and the tables that say what the syntax cannot), and the import shadows of a fenced module.

They left tests/test_lint.py, which sits in a contributor's `tests/` entry: there a contributor could accept its own
edge in ACCEPTED_EDGES, or drop the case from main(), and pass its own commit (#946 review round 7 §1, j1665). This
file is on CONTRIBUTOR_NEVER, and case_this_file_is_fenced holds it there. For the same reason it imports nothing a
contributor writes: no tests/ helper (instance_fixtures, git_env), only the standard library and the fenced modules
of tools/fabric/; the few lines it needs of them are its own below.

Stdlib only; runnable as `python3 tests/test_lint_fence.py`."""
from __future__ import annotations

import ast
import contextlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LINT = os.path.join(ROOT, "tools", "fabric", "lint.py")
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import roots  # noqa: E402 — tools/fabric, on CONTRIBUTOR_NEVER

# The runner's operator, in either form, would outrank the fixture trees the cases name (tests/instance_fixtures.py
# own_instance_tree, whose effect this is); and its git environment would reach the scratch repositories
# (tests/git_env.py scrub_process_env). Both done here, not imported: those helpers are a contributor's.
for _name in (roots.ENV_OPERATOR, *roots.OPERATOR_GIT_VARS):
    os.environ.pop(_name, None)


def _inherited_git(k: str) -> bool:
    return k.startswith("GIT_") and not (k == "GIT_CONFIG_COUNT" or k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")))


for _name in [k for k in os.environ if _inherited_git(k)]:
    del os.environ[_name]
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull


def git_env() -> dict[str, str]:
    """For a case's own git calls: no global config, ignore or attributes file, and a fixed identity."""
    env = {k: v for k, v in os.environ.items() if not _inherited_git(k)}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "XDG_CONFIG_HOME": os.devnull,
                "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
    return env


@contextlib.contextmanager
def operator_at(tree: str):
    """AGENT_FABRIC_OPERATOR naming OP(tree) for an in-process lint call, then as it was."""
    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    os.environ["AGENT_FABRIC_OPERATOR"] = OP(tree)
    try:
        yield
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


def OP(tree: str, *parts: str) -> str:
    """A path in a fixture tree's operator data, <tree>/operator."""
    return os.path.join(os.path.join(tree, "operator"), *parts)


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _lint():
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    return lint


def case_this_file_is_fenced() -> None:
    """Out of the fence, a contributor could edit these cases as it could in tests/test_lint.py; and every name this
    file imports is the standard library's or a fenced module's, so nothing it runs is a contributor's either."""
    lint = _lint()
    me = os.path.relpath(os.path.abspath(__file__), ROOT)
    assert any(lint._rule_covers(n, me) for n in lint.CONTRIBUTOR_NEVER), f"{me}: CONTRIBUTOR_NEVER does not fence it"
    fenced = lambda rel: any(lint._rule_covers(n, rel) for n in lint.CONTRIBUTOR_NEVER)  # noqa: E731
    with open(os.path.abspath(__file__), encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    for node in ast.walk(tree):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
            [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
        for name in names:
            top = name.partition(".")[0]
            if top == "__future__" or top in sys.stdlib_module_names:
                continue
            rel = os.path.join("tools", "fabric", *name.split(".")) + ".py"
            assert fenced(rel), f"{me} imports {name}, which is no stdlib module and no fenced tools/fabric module"


def case_the_engine_lists_stay_fenced() -> None:
    """Step A moved eight checkers' lists to tools/fabric/; each stays in
    CONTRIBUTOR_NEVER as it was under policies/. bash-allowlist.json does not:
    the port shrinks it (review of #572, F4)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    for n in ("command-names", "context-reads", "evidence-caps", "mechanisms", "process-spawns",
              "state-writers", "transport-calls", "work-writes"):
        assert f"tools/fabric/{n}.json" in lint.CONTRIBUTOR_NEVER, n
    assert "tools/fabric/bash-allowlist.json" not in lint.CONTRIBUTOR_NEVER


# What the closure walk in case_a_contributor_entry_never_reaches_a_definition knows that the syntax does not say. Each
# entry carries its reason, and an entry the tree no longer uses fails the case, so a reason cannot outlive its use.
#
# Top-level names an import finds outside tools/fabric/ and the standard library: the directory and module name Python
# finds it as (None: not in the tree), the importers that put it there (None: whoever registers the name), and why.
IMPORT_HOMES = {
    "identity": ("runtime", "identity", ("tools/fabric/guards/branch_size.py", "tools/fabric/gzcoord/paths.py",
                                         "tools/fabric/review_brief.py", "tools/fabric/review_mcp/server.py",
                                         "tools/fabric/review_rounds.py"),
                 "each of these inserts runtime/ on sys.path before it imports it, so runtime/identity.py runs"),
    "fabric_cli": ("tools/fabric", "cli", None,
                   "the name every loader of cli/ registers it under, by path with cli/ as its search path (grep fabric_cli)"),
    "fabric_lint_rules": ("tools/fabric", "lint_rules", None,
                          "the name lint.py registers its rules package under, by path, before it imports the parts"),
    "jsonschema": (None, None, ("tools/fabric/lint_rules/schema.py",),
                   "third-party, never in the tree: validate_json() falls back to its own check when it is not installed"),
}
# By-path loads whose path the walk cannot compute from constants, __file__ and os.path (a root the caller passes, or
# roots.engine_root() behind FABRIC_ROOT), keyed by the importer and the path's source text (a name's assignment; a
# helper's whole call): the file it lands on in this checkout, which is walked as any load is, and why that file.
BY_PATH_LOADS = {
    ("runtime/identity.py", "os.path.join(FABRIC_ROOT, 'tools', 'fabric', 'workingcopy.py')"):
        ("tools/fabric/workingcopy.py", "FABRIC_ROOT is $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/layout.py", "os.path.join(FABRIC_ROOT, 'runtime', 'identity.py')"):
        ("runtime/identity.py", "FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/layout.py", "os.path.join(FABRIC_ROOT, 'tools', 'fabric', 'workingcopy.py')"):
        ("tools/fabric/workingcopy.py", "FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/lint_rules/schema.py", "os.path.join(root, 'tools', 'fabric', 'routing.py')"):
        ("tools/fabric/routing.py", "availability_findings() judges the tree lint is given, this checkout's when lint "
                                    "judges itself"),
    ("tools/fabric/role.py", "_load('fabric_identity', os.path.join(layout.FABRIC_ROOT, 'runtime', 'identity.py'))"):
        ("runtime/identity.py", "layout.FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/routing.py", "os.path.join(root or FABRIC_ROOT, 'runtime', 'identity.py')"):
        ("runtime/identity.py", "_whose() and local_override_path() take the tree they are given (--fabric), else "
                                "FABRIC_ROOT, roots.engine_root()"),
}
# Edges out of the fence, accepted by name with their reason, and then not followed (j1659).
ACCEPTED_EDGES = {
    ("tools/fabric/review_brief.py", "tools/fabric/github/"):
        "checkpoint() and earlier_reviews() read a PR's reviews through devex-tooling's entry; fencing the "
        "package takes that entry whole, the owner's decision (j1660)",
    ("tools/fabric/review_brief.py", "tools/fabric/gh.py"):
        "earlier_reviews() asks GitHub for the PR's author, and machinery_applies() reads the engine root's origin "
        "as gh parses it (agent-fabric ADR-065 §5 rule 8); follows github/ (j1660)",
    ("tools/fabric/review_mcp/runner.py", "tools/fabric/process.py"):
        "the one owner of process lifetime, which every spawning module calls; follows github/ (j1660)",
    ("tools/fabric/review_mcp/sandbox.py", "tools/fabric/python_pin.py"):
        "CONTRIBUTOR_SUPPLY: a contributor writes it only on a for/ branch this role folds and merges",
}
# The one accepted edge onto a directory: every other entry names a single file, so that accepting an edge never
# accepts its neighbours too (#946 review round 2 §2 item 1).
ACCEPTED_DIRECTORY_EDGES = {("tools/fabric/review_brief.py", "tools/fabric/github/")}
# importlib.import_module and __import__ calls whose name the walk cannot read as a constant, keyed by the importer
# and the argument's source text: the dotted name it imports in this checkout, which is walked as any import is, and
# why that name. None is needed today.
DYNAMIC_IMPORTS: dict[tuple[str, str], tuple[str, str]] = {}
# The calls that execute a file by path, and where their path is: the argument's position and keyword. load_by_path
# (gzcoord/paths.py) and load_package (by_path.py, a directory) are the fabric's own, called across modules.
BY_PATH_LOADERS = {"spec_from_file_location": (1, "location"), "SourceFileLoader": (1, "path"),
                   "load_by_path": (1, "file"), "load_package": (1, "directory"), "run_path": (0, "path_name")}


def case_a_contributor_entry_never_reaches_a_definition() -> None:
    """ADR-018 §5 rule 8: a contributor's entry names a catalogued role, is
    whole, and admits nothing that defines a role — however broad its
    rules are spelled."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "fabric-coordinator"}, {"id": "python-dev"}]}))

        def findings(*entries: dict) -> list[str]:
            write(OP(root, "policies", "authority.json"),
                  json.dumps({"role_definitions": {"role": "fabric-coordinator"}, "contributors": list(entries)}))
            return lint.contributor_findings(root)

        excl = [n for n in (*lint.CONTRIBUTOR_NEVER, *lint.CONTRIBUTOR_SUPPLY) if n.startswith(("tools/", "tests/"))]
        good = {"role": "python-dev", "paths": ["tools/", "tests/"], "excluding": excl}
        for d in ("tools", "tests"):
            os.makedirs(os.path.join(root, d))
        assert findings(good) == [], findings(good)
        got = findings({**good, "paths": good["paths"] + ["runtime/github/"]})
        assert got == ["policies/authority.json: contributors[0] (python-dev): path 'runtime/github/' is not in "
                       "the tree; drop it or say where its files went"], got
        assert findings() == [], "no contributor, nothing to say"
        assert findings({**good, "merges": True}) == [], "a boolean merges is whole"
        got = findings({**good, "merges": "yes"})
        assert any("contributors[0]: not a whole entry" in f for f in got), got
        # A malformed entry beside a whole one of the same role is still
        # judged (review of the merges branch, F4), and a second entry is one.
        got = findings({**good, "merges": True}, {**good, "merges": "yes"})
        assert any("contributors[1] (python-dev): a second entry" in f for f in got), got
        # The order `alone` exists for: the malformed entry first, a whole one
        # after it, where the role's whole entry would have hidden it.
        got = findings({**good, "merges": "yes"}, {**good, "merges": True})
        assert any("contributors[0]: not a whole entry" in f for f in got), got
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/guards/"]})
        assert any("rule 'tools/' reaches tools/fabric/guards/" in f for f in got), got
        # The rule modules lint.py loads are the coordinator's as lint.py is:
        # a contributor entry that reaches them without excluding them is refused.
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/lint_rules/"]})
        assert any("rule 'tools/' reaches tools/fabric/lint_rules/" in f for f in got), got
        assert "tools/fabric/lint_rules/" in lint.CONTRIBUTOR_NEVER
        for loaded in ("tools/fabric/layout.py", "tools/fabric/workingcopy.py", "tools/fabric/adr.py",
                       "tools/fabric/secretstore/lineage.py", "tools/fabric/control/switch_policy.py",
                       "tools/fabric/gzcoord/carrier/roster.py"):
            assert loaded in lint.CONTRIBUTOR_NEVER, f"{loaded} is loaded by lint by path: it is fenced like lint.py"
        # What a guard imports from tools/fabric is fenced as the guard is (roots.py, #575 review §2: the authority
        # guards took their path from it, unfenced; the mechanism checkers commit_hooks.py imports, j1291), and so is
        # what those modules import, or load by path, in turn. The guards put tools/fabric on sys.path, so an import is
        # resolved to the files it executes there: a module, or a package's __init__.py and the submodule a dotted name
        # reaches; a guard's own directory too, where it runs as a script; a relative import against its own package. A
        # name found nowhere the walk knows (not there, not the standard library's, not IMPORT_HOMES) fails, as does a
        # load by path the walk cannot compute and BY_PATH_LOADS does not name, an import_module or __import__ of a name
        # it cannot read and DYNAMIC_IMPORTS does not name, and a loader wrapper's call it cannot tie to the wrapper's
        # module: a skipped edge is a fence walked round (#946 review F1). tools/fabric/cli/ is a package the guards load by path (commit_hooks.py and lint for checks
        # and table, the guard hooks job-copy-guard.py and post-review-shape-guard.py for canonical()): every module in it
        # but fabric.py, the command only bin/fabric runs, is a root of the walk, so a new one, or a new import anywhere
        # in the closure, is hard until listed.
        import collections
        fabric_dir = os.path.join(ROOT, "tools", "fabric")
        guards_dir = os.path.join(fabric_dir, "guards")
        cli_dir = os.path.join(fabric_dir, "cli")
        spec = importlib.util.spec_from_file_location("fabric_contributors_under_test", os.path.join(guards_dir, "contributors.py"))
        contributors = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(contributors)
        stdlib = contributors.stdlib_names()

        def rel_of(path: str) -> str:
            return os.path.relpath(path, ROOT).replace(os.sep, "/")

        def executed(base: str, dotted: str) -> list[str]:
            out, parts = [], dotted.split(".")
            for i in range(1, len(parts) + 1):
                stem = os.path.join(base, *parts[:i])
                out += [f for f in (stem + ".py", os.path.join(stem, "__init__.py")) if os.path.isfile(f)]
            return out

        homes_used, loads_used, dynamic_used = set(), set(), set()

        def absolute(importer: str, dotted: str, where: str) -> list[str]:
            """The files an absolute import of `dotted` in `importer` executes; one found nowhere the walk knows fails."""
            bases = [fabric_dir] + ([guards_dir] if os.path.dirname(importer) == guards_dir else [])
            hits = [fs for fs in (executed(b, dotted) for b in bases) if fs]
            # Found in both, which one runs is sys.path order, and the walk would judge one of two.
            assert len(hits) <= 1, f"{where}: {dotted} is found in both guards/ and tools/fabric/"
            if hits:
                return hits[0]
            top, _, rest = dotted.partition(".")
            if top in IMPORT_HOMES:
                home, name, importers, _ = IMPORT_HOMES[top]
                assert importers is None or rel_of(importer) in importers, \
                    f"{where} imports {dotted}, which IMPORT_HOMES finds only for {importers}"
                homes_used.add(top)
                if not home:
                    return []
                files = executed(os.path.join(ROOT, home), ".".join(p for p in (name, rest) if p))
                # A home the tree no longer has would resolve the import to nothing, and nothing would be followed.
                assert files, f"{where} imports {dotted}, which IMPORT_HOMES finds as {home}/{name}: the tree lacks it"
                return files
            assert top in stdlib, (f"{where} imports {dotted}: no file under tools/fabric/ or beside a guard, no "
                                   "standard-library name and no IMPORT_HOMES entry, so the walk cannot say what runs")
            return []

        def exact(base: str, dotted: str) -> str | None:
            stem = os.path.join(base, *dotted.split("."))
            return next((f for f in (stem + ".py", os.path.join(stem, "__init__.py")) if os.path.isfile(f)), None)

        def module_file(importer: str, dotted: str) -> str | None:
            """The file of the module `dotted` names, as absolute() finds it; "" for a module outside the tree, None
            where `dotted` is no module the walk knows (a name defined in one)."""
            bases = [fabric_dir] + ([guards_dir] if os.path.dirname(importer) == guards_dir else [])
            found = next((f for f in (exact(b, dotted) for b in bases) if f), None)
            top, _, rest = dotted.partition(".")
            if found or top not in IMPORT_HOMES:
                return found or ("" if top in stdlib else None)
            home, name = IMPORT_HOMES[top][:2]
            return exact(os.path.join(ROOT, home), ".".join(p for p in (name, rest) if p)) if home else ""

        def value(e: ast.expr, env: dict) -> str | None:
            """The string `e` computes from constants, the names in `env`, f-strings and os.path, or None."""
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                return e.value
            if isinstance(e, ast.Name):
                return env.get(e.id)
            if isinstance(e, ast.JoinedStr):
                parts = [value(v.value if isinstance(v, ast.FormattedValue) else v, env) for v in e.values]
                return None if None in parts else "".join(parts)
            if isinstance(e, ast.Call) and not e.keywords:
                # realpath read as abspath: the walk names a file as the tree spells it, as `walked` does.
                fn = {"os.path.join": os.path.join, "os.path.dirname": os.path.dirname,
                      "os.path.realpath": os.path.abspath, "os.path.abspath": os.path.abspath}.get(ast.unparse(e.func))
                args = [value(a, env) for a in e.args]
                return fn(*args) if fn and args and None not in args else None
            return None

        def own(scope: ast.AST):
            """The nodes of `scope` but those of the functions and classes nested in it (a lambda's are the scope's)."""
            todo = list(ast.iter_child_nodes(scope))
            while todo:
                n = todo.pop()
                yield n
                if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    todo.extend(ast.iter_child_nodes(n))

        def env_of(scope: ast.AST, outer: dict, bound: dict | None = None) -> dict:
            """`outer` with what `scope` binds: a name one plain assignment binds, to its value; a parameter, to what
            `bound` gives it; any other name the scope binds (a loop variable, a second assignment), to None."""
            env = dict(outer)
            if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = scope.args
                env.update({p.arg: (bound or {}).get(p.arg)
                            for p in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg) if p})
            stores = collections.Counter(n.id for n in own(scope) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
            env.update(dict.fromkeys(stores))
            for n in sorted((n for n in own(scope) if isinstance(n, ast.Assign) and len(n.targets) == 1
                             and isinstance(n.targets[0], ast.Name) and stores[n.targets[0].id] == 1), key=lambda n: n.lineno):
                env[n.targets[0].id] = value(n.value, env)
            return env

        def load_path(call: ast.Call) -> ast.expr | None:
            fn = call.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None
            if name not in BY_PATH_LOADERS:
                return None
            i, kw = BY_PATH_LOADERS[name]
            return call.args[i] if len(call.args) > i else next((k.value for k in call.keywords if k.arg == kw), None)

        def source_of(e: ast.expr, chain: list) -> str:
            """The text a load's path is known by: a name's assignments in the nearest scope that binds it, so that an
            entry names the path, never a variable a second load could share."""
            if isinstance(e, ast.Name):
                for scope in chain:
                    binds = [n.value for n in own(scope) if isinstance(n, ast.Assign) and len(n.targets) == 1
                             and isinstance(n.targets[0], ast.Name) and n.targets[0].id == e.id]
                    if binds:
                        return " | ".join(map(ast.unparse, binds))
            return ast.unparse(e)

        def wrappers_of(tree: ast.Module) -> dict:
            """The module's functions whose loader takes its path from a parameter, with those loader calls, judged at
            their callers: those a call in the module makes, and the fabric's own loaders (BY_PATH_LOADERS). Any other
            is judged where its loader is, as a path the walk cannot compute."""
            local_calls = {c.func.id for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
            out = {}
            for fn in tree.body:
                if isinstance(fn, ast.FunctionDef) and (fn.name in local_calls or fn.name in BY_PATH_LOADERS):
                    params = {p.arg for p in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs)}
                    calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and load_path(c) is not None
                             and any(isinstance(n, ast.Name) and n.id in params for n in ast.walk(load_path(c)))]
                    if calls:
                        out[fn.name] = (fn, calls)
            return out

        parsed, wrapped = {}, {}

        def tree_of(path: str) -> ast.Module:
            if path not in parsed:
                parsed[path] = ast.parse(open(path, encoding="utf-8").read())
            return parsed[path]

        def wrappers_in(path: str) -> dict:
            if path not in wrapped:
                wrapped[path] = wrappers_of(tree_of(path))
            return wrapped[path]

        # Attribute calls not judged as a wrapper's (a receiver no import names or with no one home, a local, self, a
        # call's result, a module outside the tree, or one without that wrapper), by name: one whose name
        # is a wrapper of any walked module is refused once the walks are done, as the walk cannot say whose it is.
        unresolved = []

        def loads_of(path: str, tree: ast.Module, aliases: dict):
            """(line, source text, file or None) for each file `path` executes by path: a loader's call, or the call of
            a wrappers_of, with the call's arguments: one of the module's by its bare name, another module's as an
            attribute of the name `aliases` binds that module to."""
            module_env = env_of(tree, {"__file__": path})
            wrappers = wrappers_in(path)
            inner = {id(c) for _, calls in wrappers.values() for c in calls}

            def called(n: ast.Call, wrapper: tuple, env: dict, home_env: dict):
                fn, calls = wrapper
                params = [p.arg for p in (*fn.args.posonlyargs, *fn.args.args)]
                bound = {**{p: value(a, env) for p, a in zip(params, n.args)},
                         **{k.arg: value(k.value, env) for k in n.keywords if k.arg}}
                callee = env_of(fn, home_env, bound)
                for c in calls:
                    yield n.lineno, ast.unparse(n), value(load_path(c), callee), c

            def visit(scope: ast.AST, env: dict, chain: list):
                for n in own(scope):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        yield from visit(n, env_of(n, env), [n, *chain])
                    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in wrappers:
                        yield from called(n, wrappers[n.func.id], env, module_env)
                    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and load_path(n) is None:
                        home = aliases.get(ast.unparse(n.func.value))
                        if home and n.func.attr in wrappers_in(home):
                            yield from called(n, wrappers_in(home)[n.func.attr], env,
                                              env_of(tree_of(home), {"__file__": home}))
                        else:
                            # Every other attribute call is recorded, whatever its receiver's home: what a home binds a
                            # name to, by def, assignment or import, is more than a parse can settle (#946 F5, round 5),
                            # and only calls named like a wrapper are refused, which a wrapper's rename ends (F4).
                            unresolved.append((f"{rel_of(path)}:{n.lineno}", ast.unparse(n), n.func.attr))
                    elif isinstance(n, ast.Call) and id(n) not in inner and load_path(n) is not None:
                        yield n.lineno, source_of(load_path(n), chain), value(load_path(n), env), n

            for line, text, target, call in visit(tree, module_env, [tree]):
                fn = call.func
                if target is not None and (fn.attr if isinstance(fn, ast.Attribute) else fn.id) == "load_package":
                    target = os.path.join(target, "__init__.py")
                yield line, text, target

        fenced = lambda rel: any(lint._rule_covers(n, rel) for n in lint.CONTRIBUTOR_NEVER)  # noqa: E731
        # An entry lands on the file its path's text ends in, so it cannot claim one its load does not name; a name
        # bound by several assignments is known by all of them, and each must end in it.
        for (who, text), (lands, _) in BY_PATH_LOADS.items():
            for alternative in text.split(" | "):
                joins = [c for c in ast.walk(ast.parse(alternative, mode="eval"))
                         if isinstance(c, ast.Call) and ast.unparse(c.func) == "os.path.join"]
                tail = []
                for a in reversed(joins[-1].args if joins else []):
                    if not (isinstance(a, ast.Constant) and isinstance(a.value, str)):
                        break
                    tail.insert(0, a.value)
                assert tail and lands.endswith("/".join(tail)), \
                    f"BY_PATH_LOADS ({who}, {text}): {alternative} does not land on {lands}"
        # An accepted edge is matched as a rule, so a directory target accepts every file under it.
        broad = {e for e in ACCEPTED_EDGES if not os.path.isfile(os.path.join(ROOT, e[1]))}
        assert broad == ACCEPTED_DIRECTORY_EDGES, (
            f"ACCEPTED_EDGES targets that are no single file: {sorted(broad)}; only {sorted(ACCEPTED_DIRECTORY_EDGES)} "
            "accepts a directory")
        todo = [(f"guards/{g}", os.path.join(guards_dir, g)) for g in sorted(os.listdir(guards_dir)) if g.endswith(".py")]
        todo += [(f"cli/{f} (loaded by path by the guards)", os.path.join(cli_dir, f)) for f in sorted(os.listdir(cli_dir))
                 if f.endswith(".py") and f != "fabric.py"]
        # Lint is a root too: its rules run in its process with tools/fabric on sys.path, so what they import, or load
        # by path (the carrier's roster module, alone), is lint (#941 review §2 item 1).
        rules_dir = os.path.join(fabric_dir, "lint_rules")
        todo += [("lint.py", LINT)]
        todo += [(f"lint_rules/{f}", os.path.join(rules_dir, f)) for f in sorted(os.listdir(rules_dir)) if f.endswith(".py")]
        # The one import in the closure that is not followed, because lint never runs it: memory_check.main()'s
        # --flags mode, the drain's flag phase that sends (memory_flagrun and gzmsg, jobsparts behind it). Pinned to
        # that statement: the same import anywhere else in memory_check.py, on its line too, is followed like any other.
        memory_check_py = os.path.join(fabric_dir, "memory_check.py")
        not_run = set()
        for fn in ast.parse(open(memory_check_py, encoding="utf-8").read()).body:
            if isinstance(fn, ast.FunctionDef) and fn.name == "main":
                for branch in fn.body:
                    if isinstance(branch, ast.If) and ast.unparse(branch.test) == "'--flags' in argv":
                        not_run |= {(n.lineno, n.col_offset) for n in ast.walk(branch) if isinstance(n, ast.Import)
                                    and [a.name for a in n.names] == ["memory_flagrun"]}
        assert len(not_run) == 1, "memory_check.main's --flags branch no longer imports memory_flagrun: re-judge the cut"
        walked = {path for _, path in todo}
        for _, path in todo:
            assert fenced(rel_of(path)), \
                f"{rel_of(path)} is a guard, or in the package guards load by path: CONTRIBUTOR_NEVER does not fence it"

        def no_wrapper(module: str, node: ast.ImportFrom, where: str):
            # Refuses `from module import wrapper`. loads_of judges a wrapper's call by its bare name in its own module
            # and as `module.wrapper(...)` elsewhere; a from-import binds it under a name in another module, whose bare
            # calls neither matches. A fabric loader (BY_PATH_LOADERS) passes: load_path judges it wherever it is called.
            theirs = wrappers_in(module)
            for a in node.names:
                assert a.name not in theirs or a.name in BY_PATH_LOADERS, (
                    f"{where} imports {a.name}(), which loads by path from its parameters in {rel_of(module)}: call "
                    "a loader of its own, or add it to BY_PATH_LOADERS")

        def edges_of(path: str):
            """Each file `path` executes: what its imports run, but the one cut above, and what it loads by path."""
            who = rel_of(path)
            tree = tree_of(path)
            # The name each import binds to the module it names ("" outside the tree), for loads_of's attribute calls.
            # Every home a name is bound to is kept: the map is one per file, so a second binding elsewhere in it would
            # otherwise decide what a call in another scope reaches (#946 F6).
            bindings: dict[str, set] = {}

            def bind(pairs):
                for k, f in pairs:
                    bindings.setdefault(k, set()).add(f)
            for node in ast.walk(tree):
                where = f"{who}:{getattr(node, 'lineno', 0)}"
                if isinstance(node, ast.Call) and (node.func.attr if isinstance(node.func, ast.Attribute)
                                                   else getattr(node.func, "id", None)) in ("import_module", "__import__"):
                    # An import by name is an import: a constant is resolved as one, anything else is named.
                    arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "name"), None)
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and not arg.value.startswith("."):
                        yield from absolute(path, arg.value, where)
                        continue
                    text = ast.unparse(arg) if arg is not None else ast.unparse(node)
                    assert (who, text) in DYNAMIC_IMPORTS, (
                        f"{where} imports {text} by name, which the walk cannot read: import a constant name, or name "
                        "it in DYNAMIC_IMPORTS with the module it imports")
                    dynamic_used.add((who, text))
                    yield from absolute(path, DYNAMIC_IMPORTS[(who, text)][0], where)
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                if path == memory_check_py and isinstance(node, ast.Import) and (node.lineno, node.col_offset) in not_run:
                    continue
                if isinstance(node, ast.Import):
                    for a in node.names:
                        yield from absolute(path, a.name, where)
                        parts = a.name.split(".")
                        bound = {a.asname: a.name} if a.asname else {
                            ".".join(parts[:i]): ".".join(parts[:i]) for i in range(1, len(parts) + 1)}
                        bind((k, f) for k, d in bound.items() if (f := module_file(path, d)) is not None)
                elif node.level:
                    base = os.path.dirname(path)
                    for _ in range(node.level - 1):
                        base = os.path.dirname(base)
                    mod = node.module or ""
                    found = executed(base, mod) if mod else executed(base, "__init__")
                    assert found, f"{where}: the relative import of {'.' * node.level}{mod} executes no file"
                    no_wrapper(found[-1], node, where)
                    yield from found
                    yield from (f for a in node.names for f in executed(base, f"{mod}.{a.name}" if mod else a.name))
                    # A name that is no module is bound too, to None, so it still takes the name's one home away.
                    bind((a.asname or a.name, exact(base, f"{mod}.{a.name}" if mod else a.name) or None)
                         for a in node.names)
                else:
                    found = absolute(path, node.module, where)
                    if found:
                        no_wrapper(found[-1], node, where)
                    yield from found
                    yield from (f for a in node.names for f in absolute(path, f"{node.module}.{a.name}", where))
                    bind((a.asname or a.name, module_file(path, f"{node.module}.{a.name}")) for a in node.names)
            # A name bound to two homes, or also assigned or a parameter somewhere in the file, has no one home: it is
            # left out, so a wrapper's name called on it is unknown and refused, never judged against the wrong module.
            local = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            local |= {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments)
                      for a in (*n.posonlyargs, *n.args, *n.kwonlyargs, n.vararg, n.kwarg) if a is not None}
            # And what a statement binds by a string field, not a Name: def, class, except, match (#946 F6, round 5).
            local |= {n.name for n in ast.walk(tree)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler,
                                        ast.MatchAs, ast.MatchStar)) and n.name}
            local |= {n.rest for n in ast.walk(tree) if isinstance(n, ast.MatchMapping) and n.rest}
            if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
                bindings.clear()  # a star import binds names no parse can list: no alias has one home
            aliases = {k: f for k, fs in bindings.items() if len(fs) == 1 and k not in local and (f := next(iter(fs))) is not None}
            for line, text, target in loads_of(path, tree, aliases):
                if target is None:
                    assert (who, text) in BY_PATH_LOADS, (
                        f"{who}:{line} loads {text} by path, which the walk cannot compute: build it from constants and "
                        "__file__, or name it in BY_PATH_LOADS with the file it lands on")
                    loads_used.add((who, text))
                    target = os.path.join(ROOT, BY_PATH_LOADS[(who, text)][0])
                assert os.path.isfile(target), f"{who}:{line} loads {text} by path, and {rel_of(target)} is no file"
                yield os.path.normpath(target)

        while todo:
            who, path = todo.pop()
            for f in edges_of(path):
                rel = rel_of(f)
                assert fenced(rel), f"{who} imports or loads {rel}, which CONTRIBUTOR_NEVER does not fence"
                if f not in walked:
                    walked.add(f)
                    todo.append((rel, f))
        assert os.path.join(cli_dir, "table.py") in walked and os.path.join(fabric_dir, "agent_text.py") in walked, walked
        for reached in ("memory_check.py", "agentd_unit.py", os.path.join("assembler", "links.py"),
                        os.path.join("gzcoord", "carrier", "roster.py")):
            assert os.path.join(fabric_dir, reached) in walked, f"lint's walk never reached {reached}"
        assert os.path.join(fabric_dir, "memory_flagrun.py") not in walked, "the --flags cut was not applied"
        assert not fenced("tools/fabric/cli/fabric.py"), "no guard loads cli/fabric.py: it stays a contributor's"
        # Every fenced module under tools/fabric is a root as well (j1659): what a fenced module imports runs in its
        # process, so a fence that stops at the file is a fence a contributor walks round. Unlike the guards' and lint's
        # walk above, an edge out of the fence may be accepted here, in ACCEPTED_EDGES by name and with its reason, and
        # is then not followed; an entry no import still makes is stale and fails, so a justification cannot outlive
        # its edge.
        roots = sorted(path for dp, _, fs in os.walk(fabric_dir) for path in (os.path.join(dp, f) for f in fs)
                       if path.endswith(".py") and fenced(rel_of(path)))
        assert LINT in roots and os.path.join(fabric_dir, "review_brief.py") in roots, "the fenced roots were not found"
        used, seen, todo = set(), set(roots), list(roots)
        while todo:
            path = todo.pop()
            who = rel_of(path)
            for f in edges_of(path):
                rel = rel_of(f)
                if fenced(rel):
                    if f not in seen:
                        seen.add(f)
                        todo.append(f)
                    continue
                edge = [e for e in ACCEPTED_EDGES if e[0] == who and lint._rule_covers(e[1], rel)]
                assert edge, f"{who}, fenced, imports or loads {rel}, which CONTRIBUTOR_NEVER does not fence: fence it or accept the edge"
                used.update(edge)
        assert used == set(ACCEPTED_EDGES), f"accepted edges no import makes any more: {set(ACCEPTED_EDGES) - used}"
        assert homes_used == set(IMPORT_HOMES), f"IMPORT_HOMES entries no import uses any more: {set(IMPORT_HOMES) - homes_used}"
        assert loads_used == set(BY_PATH_LOADS), f"BY_PATH_LOADS entries no load makes any more: {set(BY_PATH_LOADS) - loads_used}"
        assert dynamic_used == set(DYNAMIC_IMPORTS), \
            f"DYNAMIC_IMPORTS entries no import makes any more: {set(DYNAMIC_IMPORTS) - dynamic_used}"
        names = {}
        for f in sorted(walked | seen):
            for n in set(wrappers_in(f)) - set(BY_PATH_LOADERS):
                names.setdefault(n, []).append(rel_of(f))
        hidden = {}
        for where, text, attr in unresolved:
            if attr in names:
                hidden.setdefault(attr, set()).add((where, text))
        # By wrapper name, with the modules that define it first: a name a common method shares (json.load beside a
        # wrapper named load) is answered by renaming that wrapper, which the message has to name (#946 F4, round 6).
        assert not hidden, "; ".join(
            f"{attr}() is a loader wrapper in {', '.join(names[attr])}, and {len(calls)} call(s) of that name are on a "
            f"receiver the walk does not follow to one of its defs (a module outside the tree, one without the wrapper, "
            f"or a name with no one home), so it cannot say what they load: {sorted(calls)[:5]}"
            f"{' …' if len(calls) > 5 else ''}; call the wrapper on the module an import binds, or rename it in "
            f"{', '.join(names[attr])} if those calls are another method of that name"
            for attr, calls in sorted(hidden.items()))
        # And the exception list each fenced checker reads as data, the path its POLICY names (roots_bypass.json was
        # missed by a hand-kept list). A fenced module that is gone is said, never skipped: its POLICY would drop out.
        policies = set()
        for rel in (n for n in lint.CONTRIBUTOR_NEVER if n.startswith("tools/fabric/") and n.endswith(".py")):
            assert os.path.exists(os.path.join(ROOT, rel)), f"{rel}: CONTRIBUTOR_NEVER names a module the tree lacks"
            for node in ast.parse(open(os.path.join(ROOT, rel), encoding="utf-8").read()).body:
                if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "POLICY" for t in node.targets)
                        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                    policies.add(node.value.value)
        assert "tools/fabric/roots_bypass.json" in policies and "tools/fabric/command-names.json" in policies, policies
        for p in sorted(policies):
            assert any(lint._rule_covers(n, p) for n in lint.CONTRIBUTOR_NEVER), \
                f"{p} is the exception list a fenced checker reads: CONTRIBUTOR_NEVER does not fence it"
        # The supply tier carves nothing hard out: no supply rule sits above
        # a never-rule, and what the guards load or the managed settings run
        # is in no supply rule (hook_entry.py GUARDS, hook_jq, the seal).
        for s in lint.CONTRIBUTOR_SUPPLY:
            assert not (s.endswith("/") and any(n.startswith(s) for n in lint.CONTRIBUTOR_NEVER)), s
            assert s not in lint.CONTRIBUTOR_NEVER, f"{s} is in both tiers"
        hooks = os.path.join(ROOT, "runtime", "claude-code", "hooks")
        entry_spec = importlib.util.spec_from_file_location(
            "fabric_hook_entry_under_test", os.path.join(ROOT, "runtime", "claude-code", "managed", "hook_entry.py"))
        hook_entry = importlib.util.module_from_spec(entry_spec)
        entry_spec.loader.exec_module(hook_entry)
        hard = [m for m, _, _ in hook_entry.GUARDS.values()] + [
            "runtime/claude-code/hooks/hook_jq.py", "runtime/claude-code/hooks/session-seal.py"]
        hard += [f"runtime/claude-code/hooks/{h}" for h in os.listdir(hooks) if "guard" in h or "fence" in h]
        # And every sibling a hard hook loads by path, as the hook runs it (#941 review §2 item 2: inbox-pipe-guard.py
        # and self-kill-guard.py run inbox-watch.py for canonical_module() and NODE_SHIM). A sibling is named by a
        # string in the hook's source, with or without its .py (inbox-pipe-guard.py appends it): any string that names
        # a file beside it counts, walked until nothing new is named.
        siblings = {f for f in os.listdir(hooks) if os.path.isfile(os.path.join(hooks, f))}
        pending = [h for h in hard if h.startswith("runtime/claude-code/hooks/") and h.endswith(".py")]
        while pending:
            src = open(os.path.join(ROOT, pending.pop()), encoding="utf-8").read()
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for name in (node.value, node.value + ".py"):
                        rel = f"runtime/claude-code/hooks/{name}"
                        if name in siblings and name.endswith(".py") and rel not in hard:
                            hard.append(rel)
                            pending.append(rel)
        assert "runtime/claude-code/hooks/inbox-watch.py" in hard, "inbox-pipe-guard.py loads inbox-watch.py by path"
        for h in hard:
            assert not any(lint._rule_covers(s, h) for s in lint.CONTRIBUTOR_SUPPLY), f"{h} is a guard: hard"
        for s in lint.CONTRIBUTOR_SUPPLY:
            assert os.path.exists(os.path.join(ROOT, s)), f"{s}: a supply rule names a path the tree lacks"
        got = findings({**good, "paths": good["paths"] + ["policies/"]})
        assert any("rule 'policies/' reaches policies/" in f for f in got), got
        # Step B's operator/ twin of the never-list: without it a contributor claiming the moved
        # files passes as reaching nothing fenced.
        os.makedirs(os.path.join(root, "operator", "policies"), exist_ok=True)
        got = findings({**good, "paths": good["paths"] + ["operator/policies/"]})
        assert any("rule 'operator/policies/' reaches operator/policies/" in f for f in got), got
        # Each never-list instance tree has its operator/ twin since step B (#692 F8): a twin dropped would let a
        # contributor entry reach the moved definitions with no finding.
        for moved in ("identities/", "routing/", "policies/", "docs/adr/", "memory/"):
            assert moved in lint.CONTRIBUTOR_NEVER and "operator/" + moved in lint.CONTRIBUTOR_NEVER, moved
        # The carrier's pin and roster and GitHub's host keys: held by lint,
        # not only by the entry's own exclusions (review of #376, §2).
        host_keys = ("runtime/provisioning/github-host-keys", "runtime/provisioning/github-host-keys.fingerprints")
        for pinned_set in (lint.CARRIER_FENCE, host_keys):
            parent = os.path.dirname(pinned_set[0])
            os.makedirs(os.path.join(root, parent), exist_ok=True)
            fenced = {**good, "paths": good["paths"] + [parent + "/"], "excluding": excl + list(pinned_set)}
            assert findings(fenced) == [], findings(fenced)
            for pinned in pinned_set:
                got = findings({**fenced, "excluding": [e for e in fenced["excluding"] if e != pinned]})
                assert got == [f"policies/authority.json: contributors[0] (python-dev): rule '{parent}/' reaches "
                               f"{pinned}, which defines what a role is or enforces the fence (ADR-018 §5 rule 8)"], got
        # Review of #75: rules narrower than any sample file, each one a
        # definition or a guard.
        for narrow in ("identities/roles/python-dev/", "identities/roles/python-dev/charter.md",
                       "policies/githooks/commit-msg", "tools/fabric/guards/common.py",
                       "tools/fabric/lint_rules/", "tools/fabric/lint_rules/docs.py",
                       "identities/roles/catalog.json", "routing/effort.json",
                       # Re-review of #75: what registers the hooks, the
                       # workspace prompt, the suite runner.
                       "runtime/claude-code/workspace/settings.json", "runtime/claude-code/workspace/CLAUDE.md",
                       "runtime/claude-code/", "tests/run.py", "tools/fabric/review_brief.py",
                       "bin/fabric-review"):
            got = findings({**good, "paths": [narrow]})
            assert any(f"rule {narrow!r} reaches" in f for f in got), (narrow, got)
        got = findings({**good, "excluding": excl + ["tools/fabric/guards/x.py"],
                        "paths": ["tools/"]})
        assert not any("reaches tools/fabric/guards/" in f for f in got), "an exclusion covering the prefix suffices"
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/guards/"] + ["tools/fabric/guards/x.py"]})
        assert any("reaches tools/fabric/guards/" in f for f in got), "an exclusion of one file under it does not"
        got = findings({**good, "paths": [""]})
        assert any("not a whole entry" in f for f in got), got
        # The supply tier (A 2026-11-07): a `paths` rule above a supply path
        # must exclude it, one inside is told to name it under `supplies`,
        # and a `supplies` rule outside the tier is refused.
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/bootstrap.py"]})
        assert any("rule 'tools/' reaches tools/fabric/bootstrap.py, a supply path" in f for f in got), got
        # …and is never told it reached the fence (review of #501, F1).
        assert not any("bootstrap.py" in f and "enforces the fence" in f for f in got), got
        got = findings({**good, "paths": good["paths"] + ["tools/fabric/bootstrap.py"]})
        assert any("name it under `supplies`" in f for f in got), got
        write(os.path.join(root, "tools", "fabric", "bootstrap.py"), "")
        write(os.path.join(root, "runtime", "claude-code", "hooks", "statusline.sh"), "")
        supplying = {**good, "supplies": ["tools/fabric/bootstrap.py", "runtime/claude-code/hooks/statusline.sh"]}
        assert findings(supplying) == [], findings(supplying)
        for outside_tier in ("tools/fabric/guards/common.py", "runtime/claude-code/hooks/review-fence.py",
                             "runtime/claude-code/hooks/", "tools/fabric/"):
            got = findings({**supplying, "supplies": [outside_tier]})
            assert any(f"supplies rule {outside_tier!r} is outside the supply tier" in f for f in got), (outside_tier, got)
        got = findings({**good, "supplies": "tools/fabric/bootstrap.py"})
        assert any("not a whole entry" in f for f in got), got
        got = findings({**good, "role": ["python-dev"]})
        assert any("not a whole entry" in f for f in got), got
        got = findings({**good, "role": "web-dev"})
        assert any("not in identities/roles/catalog.json" in f for f in got), got
        got = findings({**good, "role": "fabric-coordinator"})
        assert any("the owner role needs no entry" in f for f in got), got
        write(OP(root, "identities", "roles", "catalog.json"), "{")
        got = findings(good)
        assert any("catalog.json: unreadable" in f for f in got), got
        write(OP(root, "policies", "authority.json"), json.dumps({"contributors": {"role": "x"}}))
        assert lint.contributor_findings(root) == ["policies/authority.json: `contributors` is not a list"]


def case_no_tracked_path_shadows_a_fenced_or_stdlib_module() -> None:
    """ADR-018 §5 rule 8 (review of #941, §2 item 1): tracked bytecode anywhere, or a tracked path Python would
    import in place of a fenced module of CONTRIBUTOR_NEVER, or of the standard library's at a directory fenced code
    puts first, is a finding, judged from the listing alone, one per path; the fabric's own tree has none."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    planted = {
        "tools/fabric/cli/checks/__init__.py": "in place of tools/fabric/cli/checks.py",
        "tools/fabric/agent_text/__init__.py": "in place of tools/fabric/agent_text.py",
        "tools/fabric/hidden_unicode.cpython-314-x86_64-linux-gnu.so": "in place of tools/fabric/hidden_unicode.py",
        "tools/fabric/ast.py": "standard library",
        "tools/fabric/guards/json/__init__.py": "standard library",
        "tests/os.pyc": "bytecode",
        "tools/fabric/cli/__pycache__/checks.cpython-314.pyc": "bytecode",
        "runtime/deep/x.pyc": "bytecode",
    }
    near = ("tools/fabric/agent_text.py", "tools/fabric/roots_bypass.json", "tools/fabric/control/queue.py",
            "tools/fabric/agent_text_helpers.py", "tools/fabric/ast/notes.md", "operator/policies/authority.json",
            "runtime/deep/x.pyo", "tools/__pycache__/notes.txt")
    with tempfile.TemporaryDirectory() as root:
        for p in (*planted, *near):
            write(os.path.join(root, p), "x\n")
        subprocess.run(["git", "-C", root, "init", "-q"], check=True, env=git_env())
        subprocess.run(["git", "-C", root, "add", "-A", "-f"], check=True, env=git_env())
        got = lint.import_shadow_findings(root)
        for p, said in planted.items():
            assert any(f.startswith(f"{p}: ") and said in f for f in got), (p, got)
        assert len(got) == len(planted), got
    got = lint.import_shadow_findings(ROOT)
    assert got == [], got


def main() -> int:
    cases = [
        case_this_file_is_fenced,
        case_the_engine_lists_stay_fenced,
        case_a_contributor_entry_never_reaches_a_definition,
        case_no_tracked_path_shadows_a_fenced_or_stdlib_module,
    ]
    failures = 0
    for case in cases:
        try:
            case()
            print(f"  ok   {case.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {case.__name__}: {exc}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
