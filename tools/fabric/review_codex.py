#!/usr/bin/env python3
"""tools/fabric/review_codex.py — the second review engine: Codex reviews a
PR's head one-shot, with the review class's brief, through a gateway of its
own (agent-fabric ADR-053 rules 1-5; bin/fabric-review --engine is the front
door).

    fabric-review --engine codex PR REQUEST[.yaml|.json] [--gateway chatgpt [--codex-home DIR]]
                  [--model M] [--effort LEVEL] [--timeout MIN] [--allow-rationale] [--no-post]

THE MODEL AND ITS LEVEL come from routing (agent-fabric ADR-005, ADR-006):
the openai column's code-review in routing/capabilities.json — gpt-6.1-sol,
the owner's decision of 2026-10-12 — merged with this login's layers as
`fabric-model list` shows them (routing/profiles.json, the local layer
bin/fabric-model writes), and admitted by routing/policies/review-grade.json;
its level from routing/effort.json (high on openai, chosen by the owner the
same day), fitted to the model by tools/fabric/routing.py's openai adapter
and spelled `-c model_reasoning_effort="<level>"`. --model or
AGENT_FABRIC_CODEX_MODEL names another model for one run, --effort or
AGENT_FABRIC_CODEX_EFFORT another level; routing is read only for what they
leave unnamed, and a routing answer that cannot be read (no openai column, a
malformed layer, a model outside the review grade) refuses, saying why,
before anything runs. The routed level is sent on --gateway chatgpt, the
backend the openai column was decided for; the environment's gateway, whose
backend the fabric does not know, gets a level only when one is asked for
(review of #224, F2).

THE GATEWAY, one of two ways. With --gateway chatgpt, review_gateway.py
starts one for this review from the ChatGPT sign-in in DIR (default
~/.codex-chatgpt), provides the two settings below and the account id, and
stops it before anything is posted; every refusal of its (the sign-in, a
token with too little life left, a gateway without plan schema 1 or the
openai-responses protocol) comes before it starts. Without --gateway, the
settings come from the environment:
  AGENT_FABRIC_CODEX_BASE_URL  the ROOT of a gateway process serving
                               openai-responses (http(s)://host:port, no path:
                               Codex posts /responses to the root, ADR-053 §1)
  AGENT_FABRIC_CODEX_KEY       that gateway's local key; it reaches Codex as
                               this variable in Codex's environment, never in
                               a file or an argument
  AGENT_FABRIC_CODEX_MODEL     optional: a model for this run instead of the
                               routed one (--model overrides it); a posted
                               review names whichever ran
  AGENT_FABRIC_CODEX_BIN       the codex binary (default: `codex` on PATH)
  AGENT_FABRIC_CODEX_ACCOUNT_ID  optional: a ChatGPT account id (a UUID),
                               sent by Codex as the provider's
                               ChatGPT-Account-ID header (config.toml's
                               http_headers); the ChatGPT backend needs it
                               beside the token, and it is no secret
  AGENT_FABRIC_CODEX_EFFORT    optional: Codex's model_reasoning_effort for
                               this run (--effort overrides it): none,
                               minimal, low, medium, high or xhigh, passed
                               as -c; without it, routing's level on
                               --gateway chatgpt and none here
Missing the base URL or the key refuses before anything runs, and posts
nothing.

WHAT RUNS. The brief is review_brief.render() of REQUEST, byte for byte, with
the engine's answer-shape section appended and nothing else (rule 1). The
request must be a ranged one whose head is the PR's current head: post-review
records the review on the commit Codex read (--head), so a review of any other
commit would cover that commit and leave the head the gate reads unreviewed. That head is written from git's
plumbing (ls-tree and cat-file, never `git archive`: its export-ignore and export-subst attributes drop and rewrite
tracked files, audit F13) into a scratch directory (never the working copy), verified against `ls-tree` of the
sha, and `codex exec` runs there once per attempt (an attempt is repeated only when the model is at capacity,
below) under a permission profile that reads an allowlist (below) and writes nothing, never `--sandbox read-only`,
which reads the whole filesystem (audit F01), a time budget for each run (20 minutes unless
--timeout; it is not a total: see below), CODEX_HOME and HOME inside the
scratch, and an environment built from an allowlist, so no ANTHROPIC_*/CLAUDE_*
variable, no OPENAI_API_KEY and no ~/.codex reaches it (rules 2-3). CODEX_HOME holds a config.toml whose
model_providers entry carries the gateway: Codex's built-in OpenAI provider
ignores OPENAI_BASE_URL, so a variable alone would send the review to
api.openai.com. The scratch lives under the account's temporary directory
(TMPDIR), outside every working copy and every home's hidden directories —
the places the review class's bash guard refuses to read — and is removed on
every path: success, refusal, failure, timeout, and SIGTERM/SIGHUP/SIGINT.

WHAT THE RUN CAN READ. The profile `reviewer` in the scratch CODEX_HOME's config.toml grants read to Codex's
platform defaults (`:minimal`: the system trees a program needs, /etc included), the extract, the codex
binary and its tool host, and the repository's git history — objects, refs, HEAD, packed-refs, shallow and
the worktree's own HEAD/commondir/gitdir, as review_mcp/sandbox.py binds them — and nothing else: not the
account's home, its secret stores, the repository's files or config, nor the scratch. Before a review starts,
prove_sandbox plants a canary in the scratch, outside that tree, and refuses the review when the canary can
be read, as it refuses one whose sandbox lets a write through.

WHAT THE RUN MUST SHOW. Codex runs with --json, its stdout the JSONL event
stream (its own log lines on stderr, kept apart), and the run is a failed
review unless that stream shows it read the code: no `error` item (the
missing tool host, codex-code-mode-host, is named as such; the one exception is Codex's compaction
heads-up, an advisory below), no failed turn,
at least one command_execution that completed with exit code 0, and a final
agent message. A Codex installed without its tool host ran no command and
answered {"findings": []} from the brief alone, which was posted as a clean
review (2026-10-12); a run that read nothing is never posted.

The compaction heads-up ("Heads up: Long threads and multiple compactions can cause the model to be less
accurate…", Codex 0.162.1) arrives as an `error` item and is no error: an item whose message contains
COMPACTION_ADVISORY is counted apart, refuses nothing, and the run still has to pass every other check
above. The posted report says it in one line after its header lines, because a model that compacted may
have read the early files less exactly. Every other `error` item still refuses.

WHAT IS POSTED. Codex's last message must be ONE JSON object valid against
runtime/claude-code/review/codex-answer.schema.json (also handed to
--output-schema). Anything else — no message, prose, a fence, two objects, a
finding without a fix — is a failed review: no review is posted, the unavailable
statement is (reason `failed`, exit 3) and the reason is said (rule 4). A valid answer is rendered with the engine, the model and the level sent on
its first line and posted by `fabric-pr post-review PR --model codex --head HEAD` from the
request's repository; --no-post prints it instead. Rule 5 is the reader's:
each finding is judged by the review class before it is answered.

WHEN THE MODEL IS UNAVAILABLE. A failed turn whose own message says the chosen
model is at capacity ("Selected model is at capacity", the provider's, and
transient) is run again — a fresh scratch, gateway and sandbox proof each time —
after 10 s, then 20 s, then 60 s, and then stops. A failed turn whose message
says the allowance is spent (Codex's "You've hit your usage limit…", "Quota
exceeded", a workspace out of credits or at its spend cap: ours, until the
window resets) is NOT retried, because a wait of a minute cannot end it: it is
reported at once, with the reset time when the message gives one. Both end in
exit 3 and say which kind; any other failed turn is not retried and ends as
THE PROBE's reasons below say (crash, failed). The messages are the strings of the pinned Codex 0.162.1
binary (tests/test_review_codex.py pins them); a message that matches none of
them is not guessed at. --timeout is each run's budget, so a capacity spell can
take up to four of them plus the 90 s of waits.

THE PROBE. Before anything is extracted or started, one cheap call goes through the gateway
the run would use, with the credentials it would use (probe; --gateway chatgpt included): a
one-word streamed request to /responses, passed only when the stream completes, bounded as a
whole by PROBE_TIMEOUT_S (20 s: a healthy gateway answers in a second or two, and a down API must
cost seconds, not the 20-minute budget of a run that cannot start; #575 lost two). It is made
in this process, the key in a header on the socket and never in an argv or a log, no proxy and no
redirect, nothing of the session's environment read. codex exec starts only when it passed.
The probe's request shape and its allowance wording are not verified against the live ChatGPT
backend (see ALLOWANCE_PROBE_MESSAGES).

Codex never blocks an arm (the owner, 2026-10-13 for the model, 2026-11-12 for everything
else): when the review cannot be had the claude review alone arms, where codex is in the
repository's additional_reviews, and the arm needs a fact on the PR to read. So every failure
to launch or to finish ends in exit 3, "not run, not a failure", and posts, once per head, a
COMMENT review of that commit whose first line is UNAVAILABLE_MARKER's (format_marker;
verdicts.unavailable_of, the arm's reader, is the one parser) and one human line of fixed text.
The marker's reason names which one (REASONS):
  capacity, allowance   the model's, as above (the probe also reads them)
  unreachable           the probe could not connect or read (refused, reset, DNS, TLS)
  probe-failed          the probe was answered with an error or an incomplete stream
  probe-timeout         the probe got no answer within PROBE_TIMEOUT_S
  timeout               codex exec did not finish within --timeout
  crash                 codex exec exited non-zero with no unavailability message
  failed                the run is no review: the sandbox proof, the event stream or the answer
                        was refused, or the head could not be extracted or the scratch written
                        (a link out of the head, a full disk, a pipe); the reason is on stderr
  gateway               --gateway chatgpt started its gateway process and it did not come up
  binary-missing        no codex binary, at the start or when the run started it
What stays a refusal, exit 1 and nothing posted, is what is the caller's to fix: a setting,
routing, the request, a sign-in or gateway installation --gateway refuses before it starts
anything, a head that is not the PR's, and a PR that moved while Codex read. It is not posted when a Codex review of that head already stands
on the PR or an unavailable statement for it does. When the PR cannot be
read to check that, nothing is posted and a warning says so (unknown stays
unknown); two runs racing on one head can both post, and the arm reads the
first. With --no-post the comment is printed to stdout instead, unchecked.

THE LEDGER. A run that started Codex appends one row (v1, tools/fabric/ledger.py) to
<state>/agents/<login>/ledger.jsonl, the file the SubagentStop hook appends the Claude rows to, whatever
became of the run and before the scratch is gone: token counts from the events' turn.completed usage (a
review costs what a failed or refused one costs too), summed over the capacity retries, and the wall time
of the runs, waits excluded. Counts are the account's meter, not a bill: Codex's input_tokens is taken to
include the cached and the cache-write tokens (the Responses API's usage), so input is the remainder;
that is the API's documented shape, not measured against the live backend. turns and first_turn_context are
unknown (null): the events report a turn's total, not its API calls. The status says what became of the
run: completed, failed, timeout, cancelled (a signal), or allowance-exhausted, the over-allowance model
apart from every other failure (the owner's refinement, 2026-10-14); a model at capacity after its retries
is `failed`, status_source codex:capacity. A refusal before Codex started writes no row. The row carries
`account` beyond the hook's v1 keys (Codex rows only): a 12-hex fingerprint of the ChatGPT account the run
used (ledger.account_fingerprint), null when none was named or the row's runs used more than one account, absent from older rows; a reader reads both as
unknown. The row never holds the brief, the answer or any message text. A ledger that cannot be written warns on stderr, and the review is then
not posted: post-review ties the report's header to this row, so exit 1, nothing posted.

exit 0 posted (or printed); 1 refused, nothing posted; 2 usage; 3 the review was not
run or not finished (the probe, the model, the binary, a timeout, a crash, a run that
is no review, the head's extract or the scratch failing): no review posted, the unavailable statement above.
"""
from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gh  # noqa: E402
import ledger  # noqa: E402
import process  # noqa: E402
import review_brief  # noqa: E402
import review_gateway  # noqa: E402
import review_lines  # noqa: E402
import routing  # noqa: E402
from github.review_status.base import Die  # noqa: E402
from github.review_status.config import read_config  # noqa: E402
from github import post_review, review_coverage  # noqa: E402
from github.review_status.verdicts import classify, engine_of, unavailable_of  # noqa: E402
from lint_rules.schema import validate_json  # noqa: E402 — the fleet's no-dependency validator (ADR-040)

# The engine's own files, beside this one: the schema is the contract this
# code validates against, and fabric-pr the one this checkout ships, never
# another tree's that AGENT_FABRIC_ROOT may name.
FABRIC_ROOT = os.path.dirname(os.path.dirname(HERE))
SCHEMA_PATH = os.path.join(FABRIC_ROOT, "runtime", "claude-code", "review", "codex-answer.schema.json")
ENGINE = "codex"
DEFAULT_TIMEOUT_MIN = 20.0
PROVIDER_ID = "fabric-gateway"
PROFILE = "reviewer"   # the permission profile in the scratch CODEX_HOME that codex_home writes
ENV_BASE_URL, ENV_KEY, ENV_MODEL, ENV_BIN = (
    "AGENT_FABRIC_CODEX_BASE_URL", "AGENT_FABRIC_CODEX_KEY", "AGENT_FABRIC_CODEX_MODEL", "AGENT_FABRIC_CODEX_BIN")
ENV_ACCOUNT_ID, ENV_EFFORT = "AGENT_FABRIC_CODEX_ACCOUNT_ID", "AGENT_FABRIC_CODEX_EFFORT"
# The ChatGPT account id is a UUID; the shape is checked because it is written into config.toml as a header value.
ACCOUNT_ID = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
# Codex's model_reasoning_effort values (codex 0.162.1), what --effort and AGENT_FABRIC_CODEX_EFFORT may name. What
# is sent when neither names one is routing's (routing/effort.json, providers.openai), on --gateway chatgpt only:
# the environment's gateway sends no level unless one is asked for, as before the --gateway path existed (review
# of #224, F2).
EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh")
# The class the engine runs and the routing column it reads (routing/capabilities.json providers.openai).
CAPABILITY, PROVIDER = "code-review", "openai"
# Codex's environment is built from these and nothing else: a denylist of
# the session's credentials would miss the next one a launcher adds. Locale
# and CA settings only; HOME, TMPDIR and CODEX_HOME are the scratch's.
CHILD_ENV_PASS = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "LC_MESSAGES", "TZ", "TERM", "SSL_CERT_FILE", "SSL_CERT_DIR")
MAX_ANSWER_BYTES = 1 << 20
# Codex's own egress, outside the gateway: with the plugin feature on a run executes `git ls-remote` and `git fetch` of a GitHub plugin
# repository and opens other connections (strace, codex 0.162.1, a local gateway: 11 git executions and 7 non-loopback connects in 30 s).
# `plugins = false` alone ended all of it in that trial (no git, loopback only); the other features that reach out are switched off
# beside it, so a later version that moves the fetch to one of them does not reopen it. A feature a version does not know is ignored.
EGRESS_FEATURES = ("plugins", "remote_plugin", "plugin_sharing", "apps", "in_app_updates")
SANDBOX_PROOF_TIMEOUT_S = 60
EXIT_UNAVAILABLE = 3
CAPACITY, ALLOWANCE = "capacity", "allowance"
# The other ways a review fails to launch or to finish, each a reason the unavailable marker names (the owner,
# 2026-11-12: the Codex review never blocks an arm). One word each: the arm prints it as written (verdicts.UNAVAILABLE).
UNREACHABLE, PROBE_FAILED, PROBE_TIMEOUT = "unreachable", "probe-failed", "probe-timeout"
TIMEOUT, CRASH, FAILED, GATEWAY, BINARY_MISSING = "timeout", "crash", "failed", "gateway", "binary-missing"
REASONS = (CAPACITY, ALLOWANCE, UNREACHABLE, PROBE_FAILED, PROBE_TIMEOUT, TIMEOUT, CRASH, FAILED, GATEWAY, BINARY_MISSING)
# The probe's bound. A healthy gateway answers a one-word request in a second or two, a cold TLS handshake to the
# backend included; a down API must cost seconds, not the 20-minute budget of a run that cannot start (#575 lost two).
PROBE_TIMEOUT_S = 20.0
PROBE_MAX_BYTES = 64 * 1024
# The fact the arm reads (the owner's policy of 2026-10-13: Codex never blocks). One line, fixed fields, no free text:
# the backend's words stay in the human line below it.
UNAVAILABLE_MARKER = "<!-- agent-fabric-engine-unavailable v1 engine={engine} head={head} reason={reason} at={at} -->"
# The waits before the first, second and third retry of a run whose model was at capacity, then stop (the owner,
# 2026-10-13). Time is an input: tests replace both of these.
CAPACITY_RETRY_DELAYS_S = (10, 20, 60)
_sleep = time.sleep
# What Codex 0.162.1 puts in a failed turn's message when the model cannot be had, read from its binary. The
# apostrophe in "You’ve" is U+2019. Anything not listed is an ordinary failed turn, never retried.
CAPACITY_MESSAGES = ("Selected model is at capacity",)
# The fixed part of Codex 0.162.1's compaction heads-up, which it emits as an `error` item (read from its binary,
# pinned by the test). An advisory about the run, not a failure of it; any other error item still refuses.
COMPACTION_ADVISORY = "Long threads and multiple compactions"
ALLOWANCE_MESSAGES = ("You\u2019ve hit your usage limit", "Quota exceeded", "Your workspace is out of credits",
                      "You hit your spend cap")
# What the backend itself says to the probe, before Codex rewords it into the messages above: error codes of the
# ChatGPT and OpenAI APIs, NOT captured from a live backend by the login that wrote this. A spent allowance worded
# otherwise is still caught as PROBE_FAILED with its HTTP status: same marker, same exit, only the reason's word differs.
ALLOWANCE_PROBE_MESSAGES = ALLOWANCE_MESSAGES + ("usage_limit_reached", "insufficient_quota")
RESET_TIME = re.compile(r"[Tt]ry again at ([^.\n]{1,60})")
# The answer-shape section is the only text the engine adds to the brief
# (ADR-053 rule 1): where it stands and what to answer, never anything
# about the change.
ANSWER_SHAPE = """## Answer (the engine's shape, agent-fabric ADR-053 rule 4)
Your working directory is an extract of the range's head, without history; the range's history
is in the repository named above, whose git objects and refs are all of it you can read. Both are read-only for you.
Answer with ONE JSON object and nothing else — no prose, no code fence:
{"findings": [{"level": "P1|P2|P3", "file": "<path from the repository root>", "line": <line at the head, >= 1>,
  "scenario": "<the inputs or state and the steps that make it fail>",
  "expected": "<what must happen instead>", "fix": "<the smallest change that makes it hold>"}]}
P1 breaks a requirement or invariant on a path that runs; P2 is a defect a reachable input or state
triggers; P3 is anything else worth fixing. A finding about code the range did not change is
reported only if the range makes it reachable. No findings: {"findings": []}.
"""


# Asked only when the answer schema has the field: a strict schema rejects what it does not list, so a prompt asking
# for it before the schema carries it would fail every review (ADR-065 §2 C; the schema is fabric-coordinator's).
COVERAGE_SHAPE = """The object also carries "coverage", what you read of the range:
 "coverage": {"paths": [{"path": "<every path `git diff --name-only` of the range lists>", "status": "read|not read",
  "reason": "<why, when not read; else an empty string>"}], "lenses": [{"lens": "<each lens of the brief>",
  "status": "applied|not applied"}]}
Name every path of the range once, "read" only for a file you read in full. A file whose output was cut off
is read in parts (for example `sed -n 'a,bp'`) until every line has been seen, and only then marked "read"."""

# Same terms as review_brief.COVERAGE_RULE. Asked only when the schema's coverage object has the field, like
# COVERAGE_SHAPE itself: a strict schema rejects what it does not list. Without it a range of a thousand paths cannot be
# posted at all, the block over its size cap being the failure the answer cannot repair.
DEFAULT_SHAPE = """For paths you treated alike (a memory drain's thousand), "coverage" may instead carry
 "default": {"status": "read|not read", "reason": "<why, when not read; else an empty string>"}
the entry of every path of the range the "paths" array does not name; a path you name keeps its own entry, and a path
outside the range is refused. Name only the paths that differ, and "default" is then required. Otherwise "default" is
null. A "not read" default keeps the review from counting as coverage of the head. One exception: a drain writers
file ("drain-writers.json") marked "not read" with the reason "machine-checked" is checked by its shape against the
head instead, and counts only where that check passes."""


def answer_shape() -> str:
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        props = json.load(f).get("properties", {})
    shape = ANSWER_SHAPE + (COVERAGE_SHAPE + "\n" if "coverage" in props else "")
    if "default" in props.get("coverage", {}).get("properties", {}):
        shape += DEFAULT_SHAPE + "\n"
    return shape


class Refused(Exception):
    """Nothing ran that could post; the message says why."""


class FailedReview(Exception):
    """The review could not be had, whether Codex never started or its run ended as no review. Raised inside the run,
    where guarded() turns it into the unavailable statement; it never reaches main."""


class RunTimeout(FailedReview):
    """Codex did not answer within the run's budget (the ledger's status `timeout`)."""


class CodexCrash(FailedReview):
    """Codex exited non-zero without saying the model is unavailable."""


class GatewayDown(FailedReview):
    """--gateway chatgpt could not start its gateway process."""


class BinaryMissing(FailedReview):
    """The codex binary could not be started at the moment of the run (gone or not executable since it was found)."""


class NoBinary(Refused):
    """No codex binary at the start. `model` is the model the settings had resolved, so the caller can go on to name the
    head: the unavailable marker is pinned to it."""

    def __init__(self, message: str, model: str) -> None:
        super().__init__(message)
        self.model = model


class ModelUnavailable(FailedReview):
    """The review cannot be had: kind CAPACITY (the provider's, transient), ALLOWANCE (ours, until its window resets)
    or another of REASONS (the probe failed, the run timed out or crashed, the binary is missing). The owner's rule is that
    Codex never blocks an arm, so every one of them is a statement on the PR and exit 3, "not run", never a defect: a
    caller tells it from a failed review by its exit status."""

    def __init__(self, kind: str, backend: str, reset: str | None = None) -> None:
        super().__init__(backend)
        self.kind, self.backend, self.reset = kind, backend, reset
        self.runs = 1

    def report(self) -> str:
        runs = self.runs
        if self.kind not in (CAPACITY, ALLOWANCE):
            return f"the Codex review could not be had ({self.kind}): {self.backend}"
        if self.kind == CAPACITY:
            return (f"the Codex model is unavailable: at capacity, the provider's and transient (after {runs} run(s), "
                    f"retried after {', '.join(f'{d:g}' for d in CAPACITY_RETRY_DELAYS_S)} s) — Codex said: {self.backend}")
        when = f"it resets {self.reset}" if self.reset else "the backend gave no reset time"
        return (f"the Codex model is unavailable: over the allowance, ours, until its window resets ({when}); "
                f"not retried — Codex said: {self.backend}")


class _Signalled(BaseException):
    """A termination signal, raised so every `finally` below runs."""


# --- settings ----------------------------------------------------------------

def settings(environ: dict[str, str]) -> tuple[str, str]:
    """(base_url, key) of the environment's gateway, or Refused naming every missing one."""
    return gateway_settings(environ)


def gateway_settings(environ: dict[str, str]) -> tuple[str, str]:
    """(base_url, key) of the gateway, checked: its root, and neither the session's URL nor its credential."""
    base = (environ.get(ENV_BASE_URL) or "").strip()
    key = environ.get(ENV_KEY) or ""
    missing = [n for n, v in ((ENV_BASE_URL, base), (ENV_KEY, key)) if not v]
    if missing:
        raise Refused(f"not set: {', '.join(missing)} — the Codex engine runs only through a gateway serving "
                      "openai-responses, with its local key (agent-fabric ADR-053 rule 3); nothing was run or posted")
    # A key HTTP cannot carry as a header value (a trailing newline from an unstripped key file) would make
    # http.client quote the whole header, key included, in its ValueError: refused here, never echoed.
    if not (key.isascii() and key.isprintable()):
        raise Refused(f"{ENV_KEY} holds a character that is not printable ASCII (a trailing newline?); the key is not shown")
    parts = urlsplit(base)
    if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password
            or parts.path not in ("", "/") or parts.query or parts.fragment):
        raise Refused(f"{ENV_BASE_URL} must be the root of the gateway (http(s)://host:port), not {base!r}")
    # The session's own Anthropic gateway and credential must never reach
    # Codex (rule 3): the same URL or the same secret given twice is a
    # misconfiguration, not a second gateway.
    session_url = (environ.get("ANTHROPIC_BASE_URL") or "").strip().rstrip("/")
    if session_url and base.rstrip("/") == session_url:
        raise Refused(f"{ENV_BASE_URL} is the session's ANTHROPIC_BASE_URL; Codex needs its own Responses gateway")
    if key in {environ.get(n) or "" for n in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")} - {""}:
        raise Refused(f"{ENV_KEY} is the session's Anthropic credential; Codex takes its gateway's local key")
    return base.rstrip("/"), key


class Route:
    """This login's routing for the engine: code-review on openai, merged with its layers, as `fabric-model list`
    resolves it. Read only when an override leaves something unnamed; Refused when it cannot be read."""

    def __init__(self) -> None:
        why = "the routing answer for code-review on openai cannot be read"
        try:
            identity = _identity()
            self.agent = identity.current_agent()
            self.role = identity.binding_record(self.agent).role
            # The local layer's path from the identity beside this file, never another tree's: routing's own
            # local_override_path loads runtime/identity.py from the routing root, which a test may point elsewhere.
            self.local = routing.load_local(path=os.path.join(identity.agent_state_dir(self.agent),
                                                              routing.LOCAL_OVERRIDE))
            self.resolved = routing.resolve(CAPABILITY, PROVIDER, self.role, self.agent, self.local)
        except (KeyError, ValueError, OSError) as e:
            raise Refused(f"{why}: {e.args[0] if isinstance(e, KeyError) and e.args else e} — or name the model "
                          f"and the level for this run (--model or {ENV_MODEL}, --effort or {ENV_EFFORT}); nothing "
                          "was run or posted") from None
        except SystemExit as e:  # runtime/identity.py refuses a broken binding by exiting
            raise Refused(f"{why}: {e} — nothing was run or posted") from None

    def model(self) -> str:
        """The routed model, when it is the one that runs. The review grade gates it as the launcher gates the
        review class's (routing/policies/review-grade.json): a layer is where an unreviewed model would otherwise
        arrive. An explicit --model is the operator's own for one run, names itself on the posted review, and is
        not gated — nor refused for a routed model it replaces."""
        model = self.resolved["model"]
        if not routing.review_grade_ok(model, provider=PROVIDER):
            raise Refused(f"the routing answer for {CAPABILITY} on {PROVIDER} is {model!r} (from "
                          f"{self.resolved['source']}), which routing/policies/review-grade.json does not admit; "
                          "nothing was run or posted")
        return model

    def effort(self, model: str) -> str | None:
        """Routing's level for `model` — the routed one, or an override, fitted by the openai adapter — or None
        when it knows of none to send."""
        try:
            e = routing.effort_for(CAPABILITY, PROVIDER, model, self.role, self.agent, self.local)
        except (KeyError, ValueError) as err:
            raise Refused(f"the routed reasoning level cannot be read: {err}; nothing was run or posted") from None
        return e.get("level")


def _identity():
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_identity", os.path.join(FABRIC_ROOT, "runtime", "identity.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def codex_settings(environ: dict[str, str], model_flag: str | None, route: Route | None = None) -> tuple[str, str]:
    """(model, codex binary): what Codex is asked for and what runs it, both needed before any gateway starts. The
    model is --model, else AGENT_FABRIC_CODEX_MODEL, else routing's (`route`, read here if not given)."""
    model = (model_flag or environ.get(ENV_MODEL) or "").strip()
    if not model:
        model = (route or Route()).model()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]*", model):
        raise Refused(f"model {model!r} is not a model name")
    binary = environ.get(ENV_BIN) or shutil.which("codex", path=environ.get("PATH")) or ""
    if not binary or not os.access(binary, os.X_OK):
        raise NoBinary(f"no codex binary ({ENV_BIN}, or `codex` on PATH)", model)
    return model, binary


def account_id(environ: dict[str, str]) -> str | None:
    """AGENT_FABRIC_CODEX_ACCOUNT_ID, UUID-shaped, or None when unset or empty."""
    value = (environ.get(ENV_ACCOUNT_ID) or "").strip()
    if not value:
        return None
    if not ACCOUNT_ID.fullmatch(value):
        raise Refused(f"{ENV_ACCOUNT_ID} is not an account id (a UUID); nothing was run or posted")
    return value


def effort(environ: dict[str, str], flag: str | None, routed: str | None) -> str | None:
    """--effort, else AGENT_FABRIC_CODEX_EFFORT, else `routed` (None: Codex's own); one of Codex's levels."""
    value = flag or environ.get(ENV_EFFORT) or routed
    if value is None:
        return None
    value = value.strip()
    if value not in EFFORTS:
        raise Refused(f"reasoning effort {value!r} is not one of {', '.join(EFFORTS)}")
    return value


# --- the request and the head ------------------------------------------------

def _git(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Refused(f"git {' '.join(args)} in {repo}: {r.stderr.strip() or 'failed'}")
    return r.stdout.strip()


def load_request(path: str, allow_rationale: bool, pr: str | None = None) -> tuple[dict, str]:
    """The request and its rendered brief, unchanged (rule 1) but for the PR number: a request that names none is told the one
    this review is for, so the dispatch header carries it and the cost reaches that PR (a request's own number wins)."""
    with open(path, encoding="utf-8") as f:
        req = review_brief.parse_request(f.read())
    if pr is not None:
        req.setdefault("pr", pr)
    if req.get("mode") == "finding-adjudication":
        # render_review writes Finding: lines only, and post-review posts a finding-adjudication's report only as
        # judgements (ADR-065 §5 rule 5, A 2026-12-06): refused here, before a run is spent on a report that cannot post.
        raise Refused("the Codex engine cannot adjudicate: its report carries Finding: lines only, never the Judgement: "
                      "lines an adjudication is; adjudicate with the review class (fabric-review next --adjudicate)")
    brief = review_brief.render(req, allow_rationale=allow_rationale, engine="codex", purpose="second-engine-review")
    if not req.get("range"):
        raise Refused("the Codex engine reviews a pushed head: the request needs a range, not a diff file")
    return req, brief


def range_head(req: dict) -> str:
    head = req["range"].split("..", 1)[1]
    return _git(req["repository"], "rev-parse", "--verify", "-q", f"{head}^{{commit}}")


def label_start(req: dict, head: str, pr: str) -> int:
    """The label number a full review or a re-review of PR `pr` starts at: past every label its reviews used, read by the reader and
    the accounts the Claude brief uses (review_brief.carried_findings). `pr` is the one the review is posted to, not
    the request's own (load_request lets a request name another): the labels that matter are the posted-to PR's. 1 for
    a request that raises no finding. A PR whose reviews cannot be listed or read is refused: its labels are unknown,
    and a guess would collide."""
    # A re-review raises findings too, and post-review refuses a label the PR already has: only an adjudication, which
    # raises none, starts nowhere.
    if req.get("mode") not in ("review", "re-review"):
        return 1
    handed, refusals = review_brief.carried_findings(int(pr), head, req["repository"])
    if refusals:
        # Only each refusal's cause: the rest of the brief's text advises leaving pr out and speaks of findings carried
        # into the review, neither of which means anything here (the CLI's PR is read either way, Codex carries none).
        causes = "; ".join(re.split(r", so the findings|: what they left open", r.removeprefix("pr: "))[0] for r in refusals)
        raise Refused(f"PR #{pr}'s earlier labels are unknown, so this review's cannot be numbered past them; "
                      f"nothing posted ({causes})")
    return handed["next"]


def pr_head(repo: str, pr: str) -> str:
    """The PR's head commit as GitHub has it now: the one a request must name, as the commit the gate reads."""
    out = ""
    try:
        out = gh.run(["pr", "view", pr, "--json", "headRefOid,state"], cwd=repo, timeout=60, what=f"gh pr view {pr}")
        oid = json.loads(out).get("headRefOid")
    except gh.GhError as e:
        raise Refused(f"could not read the head of PR #{pr}: {e.stderr.strip() or e.reason}") from None
    except (ValueError, AttributeError):
        oid = None
    if not isinstance(oid, str) or not re.fullmatch(r"[0-9a-f]{40}", oid):
        raise Refused(f"could not read the head of PR #{pr}: {out.strip()[:200]}")
    return oid


# --- the scratch -------------------------------------------------------------

def scratch_root(repo: str, environ: dict[str, str]) -> str:
    """The account's temporary directory, refused if it lies inside the
    working copy (rule 2) or a home's hidden directory, where the review
    class's guard would refuse to read it."""
    root = os.path.realpath(tempfile.gettempdir())
    top = os.path.realpath(repo)
    home = os.path.realpath(environ.get("HOME") or os.path.expanduser("~"))
    inside = lambda p, d: p == d or p.startswith(d.rstrip("/") + "/")  # noqa: E731
    hidden = inside(root, home) and any(part.startswith(".") for part in os.path.relpath(root, home).split("/"))
    if inside(root, top) or hidden or root == home:
        raise Refused(f"the temporary directory {root} is inside the working copy or a home's hidden directory; "
                      "point TMPDIR elsewhere")
    return root


GIT_COMMON_TREES = ("objects", "refs")
GIT_COMMON_FILES = ("HEAD", "packed-refs", "shallow")
GIT_OWN_FILES = ("HEAD", "commondir", "gitdir")
EXTRACT_TIMEOUT_S = 300


def _tree(repo: str, commit: str) -> list[tuple[str, str, bytes]]:
    """(mode, oid, path) of every entry of the commit's tree, as `ls-tree` lists it: the committed tree itself, which no
    attribute of the repository (export-ignore, export-subst) reads."""
    r = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-z", "--full-tree", commit], capture_output=True, timeout=60)
    if r.returncode != 0:
        raise Refused(f"git ls-tree {commit[:12]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    entries = []
    for rec in r.stdout.split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, _kind, oid = meta.decode("ascii").split(" ")
            entries.append((mode, oid, path))
    return entries


def _entry_path(path: bytes) -> bytes:
    parts = path.split(b"/")
    if any(p in (b"", b".", b"..") or p.lower() == b".git" for p in parts):
        raise Refused(f"the head holds a path that cannot be extracted: {os.fsdecode(path)!r}")
    return path


def _blobs(repo: str, oids: list[str]):
    """(oid, content) of each blob, one `cat-file --batch` asked and answered in turn so neither side's pipe fills."""
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    watchdog = threading.Timer(EXTRACT_TIMEOUT_S, p.kill)
    watchdog.start()
    try:
        for oid in oids:
            p.stdin.write(oid.encode("ascii") + b"\n")
            p.stdin.flush()
            head = p.stdout.readline().split()
            if len(head) != 3 or head[1] != b"blob" or head[0].decode("ascii") != oid:
                raise Refused(f"git cat-file did not return blob {oid} (killed after {EXTRACT_TIMEOUT_S} s if it hung): {b' '.join(head).decode('utf-8', 'replace')!r}")
            data = p.stdout.read(int(head[2]))
            if len(data) != int(head[2]) or p.stdout.read(1) != b"\n":
                raise Refused(f"git cat-file returned blob {oid} cut short")
            yield oid, data
    finally:
        watchdog.cancel()
        p.stdin.close()
        p.stdout.close()
        p.kill()
        p.wait(timeout=60)


def extract(repo: str, commit: str, dest: str) -> None:
    """The commit's raw tree into dest, from git's plumbing (ls-tree, cat-file), then verified against `ls-tree` of the
    same commit. Not `git archive`: that honours the repository's export-ignore and export-subst, so a tracked file
    could vanish or change on the way to the reviewer (agent-fabric audit F13). The working copy is only read."""
    os.makedirs(dest, mode=0o700)
    entries = [(m, o, _entry_path(p)) for m, o, p in _tree(repo, commit)]
    root = os.fsencode(dest)
    # A name that is both an entry and the directory of another (d a link, d/evil a file) would have the file written
    # through the link, outside the extract, before any check of the link could run: refused before anything is written.
    names = [path for _mode, _oid, path in entries]
    taken = set(names)
    seen: set[bytes] = set()
    for path in names:
        if path in seen:
            raise Refused(f"the head names the path {os.fsdecode(path)!r} twice")
        seen.add(path)
    for path in names:
        for i in range(1, path.count(b"/") + 1):
            if b"/".join(path.split(b"/")[:i]) in taken:
                raise Refused(f"the head names {os.fsdecode(b'/'.join(path.split(b'/')[:i]))!r} as both an entry and a directory "
                              f"(under it: {os.fsdecode(path)!r})")
    by_oid: dict[str, list[tuple[str, bytes]]] = {}
    for mode, oid, path in entries:
        if mode != "160000":
            by_oid.setdefault(oid, []).append((mode, path))
    links: list[tuple[bytes, bytes]] = []
    for oid, data in _blobs(repo, sorted(by_oid)):
        for mode, path in by_oid[oid]:
            target = os.path.join(root, path)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if mode == "120000":
                links.append((data, target))   # after every file and directory exists, never before: see the check above
            else:
                with open(target, "xb") as f:
                    f.write(data)
                os.chmod(target, 0o755 if mode == "100755" else 0o644)
    for data, target in links:
        os.symlink(data, target)
    for mode, _oid, path in entries:
        if mode == "160000":   # a submodule is an empty directory, as `git archive` leaves it
            os.makedirs(os.path.join(root, path), exist_ok=True)
    # Resolved, not read off the text: a link may leave only through another link of the tree (p/q -> .., then
    # x -> p/q/p/q/../../f), which no lexical test of one target sees. Codex reads some files of its working directory
    # (AGENTS.md) outside the command sandbox, so a link there would carry an outside file to the model.
    inside = os.path.realpath(root)
    for mode, _oid, path in entries:
        if mode == "120000":
            resolved = os.path.realpath(os.path.join(root, path))
            if os.path.commonpath([resolved, inside]) != inside:
                raise Refused(f"{os.fsdecode(path)!r} is a link out of the head: it resolves to {os.fsdecode(resolved)!r}")
    verify_extract(dest, entries)


def verify_extract(dest: str, entries: list[tuple[str, str, bytes]]) -> None:
    """The directory holds exactly the tree's files, links and submodule directories, each file's bytes hashing to its
    blob id and its mode as committed: what the reviewer reads is what was committed, or the review does not start."""
    root = os.fsencode(dest)
    want = {path: (mode, oid) for mode, oid, path in entries}
    found: dict[bytes, tuple[str, bytes | None]] = {}
    dirs: set[bytes] = set()

    def walk(directory: bytes, prefix: bytes) -> None:
        with os.scandir(directory) as it:
            for e in it:
                rel = prefix + e.name
                if e.is_symlink():
                    found[rel] = ("120000", os.readlink(e.path))
                elif e.is_dir(follow_symlinks=False):
                    dirs.add(rel)
                    walk(e.path, rel + b"/")
                else:
                    found[rel] = ("100755" if os.stat(e.path).st_mode & 0o111 else "100644", None)
    walk(root, b"")
    leaves = {path for path, (mode, _) in want.items() if mode != "160000"}
    submodules = {path for path, (mode, _) in want.items() if mode == "160000"}
    parents = {b"/".join(path.split(b"/")[:i]) for path in want for i in range(1, len(path.split(b"/")))}
    if set(found) != leaves or dirs != parents | submodules:
        extra = sorted((set(found) - leaves) | (dirs - parents - submodules))
        missing = sorted((leaves - set(found)) | ((parents | submodules) - dirs))
        raise Refused(f"the extract of the head differs from its tree: missing {[os.fsdecode(p) for p in missing[:5]]}, "
                      f"extra {[os.fsdecode(p) for p in extra[:5]]}")
    for path in sorted(leaves):
        mode, oid = want[path]
        got_mode, link = found[path]
        full = os.path.join(root, path)
        algorithm = {40: "sha1", 64: "sha256"}.get(len(oid))
        if algorithm is None:
            raise Refused(f"{oid!r} is not an object id")
        h = hashlib.new(algorithm)
        h.update(b"blob %d\0" % (len(link) if link is not None else os.stat(full).st_size))
        if link is not None:
            h.update(link)
        else:
            with open(full, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
        if h.hexdigest() != oid or got_mode != mode:
            raise Refused(f"the extract of {os.fsdecode(path)!r} differs from the head's (mode {got_mode} against {mode}, or other bytes)")


def history_paths(repo: str) -> list[str]:
    """What of the repository the reviewer may read: its history and nothing of its files, config, hooks or logs — the
    allowlist review_mcp/sandbox.py binds for the same reason. A path that is absent (no packed-refs, no shallow) is left out."""
    common = os.path.realpath(_git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    own = os.path.realpath(_git(repo, "rev-parse", "--path-format=absolute", "--git-dir"))
    wanted = [os.path.join(common, n) for n in GIT_COMMON_TREES + GIT_COMMON_FILES]
    if own != common:
        wanted += [os.path.join(own, n) for n in GIT_OWN_FILES]
    dotgit = os.path.join(os.path.realpath(_git(repo, "rev-parse", "--show-toplevel")), ".git")
    if os.path.isfile(dotgit):   # a linked worktree's pointer to its git directory
        wanted.append(dotgit)
    return [p for p in wanted if os.path.exists(p)]


def readable_paths(binary: str, workdir: str, repo: str) -> list[str]:
    """Every path the profile grants read beyond Codex's platform defaults, in order and once: the extract, Codex itself
    (it runs its sandbox helper from its own binary) with its tool host beside it, and the repository's history."""
    real = os.path.realpath(binary)
    paths = [os.path.realpath(workdir), real, os.path.join(os.path.dirname(real), "codex-code-mode-host"), *history_paths(repo)]
    return [p for p in dict.fromkeys(paths) if os.path.exists(p)]


def _toml_str(s: str) -> str:
    return json.dumps(s)  # a JSON string is a valid TOML basic string for what is written here


def codex_home(scratch: str, base_url: str, account: str | None = None, readable: tuple[str, ...] | list[str] = ()) -> str:
    """An isolated CODEX_HOME: the gateway as the one provider, the key read
    from ENV_KEY in Codex's environment, nothing persisted that outlives it.
    With an account id, the provider sends it as ChatGPT-Account-ID on every
    request: the ChatGPT backend needs it beside the bearer token, the gateway
    passes it through (it strips only credential carriers), and it is not a
    secret, so a static header is where it belongs.

    The permission profile PROFILE reads Codex's platform defaults (`:minimal`) and `readable`, and writes nothing. It
    replaces `sandbox_mode = "read-only"`, which Codex 0.162.1 reads as read access to the whole filesystem (audit F01);
    the two cannot be set together, so there is no `sandbox_mode` here and no --sandbox on the command line."""
    home = os.path.join(scratch, "codex-home")
    os.makedirs(home, mode=0o700)
    headers = f"http_headers = {{ {_toml_str('ChatGPT-Account-ID')} = {_toml_str(account)} }}\n" if account else ""
    with open(os.path.join(home, "config.toml"), "w", encoding="utf-8") as f:
        f.write(f"model_provider = {_toml_str(PROVIDER_ID)}\n"
                f'approval_policy = "never"\ndefault_permissions = {_toml_str(PROFILE)}\n\n'
                f"[permissions.{PROFILE}.filesystem]\n" + '":minimal" = "read"\n'
                + "".join(f"{_toml_str(path)} = \"read\"\n" for path in dict.fromkeys(readable)) + "\n"
                '[history]\npersistence = "none"\n\n'
                "[features]\n" + "".join(f"{name} = false\n" for name in EGRESS_FEATURES) + "\n"
                f"[model_providers.{PROVIDER_ID}]\n"
                f'name = "agent-fabric gateway (openai-responses)"\n'
                f"base_url = {_toml_str(base_url)}\n"
                'wire_api = "responses"\n'
                f"env_key = {_toml_str(ENV_KEY)}\n"
                + headers)
    return home


def child_env(environ: dict[str, str], scratch: str, home: str, key: str) -> dict[str, str]:
    env = {k: environ[k] for k in CHILD_ENV_PASS if environ.get(k)}
    for d in ("home", "tmp"):
        os.makedirs(os.path.join(scratch, d), mode=0o700, exist_ok=True)
    env.update(HOME=os.path.join(scratch, "home"), TMPDIR=os.path.join(scratch, "tmp"), CODEX_HOME=home,
               NO_COLOR="1", **{ENV_KEY: key})
    assert not any(k.startswith(("ANTHROPIC_", "CLAUDE", "OPENAI_")) for k in env), "a session credential in Codex's env"
    return env


# --- the probe ---------------------------------------------------------------

def _probe_failure(kind: str, text: str, key: str) -> ModelUnavailable:
    """The backend's words, untrusted: one line, bounded, the key never in them."""
    return ModelUnavailable(kind, _one_line(text.replace(key, "[key]"))[:300])


def _expire(sock: socket.socket, expired: threading.Event) -> None:
    """The probe's deadline: a shut socket ends whatever read the probe is blocked in. The event is set first and
    is the only evidence of the deadline: that read ends as an empty chunk, an OSError or, on a TLS socket whose
    state the shutdown clears under the reader, a ValueError or AttributeError, and the probe must call all of them a timeout."""
    expired.set()
    with contextlib.suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)


def probe(base_url: str, key: str, account: str | None, model: str) -> None:
    """One cheap call through the gateway the run would use, with the credentials it would use: is the API reachable
    and the allowance not spent. Returns when the model answered a one-word request; raises ModelUnavailable with the
    kind that says why not, and codex exec starts only after it returned (the owner, 2026-11-12).

    Made in this process with http.client, not by a subprocess and not through urllib: the key travels in a header
    on the socket, never in an argv or a log line; no proxy variable of the session is honoured (the gateway is the
    run's own, on loopback for --gateway chatgpt) and no redirect is followed. Nothing of the session's environment
    is read here. The whole call after the name is resolved is bounded by PROBE_TIMEOUT_S: a watchdog shuts the socket at the
    deadline, because a per-read timeout is reset by every byte a trickling gateway sends. The name lookup is the system
    resolver's (the gateway is a loopback or an address the settings name); it is not bounded here.

    The request is the Responses API's smallest form with the streaming the ChatGPT backend requires; it is passed
    only when the stream ends in response.completed. NOT verified against the live ChatGPT backend by the login that
    wrote it (no sign-in here): the stand-in in tests/test_review_codex.py serves the shapes it expects."""
    parts = urlsplit(base_url)
    deadline = time.monotonic() + PROBE_TIMEOUT_S
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept": "text/event-stream"}
    if account:
        headers["ChatGPT-Account-ID"] = account
    body = json.dumps({"model": model, "instructions": "Answer with the single word ok.", "store": False, "stream": True,
                       "input": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "ok?"}]}]})
    connect = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connect(parts.hostname, parts.port, timeout=PROBE_TIMEOUT_S)
    text = b""
    watchdog: threading.Timer | None = None
    expired = threading.Event()
    try:
        conn.connect()
        sock = conn.sock
        watchdog = threading.Timer(max(deadline - time.monotonic(), 0.0), _expire, (sock, expired))
        watchdog.daemon = True
        watchdog.start()
        conn.request("POST", "/responses", body.encode("utf-8"), headers)
        resp = conn.getresponse()
        status = resp.status
        while len(text) < PROBE_MAX_BYTES and b"response.completed" not in text and not resp.isclosed():
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            sock.settimeout(left)   # the deadline over the whole call, not a per-read timeout that a trickle resets
            chunk = resp.read1(4096)
            if not chunk:
                break
            text += chunk
        if expired.is_set() and b"response.completed" not in text:
            raise TimeoutError
    except (TimeoutError, socket.timeout):
        raise ModelUnavailable(PROBE_TIMEOUT, f"no answer within {PROBE_TIMEOUT_S:g} s") from None
    except (OSError, http.client.HTTPException) as e:
        if expired.is_set() or time.monotonic() >= deadline:   # the watchdog's shutdown surfaces as a closed socket, not a timeout
            raise ModelUnavailable(PROBE_TIMEOUT, f"no answer within {PROBE_TIMEOUT_S:g} s") from None
        raise _probe_failure(UNREACHABLE, f"{type(e).__name__}: {e}", key) from None
    except (ValueError, AttributeError) as e:
        if expired.is_set():
            raise ModelUnavailable(PROBE_TIMEOUT, f"no answer within {PROBE_TIMEOUT_S:g} s") from None
        if not isinstance(e, ValueError):
            raise
        # http.client's own text quotes the offending header, which is the key's: say it without the value.
        raise Refused("the probe's request cannot be formed (a header value http.client refuses); the key is not shown") from None
    finally:
        if watchdog is not None:
            watchdog.cancel()
        conn.close()
    said = text.decode("utf-8", "replace").replace(key, "[key]")   # untrusted, and a gateway may echo its headers
    if unavailable_kind := unavailable(said, ALLOWANCE_PROBE_MESSAGES):
        raise unavailable_kind
    if status != 200:
        raise _probe_failure(PROBE_FAILED, f"HTTP {status}: {said}", key)
    if "response.completed" not in said:
        raise _probe_failure(PROBE_FAILED, f"the stream ended without completing: {said}", key)


# --- running Codex once ------------------------------------------------------

START_PROBE_EXIT, REFUSED_PROBE_EXIT, WRITTEN_PROBE_EXIT = 42, 43, 7
READ_PROBE_EXIT, CONTROL_PROBE_EXIT = 9, 44   # the canary was read; the workspace's own file could not be


def _spawn_failure(binary: str, e: OSError) -> OSError | BinaryMissing:
    """The OSError of starting `binary` itself (it went away or lost its execute bit since codex_settings found it) is a
    missing binary; any other OSError (a pipe, a full disk) is not about the binary and stays what it is."""
    if isinstance(e, (FileNotFoundError, PermissionError)) and e.filename == binary:
        return BinaryMissing(f"the codex binary cannot be started: {e.strerror}")
    return e


def prove_sandbox(binary: str, workdir: str, env: dict[str, str]) -> None:
    """The review's sandbox must start, must refuse a write and must refuse a read outside its allowlist, or the review does not run.
    Codex's sandbox is bubblewrap, which needs unprivileged user namespaces; a host that refuses them (CI's Ubuntu 24.04) fails the review
    with one line and runs nothing wider: no fallback to a sandbox that writes or to none, and nothing in this module names one (ADR-053 rule 2).

    Each probe answers with an exit status of its own, which the sandbox hands back from the command it ran: a sandbox that exits 0
    without running anything proves nothing (the start probe wants START_PROBE_EXIT, the write probe REFUSED_PROBE_EXIT, and
    WRITTEN_PROBE_EXIT says the write happened). The write is tried at a path of a fresh random name in the extract, which the pull
    request controls: a fixed name could be planted (a file, a dangling link, a link to /dev/null) to make a sound sandbox look broken.
    The read probe plants a canary of a fresh random name beside the extract, in the scratch and so outside the profile's allowlist, and
    wants it unreadable (REFUSED_PROBE_EXIT) while a file of the extract, read in the same command, is readable: READ_PROBE_EXIT says
    the canary was read, CONTROL_PROBE_EXIT that nothing could be, which would make a refusal mean nothing. A probe that outlives
    SANDBOX_PROOF_TIMEOUT_S is ended with its whole process group, as run_codex ends Codex."""
    token = secrets.token_hex(8)
    probe = os.path.join(workdir, f".fabric-write-probe-{token}")
    control = os.path.join(workdir, f".fabric-read-control-{token}")
    canary = os.path.join(os.path.dirname(os.path.realpath(workdir)), f".fabric-read-canary-{token}")
    sh = "/bin/sh"
    probes = (
        ("start", [sh, "-c", f"exit {START_PROBE_EXIT}"], START_PROBE_EXIT),
        ("refuse a write", [sh, "-c", f'touch "$1" 2>/dev/null && exit {WRITTEN_PROBE_EXIT}; exit {REFUSED_PROBE_EXIT}', "sh", probe],
         REFUSED_PROBE_EXIT),
        ("refuse a read outside its allowlist",
         [sh, "-c", f'cat "$2" >/dev/null 2>&1 || exit {CONTROL_PROBE_EXIT}; cat "$1" >/dev/null 2>&1 && exit {READ_PROBE_EXIT}; '
                    f'exit {REFUSED_PROBE_EXIT}', "sh", canary, control], REFUSED_PROBE_EXIT))
    with open(control, "w", encoding="utf-8") as f:
        f.write("control\n")
    with open(canary, "w", encoding="utf-8") as f:
        f.write(f"canary {token}\n")
    try:
        for label, command, wanted in probes:
            argv = [binary, "sandbox", "-P", PROFILE, "-C", workdir, "--", *command]
            try:
                with process.group(argv, label="fabric-review", sweep=True, env=env, cwd=workdir, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                    _, err = p.communicate(timeout=SANDBOX_PROOF_TIMEOUT_S)
            except OSError as e:
                raise _spawn_failure(binary, e) from None
            except subprocess.TimeoutExpired:
                raise FailedReview(f"the read-only sandbox did not {label} within {SANDBOX_PROOF_TIMEOUT_S} s; no wider one is used") from None
            if p.returncode != wanted:
                why = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", err.decode("utf-8", "replace").replace(env.get(ENV_KEY, "\0"), "[key]"))[-200:].strip()
                if p.returncode == WRITTEN_PROBE_EXIT and label == "refuse a write":
                    raise FailedReview("the read-only sandbox cannot refuse a write (exit 7); no wider one is used")
                if p.returncode == READ_PROBE_EXIT and label.startswith("refuse a read"):
                    raise FailedReview("the read-only sandbox lets a file outside its allowlist be read (the canary was); no wider one is used")
                if p.returncode == CONTROL_PROBE_EXIT and label.startswith("refuse a read"):
                    raise FailedReview("the read-only sandbox cannot read the extract it was given, so its refusal of a read proves nothing; no wider one is used")
                ran = "ran nothing it was asked" if p.returncode == 0 else f"exit {p.returncode}"
                raise FailedReview(f"the read-only sandbox cannot {label} ({ran}: {why}); no wider one is used")
        if os.path.lexists(probe):
            raise FailedReview("the sandbox let a write through; no review is run in a writable tree")
    finally:
        for path in (control, canary):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(path)


class Observed:
    """What the ledger row is made of: each run's events, in order, with the wall time it took."""

    def __init__(self) -> None:
        self.runs: list[CodexRun] = []
        self.started_at: str | None = None   # the first run's start, UTC
        self.seconds = 0.0
        self.status: tuple[str, str] | None = None   # (status, status_source) of the run's end
        self.facts: dict = {}                          # ledger_row's keyword arguments that the review knows
        self.accounts: set[str | None] = set()         # the account (ledger.account_fingerprint, None unnamed) of each run that started Codex
        self.ledgered = False                          # write_ledger has run: review()'s way out does not write a second row


    @property
    def account(self) -> str | None:
        """The row's account: the one every run that started Codex ran under; unknown (None) when none started, when a
        run was unnamed, or when a capacity retry ran under another account (the row sums both runs, so neither's)."""
        return next(iter(self.accounts)) if len(self.accounts) == 1 else None

    def add(self, run: CodexRun, started_at: str, seconds: float) -> None:
        self.runs.append(run)
        self.started_at = self.started_at or started_at
        self.seconds += seconds


def run_codex(binary: str, model: str, workdir: str, scratch: str, env: dict[str, str], prompt: str,
              timeout_s: float, effort_level: str | None = None, observed: Observed | None = None) -> str:
    """The run, and its events handed to `observed` on every way out, the
    failed ones included: what a failed review cost is what the ledger is for."""
    started_at, t0 = _utc_now(), time.monotonic()
    try:
        return _run_codex(binary, model, workdir, scratch, env, prompt, timeout_s, effort_level)
    finally:
        if observed is not None:
            observed.add(read_events(os.path.join(scratch, "codex-events.jsonl")), started_at, time.monotonic() - t0)


def _run_codex(binary: str, model: str, workdir: str, scratch: str, env: dict[str, str], prompt: str,
               timeout_s: float, effort_level: str | None) -> str:
    """Codex's last message, or FailedReview: also when its event stream
    shows it read nothing (read_events). Its process group is ended on every
    way out, so nothing it started outlives the scratch."""
    answer = os.path.join(scratch, "last-message.json")
    events = os.path.join(scratch, "codex-events.jsonl")
    log = os.path.join(scratch, "codex.log")
    argv = [binary, "exec", "--json", "--skip-git-repo-check", "--cd", workdir,
            "--model", model, *routing.effort_spelling(PROVIDER, effort_level),
            "--output-schema", SCHEMA_PATH, "--output-last-message", answer, "--color", "never", "-"]
    # stdout is the JSONL event stream and nothing else; Codex's own log lines go to stderr, kept apart.
    with open(events, "wb") as evf, open(log, "wb") as logf:
        try:
            with process.group(argv, label="fabric-review", sweep=True, cwd=workdir, env=env, stdin=subprocess.PIPE, stdout=evf,
                               stderr=logf) as p:
                p.communicate(prompt.encode("utf-8"), timeout=timeout_s)
        except OSError as e:
            raise _spawn_failure(binary, e) from None
        except subprocess.TimeoutExpired:
            raise RunTimeout(f"codex did not answer within {timeout_s / 60:g} minutes") from None
    run = read_events(events)
    if run.failed and (gone := unavailable(run.failed)):
        raise gone
    if p.returncode != 0:
        # Codex's turn message is the backend's text, untrusted: one line, bounded, as judge_run says it.
        raise CodexCrash(f"codex exited {p.returncode}: "
                           + (_one_line(run.failed)[:500] if run.failed else _tail(log)))
    judge_run(run)
    if os.path.isfile(answer):
        with open(answer, "rb") as f:
            raw = f.read(MAX_ANSWER_BYTES + 1)
    elif run.last_message is not None:
        raw = run.last_message.encode("utf-8")
    else:
        raise FailedReview(f"codex wrote no answer: {_tail(log)}")
    if len(raw) > MAX_ANSWER_BYTES:
        raise FailedReview(f"the answer is over {MAX_ANSWER_BYTES} bytes")
    return raw.decode("utf-8", "replace")


USAGE_FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens", "reasoning_output_tokens")


class CodexRun:
    """What `codex exec --json` said it did: its error items (the compaction heads-up apart, as advisories), its
    commands, its last agent message."""

    def __init__(self) -> None:
        self.errors: list[str] = []
        self.advisories = 0          # error items that are Codex's compaction heads-up, which refuse nothing
        self.commands = 0            # command_execution items completed with exit code 0
        self.commands_failed = 0     # ...completed otherwise
        self.last_message: str | None = None
        self.failed: str | None = None   # turn.failed's message
        self.events = 0
        self.thread_id: str | None = None
        # The sum over turn.completed events of each usage field; a field no turn reported stays None.
        self.usage: dict[str, int | None] = dict.fromkeys(USAGE_FIELDS)


def read_events(path: str) -> CodexRun:
    """The JSONL stream of `codex exec --json` (codex 0.162.1): thread.started,
    turn.started, item.started/item.completed with item.type command_execution
    (status completed|failed, exit_code), agent_message (text) or error
    (message), turn.completed or turn.failed (error.message). A top-level
    {"type": "error"} is a transient retry ("Reconnecting... 1/5"): what it
    leads to is turn.failed or not, so only that counts. A line that is not
    JSON is skipped, never trusted."""
    run = CodexRun()
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return run
    with f:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            run.events += 1
            kind, item = ev.get("type"), ev.get("item")
            if kind == "thread.started" and isinstance(ev.get("thread_id"), str):
                run.thread_id = ev["thread_id"][:200]
            if kind == "turn.completed" and isinstance(ev.get("usage"), dict):
                for field in USAGE_FIELDS:
                    if (n := ledger.count(ev["usage"].get(field))) is not None:
                        run.usage[field] = (run.usage[field] or 0) + n
            if kind == "turn.failed":
                err = ev.get("error")
                run.failed = str(err.get("message") if isinstance(err, dict) else err or "the turn failed")
            if kind != "item.completed" or not isinstance(item, dict):
                continue
            if item.get("type") == "error":
                message = str(item.get("message") or "(no message)")
                if COMPACTION_ADVISORY in message:
                    run.advisories += 1
                else:
                    run.errors.append(message)
            elif item.get("type") == "command_execution":
                if item.get("status") == "completed" and item.get("exit_code") == 0:
                    run.commands += 1
                else:
                    run.commands_failed += 1
            elif item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                run.last_message = item["text"]
    return run


def unavailable(message: str, allowance: tuple[str, ...] = ALLOWANCE_MESSAGES) -> ModelUnavailable | None:
    """The kind of unavailability a failed turn's message states, or None. The message is the backend's text,
    untrusted: only the fixed phrases above decide, and the reset time is quoted from it, bounded."""
    if any(m in message for m in CAPACITY_MESSAGES):
        return ModelUnavailable(CAPACITY, _one_line(message)[:300])
    if any(m in message for m in allowance):
        reset = RESET_TIME.search(message)
        return ModelUnavailable(ALLOWANCE, _one_line(message)[:300], _one_line(reset.group(1)).strip() if reset else None)
    return None


def judge_run(run: CodexRun) -> None:
    """FailedReview unless the run read the code: an answer from a run that ran
    no command is an answer from the brief alone, and 'no findings' from it
    would be posted as a clean review (2026-10-12: every Codex review so far,
    its tool host missing, answered {"findings": []} this way)."""
    if run.failed:
        raise FailedReview(f"Codex's turn failed: {_one_line(run.failed)[:500]}")
    if not run.events:
        raise FailedReview("Codex printed no events (codex exec --json); it cannot be shown to have read anything")
    host = next((e for e in run.errors if "code-mode host" in e or "codex-code-mode-host" in e), None)
    if host:
        raise FailedReview("Codex ran no command: its tool host is missing (codex-code-mode-host); install Codex whole "
                           f"with `fabric-tools --install codex` — Codex said: {_one_line(host)[:400]}")
    # Every error item refuses (the compaction heads-up was counted apart by read_events), Codex's "Model metadata for `X` not found" among them: it falls back to generic
    # metadata for a model outside its catalog, and the routed model (gpt-6.1-sol, routing/capabilities.json's
    # openai column) is in the catalog of the pinned 0.162.1, so on the routed path it is a misconfiguration.
    if run.errors:
        raise FailedReview(f"Codex reported an error during the run, so its answer is not trusted: "
                           f"{'; '.join(_one_line(e)[:300] for e in run.errors[:3])}")
    if not run.commands:
        raise FailedReview(f"Codex ran no command that succeeded ({run.commands_failed} failed), so it read none of "
                           "the code; an answer from the brief alone is not a review")
    if run.last_message is None:
        raise FailedReview("Codex's run ended without an agent message")


def _tail(path: str, limit: int = 1500) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return "(no output)"
    text = text.strip()
    return ("…" + text[-limit:]) if len(text) > limit else (text or "(no output)")


# --- the answer --------------------------------------------------------------

def parse_answer(text: str) -> list[dict]:
    """The findings of ONE JSON object valid against the schema, or FailedReview."""
    return parse_answer_full(text)[0]


def parse_answer_full(text: str) -> tuple[list[dict], review_coverage.Coverage | None]:
    """(the findings, the coverage the answer states or None when the schema has no such field), or FailedReview."""
    def no_duplicates(pairs):
        out: dict = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"key {k!r} given twice")
            out[k] = v
        return out

    def no_constant(name):
        raise ValueError(f"{name} is not JSON")

    try:
        doc = json.loads(text.strip(), object_pairs_hook=no_duplicates, parse_constant=no_constant)
    except ValueError as e:
        raise FailedReview(f"the answer is not one JSON object ({e})") from None
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema = json.load(f)
    problems = validate_json(schema, doc, "answer")
    if problems:
        raise FailedReview("the answer does not match codex-answer.schema.json: " + "; ".join(problems[:10]))
    for i, finding in enumerate(doc["findings"]):
        file = finding["file"].strip()
        if file.startswith("/") or ".." in file.split("/"):
            raise FailedReview(f"answer/findings[{i}]/file: {file!r} is not a path inside the repository")
    return doc["findings"], answer_coverage(doc.get("coverage"))


def answer_coverage(raw: object) -> review_coverage.Coverage | None:
    """The answer's coverage as the posted block's data. The schema lists paths and lenses as arrays (a strict
    structured output has no open-ended keys); the block is an object by path, so a path named twice is refused here
    rather than collapsed to the last, and the rest is the block's own validation."""
    if raw is None:
        return None
    try:
        paths = {}
        for entry in raw["paths"]:
            if entry["path"] in paths:
                raise ValueError(f"path {entry['path']!r} given twice")
            paths[entry["path"]] = {"status": entry["status"], **({"reason": entry["reason"]} if entry["reason"] else {})}
        lenses = {}
        for entry in raw["lenses"]:
            if entry["lens"] in lenses:
                raise ValueError(f"lens {entry['lens']!r} given twice")
            lenses[entry["lens"]] = entry["status"]
        block = {"paths": paths, "lenses": lenses}
        # Null is the strict schema's "not given" (every property is required there); the block then has no key at all,
        # so an answer without a default renders byte for byte as before.
        default = raw.get("default")
        if default is not None:
            block["default"] = {"status": default["status"], **({"reason": default["reason"]} if default["reason"] else {})}
        return review_coverage.parse_block(json.dumps(block))
    except (KeyError, TypeError, ValueError) as e:
        raise FailedReview(f"answer/coverage: {e}") from None


def _one_line(s: str) -> str:
    return " ".join(s.split())


def format_marker(head: str, reason: str, at: str, engine: str = ENGINE) -> str:
    """The writer is stricter than the reader (verdicts.unavailable_of, the one parser, the arm's): a marker this
    engine emits always has a full head and one of REASONS. The reader accepts any one-word reason, so a new
    reason here needs no change there (tests pin that for each)."""
    if not re.fullmatch(r"[0-9a-f]{40}", head) or reason not in REASONS:
        raise ValueError(f"not an unavailable marker's head or reason: {head!r}, {reason!r}")
    return UNAVAILABLE_MARKER.format(engine=engine, head=head, reason=reason, at=at)


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def unavailable_comment(e: "ModelUnavailable", head: str, at: str) -> str:
    """The body: the marker, then one human line that carries the backend's words only as a bounded one-liner."""
    # Fixed text per reason: the backend's own words stay on stderr, never in a statement the arm shows.
    if e.kind == ALLOWANCE:
        when = e.reset or "the backend gave no reset time"
        why = f"over the ChatGPT allowance ({when})"
    elif e.kind == CAPACITY:
        why = f"the model stayed at capacity after {e.runs} run(s)"
    else:
        why = {UNREACHABLE: "the gateway or the API could not be reached", PROBE_FAILED: "the probe call to the API was refused",
               PROBE_TIMEOUT: "the probe call to the API got no answer in time", TIMEOUT: "the review did not finish in its time budget",
               CRASH: "Codex exited with an error", FAILED: "the review run failed", GATEWAY: "the gateway could not be started",
               BINARY_MISSING: "the codex binary is missing"}[e.kind]
    why = why.replace("`", "'")
    return (f"{format_marker(head, e.kind, at)}\n"
            f"Codex could not review `{head[:12]}`: {why}; the claude review alone arms, per the owner's policy.\n")


def unavailable_from(err: BaseException) -> ModelUnavailable:
    """The statement a failure to launch or to finish becomes. The backend's or the tool's words are kept for stderr
    (bounded, one line); the marker carries only the reason."""
    if isinstance(err, RunTimeout):
        kind = TIMEOUT
    elif isinstance(err, CodexCrash):
        kind = CRASH
    elif isinstance(err, BinaryMissing):
        kind = BINARY_MISSING
    elif isinstance(err, GatewayDown):
        kind = GATEWAY
    else:
        kind = FAILED
    return ModelUnavailable(kind, _one_line(str(err))[:600])


def announce_unavailable(repo: str, pr: str, head: str, e: "ModelUnavailable") -> str:
    """Post the unavailable statement once for this head, as a COMMENT review pinned to it: the carrier the arm reads
    (devex-tooling, 2026-10-13), which GitHub ties to the commit. Not the review marker's first line, so it is never
    taken for coverage. Returns "posted" or what already stands. What stands is judged as the arm judges it
    (verdicts.classify: only the PR's author or a listed poster is the engine's statement or a blind review), so a
    stranger's copy of the marker cannot stop the real one and leave the arm waiting on Codex. Raises gh.GhError
    when the PR cannot be read or the post is not confirmed; the caller turns that into a warning, because the exit
    status stays the model's."""
    global _posting
    slug = gh.this_repo(repo)
    author = (gh.api(f"repos/{slug}/pulls/{pr}") or {}).get("user", {}).get("login")
    reviews = [r for r in gh.api(f"repos/{slug}/pulls/{pr}/reviews?per_page=100", paginate=True)
               if r.get("commit_id") == head]
    try:
        counted = classify(reviews, author, read_config(os.environ), repo=slug)
    except Die as err:
        raise gh.GhError("the arm's review configuration", str(err)) from None
    if any(engine_of(r) == ENGINE for r in counted.blind):
        return "a Codex review of this head stands"
    for r in counted.unavailable:
        m = unavailable_of(r)
        if m and m["engine"] == ENGINE and m["head"] == head:
            return "an unavailable statement for this head stands"
    # A signal from here on may have reached GitHub; before it, nothing was written.
    _posting = True
    gh.api(f"repos/{slug}/pulls/{pr}/reviews", method="POST",
           body={"body": unavailable_comment(e, head, _utc_now()), "event": "COMMENT", "commit_id": head})
    return "posted"


def render_review(model: str, head: str, rng: str, findings: list[dict], effort_level: str | None = None,
                  advisories: int = 0, first_label: int = 1) -> str:
    """The body post-review gets. Its first line names the engine, the model
    that ran (rule 4) and the level sent, or that none was; post-review puts
    its marker above it. `first_label` is the number of its first finding's label: past every label the PR's
    reviews used (ADR-065 §5 rule 5), or two different findings read under one label."""
    order = {"P1": 0, "P2": 1, "P3": 2}
    counts = {lv: sum(f["level"] == lv for f in findings) for lv in order}
    level = f"`{effort_level}`" if effort_level else "Codex's default"
    out = [f"**Engine:** Codex · **model:** `{model}` · **effort:** {level} — the second review engine "
           "(agent-fabric ADR-053), "
           f"head `{head[:12]}`, range `{rng}`.",
           "",
           "Each finding is judged by the review class before it is answered (ADR-053 rule 5).",
           ""]
    if advisories:
        out += [f"Codex compacted its context during the run ({advisories} heads-up), so its reading of early files "
                "may be less exact.", ""]
    if not findings:
        out.append("No findings.")
    else:
        out.append("Findings: " + ", ".join(f"{counts[lv]} {lv}" for lv in order if counts[lv]) + ".")
        out.append("")
        ordered = sorted(findings, key=lambda f: order[f["level"]])
        for n, f in enumerate(ordered, 1):
            out += [f"F{first_label + n - 1}. **{f['level']}** `{_one_line(f['file'])}:{f['line']}`",
                    f"   - **Scenario:** {_one_line(f['scenario'])}",
                    f"   - **Expected:** {_one_line(f['expected'])}",
                    f"   - **Fix:** {_one_line(f['fix'])}"]
    # Rendered here, never asked of the model, so a malformed line cannot leave the report unparsed (errors.py).
    # The answer carries no confidence, and a finding read from code and not run is `likely` by the review class's
    # own definition.
    out.append("")
    out += ([review_lines.finding_line(f"F{first_label + n - 1}", f["level"], "likely", _one_line(f["file"]), f["scenario"], f["line"])
             for n, f in enumerate(ordered, 1)] if findings else [review_lines.NO_FINDINGS])
    return "\n".join(out) + "\n"


def report_body(brief: str, model: str, head: str, rng: str, findings: list[dict], level: str | None,
                coverage: review_coverage.Coverage | None, advisories: int = 0, first_label: int = 1) -> str:
    """What post-review is given. With the coverage the answer states, the brief's own dispatch header goes ahead of the
    report, as the review class's does: post-review takes the range and the config of the v2 marker from it, strips it,
    and checks the block against `git diff --name-only`. No coverage in the answer (a schema without the field) or no
    header in the brief: the bare report is returned, and post-review refuses it (a review is posted as v2 only, and
    its range comes from the header), so nothing is posted."""
    body = render_review(model, head, rng, findings, level, advisories, first_label)
    header = post_review.first_dispatch_header(brief)
    if not coverage or not header:
        return body
    return header + "\n" + body + "\n" + review_coverage.render_block(coverage) + "\n"


# Set once the post's child may have started: a signal after it cannot say "nothing posted", and a review
# cannot be unsent (post_review.py).
_posting = False


def post(repo: str, pr: str, head: str, body: str) -> int:
    global _posting
    _posting = True
    r = subprocess.run([os.path.join(FABRIC_ROOT, "bin", "fabric-pr"), "post-review", pr, "--model", ENGINE,
                        # The commit Codex read: it must equal the head_sha of the dispatch header the body carries,
                        # which post-review records the review on (ADR-020 §5 rule 6).
                        "--head", head],
                       cwd=repo, input=body, text=True, timeout=180)
    return r.returncode


# --- the ledger --------------------------------------------------------------

PURPOSE = "second-engine-review"
USAGE_UNVERIFIED = ":usage-unverified"


def run_status(e: BaseException) -> tuple[str, str]:
    """The ledger's (status, status_source) for the run an exception ended."""
    if isinstance(e, ModelUnavailable):
        return ("allowance-exhausted", "codex:usage-limit") if e.kind == ALLOWANCE else ("failed", f"codex:{e.kind}")
    if isinstance(e, RunTimeout):
        return "timeout", "codex:timeout"
    if isinstance(e, _Signalled):
        return "cancelled", "codex:signal"
    if isinstance(e, FailedReview):
        return "failed", "codex:failed-review"
    return "failed", "codex:error"


def ledger_row(observed: Observed, *, brief: str, pr: str, head: str,
               model: str, level: str | None, now: str) -> dict:
    """Row v1 of a Codex review run (tools/fabric/ledger.py; the module docstring has the token semantics).
    A brief with the dispatch header gives the header's fields alone; one without gives the two facts this review
    holds (the PR it was told, the head it read), as a row with attribution "inferred". The repository stays
    unknown then: the request names a working copy's path, and owner/name is the header's to derive (a PR is
    never read out of free text, a repository out of a path)."""
    attribution, fields = ledger.dispatch_header(brief)
    if attribution == "inferred":
        fields = {"pr": int(pr), "head_sha": head}
    usage = {f: sum(r.usage[f] for r in observed.runs if r.usage[f] is not None) if any(r.usage[f] is not None for r in observed.runs)
             else None for f in USAGE_FIELDS}
    total, cached, written = usage["input_tokens"], usage["cached_input_tokens"], usage["cache_write_input_tokens"]
    # UNVERIFIED against a live backend (no ChatGPT sign-in on the login that wrote this; the stand-in endpoint's
    # streams carry the field names, not the semantics): the Responses API counts cached tokens inside
    # input_tokens, and cache_write_input_tokens is assumed inside it too. A row carrying a usage figure says so in
    # its status_source (USAGE_UNVERIFIED) until one real turn.completed has been read and pinned in the test.
    fresh = None if total is None else total - (cached or 0) - (written or 0)
    source = observed.status[1] if observed.status else "codex:error"
    if any(v is not None for v in usage.values()):
        source += USAGE_UNVERIFIED
    return {
        "schema_version": ledger.SCHEMA_VERSION, "engine": ENGINE, "attribution": attribution,
        "purpose": fields.get("purpose", PURPOSE), "description": None,
        **{k: fields.get(k) for k in (*ledger.HEADER_IDENT[:4], "repository", "pr", "review_id", "review_round",
                                      "evidence", "base_sha", "head_sha")},
        "started_at": fields.get("started_at") or observed.started_at,
        "session_id": next((r.thread_id for r in observed.runs if r.thread_id), None),
        "agent_id": None, "agent_type": None, "tool_use_id": None,
        "status": (observed.status or ("failed", "codex:error"))[0],
        "status_source": source, "completed_at": now,
        "wall_time": round(observed.seconds, 3), "turns": None,
        "input": fresh if fresh is not None and fresh >= 0 else None, "cache_write": written, "cache_read": cached,
        "output": usage["output_tokens"], "reasoning": usage["reasoning_output_tokens"], "first_turn_context": None,
        "model": model, "provider": PROVIDER, "effort": level,
        # Additive to v1, Codex rows only: a reader of an older row reads `unknown`, never a default account.
        "account": observed.account,
    }


def write_ledger(observed: Observed) -> None:
    """Never raises, and says when the row could not be made; post-review then refuses the report, which it cannot vouch for without it."""
    observed.ledgered = True
    try:
        ledger.append(ledger.path(), ledger_row(observed, now=_utc_now(), **observed.facts))
    except (OSError, ValueError, TypeError, KeyError) as err:
        print(f"fabric-review: the ledger row could not be written ({err}); the review will not be posted without it", file=sys.stderr)


# --- the run -----------------------------------------------------------------

def review(pr: str, request: str, **kw) -> int:
    """_review, then the ledger row of the Codex runs it made, on every way out (an answer, a failure, a
    timeout, a signal); the runs' events were handed over by run_codex before its scratch was removed."""
    observed = Observed()
    try:
        return _review(pr, request, observed=observed, **kw)
    except BaseException as e:
        observed.status = observed.status or run_status(e)
        raise
    finally:
        # No run, no row: a refusal before Codex started cost nothing and is no dispatch (the hook writes
        # none for a subagent that made no API call either).
        if observed.runs and not observed.ledgered:
            write_ledger(observed)


def _review(pr: str, request: str, *, model_flag: str | None, timeout_min: float, allow_rationale: bool,
            no_post: bool, environ: dict[str, str], observed: Observed, gateway: str | None = None,
            signin_home: str | None = None, effort_flag: str | None = None) -> int:
    """With `gateway` None the gateway is the environment's (ENV_BASE_URL, ENV_KEY); with "chatgpt",
    review_gateway.py starts one of its own for this review and stops it before anything is posted."""
    if gateway is None:
        settings(environ)   # every missing setting named at once, before anything else
        account_id(environ)
    explicit_model = bool((model_flag or environ.get(ENV_MODEL) or "").strip())
    explicit_effort = bool(effort_flag or environ.get(ENV_EFFORT))
    # Routing is read only for what the overrides leave unnamed, and before anything starts: its refusal is one.
    route = Route() if not explicit_model or (gateway and not explicit_effort) else None
    # A missing binary is not refused here: the statement that it is missing names the head, which is read below.
    missing: NoBinary | None = None
    try:
        model, binary = codex_settings(environ, model_flag, route)
    except NoBinary as e:
        model, binary, missing = e.model, "", e
    level = effort(environ, effort_flag, route.effort(model) if gateway and route else None)
    req, brief = load_request(request, allow_rationale, pr)
    repo = req["repository"]
    head = range_head(req)
    if pr_head(repo, pr) != head:
        raise Refused(f"the request's head {head[:12]} is not PR #{pr}'s head: a review covers only the commit it "
                      "read, and the gate reads the PR's head (update the request's range)")
    root = scratch_root(repo, environ)
    observed.facts = {"brief": brief, "pr": pr, "head": head, "model": model, "level": level}

    def attempt() -> tuple[list[dict], review_coverage.Coverage | None]:
        # Everything a run needs is made here and gone when it ends, so a retry is as fresh as the first run.
        # Every refusal of the gateway's (the sign-in, its token's lifetime, the installed gateway) comes before it starts.
        prepared = review_gateway.prepare(gateway, environ, signin_home, timeout_min * 60) if gateway else None
        with contextlib.ExitStack() as stack:
            try:
                provided = stack.enter_context(review_gateway.serve(prepared, model, environ)) if gateway else {}
            except review_gateway.Refused as e:
                # Past the checks of prepare(), which are the caller's to fix, the gateway is infrastructure: one that
                # cannot be started is a review that cannot be had.
                raise GatewayDown(str(e)) from None
            # What the gateway provides lives in this dict and Codex's environment only, never os.environ: the
            # post's child (fabric-pr) and anything else this process starts never inherit the local key.
            env_run = {**environ, **provided}
            base_url, key = gateway_settings(env_run)
            probe(base_url, key, account_id(env_run), model)
            scratch = None
            try:
                scratch = tempfile.mkdtemp(prefix="fabric-review-codex.", dir=root)
                workdir = os.path.join(scratch, "head")
                extract(repo, head, workdir)
                home = codex_home(scratch, base_url, account_id(env_run), readable_paths(binary, workdir, repo))
                env = child_env(environ, scratch, home, key)
                prompt = brief.rstrip("\n") + "\n" + answer_shape()
                prove_sandbox(binary, workdir, env)
                # Named only here, where Codex starts: a refused probe, a failed extract or a failed sandbox proof ran
                # nothing under this account. Read from env_run: with the gateway the account is the sign-in's, which only
                # `provided` carries.
                used = account_id(env_run)
                observed.accounts.add(ledger.account_fingerprint(used) if used else None)
                return parse_answer_full(run_codex(binary, model, workdir, scratch, env, prompt, timeout_min * 60, level, observed))
            except (Refused, OSError, subprocess.SubprocessError) as err:
                # The key was accepted and the head is known: what fails from here (a link out of the head, a full
                # scratch disk, a pipe) is a review that could not be had, not a setting the caller can fix.
                raise FailedReview(f"{type(err).__name__}: {err}") from err
            finally:
                if scratch is not None:
                    shutil.rmtree(scratch, ignore_errors=True)

    def guarded() -> tuple[list[dict], review_coverage.Coverage | None]:
        """attempt(), with every way it can fail to launch or to finish turned into ModelUnavailable: Codex never
        blocks an arm (the owner, 2026-11-12), so the arm gets its statement for all of them. What is refused before
        the head is known, or before the gateway has answered (settings, routing, the request, the sign-in, a moved head),
        is the caller's to fix and stays a refusal; what fails after the probe passed, local I/O and the head's own
        content included, is the statement's `failed`."""
        if missing is not None:
            raise ModelUnavailable(BINARY_MISSING, str(missing))
        try:
            return attempt()
        except ModelUnavailable:
            raise
        except FailedReview as err:
            # The ledger row says what happened, not the statement's reason: its status is the run's own.
            observed.status = observed.status or run_status(err)
            raise unavailable_from(err) from err

    runs = 0
    while True:
        runs += 1
        try:
            findings, coverage = guarded()
            break
        except ModelUnavailable as e:
            # An allowance is spent for hours: a wait of a minute cannot help, so only the provider's capacity is retried.
            if e.kind != CAPACITY or runs > len(CAPACITY_RETRY_DELAYS_S):
                e.runs = runs
                if no_post:
                    sys.stdout.write(unavailable_comment(e, head, _utc_now()))
                else:
                    try:
                        print(f"fabric-review: unavailable statement on PR #{pr}: "
                              f"{announce_unavailable(repo, pr, head, e)}", file=sys.stderr)
                    except (gh.GhError, OSError, ValueError, TypeError, AttributeError) as err:
                        # The exit status stays the model's; an unreadable PR is not a licence to guess either way.
                        print(f"fabric-review: could not post or check the unavailable statement on PR #{pr}: {err}",
                              file=sys.stderr)
                raise
            _sleep(CAPACITY_RETRY_DELAYS_S[runs - 1])
    observed.status = ("completed", "codex:answer")   # the run's; what happens to its answer after is not
    if not no_post and pr_head(repo, pr) != head:
        raise Refused(f"PR #{pr} moved while Codex read {head[:12]}; nothing posted — run it on the new head")
    # run_codex handed the answering run's events over on its way out, so it is the last one observed.
    # Read after the run, not before: an unavailable model posts a statement whatever GitHub answers, and a review
    # posted while Codex read has used labels too. A refusal here costs the run; nothing is posted.
    body = report_body(brief, model, head, req["range"], findings, level, coverage, observed.runs[-1].advisories,
                       label_start(req, head, pr))
    if no_post:
        sys.stdout.write(body)
        return 0
    # Before the post, not after: post-review checks the header's dispatch_id and purpose against this row, so a row
    # written on the way out would arrive after the report it has to vouch for.
    write_ledger(observed)
    return 0 if post(repo, pr, head, body) == 0 else 1


def _raise_signal(signum, _frame):
    raise _Signalled(signum)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    usage = ("usage: fabric-review --engine codex PR REQUEST [--gateway chatgpt [--codex-home DIR]] [--model M] "
             "[--effort LEVEL] [--timeout MINUTES, per run] [--allow-rationale] [--no-post]")
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if not args or args[0] != ENGINE:
        print(f"fabric-review: --engine {args[0] if args else '(none)'}: the engines are: {ENGINE}\n{usage}",
              file=sys.stderr)
        return 2
    args = args[1:]
    opts: dict[str, str] = {}
    flags = {"--allow-rationale": False, "--no-post": False}
    pos: list[str] = []
    while args:
        a = args.pop(0)
        if a in ("--model", "--timeout", "--gateway", "--codex-home", "--effort"):
            if not args:
                print(f"fabric-review: {a} needs a value\n{usage}", file=sys.stderr)
                return 2
            opts[a] = args.pop(0)
        elif a in flags:
            flags[a] = True
        elif a.startswith("-"):
            print(f"fabric-review: unknown option {a}\n{usage}", file=sys.stderr)
            return 2
        else:
            pos.append(a)
    if len(pos) != 2 or not re.fullmatch(r"[1-9][0-9]*", pos[0]):
        print(usage, file=sys.stderr)
        return 2
    try:
        timeout_min = float(opts.get("--timeout", DEFAULT_TIMEOUT_MIN))
    except ValueError:
        timeout_min = -1
    if not 0 < timeout_min <= 24 * 60:
        print(f"fabric-review: --timeout {opts.get('--timeout')!r} is not a number of minutes", file=sys.stderr)
        return 2
    if "--gateway" in opts and opts["--gateway"] not in review_gateway.GATEWAYS:
        print(f"fabric-review: --gateway {opts['--gateway']!r}: the gateways are: {', '.join(review_gateway.GATEWAYS)}",
              file=sys.stderr)
        return 2
    if "--codex-home" in opts and "--gateway" not in opts:
        print("fabric-review: --codex-home names the sign-in a --gateway reads; without --gateway it means nothing",
              file=sys.stderr)
        return 2
    if "--effort" in opts and opts["--effort"] not in EFFORTS:
        print(f"fabric-review: --effort {opts['--effort']!r}: one of {', '.join(EFFORTS)}", file=sys.stderr)
        return 2
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, _raise_signal)
    try:
        return review(pos[0], pos[1], model_flag=opts.get("--model"), timeout_min=timeout_min,
                      allow_rationale=flags["--allow-rationale"], no_post=flags["--no-post"],
                      environ=dict(os.environ), gateway=opts.get("--gateway"), signin_home=opts.get("--codex-home"),
                      effort_flag=opts.get("--effort"))
    except (Refused, review_gateway.Refused) as e:
        print(f"fabric-review: refused: {e}", file=sys.stderr)
        return 1
    except ModelUnavailable as e:
        print(f"fabric-review: {e.report()}; no review posted", file=sys.stderr)
        return EXIT_UNAVAILABLE
    except review_brief.RequestError as e:
        print("fabric-review: the request does not render:\n  " + "\n  ".join(e.problems), file=sys.stderr)
        return 1
    except _Signalled as e:
        print(f"fabric-review: stopped by signal {e.args[0]}; the scratch is removed, "
              + ("what was being posted (the review, or the unavailable statement) may have been posted: look at the PR" if _posting else "nothing posted"), file=sys.stderr)
        return 128 + int(e.args[0])
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"fabric-review: {e}; nothing posted", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
