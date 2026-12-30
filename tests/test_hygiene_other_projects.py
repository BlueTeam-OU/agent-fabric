#!/usr/bin/env python3
"""A project's hygiene list "other_projects" (layout.load_hygiene_patterns): the names of every other registered project,
derived from the projects registry, withheld from the listing project's own slices. Synthetic registry, invented ids
(this repository is public, and the engine's hygiene lint refuses a managed project's name). Plain script: prints
ok/FAIL, exit 1 on any failure.
Kills: deriving the names from ids alone (a repository, moved_from or renamed_from name passes); dropping `allow`; an
exempt project's shared name withheld; shortest-first order (a dotted name loses its head and keeps its tail); the
listing project's own dotted name rewritten through a sibling id that begins it; the entry in the strictest set, in
another project's view or through carried_from; any of the refusals; reading the registry when no list asks."""
from __future__ import annotations

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import layout  # noqa: E402
import roots  # noqa: E402
from lint_rules.docs import OPERATOR_PROJECT_ID as DOCS_OPERATOR_ID  # noqa: E402

OWN = "alpha"
LABEL = layout.OTHER_PROJECTS_LABEL
REFER = layout.OTHER_PROJECTS_REFER_AS
REGISTRY = {"version": 1, "projects": {
    OWN: {"remotes": ["git@github.example:org/alpha-app.git"], "client": "acme"},
    # Two clients' settings projects sharing a repository name under different owners: the listing project's own
    # client's is exempt with its names, the other client's id is still withheld.
    "acme-settings": {"remotes": ["https://github.example/AcmeOrg/x-settings.git"]},
    "zenith-settings": {"remotes": ["git@github.example:zenithorg/x-settings.git"], "client": "zenith"},
    "alpha.docs": {"remotes": ["https://github.example/org/alpha-docs-site"]},
    "beta": {"remotes": ["https://git.example/org/beta-svc.git"], "renamed_from": ["betaold"]},
    "gamma": {"remotes": ["git@git.example:org/gamma.git"], "moved_from": ["git@git.example:old/gamma-legacy.git"]},
    "delta": {"remotes": ["https://git.example/org/delta-core/"]},
    # A fork whose repository shares the listing project's repository name, and one that shares the fabric's: the
    # name is the exempt project's own as well, so it is never withheld; the fork's id still is.
    "omega": {"remotes": ["https://git.example/fork/alpha-app"]},
    "sigma": {"remotes": ["https://git.example/fork/agent-fabric.git"]},
    layout.FABRIC_PROJECT_ID: {"remotes": ["https://github.example/org/agent-fabric.git"]},
    layout.OPERATOR_PROJECT_ID: {"remotes": ["https://github.example/org/operator-data.git"]},
}}
CLIENTS = {"version": 1, "clients": {"acme": {"settings_repo": "acmeorg/x-settings"},
                                     "zenith": {"settings_repo": "zenithorg/x-settings"}}}
WITHHELD = ["alpha.docs", "alpha-docs-site", "beta", "beta-svc", "betaold", "gamma", "gamma-legacy", "delta",
            "delta-core", "omega", "sigma", "BETA", "Gamma-Legacy", "zenith-settings"]
KEPT = [OWN, "alpha-app", layout.FABRIC_PROJECT_ID, layout.OPERATOR_PROJECT_ID, "operator-data",
        "acme-settings", "x-settings",
        # Only whole tokens: a name inside a longer word is not the name.
        "betamax", "subgamma", "gamma2", "deltacore",
        # "_" joins a token, as it does to \b: an identifier or a path segment that contains a name is code.
        "beta_client", "gtfs_beta", "tools/gtfs_gamma/feed.py", "DELTA_CORE_URL"]


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    tmp = tempfile.mkdtemp(prefix="hygiene-other-projects-")
    operator = os.path.join(tmp, "operator")
    registry = roots.projects_registry(root=operator)
    os.makedirs(os.path.dirname(registry))
    wc = {pid: os.path.join(tmp, pid) for pid in (OWN, "alpha.docs", "beta")}
    saved = (dict(layout._WORKING_COPIES), os.environ.get(roots.ENV_OPERATOR), layout.HYGIENE_GENERIC)

    def write(path: str, doc: object) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(doc if isinstance(doc, str) else json.dumps(doc))

    def hyg(pid: str, doc: dict) -> None:
        write(os.path.join(wc[pid], ".agent-fabric", "hygiene.json"), doc)

    def derived(**kw) -> list[tuple]:
        return [t for t in layout.load_hygiene_patterns([OWN, "alpha.docs", "beta"], **kw)
                if t[1] in (LABEL, "sibling")]

    def screen(text: str, triples: list[tuple]) -> str:
        for pattern, _label, refer in triples:
            text = pattern.sub(refer, text)
        return text

    def refused(said: str, doc: dict | None = None, *, fabric: dict | None = None, generic: dict | None = None) -> None:
        hyg(OWN, doc if doc is not None else {"patterns": []})
        policy = roots.policy("hygiene.json", root=operator)
        if fabric is not None:
            write(policy, fabric)
        if generic is not None:
            layout.HYGIENE_GENERIC = os.path.join(tmp, "generic.json")
            write(layout.HYGIENE_GENERIC, generic)
        try:
            for view in (None, OWN, "beta"):
                try:
                    layout.load_hygiene_patterns([OWN], for_project=view)
                except layout.HygieneError as exc:
                    check(f"refused ({said}) in view {view!r}", said in str(exc))
                else:
                    check(f"refused ({said}) in view {view!r}: accepted", False)
        finally:
            if os.path.lexists(policy):
                os.remove(policy)
            layout.HYGIENE_GENERIC = saved[2]

    try:
        os.environ[roots.ENV_OPERATOR] = operator
        for pid, path in wc.items():
            layout.set_working_copy(pid, path)
        check("layout's operator id is the one lint exempts", layout.OPERATOR_PROJECT_ID == DOCS_OPERATOR_ID)

        # No key: the registry is never asked, so its absence changes nothing, and the key changes nothing in a view it
        # does not hold in.
        plain = {"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city"}]}
        hyg(OWN, plain)
        views = [{}, {"for_project": OWN}, {"for_project": "beta"}, {"for_project": "beta", "carried_from": OWN}]
        shape = lambda **kw: [(p.pattern, p.flags, label, refer) for p, label, refer in layout.load_hygiene_patterns([OWN], **kw)]
        before = [shape(**v) for v in views]
        write(registry, REGISTRY)
        clients = roots.clients_registry(root=operator)
        write(clients, CLIENTS)
        check("no key: the same entries in every view with a registry as without one", [shape(**v) for v in views] == before)
        hyg(OWN, {**plain, "other_projects": {}})
        check("the key: the same entries as without it in the strictest set, another project's view, carried_from",
              [shape(**v) for v in views[:1] + views[2:]] == before[:1] + before[2:])
        check("the key: one entry more in the listing project's own view", len(shape(**views[1])) == len(before[1]) + 1)

        own = derived(for_project=OWN)
        check("one derived entry, default label and refer_as", [(t[1], t[2]) for t in own] == [(LABEL, REFER)])
        for name in WITHHELD:
            check(f"own slices withhold {name!r}", screen(f"see {name}.", own) == f"see {REFER}.")
        for name in KEPT:
            check(f"own slices keep {name!r}", screen(f"see {name}.", own) == f"see {name}.")
        # Longest first: the dotted id and the hyphenated repository are withheld whole, not as "<refer>.docs".
        check("a dotted name is withheld whole", screen("ship alpha.docs and alpha-docs-site", own)
              == f"ship {REFER} and {REFER}")
        # No settings project of its own found (no clients file, no entry, a null settings_repo): nothing extra exempt.
        for doc in (None, {"clients": {}}, {"clients": {"acme": {"settings_repo": None}}}):
            if doc is None:
                os.remove(clients)
            else:
                write(clients, doc)
            bare = derived(for_project=OWN)
            check(f"clients {doc}: the own settings project withheld",
                  screen("acme-settings x-settings", bare) == f"{REFER} {REFER}")
        write(clients, CLIENTS)
        check("not via another view: the strictest set", derived() == [])
        check("not via another view: another project's", derived(for_project="beta") == [])
        check("not via carried_from", derived(for_project="beta", carried_from=OWN) == [])
        check("not via another view: the fabric's", derived(for_project=layout.FABRIC_PROJECT_ID) == [])

        # allow: every name of the allowed project kept, the others still withheld; label and refer_as are the list's.
        hyg(OWN, {"patterns": [], "other_projects": {"allow": ["gamma", "beta"], "label": "sibling", "refer_as": "a sibling"}})
        own = derived(for_project=OWN)
        check("a list's label and refer_as", [(t[1], t[2]) for t in own] == [("sibling", "a sibling")])
        for name in ("gamma", "gamma-legacy", "beta", "beta-svc", "betaold"):
            check(f"allowed project's {name!r} kept", screen(f"see {name}.", own) == f"see {name}.")
        check("an unallowed project still withheld", screen("see delta-core.", own) == "see a sibling.")

        # The listing project's own dotted name, which a sibling's shorter id begins: its own name stays whole while
        # the sibling's id alone is still withheld.
        hyg("alpha.docs", {"patterns": [], "other_projects": {}})
        hyg(OWN, {"patterns": []})
        docs = derived(for_project="alpha.docs")
        check("own dotted name kept", screen("alpha.docs and alpha-docs-site and ALPHA.DOCS", docs)
              == "alpha.docs and alpha-docs-site and ALPHA.DOCS")
        check("a sibling id that begins it is withheld alone", screen("alpha ships alpha-app; alpha.", docs)
              == f"{REFER} ships {REFER}; {REFER}.")
        hyg("alpha.docs", {"patterns": []})

        # Nothing left to withhold: no entry rather than an empty alternation, which would match everywhere.
        write(registry, {"projects": {OWN: {}, layout.FABRIC_PROJECT_ID: {}}})
        hyg(OWN, {"patterns": [], "other_projects": {}})
        check("no other project: no entry", derived(for_project=OWN) == [])
        write(registry, REGISTRY)

        refused("is not an object", {"patterns": [], "other_projects": ["beta"]})
        refused("has keys this does not read: scope", {"patterns": [], "other_projects": {"scope": "own"}})
        for bad in ("beta", [""], [" "], [1]):
            refused("allow is not a list of non-empty strings", {"patterns": [], "other_projects": {"allow": bad}})
        refused("allow names 'gama'", {"patterns": [], "other_projects": {"allow": ["gama"]}})
        refused("allow names 'betaold'", {"patterns": [], "other_projects": {"allow": ["betaold"]}})
        for key in ("label", "refer_as"):
            refused(f"{key} is not a string", {"patterns": [], "other_projects": {key: 1}})
        refused("other_projects belongs in a project's list", fabric={"patterns": [], "other_projects": {}})
        with open(saved[2], encoding="utf-8") as fh:
            generic = json.load(fh)
        refused("other_projects belongs in a project's list", generic={**generic, "other_projects": {}})
        asking = {"patterns": [], "other_projects": {}}
        os.remove(registry)
        refused("needs the projects registry, which cannot be read", asking)
        write(registry, "{not json")
        refused("needs the projects registry, which does not parse", asking)
        write(registry, {"projects": []})
        refused("has no \"projects\" object of objects", asking)
        write(registry, {"projects": {"beta": "x"}})
        refused("has no \"projects\" object of objects", asking)
        for field, value in (("renamed_from", "bxa"), ("remotes", "https://git.example/org/beta.git"), ("moved_from", {})):
            write(registry, {"projects": {**REGISTRY["projects"], "beta": {field: value}}})
            refused(f"gives 'beta' a {field} that is not a list", asking)
        os.remove(registry)
        hyg(OWN, plain)
        check("no key and no registry: loads", shape(for_project=OWN) == before[1])
    finally:
        layout._WORKING_COPIES.clear()
        layout._WORKING_COPIES.update(saved[0])
        if saved[1] is None:
            os.environ.pop(roots.ENV_OPERATOR, None)
        else:
            os.environ[roots.ENV_OPERATOR] = saved[1]
        layout.HYGIENE_GENERIC = saved[2]
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    print("test_hygiene_other_projects:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
