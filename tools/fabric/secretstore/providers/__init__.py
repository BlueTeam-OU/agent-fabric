"""tools/fabric/secretstore/providers/ — the provider seam of docs/split/sealed-handoffs.md ("The provider seam").

CONTRACT
  module    one file per provider, keyed by the grant policy's `provider`, which is read as [a-z][a-z0-9_]* and as
            nothing else: never a path, a dotted name or a package. `load(key)` imports that file and no other.
  surface   mint(scope, expires) -> (token_id, value)   scope a tuple of text, expires an aware UTC datetime; value `bytes`
            revoke(token_id)                            a token minted here
            widen(token_id, permissions)                add `permissions` (a tuple of text) to a token in place
            narrow(token_id, permissions)               take them off again
            carries_expiry                              True when the token itself expires at `expires` at the provider
            Each call reads the minting key from the granter's own store in the same process. Each returns or raises; a
            raise is "not confirmed" to the seal (ADR-076 rule 1) and to the sweep (rule 7), which then leave the record
            open. The value never reaches `str`, a log, an argument or a file before the seal.
  refusal   a key that is not a module key, no such module, a module that cannot be imported, or one lacking a part of
            the surface: a StoreError naming the key and the part, so a policy that names a provider this engine does
            not carry is refused before any mint."""
from __future__ import annotations

import importlib
from types import ModuleType

from ..core import PROVIDER_RE, StoreError

SURFACE = ("mint", "revoke", "widen", "narrow")


def load(key: str) -> ModuleType:
    if not isinstance(key, str) or not PROVIDER_RE.fullmatch(key):
        raise StoreError(f"provider {key!r} is not a module key ([a-z][a-z0-9_]*)")
    target = f"{__name__}.{key}"
    try:
        module = importlib.import_module(target)
    except ModuleNotFoundError as e:
        if e.name == target:
            raise StoreError(f"no provider {key!r}: this engine has no {target.replace('.', '/')}.py") from None
        raise StoreError(f"provider {key!r} cannot be imported: {e}") from None
    except Exception as e:  # noqa: BLE001 — any failure of a provider's own import is the provider's, said once
        raise StoreError(f"provider {key!r} cannot be imported: {type(e).__name__}: {e}") from None
    lacking = [name for name in SURFACE if not callable(getattr(module, name, None))]
    if lacking:
        raise StoreError(f"provider {key!r} lacks {', '.join(lacking)}")
    if not isinstance(getattr(module, "carries_expiry", None), bool):
        raise StoreError(f"provider {key!r} lacks carries_expiry, a bool")
    return module
