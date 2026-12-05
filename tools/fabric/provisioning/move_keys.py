"""tools/fabric/provisioning/move_keys.py — the agent's key in a move (agent-fabric
ADR-038 rule 4: "a login moved with its home keeps its key"; ADR-064 rule 1: carried,
not rotated). A key is read as `gpg --with-colons` lists it; the committed public key
(identities/keys/<id>.asc) is what the carried one must equal.

Nothing here touches a secret: the carry is move_host.Hx.pipe's, and this module only
names the fingerprint to carry and judges what the target then lists.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Key:
    kind: str          # "pub"/"sec" (the primary) or "sub"/"ssb"
    fpr: str
    caps: str          # the capability letters as gpg prints them; lower case = the key's own, upper = the usable total
    validity: str      # field 2: r revoked, e expired, ...; "" none
    secret_here: bool  # False for a stub (field 15 `#`) and for every public record


def parse_keys(listing: str) -> list[Key]:
    """The primary and subkeys of a `--list-keys|--list-secret-keys|--show-keys --with-colons` listing, each with the fingerprint
    its `fpr` record gives. Only the first primary counts: a keyring holding several is read for one key by the caller's query."""
    out: list[Key] = []
    pending: tuple[str, str, str, bool] | None = None
    for line in listing.splitlines():
        f = line.split(":")
        if f[0] in ("pub", "sec", "sub", "ssb"):
            if f[0] in ("pub", "sec") and out:
                break
            pending = (f[0], f[11] if len(f) > 11 else "", f[1] if len(f) > 1 else "",
                       f[0] in ("sec", "ssb") and not (len(f) > 14 and f[14] == "#"))
        elif f[0] == "fpr" and pending is not None and len(f) > 9 and f[9]:
            out.append(Key(pending[0], f[9], pending[1], pending[2], pending[3]))
            pending = None
    return out


def primary(keys: list[Key]) -> Key | None:
    return keys[0] if keys and keys[0].kind in ("pub", "sec") else None


def signing_subkey(keys: list[Key]) -> Key | None:
    """The key the agent signs with: the first subkey that can sign and is not revoked or expired (ADR-038 rule 1)."""
    for k in keys:
        if k.kind in ("sub", "ssb") and "s" in k.caps.lower() and k.validity not in ("r", "e"):
            return k
    return None


def mismatches(committed: list[Key], carried: list[Key]) -> list[str]:
    """What the carried secret key lacks of, or adds to, the committed one, one line each; [] when they are the same key.
    The primary and every live subkey must be the same fingerprints, and every one of them must have its secret on this side:
    a stub (the secret left elsewhere) is not carried. A revoked or expired committed subkey is not required, but is allowed."""
    cp, tp = primary(committed), primary(carried)
    if cp is None:
        return ["the committed key lists no primary key"]
    if tp is None:
        return ["the target's keyring lists no secret key for that fingerprint"]
    out: list[str] = []
    if cp.fpr != tp.fpr:
        out.append(f"primary {tp.fpr} is not the committed {cp.fpr}")
    elif not tp.secret_here:
        out.append(f"the primary key {tp.fpr[-16:]} is there without its secret")
    want = {k.fpr: k for k in committed[1:]}
    have = {k.fpr: k for k in carried[1:]}
    for fpr, k in sorted(want.items()):
        if k.validity in ("r", "e"):
            continue
        if fpr not in have:
            out.append(f"subkey {fpr[-16:]} ({k.caps}) is not on the target")
        elif not have[fpr].secret_here:
            out.append(f"subkey {fpr[-16:]} ({k.caps}) is on the target without its secret")
    for fpr, k in sorted(have.items()):
        if fpr not in want:
            out.append(f"subkey {fpr[-16:]} ({k.caps}) is on the target and not in the committed key")
    return out
