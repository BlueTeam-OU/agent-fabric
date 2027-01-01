"""tools/fabric/provisioning/move_host.py — the one seam of move_agent.py over the
host executor (runtime/hostexec/hostexec): a command as an argument list, its
bound, its checked result, and a pipe between two hosts whose bytes this process
never reads. Every call here is `hostexec <host> [--as <login>] -- <argv>`; nothing
goes through a shell on this side, and a secret is never an argument.

THE PIPE (j189). The keyring travels `hostexec src --as L -- gpg --export-secret-keys F`
into `hostexec dst --as L -- gpg --import`: the first process's stdout IS the second's
stdin (one file descriptor, handed over), and the parent closes its copy at once, so no
secret byte is ever read, buffered, logged or written here. Only each side's last
stderr bytes are kept, and only to say why it failed.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from dataclasses import dataclass

STEP_TIMEOUT_S = 900
# What a failing side said on stderr is kept this long, then dropped: a tool that floods stderr must neither block the
# pipe it is draining nor grow this process.
STDERR_KEEP = 4096


@dataclass(frozen=True)
class Result:
    rc: int
    out: str
    err: str

    @property
    def ok(self) -> bool:
        return self.rc == 0

    def why(self, quote_out: bool = True) -> str:
        """The last non-empty line the command said, for a refusal; its status when it said nothing. `quote_out` False for a
        command whose stdout is a document (a job list), which a message never quotes."""
        for text in ((self.err, self.out) if quote_out else (self.err,)):
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            if lines:
                return lines[-1][:300]
        return f"exit {self.rc}"


def _drain(stream, sink: list[bytes]) -> None:
    # The last STDERR_KEEP bytes, not the first: a refusal quotes the last line a side said.
    kept = 0
    for chunk in iter(lambda: stream.read(4096), b""):
        sink.append(chunk)
        kept += len(chunk)
        while len(sink) > 1 and kept - len(sink[0]) >= STDERR_KEEP:
            kept -= len(sink.pop(0))
    stream.close()


def _text(parts: list[bytes]) -> str:
    return b"".join(parts).decode("utf-8", "replace")


class Hx:
    """The host executor at `path`; `env` is what the child inherits (the registry override a test sets)."""

    def __init__(self, path: str, env: dict[str, str] | None = None):
        self.path = path
        self.env = env

    def argv(self, host: str, cmd: list[str], login: str | None = None, tty: bool = False) -> list[str]:
        return [self.path, host, *(["--tty"] if tty else []), *(["--as", login] if login else []), "--", *cmd]

    def resolve(self, host: str) -> Result:
        return self._run([self.path, "--resolve", host], None, 60)

    def run(self, host: str, cmd: list[str], *, login: str | None = None, stdin: bytes | None = None,
            timeout: float = STEP_TIMEOUT_S) -> Result:
        return self._run(self.argv(host, cmd, login), stdin, timeout)

    def _run(self, argv: list[str], stdin: bytes | None, timeout: float) -> Result:
        sys.stderr.flush()
        try:
            r = subprocess.run(argv, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                               capture_output=True, timeout=timeout, env=self.env)
        except subprocess.TimeoutExpired:
            return Result(124, "", f"{os.path.basename(argv[0])}: no answer within {round(timeout)} s")
        except OSError as exc:
            return Result(127, "", f"{argv[0]}: {exc.strerror or exc}")
        return Result(r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace"))

    def through(self, host: str, cmd: list[str], *, login: str | None = None, timeout: float = 3600, tty: bool = False) -> int:
        """A command whose output is the person's to read as it comes (the worker's phases); its status. `tty` asks hostexec for
        a pty, for a command whose pinentry needs the person's terminal and the person's stdin is inherited, as for step 11's
        test signature: ssh allocates a pty only when stdin is a terminal."""
        sys.stderr.flush()
        argv = self.argv(host, cmd, login, tty)
        try:
            return subprocess.run(argv, stdin=None if tty else subprocess.DEVNULL, timeout=timeout, env=self.env).returncode
        except subprocess.TimeoutExpired:
            print(f"move-agent: {os.path.basename(argv[0])} {host}: no answer within {round(timeout)} s", file=sys.stderr)
            return 124
        except OSError as exc:
            print(f"move-agent: {argv[0]}: {exc.strerror or exc}", file=sys.stderr)
            return 127

    def pipe(self, src: tuple[str, list[str], str | None], dst: tuple[str, list[str], str | None],
             timeout: float = STEP_TIMEOUT_S) -> tuple[Result, Result]:
        """`src | dst`, each a (host, command, login). The bytes between them are never seen here (module docstring);
        both statuses come back, the exporter's first. A side that cannot start is status 127 and the other is stopped."""
        sys.stderr.flush()
        sa, da = self.argv(*src), self.argv(*dst)
        s_err: list[bytes] = []
        d_err: list[bytes] = []
        try:
            sp = subprocess.Popen(sa, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        except OSError as exc:
            return Result(127, "", f"{sa[0]}: {exc.strerror or exc}"), Result(-1, "", "not started")
        try:
            dp = subprocess.Popen(da, stdin=sp.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=self.env)
        except OSError as exc:
            sp.stdout.close()
            sp.kill()
            sp.wait()
            return Result(-1, "", "not started"), Result(127, "", f"{da[0]}: {exc.strerror or exc}")
        finally:
            sp.stdout.close()
        threads = [threading.Thread(target=_drain, args=(sp.stderr, s_err), daemon=True),
                   threading.Thread(target=_drain, args=(dp.stderr, d_err), daemon=True)]
        for t in threads:
            t.start()
        timed_out = False
        try:
            dp.wait(timeout=timeout)
            sp.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            for p in (sp, dp):
                if p.poll() is None:
                    p.kill()
                    p.wait()
        for t in threads:
            t.join(timeout=5)
        if timed_out:
            note = f"no answer within {round(timeout)} s"
            return Result(124, "", _text(s_err) or note), Result(124, "", _text(d_err) or note)
        return Result(sp.returncode, "", _text(s_err)), Result(dp.returncode, "", _text(d_err))
