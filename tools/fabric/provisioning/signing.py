"""tools/fabric/provisioning/signing.py — step 11, the fleet's signing key into the
account's keyring (carried from tools/fabric/new_agent.py): exported by this
login's gpg, imported by the account's on a pipe, never a file; the passphrase
is pinentry's, never read, echoed or passed here. With a person at this
terminal pinentry asks; without one the carry runs only for a key stored
without a passphrase (ADR-057 §5 rule 11), and a protected key stops it,
naming the one line the owner runs at a terminal. move_agent
step 2b carries the same key by the same import_key, and never a second exporter."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile

from guards import signing_policy
from provisioning import config as cfg
from provisioning.bounded import run_bounded, stop_tree
from provisioning.new_agent_args import say
from provisioning.verify import SIGNING_KEY_ONLY, signing_key_lines, signs_with_secret


# What the account's shell runs for the test signature: its terminal
# named for pinentry before the pipe takes stdin, then one detached
# signature of a fixed line, thrown away. The key is "$1", never spliced.
SIGN_TEST = ('t="$(tty)" || t=""; printf "%s\\n" "new-agent: a test signature" '
             '| GPG_TTY="$t" gpg --batch --local-user "$1" --detach-sign >/dev/null')


TERM_VALUE = re.compile(r"[A-Za-z0-9._+-]{1,64}")


def primary_fingerprint(listing: str) -> str:
    """The primary key's fingerprint in a `--with-colons` secret listing:
    the first fpr record after the first sec record; "" when there is none."""
    seen_sec = False
    for line in listing.splitlines():
        f = line.split(":")
        if f[0] == "sec":
            seen_sec = True
        elif f[0] == "fpr" and seen_sec and len(f) > 9 and re.fullmatch(r"[0-9A-F]{40,64}", f[9]):
            return f[9]
    return ""


def last_line(err, silent: str = "(gpg said nothing)") -> str:
    err.seek(0)
    lines = [ln for ln in err.read().decode("utf-8", "replace").splitlines() if ln.strip()]
    return lines[-1].strip() if lines else silent


def on_tty() -> bool:
    """A person at this terminal: stdin and stdout both one."""
    return os.isatty(0) and os.isatty(1)


def ask(cmd: list[str], *, stdin=subprocess.DEVNULL, data: bytes | None = None, env=None,
        stdout=subprocess.PIPE, silent: str = "(gpg said nothing)") -> tuple[int, str]:
    """One bounded command, its stderr kept for its last line: (0, stdout) or (status, that line). 124 is a
    timeout and 127 a command that would not start, so neither reads as "no"."""
    with tempfile.TemporaryFile() as err:
        try:
            r = run_bounded(cmd, stdin=subprocess.PIPE if data is not None else stdin, input=data,
                            stdout=stdout, stderr=err, env=env, timeout=cfg.STEP_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return 124, f"no answer within {cfg.STEP_TIMEOUT_S} s"
        except OSError as exc:
            return 127, f"{cmd[0]}: {exc.strerror or exc}"
        if r.returncode != 0:
            return r.returncode, last_line(err, silent)
        return 0, r.stdout.decode("utf-8", "replace") if r.stdout is not None else ""


def policy_key(policy_path: str) -> tuple[str, str]:
    """(fingerprint, "") the policy's `default.key`; ("", "") when it names none; ("", why) when the file is absent or fails the
    project's one reader (guards/signing_policy.py: the shape and the 40-hex fingerprint it checks). A bad or missing policy is
    a refusal, never "no key": a fleet that signs has one, and unknown stays unknown."""
    try:
        doc = signing_policy.load(policy_path, required=True)
    except signing_policy.PolicyError as exc:
        return "", str(exc)
    return doc["default"].get("key") or "", ""


def keygrips(fpr: str, gpg: str = "gpg") -> tuple[list[str], str]:
    """The keygrips of the secret parts this keyring holds of `fpr` (its primary and every subkey that is not a
    stub), with "" — or [] and why the listing gave none."""
    rc, out = ask([gpg, "--batch", "--with-colons", "--with-keygrip", "--list-secret-keys", "--", fpr])
    if rc != 0:
        return [], f"this keyring holds no secret key {fpr[-16:]}: {out}"
    grips: list[str] = []
    held = False
    for line in out.splitlines():
        f = line.split(":")
        if f[0] in ("sec", "ssb", "pub", "sub"):
            held = f[0] in ("sec", "ssb") and not (len(f) > 14 and f[14] == "#")
        elif f[0] == "grp" and held and len(f) > 9 and f[9]:
            grips.append(f[9])
    return grips, "" if grips else f"this keyring lists no keygrip with a secret part for {fpr[-16:]}"


def protection_problem(fpr: str, *, gpg: str = "gpg", agent: str = "gpg-connect-agent") -> str:
    """"" when every secret part of `fpr` is stored without a passphrase, else why not. Read from gpg-agent's `keyinfo --list`,
    the protection column (`C` clear, `P` protected): never the cached column, which says only that a passphrase was typed
    lately and which the secret-key export does not consult (gpg 2.4.9, measured). A keygrip the agent does not list, a
    column that is anything but `C`, and an agent that does not answer all count as protected: unknown is not clear."""
    grips, why = keygrips(fpr, gpg)
    if not grips:
        return why
    rc, out = ask([agent, "keyinfo --list", "/bye"])
    lines = out.splitlines()
    if rc != 0 or not lines or not lines[-1].startswith("OK"):
        return f"gpg-agent did not answer keyinfo --list ({out.strip().splitlines()[-1] if out.strip() else 'no output'})"
    protection: dict[str, str] = {}
    for line in lines:
        f = line.split()
        if len(f) >= 8 and f[0] == "S" and f[1] == "KEYINFO":
            protection[f[2]] = f[7]
    held = [g[:8] for g in grips if protection.get(g) != "C"]
    return f"keygrip(s) {', '.join(held)} of the key are stored with a passphrase (or unknown to gpg-agent)" if held else ""


def account_holds(login: str, host: str, fpr: str) -> bool:
    """True only when `login`'s keyring on `host` lists a signing secret for `fpr`; a listing that did not answer is no."""
    rc, theirs = ask([cfg.HX, host, "--as", login, "--", "gpg", "--list-secret-keys", "--with-colons", "--", fpr])
    return rc == 0 and signs_with_secret(theirs)


def signing_fpr() -> tuple[str, str]:
    """(fingerprint, "") of the secret key this login's git signs with, else ("", why)."""
    rc, key = ask(["git", "-C", cfg.ROOT, "config", "--get", "user.signingkey"])
    key = key.strip() if rc == 0 else ""
    if not key:
        return "", "this login's git config names no user.signingkey"
    rc, listing = ask(["gpg", "--list-secret-keys", "--with-colons", "--", key])
    fpr = primary_fingerprint(listing) if rc == 0 and signs_with_secret(listing) else ""
    if not fpr:
        return "", f"this login's keyring holds no signing secret for {key}" + ("" if rc == 0 else f": {listing}")
    return fpr, ""


def protected_why() -> str:
    """"" when step 11 can run with no terminal (the key this login signs with is stored without a passphrase), else the
    real reason it cannot: no signing key here, or what protection_problem found."""
    fpr, why = signing_fpr()
    return protection_problem(fpr) if fpr else why


def signing_key(login: str, host: str, *, via: str = "") -> int:
    """11. The fleet's signing key into the account's keyring: exported by
    this login's gpg and imported by the account's on a pipe, never a file;
    the passphrase is pinentry's (GPG_TTY names this terminal for it), never
    read, echoed or passed here. With no terminal the carry runs only for a
    key stored without a passphrase (ADR-057 §5 rule 11); a protected key
    fails the step, naming the owner's one terminal line. Its
    ownertrust set, then proved by a signature made as the account and
    `fabric-sign ready openpgp` as it — on every run: a key already there skips
    only the import, so a re-run repairs an ownertrust an earlier run did not
    set and proves the key again (#118 review, F2). A failure is said with
    gpg's last line and the two lines a person runs; 0-10 stay done, and this
    step alone exits 1."""
    terminal = on_tty()

    def failed(why: str) -> int:
        say(f"11. the signing key: FAILED — {why}")
        say(f"    the owner's one line, at a terminal (pinentry asks the passphrase there): {SIGNING_KEY_ONLY.format(login=login)}")
        say("    or by hand, as this login, in a terminal:")
        for text in signing_key_lines(login, via):
            print(f"new-agent: {text}", file=sys.stderr)
        return 1

    sys.stderr.flush()
    fpr, why = signing_fpr()
    if not fpr:
        return failed(why)
    as_account = [cfg.HX, host, "--as", login, "--"]
    rc, theirs = ask([*as_account, "gpg", "--list-secret-keys", "--with-colons", "--", fpr])
    if rc == 0 and signs_with_secret(theirs):
        say(f"11. the signing key {fpr[-16:]}: already in {login}'s keyring; its ownertrust and a test signature follow")
    else:
        if not terminal:
            held = protection_problem(fpr)
            if held:
                return failed(f"no terminal, and the key is not stored without a passphrase: {held}")
        why = import_key(login, fpr, as_account, terminal=terminal)
        if why:
            return failed(why)
    rc, why = ask([*as_account, "gpg", "--batch", "--import-ownertrust"], data=f"{fpr}:6:\n".encode())
    if rc != 0:
        return failed(f"its ownertrust as {login}: {why}")
    term = os.environ.get("TERM", "")
    term_env = ["env", f"TERM={term}"] if TERM_VALUE.fullmatch(term) else []
    # `--tty` only with a person at this terminal: it makes hostexec's ssh ask
    # for a pty, and with no terminal there is no one for pinentry to ask.
    tty = ["--tty"] if terminal else []
    sys.stderr.flush()
    # stdout is the person's terminal, never a pipe: over ssh (`hostexec
    # --tty` is `ssh -t`) the remote pty — the one pinentry draws on, and
    # gpg's stderr with it — comes back on ssh's stdout, and a captured
    # stdout hid the prompt (#118 review, F1). So on that backend gpg's
    # words are on the terminal, not in the stderr file.
    shown = {"stdin": None, "stdout": None, "silent": "gpg's words are above, on the terminal"} if terminal else {}
    rc, why = ask([cfg.HX, host, *tty, "--as", login, "--", *term_env, "sh", "-c", SIGN_TEST, "_", fpr], **shown)
    if rc != 0:
        return failed(f"the test signature as {login}: {why}")
    rc, why = ask([cfg.HX, host, *tty, "--as", login, "--", *term_env, cfg.ACCOUNT_SIGN, "ready", "openpgp", fpr], **shown)
    if rc != 0:
        return failed(f"fabric-sign ready openpgp as {login}: {why}")
    say(f"11. the signing key: in {login}'s keyring, trusted, a test signature made as it, and fabric-sign ready — done.")
    return 0


def import_key(login: str, fpr: str, as_account: list[str], *, terminal: bool | None = None, gpg: str = "gpg",
               say=say, step: str = "11.") -> str:
    """The export here piped into the import as the account; "" when both
    exited 0, else what failed, with gpg's last line. The one exporter of the
    fleet's signing key: new-agent step 11 and move_agent step 2b both call it."""
    terminal = on_tty() if terminal is None else terminal
    say(f"{step} the signing key {fpr[-16:]}: exported here, imported as {login}; "
        + ("gpg's pinentry asks for its passphrase" if terminal else "the key is stored without a passphrase"))
    env = dict(os.environ)
    if terminal and not env.get("GPG_TTY") and os.isatty(0):
        env["GPG_TTY"] = os.ttyname(0)
    with tempfile.TemporaryFile() as exp_err, tempfile.TemporaryFile() as imp_err:
        exp = subprocess.Popen([gpg, "--export-secret-keys", "--", fpr], stdout=subprocess.PIPE, stderr=exp_err, env=env)
        try:
            imp = subprocess.Popen([*as_account, "gpg", "--batch", "--import"], stdin=exp.stdout,
                                   stdout=subprocess.DEVNULL, stderr=imp_err)
        except OSError as exc:
            stop_tree(exp)
            return f"import as {login}: {exc.strerror or exc}"
        finally:
            exp.stdout.close()
        try:
            imp.wait(timeout=cfg.STEP_TIMEOUT_S)
            exp.wait(timeout=60)
        except subprocess.TimeoutExpired:
            for p in (exp, imp):
                if p.poll() is None:
                    stop_tree(p)
            return f"the export or the import gave no answer within {cfg.STEP_TIMEOUT_S} s"
        # The export first: an import that read nothing says so, and the
        # export's own line is the cause.
        if exp.returncode != 0:
            return f"the export here: {last_line(exp_err)}"
        if imp.returncode != 0:
            return f"the import as {login}: {last_line(imp_err)}"
    return ""
