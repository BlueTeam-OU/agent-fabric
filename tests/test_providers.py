#!/usr/bin/env python3
"""The provider seam (docs/split/sealed-handoffs.md, "The provider seam"): secretstore/providers/__init__.py.

`load(key)` imports one module of the providers package, named by the policy's key and by nothing else: a key that is
not [a-z][a-z0-9_]* (a path, a dotted name, a capital) is refused before an import is tried; a module that is not there,
one that fails to import, and one missing a part of the surface (mint, revoke, widen, narrow, a bool carries_expiry)
are each a StoreError naming the key and the part.

Mutations each case fails on: the key pattern dropped (the key cases, which would import `os` or climb), a missing
module let through as an ImportError (the missing case), the surface check dropped (the lacking cases), carries_expiry
accepted as any truthy value (the non-bool case), an import failure of the provider's own taken for "no provider" (the
broken-import case names the cause).

Modules are written into a scratch directory added to the package's path, and removed with it. Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
from secretstore import providers  # noqa: E402
from secretstore.core import StoreError  # noqa: E402

GOOD = """carries_expiry = True
def mint(scope, expires): return "tok", b"value"
def revoke(token_id): pass
def widen(token_id, permissions): pass
def narrow(token_id, permissions): pass
"""
MODULES = {
    "fake_good": GOOD,
    "fake_no_narrow": GOOD.replace("def narrow(token_id, permissions): pass\n", ""),
    "fake_not_callable": GOOD.replace("def revoke(token_id): pass\n", "revoke = 1\n"),
    "fake_no_expiry_flag": GOOD.replace("carries_expiry = True\n", ""),
    "fake_expiry_truthy": GOOD.replace("carries_expiry = True", "carries_expiry = 1"),
    "fake_broken_import": "import a_module_that_is_not_there_anywhere\n" + GOOD,
    "fake_raises": "raise RuntimeError('boom')\n",
}


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:500]}"))
        fails += not good

    def refuses(label: str, key: str, says: str) -> None:
        try:
            providers.load(key)
        except StoreError as e:
            check(label, says in str(e), e)
        else:
            check(label, False, "loaded")

    with tempfile.TemporaryDirectory() as tmp:
        for name, body in MODULES.items():
            with open(os.path.join(tmp, f"{name}.py"), "w") as fh:
                fh.write(body)
        providers.__path__.append(tmp)
        try:
            mod = providers.load("fake_good")
            check("a module with the whole surface loads", mod.carries_expiry is True and mod.mint((), None) == ("tok", b"value"))
            refuses("a module lacking narrow is refused", "fake_no_narrow", "lacks narrow")
            refuses("a surface part that is not callable is refused", "fake_not_callable", "lacks revoke")
            refuses("a module with no carries_expiry is refused", "fake_no_expiry_flag", "carries_expiry")
            refuses("a carries_expiry that is not a bool is refused", "fake_expiry_truthy", "carries_expiry")
            refuses("a provider whose own import fails says why, not `no provider`", "fake_broken_import",
                    "a_module_that_is_not_there_anywhere")
            refuses("a provider that raises on import is the provider's, said once", "fake_raises", "RuntimeError")
            refuses("a key with no module says this engine has none", "fake_absent", "no provider 'fake_absent'")
            for bad in ("", "Fake", "fake.good", "fake/good", "../fake_good", "fake-good", "1fake", "os", " fake_good"):
                if bad == "os":
                    # A valid key that names no provider module: the package's own namespace is all that is imported.
                    refuses("a module key outside the package is not imported", bad, "no provider 'os'")
                else:
                    refuses(f"the key {bad!r} is refused before any import", bad, "not a module key")
            check("a non-string key is refused", _raises(lambda: providers.load(None)))
        finally:
            providers.__path__.remove(tmp)
            for name in MODULES:
                sys.modules.pop(f"secretstore.providers.{name}", None)
    return 1 if fails else 0


def _raises(fn) -> bool:
    try:
        fn()
    except StoreError:
        return True
    return False


if __name__ == "__main__":
    sys.exit(main())
