#!/usr/bin/env python3
"""bin/fabric-sign (agent-fabric ADR-057), run as git runs it: a real `git commit`
with gpg.program / gpg.ssh.program naming the shim, in a throwaway GNUPGHOME
holding a key shaped like an agent's (a certify-only primary and one signing
subkey), against a fake `ots` that records its calls and can be told to fail.
What is proved: a commit signed in each format verifies, a timestamp request
that fails leaves no commit and no signature (and its positive control signs),
the proof waits in the spool keyed by the signature and becomes the commit's
note, a note carried over by an amend is replaced, and verification does not
depend on the proof. The live calendars are not contacted (docs/live-checks).

Exit codes: 0 all checks passed, 1 one or more failed."""
from __future__ import annotations

import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from git_env import scrub_process_env  # noqa: E402
scrub_process_env()
from signing_fixture import drop_key, make_agent_key  # noqa: E402
from signing import notes, proof, sign as signmod  # noqa: E402

SIGN = os.path.join(HERE, "bin", "fabric-sign")
T = tempfile.mkdtemp(prefix="test_fabric_sign.")
GNUPG, PRIMARY, SUB = make_agent_key(T)
SPOOL = f"{T}/spool"
OTS_LOG = f"{T}/ots.log"
REPO = f"{T}/repo"
FAKE_OTS = f"{T}/ots"
SCRATCH = f"{T}/tmp"
os.makedirs(SCRATCH)
fails = 0

with open(FAKE_OTS, "w", encoding="utf-8") as f:
    f.write(f'''#!{sys.executable}
import hashlib, os, sys
path = sys.argv[-1]
with open({OTS_LOG!r}, "a") as log:
    log.write(" ".join(sys.argv[1:-1]) + "\\n")
mode = os.environ.get("FAKE_OTS_MODE", "ok")
if mode == "fail":
    sys.stderr.write("Exception: Timeout\\n")
    sys.exit(1)
if mode == "nofile":
    sys.exit(0)
digest = hashlib.sha256(open(path, "rb").read() + (b"x" if mode == "wrongdigest" else b"")).digest()
open(path + ".ots", "wb").write({proof.MAGIC!r} + b"\\x01\\x08" + digest + b"\\x00calendar")
''')
os.chmod(FAKE_OTS, 0o755)
# Every case runs with AGENT_FABRIC_PYTHON aimed at this decoy, which marks
# that it ran: the signer takes its interpreter from FABRIC_SIGN_PYTHON only
# (bin/fabric-sign says why), so the mark is never made.
DECOY_PYTHON, DECOY_MARK = f"{T}/decoy-python", f"{T}/decoy-ran"
with open(DECOY_PYTHON, "w", encoding="utf-8") as f:
    f.write(f"#!/bin/sh\ntouch {DECOY_MARK}\nexit 1\n")
os.chmod(DECOY_PYTHON, 0o755)


def check(label: str, good: bool, detail: str = "") -> None:
    global fails
    if good:
        print(f"  ok   {label}")
        return
    fails += 1
    print(f"  FAIL {label}: {detail}")


def env(**extra: str) -> dict[str, str]:
    return {"PATH": "/usr/bin:/bin", "HOME": f"{T}/home", "LANG": "C.UTF-8", "GNUPGHOME": GNUPG,
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
            "FABRIC_SIGN_PYTHON": sys.executable, "AGENT_FABRIC_PYTHON": DECOY_PYTHON, "FABRIC_SIGN_OTS": FAKE_OTS, "FABRIC_SIGN_SPOOL": SPOOL,
            # Its own, removed with T: git 2.47 (Debian stable) leaves a .git_signing_key_tmp* in $TMPDIR for every
            # literal-key SSH signature, which the runner's leak check reports (2c8cda7d, test_signing_rule5).
            "TMPDIR": SCRATCH, "PYTHONDONTWRITEBYTECODE": "1", **extra}


def git(*args: str, e: dict | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", REPO, *args], env=e or env(), capture_output=True, text=True, input=stdin, timeout=120)


def fresh_repo() -> None:
    shutil.rmtree(REPO, ignore_errors=True)
    shutil.rmtree(SPOOL, ignore_errors=True)
    os.makedirs(REPO)
    git("init", "-q", "-b", "main")
    git("config", "notes.rewriteRef", notes.REF)


def sign_args(fmt: str) -> list[str]:
    if fmt == "openpgp":
        return ["-c", f"gpg.program={SIGN}", "-c", f"user.signingkey={SUB}!", "-c", "commit.gpgsign=true"]
    ssh_key = subprocess.run([SIGN, "key", "ssh", PRIMARY], env=env(), capture_output=True, text=True, timeout=60).stdout.strip()
    return ["-c", "gpg.format=ssh", "-c", f"gpg.ssh.program={SIGN}", "-c", f"user.signingkey={ssh_key}",
            "-c", "commit.gpgsign=true"]


def commit(fmt: str, name: str, *extra: str, e: dict | None = None) -> subprocess.CompletedProcess:
    with open(f"{REPO}/{name}", "w", encoding="utf-8") as f:
        f.write(name + "\n")
    git("add", name)
    return git(*sign_args(fmt), "commit", "-q", "-m", name, *extra, e=e)


def signature_of(rev: str = "HEAD") -> bytes:
    return notes.commit_signature(subprocess.run(["git", "-C", REPO, "cat-file", "commit", rev], env=env(), capture_output=True, timeout=30).stdout)


def head() -> str:
    return git("rev-parse", "HEAD").stdout.strip()


def head_or_none() -> str | None:
    p = git("rev-parse", "--verify", "-q", "HEAD")
    return p.stdout.strip() if p.returncode == 0 else None


def spooled() -> list[str]:
    return sorted(os.listdir(SPOOL)) if os.path.isdir(SPOOL) else []


def note_blob(rev: str = "HEAD") -> bytes | None:
    p = subprocess.run(["git", "-C", REPO, "notes", f"--ref={notes.REF}", "show", rev], env=env(), capture_output=True, timeout=30)
    return p.stdout if p.returncode == 0 else None


def ots_calls() -> list[str]:
    try:
        with open(OTS_LOG, encoding="utf-8") as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


def allowed_signers() -> str:
    pub = subprocess.run([SIGN, "key", "ssh", PRIMARY], env=env(), capture_output=True, text=True, timeout=60).stdout.strip()
    path = f"{T}/allowed_signers"
    with open(path, "w", encoding="utf-8") as f:
        f.write("t@example.invalid " + pub.removeprefix("key::") + "\n")
    return path


def verify(fmt: str) -> subprocess.CompletedProcess:
    cfg = ["-c", f"gpg.program={SIGN}"] if fmt == "openpgp" else \
        ["-c", "gpg.format=ssh", "-c", f"gpg.ssh.program={SIGN}", "-c", f"gpg.ssh.allowedSignersFile={allowed_signers()}"]
    return git(*cfg, "verify-commit", "HEAD")


def run() -> None:
    for fmt in ("openpgp", "ssh"):
        print(f"a commit signed in {fmt}")
        fresh_repo()
        r = commit(fmt, "a")
        check("git commit succeeds", r.returncode == 0, r.stderr)
        sig = signature_of()
        marker = b"BEGIN PGP SIGNATURE" if fmt == "openpgp" else b"BEGIN SSH SIGNATURE"
        check("the commit carries a signature of that format", marker in sig, sig[:60].decode(errors="replace"))
        v = verify(fmt)
        check("git verify-commit accepts it", v.returncode == 0, v.stderr)
        key = proof.key_of(sig)
        check("its proof waits in the spool, named by the signature's digest", spooled() == [key + ".ots"], str(spooled()))
        waiting = open(f"{SPOOL}/{key}.ots", "rb").read() if spooled() else b""
        check("…and is a proof of exactly that signature", proof.matches(sig, waiting))
        check("the stamp was asked for with no Bitcoin client", ots_calls() and ots_calls()[-1].startswith("--no-bitcoin"), str(ots_calls()))
        check("the spool is private", (os.stat(SPOOL).st_mode & 0o777) == 0o700 and
              (os.stat(f"{SPOOL}/{key}.ots").st_mode & 0o777) == 0o600)
        n = subprocess.run([SIGN, "note", "HEAD"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
        check("`note` attaches it", n.returncode == 0 and n.stdout.split() == ["ATTACHED", head()], n.stdout + n.stderr)
        check("the note is the proof, byte for byte", note_blob() == waiting)
        check("the spool entry stays until the note is seen to equal it", spooled() == [key + ".ots"], str(spooled()))
        n = subprocess.run([SIGN, "note", "HEAD"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
        check("`note` again changes nothing", n.stdout.split() == ["PRESENT", head()] and note_blob() == waiting, n.stdout)
        check("…and then the spool entry is gone", spooled() == [])

        print(f"the timestamp request fails ({fmt})")
        fresh_repo()
        commit(fmt, "base")
        before = head()
        scratch = f"{T}/tmp-{fmt}"
        shutil.rmtree(scratch, ignore_errors=True)
        os.makedirs(scratch)
        for mode in ("fail", "nofile", "wrongdigest"):
            r = commit(fmt, "b" + mode, e=env(FAKE_OTS_MODE=mode, TMPDIR=scratch))
            # Only *.sig: some git versions also leave their own .git_signing_key_tmp* (a public key) behind.
            left = [n for n in os.listdir(scratch) if n.endswith(".sig")]
            check(f"[{mode}] no signature is left in TMPDIR", left == [], str(left))
            check(f"[{mode}] the commit fails", r.returncode != 0, r.stdout)
            check(f"[{mode}] and no commit was made", head() == before, head())
            check(f"[{mode}] the message says the commit is not signed", "not signed" in r.stderr, r.stderr)
        r = commit(fmt, "gone", e=env(FABRIC_SIGN_OTS=f"{T}/no-such-ots"))
        check("a missing ots client fails the commit, naming it", r.returncode != 0 and "no-such-ots" in r.stderr and head() == before, r.stderr)
        check("no proof was kept for a signature that was withheld", len(spooled()) == 1, str(spooled()))
        r = commit(fmt, "control")
        check("positive control: the same commit with a working stamp signs", r.returncode == 0 and head() != before, r.stderr)
        if fmt == "ssh":
            control = f"{GNUPG}/sshcontrol"
            ours = open(control, encoding="utf-8").read()
            other = "0" * 40
            with open(control, "w", encoding="utf-8") as f:
                f.write(other)  # a hand edit that lost its final newline, and lists no key of ours
            r = commit(fmt, "sshcontrol")
            lines = open(control, encoding="utf-8").read().splitlines()
            check("a sshcontrol without a final newline keeps its last entry whole", r.returncode == 0 and other in lines, f"{lines} {r.stderr}")
            check("…and gains the key's keygrip on a line of its own", len(lines) == 2 and len(lines[1]) == 40, str(lines))
            with open(control, "w", encoding="utf-8") as f:
                f.write(ours)

        print(f"verification does not need the proof ({fmt})")
        r = commit(fmt, "v")
        shutil.rmtree(SPOOL, ignore_errors=True)
        v = verify(fmt)
        check("verify-commit passes with no proof anywhere and no network", v.returncode == 0, v.stderr)
        n = subprocess.run([SIGN, "note", "HEAD"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
        check("`note` with no proof says MISSING and exits 1", n.stdout.split()[:1] == ["MISSING"] and n.returncode == 1, n.stdout + n.stderr)

    print("a signature that gpg itself refuses")
    fresh_repo()
    git("config", "user.signingkey", "0" * 40)
    open(OTS_LOG, "w").close()
    with open(f"{REPO}/z", "w") as f:
        f.write("z\n")
    git("add", "z")
    r = git("-c", f"gpg.program={SIGN}", "-c", f"user.signingkey={'0' * 40}", "-c", "commit.gpgsign=true", "commit", "-q", "-m", "z")
    check("the commit fails", r.returncode != 0)
    check("no timestamp was requested for it and nothing waits", ots_calls() == [] and spooled() == [], str(ots_calls()))

    print("a note that an amend carried over")
    fresh_repo()
    commit("openpgp", "a")
    subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, timeout=60)
    old_note = note_blob()
    r = git(*sign_args("openpgp"), "commit", "-q", "--amend", "-m", "a again")
    check("the amend signs again", r.returncode == 0, r.stderr)
    carried = note_blob()
    check("git carried the old proof over (the premise)", carried == old_note and not proof.matches(signature_of(), carried or b""))
    n = subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
    check("`note` replaces it with the new signature's", n.stdout.split()[0] == "ATTACHED" and proof.matches(signature_of(), note_blob() or b""), n.stdout)
    git(*sign_args("openpgp"), "commit", "-q", "--amend", "-m", "a third time")
    shutil.rmtree(SPOOL, ignore_errors=True)
    n = subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
    check("with no proof waiting a carried-over note is STALE, not accepted", n.stdout.split()[0] == "STALE" and n.returncode == 1, n.stdout)

    print("a note that git concatenated behind the right proof")
    fresh_repo()
    commit("openpgp", "a")
    first = proof.Spool(SPOOL).get(proof.key_of(signature_of()))
    subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, timeout=60)
    other = proof.MAGIC + b"\x01\x08" + b"\x11" * 32 + b"\x00old"
    blob = subprocess.run(["git", "-C", REPO, "hash-object", "-w", "--stdin"], input=first + b"\n\n" + other, env=env(), capture_output=True, timeout=30).stdout.decode().strip()
    git("notes", f"--ref={notes.REF}", "add", "-f", "-C", blob, "HEAD")
    check("(premise) the note now starts with the right proof", (note_blob() or b"").startswith(first) and note_blob() != first)
    n = subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
    check("it is replaced by the clean proof from the spool, not read as present", n.stdout.split()[0] == "ATTACHED" and note_blob() == first, n.stdout)
    git("notes", f"--ref={notes.REF}", "add", "-f", "-C", blob, "HEAD")
    shutil.rmtree(SPOOL, ignore_errors=True)
    n = subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
    check("with nothing waiting it is STALE, never accepted", n.stdout.split()[0] == "STALE", n.stdout)

    print("an unsigned commit")
    fresh_repo()
    with open(f"{REPO}/u", "w") as f:
        f.write("u\n")
    git("add", "u")
    git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "u")
    n = subprocess.run([SIGN, "note"], cwd=REPO, env=env(), capture_output=True, text=True, timeout=60)
    check("`note` says UNSIGNED and exits 0", n.stdout.split()[0] == "UNSIGNED" and n.returncode == 0, n.stdout + n.stderr)

    print("the key helper")
    for fmt, want in (("openpgp", SUB + "!"), ("ssh", "key::ssh-ed25519 ")):
        p = subprocess.run([SIGN, "key", fmt, PRIMARY], env=env(), capture_output=True, text=True, timeout=60)
        check(f"`key {fmt}` prints the subkey's value for user.signingkey", p.returncode == 0 and p.stdout.strip().startswith(want.upper() if fmt == "openpgp" else want) , p.stdout + p.stderr)
    p = subprocess.run([SIGN, "key", "x509"], env=env(), capture_output=True, text=True, timeout=60)
    check("an unknown format is a usage error", p.returncode == 2, p.stderr)

    nokeyring = f"{T}/no-keyring-home"
    os.makedirs(nokeyring)  # so that gpg, if it ran, could create .gnupg
    for fmt in ("openpgp", "ssh"):
        p = subprocess.run([SIGN, "key", fmt, PRIMARY], env=env(GNUPGHOME=f"{nokeyring}/.gnupg"), capture_output=True, text=True, timeout=60)
        check(f"`key {fmt}` with no keyring is refused, naming the path, and creates none",
              p.returncode == 1 and f"no keyring at {nokeyring}/.gnupg" in p.stderr and p.stdout == "" and not os.path.exists(f"{nokeyring}/.gnupg"), p.stdout + p.stderr)
    p = subprocess.run([SIGN, "key", "openpgp", PRIMARY], env={k: v for k, v in env(HOME=nokeyring).items() if k != "GNUPGHOME"},
                       capture_output=True, text=True, timeout=60)
    check("…and without GNUPGHOME the path is ~/.gnupg", p.returncode == 1 and f"no keyring at {nokeyring}/.gnupg" in p.stderr and not os.path.exists(f"{nokeyring}/.gnupg"), p.stdout + p.stderr)

    print("a named primary that signs itself (a shared key)")
    genv = {**os.environ, "GNUPGHOME": GNUPG}

    def gen(uid: str, usage: str) -> str:
        subprocess.run(["gpg", "--batch", "--quiet", "--passphrase", "", "--quick-gen-key", uid, "ed25519", usage, "never"],
                       env=genv, check=True, capture_output=True, timeout=60)
        out = subprocess.run(["gpg", "--batch", "--with-colons", "--list-keys", uid], env=genv, check=True, capture_output=True, text=True, timeout=30).stdout
        return next(l.split(":")[9] for l in out.splitlines() if l.startswith("fpr:"))

    shared = gen("shared <shared@example.invalid>", "cert,sign")      # [SC], no subkey: the owner's shape
    certonly = gen("certonly <certonly@example.invalid>", "cert")      # no S, no subkey
    expired = gen("expired <expired@example.invalid>", "cert,sign")
    subprocess.run(["gpg", "--batch", "--quiet", "--quick-set-expire", expired, "seconds=1"], env=genv, check=True, capture_output=True, timeout=60)
    time.sleep(2.5)
    for fmt in ("openpgp", "ssh"):
        p = subprocess.run([SIGN, "key", fmt, expired], env=env(), capture_output=True, text=True, timeout=60)
        check(f"`key {fmt} PRIMARY` of a primary that has expired is refused",
              p.returncode == 1 and "primary cannot sign" in p.stderr and p.stdout == "", p.stdout + p.stderr)
    for fmt, want in (("openpgp", shared + "!"), ("ssh", "key::ssh-ed25519 ")):
        p = subprocess.run([SIGN, "key", fmt, shared], env=env(), capture_output=True, text=True, timeout=60)
        check(f"`key {fmt} PRIMARY` of a primary that can sign signs with the primary",
              p.returncode == 0 and p.stdout.strip().startswith(want), p.stdout + p.stderr)
        p = subprocess.run([SIGN, "key", fmt, certonly], env=env(), capture_output=True, text=True, timeout=60)
        check(f"`key {fmt} PRIMARY` of a primary without S and without a subkey is refused",
              p.returncode == 1 and "primary cannot sign" in p.stderr and p.stdout == "", p.stdout + p.stderr)
    fresh_repo()
    for fmt in ("openpgp", "ssh"):
        p = subprocess.run([SIGN, "ready", fmt, shared], env=env(), capture_output=True, text=True, timeout=180)
        check(f"`ready {fmt} PRIMARY` signs and timestamps a test commit with the primary", p.returncode == 0 and "signed and timestamped" in p.stdout, p.stdout + p.stderr)
        p = subprocess.run([SIGN, "ready", fmt, certonly], env=env(), capture_output=True, text=True, timeout=180)
        check(f"`ready {fmt}` of a primary without S: exit 1, step 1", p.returncode == 1 and "step 1 key" in p.stderr and p.stdout == "", p.stdout + p.stderr)
    # The same key as the account's store key (no explicit PRIMARY) keeps the ADR-038 refusal.
    import secretstore.keys as store_keys
    real = store_keys.key_of_store
    store_keys.key_of_store = lambda: shared
    try:
        try:
            signmod.key_value(["openpgp"], env())
            check("the store key without a signing subkey is refused", False, "it printed a key")
        except signmod.Failure as e:
            check("the store key without a signing subkey is refused", "0 usable Ed25519 signing subkeys, not one" in str(e), str(e))
    finally:
        store_keys.key_of_store = real
    # A subkey, when the named primary has one, still wins over the primary.
    subprocess.run(["gpg", "--batch", "--quiet", "--passphrase", "", "--quick-add-key", shared, "ed25519", "sign", "never"],
                   env=genv, check=True, capture_output=True, timeout=60)
    p = subprocess.run([SIGN, "key", "openpgp", shared], env=env(), capture_output=True, text=True, timeout=60)
    check("a named primary that has a signing subkey signs with the subkey, not itself",
          p.returncode == 0 and p.stdout.strip() != shared + "!" and p.stdout.strip().endswith("!"), p.stdout + p.stderr)

    print("an ots that exists and cannot be run")
    unrunnable = f"{T}/ots-noexec"
    shutil.copy(FAKE_OTS, unrunnable)
    os.chmod(unrunnable, 0o644)
    fresh_repo()
    before = head_or_none()
    for fmt in ("openpgp", "ssh"):
        r = commit(fmt, "noexec" + fmt, e=env(FABRIC_SIGN_OTS=unrunnable))
        check(f"[{fmt}] the commit fails with one line naming the client and the installer, no traceback",
              r.returncode != 0 and unrunnable in r.stderr and "cannot be run" in r.stderr and "install_ots.py" in r.stderr
              and "Traceback" not in r.stderr and head_or_none() == before, r.stderr)
    check("no proof was kept for it", spooled() == [], str(spooled()))
    badshebang = f"{T}/ots-badshebang"
    with open(badshebang, "w") as f:
        f.write("#!/nonexistent/python3\n")
    os.chmod(badshebang, 0o755)
    r = commit("openpgp", "badshebang", e=env(FABRIC_SIGN_OTS=badshebang))
    check("an ots whose shebang interpreter is missing: cannot be run, its interpreter, the installer, no traceback",
          r.returncode != 0 and badshebang in r.stderr and "cannot be run (its interpreter is missing" in r.stderr
          and "not installed" not in r.stderr and "install_ots.py" in r.stderr and "Traceback" not in r.stderr, r.stderr)

    print("`ready` killed with SIGTERM (a bounded bootstrap)")
    sleeper = f"{T}/ots-sleeps"
    started = f"{T}/ots-sleeps.started"
    with open(sleeper, "w", encoding="utf-8") as f:
        f.write(f"#!{sys.executable}\nimport time\nopen({started!r}, 'w').close()\ntime.sleep(20)\n")
    os.chmod(sleeper, 0o755)
    before = sorted(os.listdir(SCRATCH))
    proc = subprocess.Popen([SIGN, "ready", "openpgp", PRIMARY], env=env(FABRIC_SIGN_OTS=sleeper), stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(300):
        if os.path.exists(started):
            break
        time.sleep(0.1)
    during = [n for n in os.listdir(SCRATCH) if n.startswith("fabric-sign-ready-")]
    proc.terminate()   # the signer alone: its children are not what is under test
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
    try:
        os.killpg(proc.pid, signal.SIGKILL)   # the sleeper and git, left running by design
    except ProcessLookupError:
        pass
    left = [n for n in os.listdir(SCRATCH) if n.startswith("fabric-sign-ready-")]
    check("control: while the stand-in ots sleeps the scratch directory exists", len(during) == 1, str(during))
    check("SIGTERM to `ready` removes its scratch directory and ends it 143", left == [] and proc.returncode == 143,
          f"{left} rc={proc.returncode}")

    print("the readiness check (`ready`)")
    fresh_repo()
    before = (head_or_none(), sorted(os.listdir(SCRATCH)))
    for fmt in ("openpgp", "ssh"):
        open(OTS_LOG, "w").close()
        p = subprocess.run([SIGN, "ready", fmt, PRIMARY], env=env(), capture_output=True, text=True, timeout=180)
        check(f"ready {fmt}: key and ots present -> exit 0, one line", p.returncode == 0 and len(p.stdout.splitlines()) == 1
              and "signed and timestamped" in p.stdout, p.stdout + p.stderr)
        check(f"...ready {fmt} asked ots for exactly one stamp", len(ots_calls()) == 1, str(ots_calls()))
    check("...it left no proof in the account's spool, no file in TMPDIR, no commit in the repository",
          spooled() == [] and sorted(os.listdir(SCRATCH)) == before[1] and head_or_none() == before[0],
          (spooled(), os.listdir(SCRATCH)))
    # Run from a git hook or alias, ready inherits the outer repository's GIT_DIR and its kin.
    outer = {"GIT_DIR": f"{REPO}/.git", "GIT_WORK_TREE": REPO, "GIT_INDEX_FILE": f"{REPO}/.git/index",
             "GIT_OBJECT_DIRECTORY": f"{REPO}/.git/objects", "GIT_COMMON_DIR": f"{REPO}/.git"}
    p = subprocess.run([SIGN, "ready", "openpgp", PRIMARY], env=env(**outer), capture_output=True, text=True, timeout=180)
    check("ready under an inherited GIT_DIR and its kin passes in its own scratch repository, the outer one untouched",
          p.returncode == 0 and head_or_none() == before[0] and sorted(os.listdir(SCRATCH)) == before[1], p.stdout + p.stderr)
    p = subprocess.run([SIGN, "ready", "openpgp", PRIMARY], env=env(FABRIC_SIGN_OTS=f"{T}/no-such-ots"), capture_output=True, text=True, timeout=180)
    check("ready with no ots: exit 1 naming step 3 and the missing client",
          p.returncode == 1 and "step 3 sign and timestamp" in p.stderr and "not installed" in p.stderr and p.stdout == "", p.stdout + p.stderr)
    p = subprocess.run([SIGN, "ready", "ssh", PRIMARY], env=env(FABRIC_SIGN_OTS=f"{T}/no-such-ots"), capture_output=True, text=True, timeout=180)
    check("...in the ssh format as well", p.returncode == 1 and "step 3 sign and timestamp" in p.stderr, p.stdout + p.stderr)
    p = subprocess.run([SIGN, "ready", "openpgp", PRIMARY], env=env(FAKE_OTS_MODE="fail"), capture_output=True, text=True, timeout=180)
    check("ready with a stamp that fails: exit 1, step 3", p.returncode == 1 and "step 3 sign and timestamp" in p.stderr, p.stdout + p.stderr)
    p = subprocess.run([SIGN, "ready", "openpgp", "0" * 40], env=env(), capture_output=True, text=True, timeout=180)
    check("ready with no key: exit 1 naming step 1", p.returncode == 1 and "step 1 key" in p.stderr and p.stdout == "", p.stdout + p.stderr)
    p = subprocess.run([SIGN, "ready", "x509"], env=env(), capture_output=True, text=True, timeout=60)
    check("ready with an unknown format is a usage error", p.returncode == 2, p.stderr)
    check("every failed run left the same: no spool, no TMPDIR file", spooled() == [] and sorted(os.listdir(SCRATCH)) == before[1],
          (spooled(), os.listdir(SCRATCH)))

    print("the spool")
    sp = proof.Spool(f"{T}/spool2")
    sp.put("a" * 64, b"p")
    old = time.time() - proof.SPOOL_MAX_AGE_S - 10
    os.utime(f"{T}/spool2/{'a' * 64}.ots", (old, old))
    sp.put("b" * 64, b"q")
    sp.prune()
    check("a proof older than the bound is pruned, a fresh one kept", sp.get("a" * 64) is None and sp.get("b" * 64) == b"q")
    check("proof_digest refuses what is not a proof", not proof.matches(b"x", b"not a proof") and not proof.matches(b"x", proof.MAGIC))
    check("the key is the digest of the signature without its surrounding whitespace",
          proof.key_of(b"\nsig\n") == hashlib.sha256(b"sig").hexdigest())


try:
    run()
    check("no case ran AGENT_FABRIC_PYTHON's interpreter: the signer reads FABRIC_SIGN_PYTHON alone",
          not os.path.exists(DECOY_MARK))
finally:
    drop_key(GNUPG)
    shutil.rmtree(T, ignore_errors=True)
print(f"{fails} failed" if fails else "all passed")
sys.exit(1 if fails else 0)
