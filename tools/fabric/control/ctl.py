"""tools/fabric/control/ctl.py — the coordinator's side of the control plane:
post one request on the control channel, read the replies, print them
(ADR-040 Wave 8, ported from runtime/control/ctl.mjs, deleted in step s8;
bin/fabric-ctl runs this on the pinned Python).

    fabric-ctl <login|all> [status|usage|identity|keys|fabric|session|script|recall|host|disk|accounts|ping] [--json] [--timeout S]
    fabric-ctl <login|all> tokens [--days N] [--by day|account|cache] [--usd]
    fabric-ctl <login|all> activity [--days N]
    fabric-ctl <login|all> memory --out <dir>
    fabric-ctl <login|all> upgrade claude [--version V] | upgrade fabric
    fabric-ctl <login|all> secrets-sync [--expect SHA12] [--restart]
    fabric-ctl <login|all> restart
    fabric-ctl <login|all> ssh-agent
    fabric-ctl <login|all> deaf | presence | jobs | tools | local | local-prune | secrets-selftest
    fabric-ctl <login|all> branches [--sweep]
    fabric-ctl <login|all> drift
    fabric-ctl <login|all> tools-install <tool>
    fabric-ctl <login>... clone <project-id>
    fabric-ctl <login|all> gateway | gateway-install --version V
    fabric-ctl <login|all> <carrier> | <carrier>-install      (the carrier's transport; gzcoord.carrier.CARRIER_NAME)
    fabric-ctl <login|all> <carrier>-mode --mode relay-record|carrier-record|carrier-only
    fabric-ctl <login|all> hold --reason "<why>" [--decision <MESSAGE-ID>] | unhold
    fabric-ctl <login> jobs-add [--topic T] [--project P] [--priority P] [--] "<title>"
    fabric-ctl <holder> pool-add --role R [--topic T] [--project P] [--priority P] [--] "<title>"
    fabric-ctl <login|all> states [--follow] [--json]
    fabric-ctl <coordinator> switch
    fabric-ctl <login|all> control-start | control-stop | harness-start | harness-stop [--include-self] [--json]
    fabric-ctl <login|all> harness-restart [--include-self] [--json]
    fabric-ctl keygen [--force]
    fabric-ctl <login> <action-op> ... --via hostexec      an action to one account with no relay (control/breakglass.py)

The control-start / control-stop / harness-start / harness-stop ops are the exception: they send no request
and read no replies (the agent that would answer is what they start or stop), and
their --timeout bounds each host call. harness-restart (control/harness_restart.py) is
a sequence of them that asks `states` and `presence` of each account between the steps. Everything below is about the others.

A login becomes an address through the registry's placement
(<host>/<login>); `all` is every placement that is an agent (a human login
has no control agent, ADR-044), addressed as "*". The request goes out once;
the replies are read from the relay's history after the request's own id
(since_id, no cursor, nothing left behind) every half second until every
expected address has answered or the timeout is spent (the operation's own
budget: 20 s by default, 5 s for ping). An address that stayed silent is a
row that says so, and the exit code is 1 — a table is never short.
Stateless: a run leaves one request record and the agents' replies on the
channel, and nothing else anywhere. Except `--via hostexec`, which sends no
relay record and leaves its journal line pair in fabric-op.jsonl (and the
target's, control/breakglass.py).

THE CONTRACT, as the Node's, frozen by its tests (ctl.test.mjs, ported case
for case in tests/test_control_ctl.py) and held to the Node's tables by
parity cases until the Node was deleted (git history has them): argv and its refusals, the
request sent (keys and their order), the rows, every table byte for byte —
JavaScript's padEnd and padStart by UTF-16 code unit, toFixed's rounding
half up, String() of whatever an account sent — the bundles written by a
drain, the exit codes (0 every expected account answered and every action
succeeded; 1 a silent account, an unfinished drain or a failed action; 2 a
refusal; 3 no token, no signing key or a relay that could not be reached; with
--via also an unwritable journal or a hostexec that gave no reply),
and stdout against stderr (tables and --json rows on stdout; every
`fabric-ctl: ` line on stderr).

WHERE THE PORT DIFFERS ON PURPOSE
  * A message an exception carries (an unreadable registry, a JSON parse
    error) is the language's own, as the Node's was: only that it is one
    line on stderr with exit 1 is the contract.
  * Sorting by name (hosts, Claude accounts, disk rows) uses `collate`, a
    key close to ICU's root collation, which Node's localeCompare applies:
    control characters ignorable, case after letters (lower first), the
    rest by code point. It agrees for what logins, hosts and e-mail
    addresses are made of (lowercase letters, digits, `.`, `-`, `@`); it
    differs for text ICU orders by script, accent or punctuation class.
  * The drain's bundles are written with the mode set before the bytes
    (os.open with 0600), not written and then chmod-ed.
  * A forged reply must not stop the table, where the Node throws on some
    shapes (an array read from a number or a null; a part or a bundle that
    is not an object): such a field reads as empty, a part or bundle that is
    not an object is skipped, a working_copy that is not text is written as
    String() writes it, and a memory reply whose bundles are not an array
    counts as a refused drain (exit 1), as it does there. The parity cases
    compare every table the Node prints and leave to Python what the Node
    refuses.
  * What is JavaScript's own and not a contract is not copied: a string or
    an array standing for a key's refusal record prints String.prototype.at's
    source in the Node (excluded from the corpus).
  * A relay record without an id leaves the cursor where it was (the Node
    sets it to undefined, and the next read says the history is gone).
"""
from __future__ import annotations

import base64
import binascii
import decimal
import functools
import gzip
import hashlib
import math
import os
import re
import subprocess
import sys
import time
import zlib
from typing import Any, Callable

_HERE = os.path.dirname(os.path.realpath(__file__))
# Run as a script, sys.path[0] is control/, whose secrets.py and tools.py would
# shadow the standard library's and the fabric's own: tools/fabric goes first
# instead, as control/gzcoord.py does for the same reason.
if sys.path and os.path.realpath(sys.path[0] or ".") == _HERE:
    sys.path[0] = os.path.dirname(_HERE)
elif os.path.dirname(_HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(_HERE))

from control import js  # noqa: E402
from control.gzcoord import FABRIC_ROOT, api, inbox_root, integration_config, relay_failure, synced_token, token as gz_token, whoami as gz_whoami
from control.opnames import OPS, PUBLIC_OPS
from control.pool import check_pool_args, pool_holder
from control.jobs import check_job_args
from control.worktree import BUDGET_S as WORKTREE_BUDGET_S, check_worktree_args
from control import carrier_cfg, hold as hold_mod
from control import transport_mode as mode_mod
from control.transport_mode import MODE_OP
from control.selftest import SELFTEST_BUDGET_S
from control.restart import RESTART_BUDGET_S
from control.sessions import SESSION_ID
from control.sign import ACTION_OPS, ACTION_TTL_MAX_S, generate_operator_key, public_key_from, sign_request
from control import harness_restart, prices, state_read, state_record, units
from control.branches_op import BRANCHES_SWEEP_BUDGET_S
from control.clone import CLONE_BUDGET_S
from control.gateway import GATEWAY_INSTALL_BUDGET_S
from control.carrier_install import (CARRIER_INSTALL_BUDGET_S, CARRIER_RESTART_BUDGET_S, CARRIER_RERENDER_BUDGET_S, CARRIER_READ_BUDGET_S, CARRIER_START_BUDGET_S, CARRIER_STOP_BUDGET_S,
                                     INSTALL_OP, START_OP, STOP_OP)
from control.carrier_evidence import EVIDENCE_BUDGET_S, EVIDENCE_OP, ISO_RE as EVIDENCE_TIME, ALL_SECTIONS as EVIDENCE_SECTIONS
from control import evidence_collect
from control.carrier_plugin import CARRIER_PLUGIN_BUDGET_S, PLUGIN_OP
from gzcoord.carrier import CARRIER_LABEL, CARRIER_NAME, control_link as link, parity as _parity
from control.tools import TOOL_NAME, TOOLS_INSTALL_BUDGET_S
from control.upgrade import FABRIC_UPGRADE_BUDGET_S, PIECES, UPGRADE_BUDGET_S, VERSION_RE, pinned_version, state_dir
import roots
from registry_id import REGISTRY_ID

UNDEFINED = js.UNDEFINED


# ── the verbs ───────────────────────────────────────────────────────
#
# One table: USAGE, `<verb> --help` and `--verbs` are all rendered from it, so
# they cannot drift. Help reads this table and nothing else (no registry, no
# relay, no token): it has to work with the fleet and the control agents down.

class Verb:
    """What a person and a completion need to know about one verb."""

    def __init__(self, name: str, about: str, example: str, *, usage: tuple = (), target: str = "<login|all>", args: str = "",
                 options: tuple = (), words: tuple = (), signed: str = "", read: bool = False) -> None:
        self.name = name
        self.about = about
        self.example = example
        self.usage = usage       # (synopsis after "fabric-ctl ", note or None) lines this verb contributes to USAGE, in order
        self.target = target
        self.args = args        # the words after the verb, as the synopsis shows them
        self.options = options   # (flag as written, what it does)
        self.words = words       # fixed words that follow the verb (upgrade claude)
        self.signed = signed     # "" a read; "always" an action; else the option that makes it one
        self.read = read         # one of the verbs USAGE's first line folds into an alternation


JSON_OPT = ("--json", "one JSON object per line instead of the table")
TIMEOUT_OPT = ("--timeout S", "seconds to wait for the answers (a positive number; each verb has its own default)")
COMMON = (JSON_OPT, TIMEOUT_OPT)
VIA_NOTE = ("--via hostexec sends the signed action to one account through the host executor with no relay (bin/fabric-op there): "
            "one login, never all; the table is the one a relay reply makes")
JOB_OPTS = (("--topic T", "the job's topic"), ("--project P", "the project the job is for"), ("--priority P", "the job's priority"))


def _read(name: str, about: str) -> Verb:
    return Verb(name, about, f"fabric-ctl all {name}", options=COMMON, read=True)


VERBS: tuple[Verb, ...] = (
    _read("status", "Everything at once: identity, usage, keys, fabric head, sessions, harness, managed settings, inbox and the fleet hold. The verb when none is given."),
    _read("usage", "Each account's Claude usage windows."),
    _read("identity", "Who each account is and which Claude account its sessions run on."),
    _read("keys", "Each account's key state: Claude credentials, the operator signing secret, the store and the Codex sign-in. Never a value."),
    _read("fabric", "The fabric checkout each account runs on: head, branch, how far behind origin/main, and whether the tree is clean."),
    _read("session", "Each account's sessions."),
    _read("script", "The writing scripts and languages in each account's last 24 hours of session text."),
    _read("recall", "What each account's last 24 hours of session records recall."),
    _read("host", "The machine, one row per host: load, memory and the Xen balloon, disks, the leases held, the largest processes."),
    _read("disk", "Each account's own home, largest first: total, its largest entry, the target/ directories under ~/projects."),
    _read("accounts", "Each observed Claude account's windows: session, weekly, per-model weekly."),
    _read("ping", "Whether each control agent answers, and how fast. Waits 5 s by default."),
    Verb("tokens", "Each login's spend from its own session records, grouped by Claude account with its share.", "fabric-ctl all tokens --days 7",
         usage=(("<login|all> tokens [--days N] [--by day|account|cache] [--usd]", None),), args="[--days N] [--by day|account|cache] [--usd]",
         options=(("--days N", "the window, a positive number of days"),
                  ("--by day|account|cache", "per UTC day (requests, cache use, hours worked, peak a minute), per provider account at request time, "
                                       "or the prompt cache's use per login and per account (hit rate, writes by lifetime, cold requests), "
                                       "with each total saying how many logins answered it"),
                  ("--usd", "add a USD column, the tokens at the API's list prices (routing/model-prices.json): an equivalent, the accounts are flat-rate plans")) + COMMON),
    Verb("activity", "Each login's counts per UTC day from what only it holds: sessions, active hours, compactions, subagent dispatches by class, refusals, job transitions, GZCoord messages.",
         "fabric-ctl all activity --days 7", usage=(("<login|all> activity [--days N]", None),), args="[--days N]",
         options=(("--days N", "the window in UTC days, today included (default 7, at most 90)"),) + COMMON),
    Verb("memory", "The drain: each account's memory bundles, written to <dir>/<login>/<working copy>.tar.", "fabric-ctl all memory --out ./drain",
         usage=(("<login|all> memory --out <dir>", None),), args="--out <dir>",
         options=(("--out DIR", "where the bundles are written (required)"), JSON_OPT,
                  ("--timeout S", "seconds to wait for the answers (a positive number, default 120), then up to 30 s more "
                                  "(SECOND_ASK_S) asking again each account that gave no whole answer"))),
    Verb("upgrade", "Move each account's harness (claude) or fabric checkout (fabric) to the pin, then resume a running session on it.",
         "fabric-ctl all upgrade fabric", usage=(("<login|all> upgrade claude [--version V]", None),
                                                 ("<login|all> upgrade fabric", "every account to this checkout's origin/main, then bootstrap")),
         args="claude [--version V] | fabric", signed="always", words=("claude", "fabric"),
         options=(("--version V", "digits.digits.digits; with claude only (fabric takes none: it moves to this checkout's origin/main)"),) + COMMON),
    Verb("secrets-sync", "Re-apply each login's own secret store, prove it, and resume a session.", "fabric-ctl db-admin secrets-sync --restart",
         usage=(("<login|all> secrets-sync [--expect SHA12] [--restart]", None),), args="[--expect SHA12] [--restart]", signed="always",
         options=(("--expect SHA12", "the 12-hex setup-token fingerprint the account must hold (fabric-accounts templates)"),
                  ("--restart", "resume a session on the result")) + COMMON),
    Verb("deaf", "Each account whose session is idle with no inbox watch while work waits (j188): how the watch ended and for how long.",
         "fabric-ctl all deaf", usage=(("<login|all> deaf", None),), options=COMMON),
    Verb("ssh-agent", "Each account's own ssh-agent.service: whether it is active, its MainPID and start, command line, cgroup, core limit, who owns its environ, the unit's drop-ins, and the keys it holds as ssh-add -l lists them (fingerprint, comment, type). Never key material; an absent unit or no agent is said.",
         "fabric-ctl db-admin ssh-agent", usage=(("<login|all> ssh-agent", "an operator's read of the account's own user unit ssh-agent.service and the keys loaded in it"),), options=COMMON),
    Verb("presence", "Whether each account has a session running, since when, as which role.", "fabric-ctl all presence",
         usage=(("<login|all> presence", "any placed account may ask"),), options=COMMON),
    Verb("state", "Each account's newest state record, as the account itself keeps and answers it: one table row each, asked of the accounts under any carrier.",
         "fabric-ctl all state", usage=(("<login|all> state", "any placed account may ask"),), options=COMMON),
    Verb("jobs", "Each account's stored job list.", "fabric-ctl all jobs", usage=(("<login|all> jobs", None),), options=COMMON),
    Verb("worktree", "One open job's worktree on one account: clean, dirty with a count of changed paths, or missing, and whether its branch is ahead of its pushed ref (local refs only; nothing fetched, nothing written).",
         "fabric-ctl alice worktree j12",
         usage=(("<login> worktree <j<n>>", "an operator's read of the open job's worktree, its path taken from the account's own job list; one login, never all"),),
         args="<j<n>>", options=COMMON),
    Verb("tools", "Each account's missing required tools, from its hourly report.", "fabric-ctl all tools",
         usage=(("<login|all> tools", "each account: its missing required tools, from its hourly report"),), options=COMMON),
    Verb("tools-install", "Install the tool its registry pin names, on the accounts with a working copy of a project that declares it.",
         "fabric-ctl all tools-install shellcheck",
         usage=(("<login|all> tools-install <tool>", "an action: install the tool its registry pin names, on the accounts with a working copy of a project that declares it"),),
         args="<tool>", signed="always", options=COMMON),
    Verb("clone", "Place a registered project's working copy on an account that already exists, and bootstrap it.",
         "fabric-ctl alice clone my-project",
         usage=(("<login>... clone <project-id>", "an action: clone the registry's remote into ~/projects/<id> as the account (a clone already there is `present`, its origin pointed at the registry's) and run its bootstrap; never `all`"),),
         args="<project-id>", signed="always", options=COMMON),
    Verb("restart", "Stop the account's running session so its launcher resumes it on the current fabric. One account at a time for all; refused while an upgrade or a secrets-sync runs.",
         "fabric-ctl db-admin restart",
         usage=(("<login|all> restart", "an action: stop the account's running session so its launcher resumes it on the current fabric; one account at a time for all; refused while an upgrade or a secrets-sync runs"),),
         signed="always", options=COMMON),
    Verb("gateway", "Each account's gateway binary, its version and digest.", "fabric-ctl all gateway",
         usage=(("<login|all> gateway", "each account: the gateway binary it has, its version and digest"),), options=COMMON),
    Verb("gateway-install", "Install the gateway release the reviewed pin names, SHA-256 checked. A running gateway is never stopped.",
         "fabric-ctl all gateway-install --version 1.2.3",
         usage=(("<login|all> gateway-install --version V", "an action: install the gateway release the reviewed pin names, SHA-256 checked; a running gateway is never stopped"),),
         args="--version V", signed="always", options=(("--version V", "digits.digits.digits: the release (required)"),) + COMMON),
    Verb(CARRIER_NAME, f"Each account's {CARRIER_LABEL} programs: the version they print, their digests, and whether the two user-unit templates are there.",
         f"fabric-ctl all {CARRIER_NAME}",
         usage=((f"<login|all> {CARRIER_NAME}", f"each account: the {CARRIER_LABEL} version it has installed, its digests, whether the unit templates are present, and whether its units are on the channel"),), options=COMMON),
    Verb(INSTALL_OP, f"Install the {CARRIER_LABEL} release the reviewed pin names, from its archive with the archive's own install.sh; size and SHA-256 checked first. Enables nothing.",
         f"fabric-ctl all {INSTALL_OP}",
         usage=((f"<login|all> {INSTALL_OP}", f"an action: install the {CARRIER_LABEL} release the reviewed pin names with the archive's own install.sh, size and SHA-256 checked first; the units that ran are restarted and checked, or the old programs come back; enables nothing"),),
         signed="always", options=COMMON),
    Verb(PLUGIN_OP, f"Retire this account's user-scope copy of the {CARRIER_LABEL} Claude Code plugin once the host's managed settings carry it (the plugin then loads from the root-owned marketplace). Refused, changing nothing, where they do not; a second run changes nothing.",
         f"fabric-ctl all {PLUGIN_OP}",
         usage=((f"<login|all> {PLUGIN_OP}", f"an action: where the host's managed settings enable the {CARRIER_LABEL} plugin from a directory marketplace that exists, uninstall this account's user-scope copy, remove its user marketplace and delete ~/.local/share/{CARRIER_NAME}/claude-plugin; answers \"managed\". Where they do not it answers \"refused\", naming the operator's reinstall, and changes nothing; `upgrade fabric` runs it"),),
         signed="always", options=COMMON),
    Verb(START_OP, f"Start the {CARRIER_LABEL} units of the roster's profile: config.yaml rendered from the roster, the daemon then the client enabled and started, the channel checked. A check that fails stops both.",
         f"fabric-ctl db-admin {START_OP}",
         usage=((f"<login|all> {START_OP}", f"an action: render the profile's config.yaml, enable --now the daemon then the client unit, and check the channel; refused without a valid roster row, the pin's programs or linger; a unit that does not come up stops both"),),
         signed="always", options=COMMON),
    Verb(STOP_OP, f"Stop the {CARRIER_LABEL} units: disable --now the client and the daemon and confirm neither runs. The relay carries alone again.",
         f"fabric-ctl db-admin {STOP_OP}",
         usage=((f"<login|all> {STOP_OP}", f"an action: disable --now the {CARRIER_LABEL} client and daemon units and confirm both are inactive (the rollback of {START_OP})"),),
         signed="always", options=COMMON),
    Verb(EVIDENCE_OP, f"Each account's {CARRIER_LABEL} parity evidence for a window: the arrival lines, the delivery records and the kind of each message, and the shown ledger's lines (the carrier-outage drill's) and the sender's log of sends the carrier did not accept, metadata only, never a body. Paged by itself.",
         f"fabric-ctl all {EVIDENCE_OP} --since 2026-10-26T05:20:00Z --until 2026-10-27T05:20:00Z --out ./evidence",
         usage=((f"<login|all> {EVIDENCE_OP} --since T --until T [--out <dir>]",
                 f"a signed read: each account's gzcoord-arrivals.jsonl lines, {CARRIER_LABEL} delivery records and message kinds, and its shown ledger lines (the carrier-outage drill's) and its mirror-refusal log (the report's cause of a miss with no sender record), for [T, T) as YYYY-MM-DDTHH:MM:SSZ, paged until complete; with --out filed as <dir>/<login>/ for gzcoord-carrier parity --collected; a body never leaves an account"),),
         args="--since T --until T [--out <dir>] [--section S]", signed="always",
         options=(("--since T", "the window's start, YYYY-MM-DDTHH:MM:SSZ (required)"), ("--until T", "the window's end, exclusive (required)"),
                  ("--out DIR", "file the collection as DIR/<login>/{arrivals.jsonl,deliveries.jsonl,shown.jsonl,mirror.jsonl,kinds.json,meta.json}"),
                  ("--section S", "arrivals, deliveries, shown or mirror: one page of that section only, from --since; its `next` is the --since of the following page")) + COMMON),
    Verb(MODE_OP, f"Move the account's GZCoord transport mode: relay-record (the legacy stage), carrier-record or carrier-only (what an account with no mode file is in). The mode is the account's own state; {CARRIER_NAME} shows it.",
         f"fabric-ctl db-admin {MODE_OP} --mode carrier-record",
         usage=((f"<login|all> {MODE_OP} --mode M", f"an action: write the account's transport-mode.json (M one of {', '.join(mode_mod.MODES)}); carrier-only is refused while any placed account reports relay-record or does not report; an account that does not answer is not moved, and is named"),),
         args="--mode M", signed="always", options=(("--mode M", f"{', '.join(mode_mod.MODES)} (required)"),) + COMMON),
    Verb("jobs-add", "Add a job to one agent's list. A job is one agent's, never the fleet's.", 'fabric-ctl db-admin jobs-add --project agent-fabric "port the thing"',
         usage=(('<login> jobs-add [--topic T] [--project P] [--priority P] [--] "<title>"', None),), target="<login>",
         args='[--topic T] [--project P] [--priority P] [--] "<title>"', signed="always",
         options=JOB_OPTS + (("--", "ends the options: the next word is the title even if it starts with a dash"),) + COMMON),
    Verb("hold", "Hold the account: it takes no new job until unhold (ADR-037 rule 13). The active job goes on to its artifact.",
         'fabric-ctl all hold --reason "release freeze" --decision 01a18d02-edd3-7bef-8fe9-965718c256b5',
         usage=(('<login|all> hold --reason "<why>" [--decision <MESSAGE-ID>]', "an action: write the account's hold.json; fabric-jobs switch and start and fabric-fresh --job then refuse; an account that does not answer is not held, and is named"),),
         args='--reason "<why>" [--decision <MESSAGE-ID>]', signed="always",
         options=(("--reason WHY", "one line of at most 200 characters (required)"), ("--decision ID", "the GZCoord MESSAGE-ID of the decision that holds")) + COMMON),
    Verb("unhold", "Lift the hold: the account takes jobs again. `none` for an account that was not held.", "fabric-ctl all unhold",
         usage=(("<login|all> unhold", "an action: remove the account's hold.json; `none` where there was none"),), signed="always", options=COMMON),
    Verb("pool-add", "Add a job to a role's pool, through the account that holds the pool.", 'fabric-ctl pool-holder pool-add --role python-dev "port the thing"',
         usage=(('<holder> pool-add --role R [--topic T] [--project P] [--priority P] [--] "<title>"', None),), target="<holder>",
         args='--role R [--topic T] [--project P] [--priority P] [--] "<title>"', signed="always",
         options=(("--role R", "the role whose pool receives the job (required)"),) + JOB_OPTS
         + (("--", "ends the options: the next word is the title even if it starts with a dash"),) + COMMON),
    Verb("secrets-selftest", "An own secret set, used and removed on each account (fabric-secrets selftest); pass or fail per step.", "fabric-ctl all secrets-selftest",
         usage=(("<login|all> secrets-selftest", None),), signed="always", options=COMMON),
    Verb("local", "Each account's per-clone settings.local.json: names only, never a value.", "fabric-ctl all local", usage=(("<login|all> local", None),), options=COMMON),
    Verb("local-prune", "Remove from each clone's settings.local.json env the entries that duplicate a synced secret.", "fabric-ctl all local-prune", usage=(("<login|all> local-prune", None),),
         signed="always", options=COMMON),
    Verb("branches", "Each account, per working copy: the last sweep, its local branches and worktrees, how many are wholly on the default branch. No fetch, nothing changed; with --sweep the account runs fabric-branches --sweep.",
         "fabric-ctl all branches --sweep",
         usage=(("<login|all> branches", "each account, per working copy: the last sweep, its local branches and worktrees, how many are wholly on the default branch; no fetch, nothing changed"),
                ("<login|all> branches --sweep", "an action: the account runs fabric-branches --sweep in each working copy with no uncommitted change and no build or suite running in it")),
         args="[--sweep]", signed="--sweep",
         options=(("--sweep", "an action (signed): sweep the branches that are wholly on the default branch"),) + COMMON),
    Verb("drift", "Each account: the files the fabric wrote there that are edited or missing, and what bootstrap --dry-run would change that the record does not explain. Nothing changed.",
         "fabric-ctl all drift", usage=(("<login|all> drift", "each account: the files the fabric wrote there that are edited or missing, and what bootstrap --dry-run would change that the record does not explain; nothing changed"),),
         options=COMMON),
    Verb("states", "What each account's sessions are doing (working, blocked, idle), from agentd's state records. Reads the channel (with the second carrier alone, asks each account's agentd instead).",
         "fabric-ctl all states --follow", usage=(("<login|all> states [--follow] [--json]", None),), args="[--follow] [--json]",
         options=(("--follow", "keep waiting and print an account's row whenever it changes"), JSON_OPT)),
    Verb("switch", "The account switch controller's mode and move log (ADR-052). Any other account has none.", "fabric-ctl fabric-coordinator switch",
         usage=(("<coordinator> switch", "the account switch controller's mode and move log, ADR-052; any other account has none"),),
         target="<coordinator>", options=COMMON),
    Verb("control-start", "Start each account's stopped control agent through the host executor, read back by is-active. Sends no request.",
         "fabric-ctl all control-start",
         usage=(("<login|all> control-start [--json]", "starts each account's stopped control agent through the host executor, read back by is-active; sends no request; --timeout bounds each host call, default 60"),),
         args="[--json]", options=COMMON),
    Verb("control-stop", "Stop each account's control agent, the unit staying enabled. This session's own account's only with --include-self. Sends no request.",
         "fabric-ctl db-admin control-stop", usage=(("<login|all> control-stop [--json] [--include-self]", "stops it, the unit staying enabled but stopped until control-start (Restart= does not undo a stop); this session's own account's agent only with --include-self"),),
         args="[--json] [--include-self]", options=COMMON + (("--include-self", "also stop the agent of the account this session runs under"),)),
    Verb("harness-start", "Start each account's harness unit (its FleetDeck server and the session pane in it), read back by is-active. Sends no request.",
         "fabric-ctl all harness-start",
         usage=(("<login|all> harness-start [--json]", "starts each account's stopped harness unit through the host executor, read back by is-active; sends no request; --timeout bounds each host call, default 60"),),
         args="[--json]", options=COMMON),
    Verb("harness-stop", "Stop each account's harness unit: the session ends as `fabric-ctl restart` ends it (SIGTERM), the unit staying enabled. This session's own account's only with --include-self. Sends no request.",
         "fabric-ctl db-admin harness-stop", usage=(("<login|all> harness-stop [--json] [--include-self]", "stops it, the unit staying enabled; this session's own account's only with --include-self"),),
         args="[--json] [--include-self]", options=COMMON + (("--include-self", "also stop the harness of the account this session runs under"),)),
    Verb(units.RESTART_OP, "Restart each idle account's harness unit, one at a time, so its pane resumes the session by itself. A session that is not idle refuses its account. This session's own account's only with --include-self. Sends no request.",
         "fabric-ctl all harness-restart",
         usage=(("<login|all> harness-restart [--json] [--include-self]", "one account at a time, only while every session in its state record is idle: stop the harness unit, restart it with a one-shot resume marker the account writes, and read back a new server and a new session; stops at the first failure; --timeout bounds each host call, default 60"),),
         args="[--json] [--include-self]", options=COMMON + (("--include-self", "also restart the harness of the account this session runs under"),)),
    Verb("keygen", "Make the operator signing key an action needs. Takes no login.", "fabric-ctl keygen", usage=(("keygen [--force]", None),),
         target="", args="[--force]", options=(("--force", "replace an existing key"),)),
)
VERB = {v.name: v for v in VERBS}
assert len(VERB) == len(VERBS), "a verb is in the table once"


def _line(synopsis: str, note: str | None) -> str:
    return f"fabric-ctl {synopsis}" + (f"   ({note})" if note else "")


def render_usage() -> str:
    """The whole usage text. The read verbs fold into the one alternation on its first line, in table order."""
    lines = [f"fabric-ctl <login|all> [{'|'.join(v.name for v in VERBS if v.read)}] [--json] [--timeout S]"]
    lines += [_line(*u) for v in VERBS for u in v.usage]
    return "usage: " + "\n       ".join(lines)


def render_help(verb: str) -> str:
    v = VERB[verb]
    head = " ".join(w for w in ("fabric-ctl", v.target, v.name, v.args) if w)
    out = [f"usage: {head}", "", v.about, "",
           "action: " + {"": "no, a read; nothing is signed", "always": "yes, signed with the operator key (an unsigned one is refused by every agent)"}.get(
               v.signed, f"only with {v.signed}, which is signed with the operator key; without it a read")]
    if v.options:
        out += ["", "options:"] + [f"  {flag:<16}{what}" for flag, what in v.options]
    if v.signed:
        out += ["", VIA_NOTE]   # not in `options`: those are the flags every verb's parse and completion pin one for one
    out += ["", "example:", f"  {v.example}"]
    return "\n".join(out)


def verbs_listing(verb: str | None = None) -> list[str]:
    """What `--verbs [verb]` prints, one per line: the verb names, sorted; or one verb's options and fixed words."""
    if verb is None:
        return sorted(VERB)
    v = VERB[verb]
    return sorted({f.split()[0] for f, _ in v.options if f != "--"} | set(v.words))


USAGE = render_usage()

TOKENS_BY = ("day", "account", "cache")
VALUE_OPTIONS = ("--by", "--via", "--timeout", "--out", "--since", "--until", "--section", "--days", "--version", "--expect", "--topic", "--project", "--priority", "--role")


def help_request(argv: list[str]) -> tuple[str, str | None] | None:
    """What a help or verb-list word in argv asks for, decided from argv alone (no registry, no relay, no token):
    ("verbs", verb or None), ("usage", None), ("help", verb) or ("unknown", the word). None when argv asks for none of them."""
    if argv[:1] == ["--verbs"]:
        return ("verbs", argv[1] if len(argv) > 1 else None)
    words: list[str] = []
    asked = False
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a == "--":
            break   # what follows is a jobs-add or pool-add title, never an option
        elif a in ("-h", "--help"):
            asked = True
        elif a in VALUE_OPTIONS:
            skip = True
        elif not a.startswith("-"):
            words.append(a)
    if words[:1] == ["help"]:
        asked, words = True, words[1:]
        return ("help", words[0]) if words and words[0] in VERB else ("unknown", words[0]) if words else ("usage", None)
    if not asked:
        return None
    found = next((w for w in words if w in VERB), None)
    if found:
        return ("help", found)
    # `<target> <word>` is the one shape that names a verb we do not know. A lone word is a target; more words may be several
    # targets (`alice bob --help`), and no registry is read here to tell a login from a verb: the whole usage is the help.
    return ("unknown", words[1]) if len(words) == 2 else ("usage", None)

FETCH_TIMEOUT_S = 60


class CtlError(Exception):
    """What the Node threw as an Error: a refusal said in one line."""


# ── JavaScript's reading of text and numbers ────────────────────────

def pad_end(s: Any, n: int) -> str:
    s = js.string(s)
    return s + " " * max(0, n - js.length(s))


def pad_start(s: Any, n: int) -> str:
    s = js.string(s)
    return " " * max(0, n - js.length(s)) + s


def to_fixed(x: Any, digits: int) -> str:
    """Number.prototype.toFixed: the exact decimal expansion rounded half up
    (the larger n of two equally near ones), where Python's format rounds a
    tie to even; 1e21 and up are written as Number::toString writes them."""
    x = float(x)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if abs(x) >= 1e21:
        return js.string(x)
    q = decimal.Decimal(10) ** -digits
    out = format(decimal.Decimal(abs(x)).quantize(q, rounding=decimal.ROUND_HALF_UP), "f")
    return ("-" if x < 0 else "") + out   # the spec prefixes "-" for any x < 0, so (-0.4).toFixed(0) is "-0"


_CONTROL = re.compile("[\u0000-\u001f\u007f-\u009f]")


def esc(n: Any) -> str:
    """What an account sent, printed in the operator's terminal: its C0 and C1
    control characters are shown escaped, never sent to the terminal (review
    of #92, round 4)."""
    return _CONTROL.sub(lambda m: f"\\x{ord(m.group(0)):02x}", js.string(n))


def dig(obj: Any, *path: str) -> Any:
    """obj?.a?.b: UNDEFINED where JavaScript would say undefined."""
    for key in path:
        if not isinstance(obj, dict) or key not in obj:
            return UNDEFINED
        obj = obj[key]
    return obj


def first(v: Any) -> Any:
    """v?.[0]: an array's first element, a string's first character."""
    return v[0] if isinstance(v, (list, str)) and len(v) else None


def jlen(v: Any) -> Any:
    """v.length: an array's or string's, undefined for the rest."""
    return len(v) if isinstance(v, (list, str)) else UNDEFINED


def arr(v: Any) -> list:
    """A list to walk: what an account sent where an array is read, a string's
    characters (for...of walks them; map and find throw there, and nothing is
    owed to a throw), or nothing. A forged reply must not stop the table."""
    return v if isinstance(v, list) else list(v) if isinstance(v, str) else []


def is_empty(v: Any) -> bool:
    """`!v.length`: true for anything without a length, as undefined is falsy."""
    return not (isinstance(v, (list, str)) and len(v) > 0)


def nullish(v: Any, default: Any = None) -> Any:
    """`v ?? default`."""
    return default if v is None or v is UNDEFINED else v


def collate(s: str) -> tuple[str, str, str]:
    """A sort key close to ICU's root collation, which Node's localeCompare
    applies: control characters are ignorable, case differs only after letters
    do (lower before upper), and the rest is by code point."""
    plain = _CONTROL.sub("", s)
    return (plain.casefold(), plain.swapcase(), s)


# ── the request ─────────────────────────────────────────────────────

def origin_main(root: str | None = None, run: Callable[..., Any] = subprocess.run) -> str | None:
    """The commit `upgrade fabric` moves every account to: this checkout's
    origin/main after a fetch, never its HEAD — a coordinator on a branch
    must not ship the branch. A fetch that fails leaves no commit, and
    nothing is sent."""
    root = FABRIC_ROOT if root is None else root

    def git(*a: str) -> str:
        r = run(["git", "-C", root, *a], capture_output=True, text=True, timeout=FETCH_TIMEOUT_S, check=True, stdin=subprocess.DEVNULL)
        return str(r.stdout).strip()
    try:
        git("fetch", "-q", "origin", "main")
        return git("rev-parse", "origin/main")
    except (subprocess.SubprocessError, OSError):
        return None


def job_args(a: dict) -> dict:
    out: dict = {}
    if a["title"] is not None:
        out["title"] = a["title"]
    for key in ("topic", "project", "priority"):
        if a[key] is not None and a[key] is not UNDEFINED:
            out[key] = a[key]
    return out


def build_request(args: dict, *, id: str, from_: str, to: Any, cfg: dict, ts: str | None = None,  # noqa: A002
                  commit: Callable[[], Any] | None = None, version: Callable[[], Any] | None = None) -> dict:
    """The request this command sends, before it is signed: a Request
    (protocol), held to ENVELOPE_KEYS by the protocol suite for every op shape
    built here. `commit` and `version` read origin/main and the pinned
    harness, called only for an upgrade."""
    ts = js.iso_now() if ts is None else ts
    commit = commit or (lambda: origin_main())
    version = version or (lambda: pinned_version(FABRIC_ROOT))
    op = args["op"]
    cap = ACTION_TTL_MAX_S if op in ACTION_OPS else math.inf
    ttl = min(cap, max(cfg["ttl_s"], math.ceil(args["timeout"])))
    req: dict = {"v": 1, "kind": "request", "id": id, "from": from_, "to": to, "op": op, "ts": ts,
                 "ttl_s": int(ttl) if isinstance(ttl, float) and ttl.is_integer() else ttl}
    if js.truthy(args["days"]):
        req["days"] = args["days"]
    if op == "tokens" and args.get("usd") and prices.tier_edges(args["usd"]):
        req["args"] = {"tiers": prices.tier_edges(args["usd"])}   # the table's own thresholds: the op splits, this prices
    if op == "upgrade":
        if args["piece"] == "fabric":
            req["args"] = {"piece": "fabric", "commit": commit()}
        else:
            req["args"] = {"piece": args["piece"], "version": args["version"] if args["version"] is not None else version()}
    if op == "jobs-add":
        req["args"] = job_args(args)
    if op == "hold":
        req["args"] = {"reason": args["reason"], **({"decision": args["decision"]} if args.get("decision") is not None else {})}
    if op == MODE_OP:
        req["args"] = {"mode": args["mode"]}
    if op == "tools-install":
        req["args"] = {"tool": args["tool"]}
    if op == "clone":
        req["args"] = {"project": args["tool"]}
    if op == "worktree":
        req["args"] = {"job": args["tool"]}
    if op == "gateway-install":
        req["args"] = {"version": args["version"]}
    if op == EVIDENCE_OP:
        req["args"] = {"section": args.get("section"), "since": args["since"], "until": args["until"]}
    if op == "pool-add":
        req["args"] = {**({"role": args["role"]} if args["role"] is not None else {}), **job_args(args)}
    if op == "secrets-sync" and (js.truthy(args["expect"]) or args["restart"]):
        req["args"] = {**({"expect": args["expect"]} if js.truthy(args["expect"]) else {}), **({"restart": True} if args["restart"] else {})}
    return req


def placements(registry: str | None = None) -> list[dict]:
    """A placed login's kind (ADR-044): an agent runs agentd and answers; a
    human runs none, so `all` never waits on one and naming one is refused."""
    registry = roots.hosts_registry(empty_is_set=True) if registry is None else registry
    with open(registry, encoding="utf-8", errors="replace") as fh:
        d = js.json_parse(fh.read())
    kinds = nullish(dig(d, "kinds"), {})
    placement = nullish(dig(d, "placement"), {})
    out = []
    for login in js.keys(placement) if isinstance(placement, dict) else []:
        host = placement[login]
        out.append({"login": login, "host": host, "address": f"{js.string(host)}/{login}",
                    "kind": "human" if isinstance(kinds, dict) and kinds.get(login) == "human" else "agent"})
    return out


def parse_args(argv: list[str]) -> dict:
    out: dict = {"targets": [], "op": "status", "json": False, "timeout": None, "out": None, "days": None, "piece": None, "version": None,
                 "force": False, "expect": None, "restart": False, "title": None, "topic": None, "project": None, "priority": None,
                 "role": None, "follow": False, "tool": None, "sweep": False}
    i = 0
    n = len(argv)

    def nxt() -> Any:
        nonlocal i
        i += 1
        return argv[i] if i < n else UNDEFINED
    while i < n:
        a = argv[i]
        # A jobs-add title that starts with a dash follows `--`, as for
        # fabric-jobs itself: after it the next word is the title, never an option.
        titled = out["op"] in ("jobs-add", "pool-add")
        if titled and out["title"] is None and a == "--":
            t = nxt()
            out["title"] = None if t is UNDEFINED else t
            i += 1
            continue
        if a == "--json":
            out["json"] = True
        elif a == "--timeout":
            out["timeout"] = _number(nxt())
        elif a.startswith("--timeout="):
            out["timeout"] = _number(a[10:])
        elif a == "--out":
            out["out"] = nxt()
        elif a.startswith("--out="):
            out["out"] = a[6:]
        elif a in ("--since", "--until", "--section"):
            out[a[2:]] = nxt()
        elif a.startswith(("--since=", "--until=", "--section=")):
            out[a[2:a.index("=")]] = a[a.index("=") + 1:]
        elif a == "--days":
            out["days"] = _number(nxt())
        elif a.startswith("--days="):
            out["days"] = _number(a[7:])
        elif a == "--version":
            out["version"] = nxt()
        elif a.startswith("--version="):
            out["version"] = a[10:]
        elif a == "--via":
            out["via"] = nxt()   # absent otherwise: the parse defaults are pinned by the frozen suite
        elif a.startswith("--via="):
            out["via"] = a[6:]
        elif a == "--force":
            out["force"] = True
        elif a == "--expect":
            out["expect"] = nxt()
        elif a.startswith("--expect="):
            out["expect"] = a[9:]
        elif a == "--restart":
            out["restart"] = True
        elif a == "--sweep":
            out["sweep"] = True
        elif a == "--follow":
            out["follow"] = True
        elif a == "--include-self":
            out["include_self"] = True   # absent otherwise: the parse defaults are pinned by the frozen suite
        elif a == "--topic":
            out["topic"] = nxt()
        elif a.startswith("--topic="):
            out["topic"] = a[8:]
        elif a == "--project":
            out["project"] = nxt()
        elif a.startswith("--project="):
            out["project"] = a[10:]
        elif a == "--priority":
            out["priority"] = nxt()
        elif a.startswith("--priority="):
            out["priority"] = a[11:]
        elif a == "--reason":
            out["reason"] = nxt()
        elif a.startswith("--reason="):
            out["reason"] = a[9:]
        elif a == "--mode":
            out["mode"] = nxt()
        elif a.startswith("--mode="):
            out["mode"] = a[7:]
        elif a == "--decision":
            out["decision"] = nxt()
        elif a.startswith("--decision="):
            out["decision"] = a[11:]
        elif a == "--usd":
            out["usd"] = True   # absent otherwise: the parse defaults are pinned by the frozen suite
        elif a == "--by":
            out["by"] = nxt()   # absent otherwise: the parse defaults are pinned by the frozen suite
        elif a.startswith("--by="):
            out["by"] = a[5:]
        elif a == "--role":
            out["role"] = nxt()
        elif a.startswith("--role="):
            out["role"] = a[7:]
        elif a in ("-h", "--help"):
            out["help"] = True
        elif a.startswith("--"):
            raise CtlError(f"unknown option {a}")
        elif a == "keygen" and not out["targets"]:
            out["op"] = "keygen"
        elif out["op"] in ("tools-install", "clone", "worktree") and out["tool"] is None:
            out["tool"] = a   # the word after `tools-install` is the tool, after `clone` the project, never a login
        elif out["op"] == "upgrade" and out["piece"] is None:
            out["piece"] = a   # the word after `upgrade` is the piece, never a login
        elif titled and out["title"] is None:
            out["title"] = a   # the word after `jobs-add` or `pool-add` is the title, never a login
        elif (a in OPS or a == "states" or a in units.UNIT_OPS or a == units.RESTART_OP) and out["targets"]:
            out["op"] = a
        else:
            out["targets"].append(a)
        i += 1
    if out.get("via") is not None and out["via"] != "hostexec":
        raise CtlError("--via takes hostexec: the only path besides the relay")
    if out["sweep"] and out["op"] != "branches":
        raise CtlError("--sweep goes with branches only")
    if out.pop("sweep"):
        out["op"] = "branches-sweep"   # a read and an action are two ops: only the second is signed
    op = out["op"]
    if out["timeout"] is None:
        out["timeout"] = (units.STEP_TIMEOUT_S if op in units.UNIT_OPS or op == units.RESTART_OP else 5 if op == "ping" else 120 if op == "memory" else 60 if op in ("tokens", "activity") else 300 if op == "accounts"
                          else 200 if op == "disk" else (FABRIC_UPGRADE_BUDGET_S + CARRIER_RESTART_BUDGET_S + CARRIER_RERENDER_BUDGET_S + CARRIER_PLUGIN_BUDGET_S if out["piece"] == "fabric" else UPGRADE_BUDGET_S) if op == "upgrade"
                          else 240 if op == "secrets-sync" else WORKTREE_BUDGET_S if op == "worktree" else CLONE_BUDGET_S if op == "clone" else RESTART_BUDGET_S if op == "restart" else TOOLS_INSTALL_BUDGET_S if op == "tools-install"
                          else GATEWAY_INSTALL_BUDGET_S if op == "gateway-install"
                          else CARRIER_INSTALL_BUDGET_S if op == INSTALL_OP
                          else CARRIER_PLUGIN_BUDGET_S if op == PLUGIN_OP
                          else CARRIER_START_BUDGET_S if op == START_OP
                          else CARRIER_STOP_BUDGET_S if op == STOP_OP
                          else CARRIER_READ_BUDGET_S if op == CARRIER_NAME or (op == MODE_OP and out.get("mode") == mode_mod.CARRIER_ONLY)   # only the move to carrier-only reads the whole fleet first; the others write one account
                          else EVIDENCE_BUDGET_S if op == EVIDENCE_OP
                          else BRANCHES_SWEEP_BUDGET_S if op == "branches-sweep" else 180 if op == "branches"
                          else 90 if op == "drift"
                          else SELFTEST_BUDGET_S if op == "secrets-selftest" else 20)
    if op == "upgrade" and out["piece"] not in PIECES:
        raise CtlError(f"upgrade takes a piece: {', '.join(PIECES)}")
    version = out["version"]
    if version is not None and (op not in ("upgrade", "gateway-install") or not (isinstance(version, str) and VERSION_RE.fullmatch(version))):
        raise CtlError("--version takes digits.digits.digits, with upgrade and gateway-install only")
    if op == "gateway-install" and version is None:
        raise CtlError("gateway-install takes --version V: the release the reviewed pin names")
    if version is not None and out["piece"] == "fabric":
        raise CtlError("upgrade fabric takes no --version: it moves every account to this checkout's origin/main")
    if (out["expect"] is not None or out["restart"]) and op != "secrets-sync":
        raise CtlError("--expect and --restart go with secrets-sync only")
    if out["expect"] is not None and not (isinstance(out["expect"], str) and re.fullmatch(r"[0-9a-f]{12}", out["expect"])):
        raise CtlError("--expect takes a 12-hex setup-token fingerprint (fabric-accounts templates)")
    days = out["days"]
    if days is not None and (op not in ("tokens", "activity") or not math.isfinite(days) or days <= 0):
        # The first sentence is the Node CLI's, frozen with the wire (tests/fixtures/node-oracle-*); activity's refusal says the whole truth.
        raise CtlError("--days takes a positive number of days, with tokens only" if op != "activity" else "--days takes a positive number of days")
    if "usd" in out and op != "tokens":
        raise CtlError("--usd goes with tokens only")
    if "by" in out and (op != "tokens" or out["by"] not in TOKENS_BY):
        raise CtlError(f"--by takes {' or '.join(TOKENS_BY)}, with tokens only")
    if (out["topic"] is not None or out["project"] is not None or out["priority"] is not None) and op not in ("jobs-add", "pool-add"):
        raise CtlError("--topic, --project and --priority go with jobs-add and pool-add only")
    # Not in the defaults: the parser's answer for every other verb is the frozen shape (tests/test_control_frozen.py).
    if ("reason" in out or "decision" in out) and op != "hold":
        raise CtlError("--reason and --decision go with hold only")
    if "mode" in out and op != MODE_OP:
        raise CtlError(f"--mode goes with {MODE_OP} only")
    if op == MODE_OP:
        if not isinstance(out.get("mode"), str):
            raise CtlError(f"{MODE_OP} takes --mode {'|'.join(mode_mod.MODES)}")
        bad = mode_mod.check_mode(out["mode"])
        if bad:
            raise CtlError(f"{MODE_OP}: {bad}")
    if op == "hold":
        if not isinstance(out.get("reason"), str):
            raise CtlError('hold takes --reason "<why>": one line')
        bad = hold_mod.check_hold(out["reason"], out.get("decision") if isinstance(out.get("decision"), str) else None if "decision" not in out else "")
        if bad:
            raise CtlError(f"hold: {bad}")
    if out["role"] is not None and op != "pool-add":
        raise CtlError("--role goes with pool-add only")
    # A placed agent lists and claims for itself, through fabric-jobs: the
    # claim lands on its own list, which no operator's command can write.
    if op in ("pool-list", "pool-claim"):
        raise CtlError(f"{op} is fabric-jobs's: a placed agent runs fabric-jobs {op}")
    if op == "job-state":
        raise CtlError("job-state is fabric-jobs's: a blocker `job:<login>/j<n>` asks it")
    if op == "pool-add":
        bad = check_pool_args({**({"role": out["role"]} if out["role"] is not None else {}), **job_args(out)})
        if bad:
            raise CtlError(f"pool-add: {bad}")
        if len(out["targets"]) != 1 or out["targets"][0] == "all":
            raise CtlError("pool-add names the one login that holds the pool")
    if op == "tools-install" and (out["tool"] is None or not TOOL_NAME.fullmatch(out["tool"])):
        raise CtlError("tools-install takes a tool name: fabric-ctl <login|all> tools-install <tool>")
    if op == "clone":
        if out["tool"] is None or not REGISTRY_ID.fullmatch(out["tool"]):
            raise CtlError("clone takes a project id: fabric-ctl <login>... clone <project-id>")
        if not out["targets"] or "all" in out["targets"]:
            raise CtlError("clone names the logins it places a working copy on, never `all`")
    if op == "worktree":
        bad = check_worktree_args({"job": out["tool"]}) if out["tool"] is not None else "worktree takes a job id"
        if bad:
            raise CtlError(f"worktree: {bad}. fabric-ctl <login> worktree <j<n>>")
        if len(out["targets"]) != 1 or out["targets"][0] == "all":
            raise CtlError("worktree names the one login whose job it reads, never `all`")
    bad = units.check_args(out)
    if bad:
        raise CtlError(bad)
    if out["follow"] and op != "states":
        raise CtlError("--follow goes with states only")
    if op == "jobs-add":
        bad = check_job_args(job_args(out))
        if bad:
            raise CtlError(f"jobs-add: {bad}")
        if len(out["targets"]) != 1 or out["targets"][0] == "all":
            raise CtlError("jobs-add names one login: a job is one agent's, never the fleet's")
    bad = evidence_args_problem(out)
    if bad:
        raise CtlError(bad)
    if op == "memory" and not js.truthy(out["out"]):
        raise CtlError("memory takes --out <dir>: where the drain bundles are written")
    if out.get("via") is not None:
        if op not in ACTION_OPS:
            raise CtlError(f"--via hostexec goes with an action op only ({op} is a read: fabric-host run asks it without the relay)")
        if len(out["targets"]) != 1 or out["targets"][0] == "all":
            raise CtlError("--via hostexec names one login: the target refuses a request addressed to everyone")
    t = out["timeout"]
    if not (isinstance(t, (int, float)) and math.isfinite(t) and t > 0):
        raise CtlError("--timeout takes seconds, a positive number")
    return out


def evidence_args_problem(a: dict) -> str | None:
    """What is wrong with the window and paging options of this command line, or None."""
    # since, until and section exist only when given: the options of every other verb keep the shape tests/fixtures/node-oracle-ctl-upgrade-sessions-queue.json froze (tests/test_control_frozen.py).
    if a["op"] != EVIDENCE_OP:
        if any(a.get(k) is not None for k in ("since", "until", "section")):
            return f"--since, --until and --section go with {EVIDENCE_OP} only"
        return None
    times = {k: a[k] for k in ("since", "until") if a.get(k) is not None}
    if len(times) < 2:
        return f"{EVIDENCE_OP} takes --since T and --until T, YYYY-MM-DDTHH:MM:SSZ"
    for k, v in times.items():
        if not (isinstance(v, str) and EVIDENCE_TIME.fullmatch(v) and _evidence_time(v) is not None):
            return f"--{k} takes YYYY-MM-DDTHH:MM:SSZ"
    if not _evidence_time(a["since"]) < _evidence_time(a["until"]):
        return "--since is before --until"
    if a.get("section") is not None and a["section"] not in EVIDENCE_SECTIONS:
        return f"--section is one of {', '.join(EVIDENCE_SECTIONS)}"
    if a.get("section") is not None and a["out"] is not None:
        return "--out files a whole collection: it does not go with --section"
    return None


def _evidence_time(v: str) -> float | None:
    try:
        return _parity.parse_t(v)
    except (ValueError, OverflowError):
        return None


def _number(v: Any) -> float:
    """Number(v) of an argv word, or of a missing one (undefined: NaN)."""
    n = js.number("undefined" if v is UNDEFINED else v)
    return int(n) if math.isfinite(n) and n.is_integer() else n


# ── the drain bundles ───────────────────────────────────────────────
#
# <out>/<login>/<working copy>.tar, each reassembled from its parts,
# gunzipped, checked against the sha256 the first reply named, and checked to
# be that login's — the tar's manifest names who harvested it, and a reply is
# only a record on a channel every token holder can write, so a bundle whose
# manifest says another agent is refused as `wrong-agent` rather than filed
# under a name it did not come from. A bundle that does not verify is not
# written, and the row says so. Directories 0700, files 0600: a drain is
# other people's memory.

def manifest_agent(tar: bytes) -> Any:
    """The harvester writes manifest.json as the first member: a 512-byte
    header (name at 0, size in octal at 124), then the bytes."""
    if len(tar) < 512 or tar[:100].decode("utf-8", "replace").split("\0", 1)[0] != "manifest.json":
        return None
    size_text = tar[124:136].decode("utf-8", "replace").split("\0", 1)[0].strip()
    m = re.match(r"[0-7]+", size_text)
    if not m:
        return None   # parseInt of a size with no octal digit is NaN: the slice is empty and does not parse
    size = int(m.group(0), 8)
    try:
        doc = js.json_parse(tar[512:512 + size].decode("utf-8", "replace"))
    except ValueError:
        return None
    agent = doc.get("agent") if isinstance(doc, dict) else None
    return None if agent is None else agent


def part_key(from_: Any, p: Any) -> str:
    return f"{js.string(from_)}\u0000{js.string(dig(p, 'slug'))}\u0000{js.string(dig(p, 'part'))}"


def write_bundles(out: str, expected: list[dict], replies: list[dict], parts: dict) -> None:
    # Two bundles of one account never share a file: the second would replace
    # the first and one memory directory would never reach the drain unsaid.
    written_now: set[str] = set()
    for e in expected:
        r = next((x for x in replies if x.get("from") == e["address"]), None)
        if r is None:
            continue
        got = list(parts.get(e["address"], {}).values())
        bundles = dig(r, "data", "memory", "bundles")
        for b in bundles if isinstance(bundles, list) else []:
            if not isinstance(b, dict) or b.get("status") != "ok":
                continue
            mine = sorted((p for p in got if js_eq(dig(p, "slug"), b.get("slug", UNDEFINED))), key=functools.cmp_to_key(by_part))
            if not js_eq(len(mine), b.get("parts", UNDEFINED)) or any(not js_eq(dig(p, "part"), i + 1) for i, p in enumerate(mine)):
                b["written"] = None
                b["status"] = "incomplete"
                continue
            try:
                tar = gzip_decompress(_b64decode("".join("" if dig(p, "chunk") in (None, UNDEFINED) else S(p["chunk"]) for p in mine)))
            except (zlib.error, binascii.Error, OSError, EOFError, KeyError, TypeError):
                b["status"] = "unreadable"
                continue
            if hashlib.sha256(tar).hexdigest() != b.get("sha256"):
                b["status"] = "sha-mismatch"
                continue
            agent = manifest_agent(tar)
            if agent != e["login"]:
                b["status"] = "wrong-agent"
                b["manifest_agent"] = agent
                continue
            # mkdir's mode and a file's apply only on creation: a directory or a
            # tar left by an earlier drain keeps its mode unless set again.
            d = os.path.join(out, e["login"])
            mkdir_private(d)
            os.chmod(d, 0o700)
            # The projects root's own memory is filed under the fabric checkout
            # too (memory_dirs): its tar is named apart from the checkout's own.
            file = os.path.join(d, f"{js_basename(b['working_copy'])}{'-projects-root' if js.truthy(b.get('projects_root')) else ''}.tar")
            if file in written_now:
                b["written"] = None
                b["status"] = "duplicate-target"
                continue
            written_now.add(file)
            fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(tar)
            b["written"] = file


def js_eq(a: Any, b: Any) -> bool:
    """a === b for JSON values: no coercion (true is not 1, "1" is not 1)."""
    if a is UNDEFINED or b is UNDEFINED:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def by_part(x: Any, y: Any) -> int:
    """sort((x, y) => x.part - y.part): a NaN difference leaves the order as it was."""
    d = _js_sub(dig(x, "part"), dig(y, "part"))
    return 0 if d == 0 or math.isnan(d) else -1 if d < 0 else 1


def mkdir_private(path: str) -> None:
    """mkdir -p whose every created directory is 0700, as Node's recursive
    mkdir with a mode makes them; os.makedirs gives only the last one its mode."""
    missing = []
    p = os.path.abspath(path)
    while not os.path.isdir(p):
        missing.append(p)
        p = os.path.dirname(p)
    for d in reversed(missing):
        try:
            os.mkdir(d, 0o700)
        except FileExistsError:
            pass


def _b64decode(text: str) -> bytes:
    """Buffer.from(text, 'base64'): unpadded input is read, characters outside
    the alphabet are skipped."""
    cleaned = re.sub(r"[^A-Za-z0-9+/]", "", text.split("=", 1)[0].replace("-", "+").replace("_", "/"))   # decoding stops at the first "="
    if len(cleaned) % 4 == 1:
        cleaned = cleaned[:-1]   # one character is not a byte: dropped, as the Node drops it
    return base64.b64decode(cleaned + "=" * (-len(cleaned) % 4))


def js_basename(p: Any) -> str:
    """path.basename: a trailing separator does not make the name empty."""
    return os.path.basename(S(p).rstrip("/"))   # a non-string is written as String() does, where the Node threw


def gzip_decompress(data: bytes) -> bytes:
    """zlib.gunzipSync: members back to back and zero padding after them are
    read, any other trailing byte is refused, as gzip.decompress does."""
    return gzip.decompress(data)


# ── rows ────────────────────────────────────────────────────────────

def rows(expected: list[dict], replies: list[dict]) -> list[dict]:
    """One row per expected address from the replies collected."""
    by = {r.get("from"): r for r in replies}
    out = []
    for e in expected:
        r = by.get(e["address"])
        if r is None:
            out.append({"account": e["login"], "host": e["host"], "status": "no answer"})
            continue
        d = nullish(r.get("data"), {})

        def g(*path: str) -> Any:
            v = dig(d, *path)
            return None if v is UNDEFINED else v
        acct = dig(d, "identity", "claude_account")
        email = dig(acct, "email")
        if email is UNDEFINED or email is None:
            email = f"setup-token {S(dig(d, 'identity', 'claude_account', 'token_sha256_12'))}" if dig(acct, "via") == "setup-token" else None
        out.append({"account": e["login"], "host": e["host"], "status": "ok", "op": r["op"] if "op" in r else UNDEFINED, "latency_ms": nullish(r.get("latency_ms"), None),
                    "email": email, "role": g("identity", "role"),
                    "five_hour": g("usage", "five_hour"), "seven_day": g("usage", "seven_day"), "usage_status": g("usage", "status"),
                    "keys": g("keys"), "fabric": g("fabric"), "session": g("session"), "script": g("script"), "recall": g("recall"),
                    "tokens": g("tokens"), "memory": g("memory"), "machine": g("host"), "disk": g("disk"), "accounts": g("accounts"),
                    "upgrade": g("upgrade"), "secretsSync": g("secrets-sync"), "restart": g("restart"), "presence": g("presence"), "jobs": g("jobs"), "tools": g("tools"),
                    "jobsAdd": g("jobs-add"), "toolsInstall": g("tools-install"), "gateway": g("gateway"), "gatewayInstall": g("gateway-install"), CARRIER_NAME: g(CARRIER_NAME), f"{CARRIER_NAME}Install": g(INSTALL_OP), f"{CARRIER_NAME}PluginInstall": g(PLUGIN_OP), f"{CARRIER_NAME}Start": g(START_OP), f"{CARRIER_NAME}Stop": g(STOP_OP), "poolAdd": g("pool-add"), "local": g("local"),
                    "localPrune": g("local-prune"), "selftest": g("secrets-selftest"), "agentd": g("agentd"),
                    # Only where the control agent answered them (an older one does not): a row never says null for a section nobody asked.
                    **{k: g(k) for k in ("harness", "managed", "inbox", "switch", "drift", "state", "deaf", "space", "fleet_hold", "activity") if dig(d, k) is not UNDEFINED},
                    **{key: g(op) for key, op in (("branches", "branches"), ("branchesSweep", "branches-sweep"), ("clone", "clone"), ("worktree", "worktree"), ("sshAgent", "ssh-agent"), ("hold", "hold"), ("unhold", "unhold"), (f"{CARRIER_NAME}Evidence", EVIDENCE_OP), (f"{CARRIER_NAME}Mode", MODE_OP)) if dig(d, op) is not UNDEFINED}})
    return out


# What counts as success for each action; anything else fails the run.
ACTION_OK = {"upgrade": ["current", "upgraded"], "secrets-sync": ["synced"], "jobs-add": ["added", "listed"], "local-prune": ["pruned", "clean"],
             "secrets-selftest": ["pass"], "pool-add": ["added"], "tools-install": ["installed", "current", "skipped"], "clone": ["cloned", "present"],
             "gateway-install": ["installed", "current"], INSTALL_OP: ["installed", "current"], PLUGIN_OP: ["managed"], START_OP: ["started"], STOP_OP: ["stopped"], EVIDENCE_OP: ["ok"], MODE_OP: ["set"], "branches-sweep": ["swept"], "hold": ["held"], "unhold": ["released", "none"], "restart": ["restarted", "no-session", "yours"]}


def targets_of(targets: list[str], placed: list[dict]) -> dict:
    """Who is asked: `all` is every agent, never a human, which has no control
    agent to answer (ADR-044 rule 4); a name must be placed and an agent."""
    if len(targets) == 1 and targets[0] == "all":
        return {"expected": [p for p in placed if p["kind"] == "agent"], "everyone": True}
    expected = []
    for t in targets:
        p = next((x for x in placed if x["login"] == t), None)
        if p is None:
            return {"refused": f"{t} is not a placed account (runtime/hosts/registry.json)"}
        if p["kind"] == "human":
            return {"refused": f"{t} is a human login (ADR-044): no control agent answers for it"}
        expected.append(p)
    return {"expected": expected}


# ── the tables ──────────────────────────────────────────────────────
#
# What an account sent is untrusted text and may have any shape: it is read
# with dig (JavaScript's `?.`: undefined for a missing or non-object step)
# and written with S (String(): "undefined", "null", "[object Object]" as the
# Node's template literals wrote them).

S = js.string
T = js.truthy


def number_of(v: Any) -> float:
    from control.agentd import number_of as n
    return n(v)


def usub(s: Any, a: int, b: int | None = None) -> str:
    """s.slice(a, b) in UTF-16 code units."""
    raw = S(s).encode("utf-16-le", "surrogatepass")
    return raw[2 * a:None if b is None else 2 * b].decode("utf-16-le", "surrogatepass")


def trim_end(s: str) -> str:
    return s.rstrip(js.SPACE)


def j(*items: Any) -> str:
    return "".join(items)


def pct(w: Any) -> str:
    u = dig(w, "utilization")
    return f"{pad_start(to_fixed(number_of(u), 0), 3)}%" if T(w) and u is not UNDEFINED and u is not None else "   -"


def at(w: Any) -> str:
    r = dig(w, "resets_at")
    return usub(r, 0, 16) if T(w) and T(r) else "-"


def _samples(p: Any) -> Any:
    n = dig(p, "hour", "samples")
    return n if isinstance(n, (int, float)) and not isinstance(n, bool) else 0


def pressure_text(answers: list) -> str:
    """The host's memory pressure line. Every daemon on a host samples the same
    machine; the one with the most samples in the hour has been up longest and
    speaks for it. some/full are PSI avg10, a % of the last ten seconds."""
    def hhmm(ts: Any) -> str:
        return f"{usub(ts, 11, 16)}Z"

    def N(n: Any) -> str:
        return "-" if n is None or n is UNDEFINED else S(n)
    oks = sorted((p for p in answers if dig(p, "status") == "ok"), key=lambda p: -_samples(p))   # stable, as Array.prototype.sort is
    best = oks[0] if oks else None
    if best is None:
        p = next((x for x in answers if dig(x, "status") == "failed"), None)
        if p is None:
            p = next((x for x in answers if T(x)), None)
        if p is None:
            return "-"
        if dig(p, "status") == "none":
            return "no samples yet"
        return f"{esc(dig(p, 'status'))}{': ' + esc(p['error']) if T(dig(p, 'error')) else ''}"
    lasts = arr(dig(best, "last"))
    last = ", ".join(f"{hhmm(dig(x, 'ts'))} {N(dig(x, 'some_avg10'))}/{N(dig(x, 'full_avg10'))} {N(dig(x, 'mem_available_mb'))} MB" for x in lasts) or "-"
    h = nullish(dig(best, "hour"), {})

    def w(label: str, x: Any, unit: str = "") -> str:
        return f"{label} {S(dig(x, 'value')) + unit + ' at ' + hhmm(dig(x, 'ts')) if T(x) else '-'}"
    return (f"last {last} (some/full avg10 %, available); worst of the hour ({N(dig(h, 'samples'))} samples): "
            f"{w('some', dig(h, 'some_avg10'))}, {w('full', dig(h, 'full_avg10'))}, {w('available', dig(h, 'mem_available_mb'), ' MB')}")


def _row(r: dict) -> str:
    return f"{pad_end(r['account'], 22)} {r['status']}"


def _unless(r: dict, u: Any) -> bool:
    """The first lines of nearly every table: not answered, or no result."""
    return r["status"] != "ok" or not T(u)


def _table_selftest(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 8)} steps"]
    for r in rs:
        u = r.get("selftest")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        steps_ = arr(dig(u, "steps"))
        steps = ", ".join(f"{esc(dig(s, 'step'))} {'ok' if T(dig(s, 'ok')) else 'FAIL'}" for s in steps_)
        failed = next((s for s in steps_ if not T(dig(s, "ok"))), None)
        why = nullish(dig(failed, "reason"), nullish(dig(u, "reason"), nullish(dig(u, "note"), "")))
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(esc(nullish(dig(u, 'status'), 'no status')), 8)} {steps}{'  (' + esc(why) + ')' if T(why) else ''}"))
    return lines


def _table_secrets_sync(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('claude sign-in', 34)} {pad_end('session', 28)} reason"]
    for r in rs:
        u = r.get("secretsSync")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        cs = dig(u, "claude_sign_in")
        si = f"setup-token {S(dig(cs, 'token_sha256_12'))}" if dig(cs, "via") == "setup-token" else S(nullish(dig(cs, "via"), "-"))
        missing = dig(u, "missing")
        tail = nullish(dig(u, "reason"), nullish(dig(u, "note"), f"missing in the store: {', '.join('' if x is None else S(x) for x in missing)}" if T(missing) and isinstance(missing, list)
                                                else (f"missing in the store: {S(missing)}" if T(missing) else "")))
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} {pad_end(si, 34)} "
                              f"{pad_end(S(nullish(dig(u, 'session'), '-')), 28)} {S(tail)}"))
    return lines


def secrets_of(f: Any) -> Any:
    v = dig(f, "secrets")
    return v if isinstance(v, (list, str)) else []


def _table_local(op: str, rs: list) -> list[str]:
    # Names and counts only: the reply never carries a value.
    lines = [f"{pad_end('account', 22)} {pad_end('working copy', 18)} {pad_end('status', 10)} {'env (secrets marked *)  permissions  other keys' if op == 'local' else 'removed / reason'}"]
    for r in rs:
        u = r.get("local") if op == "local" else r.get("localPrune")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        if dig(u, "status") != "ok" and op == "local":
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('', 18)} {esc(dig(u, 'status'))}{': ' + esc(u['error']) if T(dig(u, 'error')) else ''}")
            continue
        if op == "local-prune" and not T(dig(u, "files")):
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('', 18)} {esc(dig(u, 'status'))}  {esc(nullish(dig(u, 'reason'), ''))}"))
            continue
        files = dig(u, "files")
        if is_empty(files):
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('-', 18)} none")
            continue
        for i, f in enumerate(files):
            head = f"{pad_end('' if i else r['account'], 22)} {pad_end(esc(dig(f, 'working_copy')), 18)} {pad_end(esc(dig(f, 'status')), 10)}"
            if op == "local-prune":
                removed = dig(f, "removed")
                shown = " ".join(esc(x) for x in removed) if not is_empty(removed) else ""
                lines.append(trim_end(f"{head} {shown or esc(nullish(dig(f, 'reason'), ''))}"))
                continue
            if dig(f, "status") != "ok":
                lines.append(trim_end(head))
                continue
            env = "-" if is_empty(dig(f, "env")) else " ".join(f"{esc(n)}{'*' if n in secrets_of(f) else ''}" for n in f["env"])
            p = dig(f, "permissions")
            other = "-" if is_empty(dig(f, "keys")) else " ".join(esc(k) for k in f["keys"])
            lines.append(f"{head} {env}  allow {S(dig(p, 'allow'))}/deny {S(dig(p, 'deny'))}/ask {S(dig(p, 'ask'))}  {other}")
    return lines


def _age_words(seconds: Any) -> str:
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or seconds < 0:
        return "?"
    return f"{int(seconds // 86400)}d" if seconds >= 86400 else f"{int(seconds // 3600)}h" if seconds >= 3600 else f"{int(seconds // 60)}m"


def _cell(v: Any) -> str:
    """A count an account sent: an integer as itself, anything else escaped text."""
    return str(v) if isinstance(v, int) and not isinstance(v, bool) else esc(S(v)) if v is not None else "?"


def _names(v: Any, total: Any) -> str:
    if v is None:
        return "?"
    if not isinstance(v, list) or not v:
        return "-"
    more = f" (+{total - len(v)} more)" if isinstance(total, int) and not isinstance(total, bool) and total > len(v) else ""
    return " ".join(esc(x) for x in v) + more


def _table_branches(op: str, rs: list) -> list[str]:
    """Per account, per working copy. What an account sent reaches this terminal escaped (esc)."""
    sweep = op == "branches-sweep"
    head = (f"{pad_end('account', 22)} {pad_end('working copy', 18)} {pad_end('status', 8)} "
            + ("deleted / kept / why" if sweep else "last sweep  branches  merged  worktrees  removable  fetched  dirty"))
    lines = [head]
    for r in rs:
        u = r.get("branchesSweep") if sweep else r.get("branches")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        rows = dig(u, "working_copies")
        if not isinstance(rows, list):
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('', 18)} {esc(nullish(dig(u, 'status'), 'no status'))}  {esc(nullish(dig(u, 'reason'), ''))}"))
            continue
        if not rows:
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('-', 18)} none")
            continue
        for i, w in enumerate(rows):
            lead = f"{pad_end('' if i else r['account'], 22)} {pad_end(esc(dig(w, 'working_copy')), 18)} {pad_end(esc(dig(w, 'status')), 8)}"
            if dig(w, "status") not in ("ok", "swept") and not (sweep and T(dig(w, "deleted"))):
                lines.append(trim_end(f"{lead} {esc(nullish(dig(w, 'why'), ''))}"))
            elif sweep:
                why = f"  ({esc(dig(w, 'why'))})" if T(dig(w, "why")) else ""
                lines.append(trim_end(f"{lead} deleted {_names(dig(w, 'deleted'), dig(w, 'deleted_total'))}; kept {_names(dig(w, 'kept'), dig(w, 'kept_total'))}"
                                      f"; worktrees removed {_names(dig(w, 'worktrees_removed'), None)}, kept {_names(dig(w, 'worktrees_kept'), None)}{why}"))
            else:
                last = dig(w, "last_sweep")
                lines.append(trim_end(f"{lead} {pad_end(esc(last) if isinstance(last, str) else 'never', 11)} {pad_end(_cell(dig(w, 'branches')), 9)} "
                                      f"{pad_end(_cell(dig(w, 'merged')), 7)} {pad_end(_cell(dig(w, 'worktrees')), 10)} {pad_end(_cell(dig(w, 'removable_worktrees')), 10)} "
                                      f"{pad_end(_age_words(dig(w, 'fetched_age_s')), 8)} {'yes' if dig(w, 'dirty') is True else 'no'}"
                                      + (f"  ({dig(w, 'unknown')} not counted)" if isinstance(dig(w, 'unknown'), int) and not isinstance(dig(w, 'unknown'), bool) and dig(w, 'unknown') else "")))
    return lines


def _table_drift(rs: list) -> list[str]:
    """Per account: the counts, then one line per finding. What an account sent reaches this terminal escaped (esc)."""
    lines = [f"{pad_end('account', 22)} {pad_end('status', 8)} ok  edited  missing  unreadable  retired  stale"]
    for r in rs:
        u = r.get("drift")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        c = dig(u, "counts")
        if dig(u, "status") not in ("ok", "drift") or not T(c):
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(esc(nullish(dig(u, 'status'), 'no status')), 8)} {esc(nullish(dig(u, 'reason'), ''))}"))
            continue
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(esc(dig(u, 'status')), 8)} {pad_end(_cell(dig(c, 'ok')), 3)} {pad_end(_cell(dig(c, 'edited')), 7)} "
                              f"{pad_end(_cell(dig(c, 'missing')), 8)} {pad_end(_cell(dig(c, 'unreadable')), 11)} {pad_end(_cell(dig(c, 'retired')), 8)} {_cell(dig(c, 'stale'))}"))
        found = dig(u, "findings")
        for f in found if isinstance(found, list) else []:
            lines.append(trim_end(f"{pad_end('', 22)}   {pad_end(esc(dig(f, 'kind')), 10)} {esc(dig(f, 'path'))}"
                                  + (f": {esc(dig(f, 'detail'))}" if T(dig(f, "detail")) else "")))
        if dig(u, "truncated") is True:
            lines.append(trim_end(f"{pad_end('', 22)}   ... {_cell(dig(u, 'findings_total'))} findings in all"))
    return lines


def _table_jobs(rs: list) -> list[str]:
    lines: list[str] = []
    for r in rs:
        if _unless(r, r.get("jobs")):
            lines.append(_row(r))
            continue
        # ADR-037 rule 13: a held account says so before its jobs (a hold.json that cannot be read is a hold).
        held = dig(r.get("jobs"), "hold")
        if T(held):
            lines.append(esc(f"{pad_end(r['account'], 22)} HELD  " + (f"hold unreadable: {S(held['unreadable'])}" if T(dig(held, "unreadable")) else S(dig(held, "reason")))
                             + (f" (decision {S(held['decision'])})" if T(dig(held, "decision")) else "")))
        if dig(r.get("jobs"), "status") != "ok":
            lines.append(f"{pad_end(r['account'], 22)} jobs {S(dig(r['jobs'], 'status'))}{': ' + S(r['jobs']['error']) if T(dig(r['jobs'], 'error')) else ''}")
            continue
        jobs = r.get("jobs").get("jobs") if isinstance(r.get("jobs"), dict) else UNDEFINED
        if is_empty(jobs):
            lines.append(f"{pad_end(r['account'], 22)} no open jobs")
            continue
        # What an account sent reaches this terminal escaped (esc), like every other table.
        for i, jb in enumerate(jobs):
            prio = "normal" if dig(jb, "priority") is UNDEFINED else ("?" if jb["priority"] is None else S(jb["priority"]))
            project = dig(jb, "project")
            topic = f" [{S(jb['topic'])}]" if T(dig(jb, "topic")) else ""
            source = f" ({S(dig(jb, 'source'))})" if dig(jb, "source") != "self" else ""
            blocked = f" — on {S(jb['blocked_on'])}" if T(dig(jb, "blocked_on")) else ""
            lines.append(esc(f"{pad_end('' if i else r['account'], 22)} {pad_end(S(dig(jb, 'id')), 5)} {pad_end(S(dig(jb, 'state')), 9)} {pad_end(prio, 8)} "
                             f"{pad_end(S(project) if project is not UNDEFINED and project is not None else '-', 14)} {S(dig(jb, 'title'))}{topic}{source}{blocked}"))
    return lines


def _age(age_s: Any) -> str:
    return (f"{S(age_s)} s" if age_s < 120 else f"{S(js_round(age_s / 60))} min" if age_s < 7200 else f"{S(js_round(age_s / 3600))} h"
            if age_s < 172800 else f"{S(js_round(age_s / 86400))} days")


def js_round(x: float) -> Any:
    from control.ops import util
    return util.js_round(x)


def _finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _table_tools(rs: list) -> list[str]:
    lines: list[str] = []
    for r in rs:
        t = r.get("tools")
        if _unless(r, t):
            lines.append(_row(r))
            continue
        if dig(t, "status") == "none":
            lines.append(f"{pad_end(r['account'], 22)} no report yet")
            continue
        if dig(t, "status") != "ok":
            lines.append(f"{pad_end(r['account'], 22)} tools {esc(dig(t, 'status'))}{': ' + esc(t['error']) if T(dig(t, 'error')) else ''}")
            continue
        if not isinstance(t.get("tools"), list) or not _finite(t.get("age_s")):
            lines.append(f"{pad_end(r['account'], 22)} tools: malformed reply")
            continue
        age = _age(t["age_s"])
        missing = [x for x in t["tools"] if T(x) and dig(x, "status") != "ok" and not T(dig(x, "optional"))]
        if not missing:
            lines.append(f"{pad_end(r['account'], 22)} nothing required is missing (report {age} old)")
            continue
        for i, x in enumerate(missing):
            lines.append(f"{pad_end('' if i else r['account'], 22)} {pad_end(esc(dig(x, 'project')), 14)} {pad_end(esc(dig(x, 'name')), 16)} {pad_end(esc(dig(x, 'status')), 8)} "
                         f"needs {esc(dig(x, 'version') if T(dig(x, 'version')) else 'any')}, {esc(dig(x, 'where') if T(dig(x, 'where')) else '?')}"
                         + (f"  (report {age} old)" if i == len(missing) - 1 else ""))
    return lines


def _table_tools_install(rs: list) -> list[str]:
    lines = []
    for r in rs:
        u = r.get("toolsInstall")
        body = r["status"] if _unless(r, u) else f"{pad_end(S(dig(u, 'status')), 9)} {S(nullish(dig(u, 'tool'), ''))} {S(nullish(dig(u, 'version'), ''))}{' ' + S(u['reason']) if T(dig(u, 'reason')) else ''}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {body}")))
    return lines


def _table_clone(rs: list) -> list[str]:
    lines = []
    for r in rs:
        u = r.get("clone")
        if _unless(r, u):
            body = r["status"]
        else:
            origin = f" (origin {S(dig(u, 'origin'))})" if T(dig(u, "origin")) and dig(u, "origin") != "keep" else ""
            note = f"  {S(u['reason'])}" if T(dig(u, "reason")) else f"  warning: {S(u['warning'])}" if T(dig(u, "warning")) else ""
            body = f"{pad_end(S(dig(u, 'status')), 9)} {S(nullish(dig(u, 'project'), ''))}{origin}{note}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {body}")))
    return lines


def _table_worktree(rs: list) -> list[str]:
    lines = []
    for r in rs:
        u = r.get("worktree")
        if _unless(r, u):
            body = r["status"]
        elif dig(u, "status") != "ok":
            body = f"{S(dig(u, 'status'))}  {S(nullish(dig(u, 'reason'), nullish(dig(u, 'error'), '')))}"
        else:
            where = "" if dig(u, "state") == "missing" else f"  {S(dig(u, 'changed'))} changed  ahead {S(nullish(dig(u, 'ahead'), '-'))}  pushed {S(nullish(dig(u, 'pushed'), '-'))}"
            body = f"{S(dig(u, 'job'))} {S(dig(u, 'state'))}{where}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {body}")))
    return lines


def _percent(x: Any) -> str:
    return f"{round(x * 100)}%" if isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 else "-"


def _epoch_s(x: Any) -> float | None:
    """A timestamp the gateway wrote, as seconds since the epoch; milliseconds are told by size."""
    if not isinstance(x, (int, float)) or isinstance(x, bool) or x < 0:
        return None
    return x / 1000 if x > 1e11 else float(x)


def _usage_words(u: Any) -> str:
    """The usage the launcher relayed (control/gateway.py usage), as a few words after the version
    row. A reading is the gateway's, per credential source and generation, unlabelled by account."""
    if not isinstance(u, dict):
        return ""
    status = u.get("status")
    if status != "ok":
        why = f" ({u['reason']})" if isinstance(u.get("reason"), str) else ""
        return f"usage: {status}{why}"
    shown = []
    for e in u.get("credentials") or []:
        reading = e.get("usage") if isinstance(e, dict) else None
        if not isinstance(reading, dict):
            shown.append("no reading yet")
            continue
        five, seven = reading.get("five_hour"), reading.get("seven_day")
        now = time.time()

        def window(w: Any) -> str:
            if not isinstance(w, dict):
                return _percent(None)
            ends = _epoch_s(w.get("reset"))
            # A window that ended since the reading says nothing of the one running now; fetched_at only
            # dates the relay's ask, so the gateway's own reset and read_at are what age a reading.
            return "reset" if ends is not None and ends <= now else _percent(w.get("utilization"))
        read = _epoch_s(e.get("read_at"))
        age = f"read {int(max(now - read, 0))}s ago" if read is not None else "read at unknown time"
        shown.append(f"5h {window(five)} 7d {window(seven)}"
                     f"{' ' + reading['status'] if isinstance(reading.get('status'), str) else ''} ({age})")
    return "usage: " + ("; ".join(shown) if shown else "no source yet") + f" (asked {u.get('fetched_at')})"


def _table_gateway(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('version', 9)} {pad_end('contract', 8)} digest"]
    for r in rs:
        u = r.get("gateway")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        digest = S(dig(u, "installed_sha256"))[:12] if T(dig(u, "installed_sha256")) else "-"
        why = f"  {S(u['reason'])}" if T(dig(u, "reason")) else ""
        words = _usage_words(u.get("usage")) if isinstance(u, dict) else ""
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} "
                                  f"{pad_end(S(nullish(dig(u, 'version'), '-')), 9)} {pad_end(S(nullish(dig(u, 'contract'), '-')), 8)} {digest}{why}"
                                  f"{'  ' + words if words else ''}")))
    return lines


def _table_switch(rs: list) -> list[str]:
    """The switch controller's mode and the last lines of its move log (control/switch_log.py), one block an
    account; an account that keeps no log says none."""
    from control import switch_log
    lines = [f"{pad_end('account', 22)} {pad_end('mode', 7)} move log"]
    for r in rs:
        u = r.get("switch")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        status = S(nullish(dig(u, "status"), "no status"))
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'mode'), '-')), 7)} "
                                  f"{'no move logged' if status == 'none' else status}")))
        for e in arr(dig(u, "lines")) if status == "ok" else []:
            if isinstance(e, dict):
                lines.append(esc("  " + switch_log.words(e)))
    return lines


def _table_restart(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 11)} reason"]
    for r in rs:
        u = r.get("restart")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 11)} "
                                  f"{S(nullish(dig(u, 'reason'), nullish(dig(u, 'note'), '')))}")))
    return lines


def _table_gateway_install(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('version', 9)} {pad_end('verified sha256', 16)} reason"]
    for r in rs:
        u = r.get("gatewayInstall")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        digest = S(dig(u, "sha256"))[:12] if T(dig(u, "sha256")) else "-"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} "
                                  f"{pad_end(S(nullish(dig(u, 'version'), '-')), 9)} {pad_end(digest, 16)} {S(nullish(dig(u, 'reason'), ''))}")))
    return lines


def _mode_cell(u: Any) -> str:
    """`-` for an agent that does not report a mode (an older one), `unreadable` for a mode file that cannot be read: neither
    is shown as the default."""
    m = dig(u, "transport_mode")
    if not isinstance(m, dict):
        return "-"
    return S(m["mode"]) if isinstance(m.get("mode"), str) else "unreadable"


def _table_carrier_mode(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} mode / reason"]
    for r in rs:
        u = r.get(f"{CARRIER_NAME}Mode")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        moved = f"{S(dig(u, 'previous'))} -> {S(dig(u, 'mode', 'mode'))}" if dig(u, "status") == "set" else ""
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} {S(nullish(dig(u, 'reason'), moved))}")))
    return lines


def _table_carrier(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 11)} {pad_end('mode', 15)} {pad_end('version', 9)} {pad_end('pinned', 7)} {pad_end('units', 6)} {pad_end('channel', 12)} {pad_end('stranded', 9)} reason"]
    for r in rs:
        u = r.get(CARRIER_NAME)
        if _unless(r, u):
            lines.append(_row(r))
            continue
        units_ = dig(u, "units")
        have = "-" if not isinstance(units_, dict) else "both" if units_ and all(v is True for v in units_.values()) else "no"
        pinned = dig(u, "pinned")
        channel = dig(u, "channel")
        why = nullish(dig(u, "reason"), "") or nullish(dig(channel, "reason"), "")
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 11)} "
                                  f"{pad_end(_mode_cell(u), 15)} "
                                  f"{pad_end(S(nullish(dig(u, 'version'), '-')), 9)} {pad_end('yes' if pinned is True else 'no' if pinned is False else '-', 7)} "
                                  f"{pad_end(have, 6)} {pad_end(S(nullish(dig(channel, 'status'), '-')), 12)} "
                                  f"{pad_end(_stranded_cell(u), 9)} {S(why)}")))
    return lines


def _stranded_cell(u: Any) -> str:
    """`-` for an agent that does not report its outbox, `?` for one that could not read it, else how many deliveries are older
    than the bound (`0` is the soak's answer)."""
    o = dig(u, "outbox")
    if not isinstance(o, dict):
        return "-"
    return S(o["older"]) if o.get("status") == "ok" and isinstance(o.get("older"), int) else "?"


def _table_carrier_install(rs: list, key: str | None = None) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('version', 9)} {pad_end('verified sha256', 16)} reason"]
    for r in rs:
        u = r.get(key or f"{CARRIER_NAME}Install")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        digest = S(dig(u, "sha256"))[:12] if T(dig(u, "sha256")) else "-"
        # The units' check is the news on an installed row; a failure's reason already carries it.
        note = nullish(dig(u, "reason"), "") or (f"units: {S(dig(u, 'units', 'check'))}" if T(dig(u, "units", "check")) else "")
        if T(dig(u, "units", "path")):      # an install that stayed only after the stop and start says so
            note = f"{note} ({S(dig(u, 'units', 'path'))})"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} "
                                  f"{pad_end(S(nullish(dig(u, 'version'), '-')), 9)} {pad_end(digest, 16)} {S(note)}")))
    return lines


def _table_plugin_install(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} retired / reason"]
    for r in rs:
        u = r.get(f"{CARRIER_NAME}PluginInstall")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        gone = dig(u, "retired")
        note = nullish(dig(u, "reason"), "") or (", ".join(S(x) for x in gone) if isinstance(gone, list) and gone else "nothing to retire")
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} {S(note)}")))
    return lines


def _table_carrier_units(rs: list, op: str) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} units / reason"]
    for r in rs:
        u = r.get(f"{CARRIER_NAME}{'Start' if op == START_OP else 'Stop'}")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        units = dig(u, "units")
        states = ", ".join(f"{k.split('@')[0].split('-')[-1]} {S(v)}" for k, v in units.items()) if isinstance(units, dict) else ""
        note = nullish(dig(u, "reason"), "") or ("already running; " if dig(u, "already_running") is True else "re-rendered; " if dig(u, "rerendered") is True else "") + states
        # The stop goes ahead past a self-start mark it cannot remove; this is the only place an operator learns it stands.
        if dig(u, "selfstart_mark"):
            note = f"{note}; {S(dig(u, 'selfstart_mark'))}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} {S(note)}")))
    return lines


def _table_carrier_evidence(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 11)} {pad_end('arrivals', 9)} {pad_end('deliveries', 11)} {pad_end('kinds', 6)} {pad_end('journal', 10)} reason / next"]
    for r in rs:
        u = r.get(f"{CARRIER_NAME}Evidence")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        c = dig(u, "counts")
        if isinstance(c, dict):       # a whole collection
            cells = [S(c.get(k)) for k in ("arrivals", "deliveries", "kinds")]
            note = nullish(dig(u, "reason"), "")
            drill = dig(u, "relay_outage")      # the shown ledger's record, under the name collections were filed with
            if not note and isinstance(drill, dict) and drill.get("complete") is not True:
                note = f"shown ledger: {S(nullish(drill.get('reason'), 'incomplete'))}"      # the report stands; --carrier-drill is refused
            mirror = dig(u, "mirror_log")
            if not note and isinstance(mirror, dict) and mirror.get("complete") is not True:
                note = f"mirror log: {S(nullish(mirror.get('reason'), 'incomplete'))}"      # the report's cause of a miss reads "not collected"
        else:                         # one page of one section
            n = len(dig(u, "rows")) if isinstance(dig(u, "rows"), list) else "-"
            cells = [S(n) if dig(u, "section") == "arrivals" else "-", S(n) if dig(u, "section") == "deliveries" else "-", S(len(dig(u, "kinds"))) if isinstance(dig(u, "kinds"), dict) else "-"]
            note = nullish(dig(u, "reason"), "") or (f"next {S(dig(u, 'next'))}" if T(dig(u, "next")) else "")
        status = S(nullish(dig(u, "status"), "ok" if isinstance(c, dict) and dig(u, "complete") is True else "incomplete"))
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {pad_end(status, 11)} {pad_end(cells[0], 9)} {pad_end(cells[1], 11)} {pad_end(cells[2], 6)} "
                                  f"{pad_end(S(nullish(dig(u, 'journal'), '-')), 10)} {S(note)}")))
    return lines


def _table_jobs_add(rs: list) -> list[str]:
    lines = []
    for r in rs:
        u = r.get("jobsAdd")
        body = r["status"] if _unless(r, u) else f"{S(dig(u, 'status'))}  {S(nullish(dig(u, 'job'), nullish(dig(u, 'reason'), '')))}"
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {body}"))
        if T(dig(u, "warning")):
            lines.append(f"{pad_end('', 22)} {S(u['warning'])}")
    return lines


def _table_hold(rs: list, op: str) -> list[str]:
    lines = []
    for r in rs:
        u = r.get(op)
        if _unless(r, u):
            body = r["status"]
        elif op == "hold" and dig(u, "status") == "held":
            body = f"held  {S(nullish(dig(u, 'hold', 'reason'), ''))}"
        else:
            body = f"{S(dig(u, 'status'))}  {S(nullish(dig(u, 'reason'), ''))}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {body}")))
    return lines


def _table_pool_add(rs: list) -> list[str]:
    lines = []
    for r in rs:
        u = r.get("poolAdd")
        if _unless(r, u):
            body = r["status"]
        elif dig(u, "status") == "added":
            job = dig(u, "job")
            body = f"added  {S(dig(job, 'id'))} {S(dig(job, 'role'))} {S(dig(job, 'priority'))}: {S(dig(job, 'title'))}"
        else:
            body = f"{S(dig(u, 'status'))}  {S(nullish(dig(u, 'reason'), ''))}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {body}")))
    return lines


def _table_presence(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('session', 12)} {pad_end('since (UTC)', 20)} {pad_end('role', 20)} project"]
    for r in rs:
        p = r.get("presence")
        if _unless(r, p):
            lines.append(_row(r))
            continue
        if dig(p, "status") != "ok":
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('unknown', 12)} {S(nullish(dig(p, 'error'), ''))}"))
            continue
        since = usub(S(p["since"]), 0, 19).replace("T", " ", 1) if T(dig(p, "since")) else "-"
        sessions = dig(p, "sessions")
        online = (f"{'planning' if T(dig(p, 'planning')) else 'running'}{' ×' + S(sessions) if _gt1(sessions) else ''}") if T(dig(p, "online")) else "none"
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(online, 12)} {pad_end(since, 20)} {pad_end(S(nullish(dig(p, 'role'), '-')), 20)} {S(nullish(dig(p, 'project'), '-'))}"))
    return lines


def _table_state(rs: list) -> list[str]:
    """One row per account as `states` prints it; an account that has no record to give is unknown, with its reason."""
    lines = [f"{pad_end('account', 22)} {pad_end('state', 8)} {pad_end('role', 18)} sessions"]
    for r in rs:
        s = r.get("state")
        if _unless(r, s):
            lines.append(_row(r))
            continue
        rec = dig(s, "state")
        if not isinstance(rec, dict):
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('unknown', 8)} {printable(nullish(dig(s, 'why'), 'no record'))}"))
            continue
        # The reply is a peer's word: shown as r's state only when it says it is r's and is the record agentd writes (what `states` holds
        # every record to), else unknown.
        address = f"{r['host']}/{r['account']}"
        if dig(s, "address") != address or state_record_of({"content": js.stringify(rec)}, {address}) is None:
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('unknown', 8)} the answer is not a state record of {address}"))
            continue
        row = state_row(S(nullish(rec.get("from"), r["account"])), rec)
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(printable(row['state']), 8)} {pad_end(printable(nullish(row.get('role'), '-')), 18)} "
                              f"{len(row['sessions'])}{'  (' + printable(row['why']) + ')' if row.get('why') else ''}{'  DISK LOW' if rec.get('disk_low') is True else ''}"))
    return lines


def _gt1(v: Any) -> bool:
    """`v > 1` as JavaScript compares it: a string is a number, undefined is NaN."""
    if isinstance(v, bool):
        return int(v) > 1
    if isinstance(v, (int, float)):
        return v > 1
    if isinstance(v, str):
        return number_of(v) > 1
    if v is None:
        return False
    return False if v is UNDEFINED else number_of(S(v)) > 1


def _agent_note(line: str, r: dict) -> str:
    """What the pre-read of the account's control agent says, at the end of its row ("" for a run that read none)."""
    return f"{line}  [{r['control_agent']}]" if r.get("control_agent") else line


def _table_upgrade(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('from → to', 22)} {pad_end('session', 26)} reason"]
    for r in rs:
        u = r.get("upgrade")
        if _unless(r, u):
            lines.append(_agent_note(_row(r), r))
            continue
        if dig(u, "status") == "current":
            ft = f"{S(dig(u, 'to'))} (main)" if dig(u, "piece") == "fabric" else f"{S(dig(u, 'version'))} (pinned)"
        else:
            ft = f"{S(nullish(dig(u, 'from'), '-'))} → {S(nullish(dig(u, 'to'), '-'))}"
        # A claude upgrade reruns user-settings.py (#74) and says how it went
        # in `settings`; without it in the row, a fleet run needed a read-back
        # per account to know whether every auto-mode list was refreshed.
        first = nullish(dig(u, "reason"), dig(u, "note"))
        settings = dig(u, "settings")
        # A roster step that failed is already in `reason` ("roster: failed (...)", upgrade.py), so only the success, which puts no word
        # in reason or note, is added here: without it an operator cannot tell a re-render that ran from one that did not (#727, j279).
        roster = dig(u, "roster")
        parts = [x for x in (first, f"settings {S(settings)}" if T(settings) else None, "roster re-rendered" if roster == "re-rendered" else None) if T(x)]
        why = "; ".join(S(x) for x in parts)
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(S(nullish(dig(u, 'status'), 'no status')), 10)} {pad_end(ft, 22)} {pad_end(S(nullish(dig(u, 'session'), '-')), 26)} {why}"))
        lines[-1] = _agent_note(lines[-1], r)
    return lines


def _table_accounts(rs: list) -> list[str]:
    # One row per observed CLAUDE account, not per login: only the observer's
    # daemon has any; the rest answer `none` and are not rows.
    def meter(a: Any, kind: str) -> str:
        l = next((x for x in arr(dig(a, "limits")) if dig(x, "kind") == kind), None)
        if l is None:
            return "   -"
        return f"{pad_start(S(nullish(dig(l, 'percent'), '-')), 3)}% {usub(S(nullish(dig(l, 'resets_at'), '-')), 0, 16)}"
    lines = [f"{pad_end('claude account', 34)} {pad_end('status', 14)} {pad_end('session / resets', 22)} {pad_end('weekly / resets', 22)} "
             f"{pad_end('per-model weekly / resets', 34)} {pad_end('read at', 17)} observer"]
    n = answered = 0
    for r in rs:
        if r["status"] != "ok":
            lines.append(f"{pad_end('-', 34)} {pad_end(r['status'], 14)} ({r['account']})")
            continue
        answered += 1
        acc = r.get("accounts")
        if not T(acc) or dig(acc, "status") == "none":
            continue
        if dig(acc, "status") != "ok":
            lines.append(trim_end(f"{pad_end('-', 34)} {pad_end(S(dig(acc, 'status')), 14)} {S(nullish(dig(acc, 'error'), ''))}") + f"  ({r['account']})")
            n += 1
            continue
        for a in arr(dig(acc, "accounts")):
            n += 1
            scoped = next((x for x in arr(dig(a, "limits")) if dig(x, "kind") == "weekly_scoped"), None)
            sc = f"{meter(a, 'weekly_scoped')}{' ' + S(scoped['model']) if T(dig(scoped, 'model')) else ''}" if scoped is not None else "   -"
            who = nullish(dig(a, "email"), dig(a, "slug"))
            lines.append(f"{pad_end(S(who), 34)} {pad_end(S(dig(a, 'status')), 14)} {pad_end(meter(a, 'session'), 22)} {pad_end(meter(a, 'weekly_all'), 22)} "
                         f"{pad_end(sc, 34)} {pad_end(usub(S(nullish(dig(a, 'read_at'), '-')), 0, 16), 17)} {r['account']}{'  ' + S(a['error']) if T(dig(a, 'error')) else ''}")
    # "Nothing observed" is a finding only when a daemon said so; silence is not.
    if not n and answered:
        lines.append("no Claude account is observed — bin/fabric-accounts login <account> on the coordinator's login "
                     "(docs/adr/ADR-031-claude-accounts-assigned-applied-and-proved-by-signed-action.md)")
    return lines


def _table_ping(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} latency"]
    for r in rs:
        lat = r.get("latency_ms")
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(r['status'], 10)} {S(lat) + ' ms' if lat is not None else ''}"))
    return lines


def _table_memory(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} bundles"]
    for r in rs:
        if r["status"] != "ok":
            lines.append(_row(r))
            continue
        mem = r.get("memory")
        if T(mem) and dig(mem, "status") != "ok":
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} memory {S(dig(mem, 'status'))}{': ' + S(mem['error']) if T(dig(mem, 'error')) else ''}")
            continue
        bs = nullish(dig(mem, "bundles"), [])
        if is_empty(bs):
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} no memory")
            continue
        for b in bs:
            rep_ = dig(b, "report")
            rep = (f"{S(dig(rep_, 'claims'))} claim(s), {S(nullish(dig(rep_, 'counts', 'reflection'), 0))} from reflection, {S(jlen(dig(rep_, 'needs_rendering')))} need rendering, {S(jlen(dig(rep_, 'skipped_no_roles_class')))} skipped"
                   if T(rep_) else "no report")
            status = dig(b, "status")
            if status == "harvest-failed":
                why = ": " + " ".join(S(nullish(dig(b, "error"), "")).strip().split("\n")[-2:])
            elif status == "wrong-agent":
                why = f": manifest names {S(nullish(dig(b, 'manifest_agent'), 'nobody'))}"
            else:
                why = ""
            wc = dig(b, "working_copy")
            name = (js_basename(wc) + (" (projects root)" if T(dig(b, "projects_root")) else "")) if T(wc) else S(dig(b, "slug"))
            written = dig(b, "written")
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(name, 24)} {S(dig(b, 'files'))} memories  {S(status)}{why}"
                                  f"{' -> ' + S(written) if T(written) else ''}  {rep if status == 'ok' else ''}"))
    return lines


def _entries(o: Any) -> list[tuple[str, Any]]:
    """Object.entries(o): a string is its characters, an array its elements."""
    if isinstance(o, dict):
        return [(k, o[k]) for k in js.keys(o)]
    if isinstance(o, str):
        return [(str(i), c) for i, c in enumerate(o)]
    if isinstance(o, list):
        return [(str(i), v) for i, v in enumerate(o)]
    return []


def _table_script(rs: list) -> list[str]:
    def top(s: Any) -> Any:
        return None if not T(s) or dig(s, "status") != "ok" else s
    # The shares are the numeric entries but `letters` and `files`; the section's status, blocks and language ride beside them.

    def fmt(sh: Any) -> str:
        if not T(sh) or not T(dig(sh, "letters")):
            return "-"
        shares = [(k, v) for k, v in _entries(sh) if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("letters", "files")][:3]
        return ", ".join(f"{k} {S(v)}%" for k, v in shares) + f" ({S(sh['letters'])} letters)"

    def bins(b: Any) -> str:
        return "-" if not T(b) else f"{S(dig(b, 'only'))} only / {S(dig(b, 'mixed'))} mixed / {S(dig(b, 'latin'))} latin"

    def lang(l: Any) -> str:
        if not T(l):
            return ""
        if dig(l, "status") != "ok":
            return " — lang unavailable"
        if not T(dig(l, "paragraphs")):
            return ""
        shares = ", ".join(f"{k} {S(v)}%" for k, v in _entries(dig(l, "shares"))[:3]) or "-"
        return " — lang " + shares + (f" ({S(l['unreliable'])} unreliable)" if T(dig(l, "unreliable")) else "")

    def notes(n: Any) -> str:
        if dig(n, "status") == "not measured":
            return f"not measured: {S(dig(n, 'reason'))}"
        if not T(n) or dig(n, "status") != "ok":
            return "none"
        return f"{S(dig(n, 'files'))} file(s): {bins(dig(n, 'blocks'))}{lang(dig(n, 'language'))} — {fmt(n)}"

    def workers(w: Any) -> str:
        if not T(w) or dig(w, "status") != "ok":
            return "-"
        return (f"{S(dig(w, 'files'))} file(s): in {bins(dig(w, 'input', 'blocks'))}{lang(dig(w, 'input', 'language'))} / "
                f"out {bins(dig(w, 'text', 'blocks'))}{lang(dig(w, 'text', 'language'))}")
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('notes (the signature: paragraphs by script)', 70)} {pad_start('turns', 5)}  "
             f"{pad_end('text, by script', 44)} {pad_end('thinking (stored text only)', 40)} workers (input / answers)"]
    for r in rs:
        if r["status"] != "ok":
            lines.append(_row(r))
            continue
        s = top(r.get("script"))
        if s is None:
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(notes(dig(r['script'], 'notes')), 70)} {S(nullish(dig(r['script'], 'status'), '-'))}")
            continue
        tb = dig(s, "thinking_blocks")
        th = "-" if not T(tb) else f"{bins(tb)} / {S(dig(tb, 'empty'))} unreadable"
        lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(notes(dig(s, 'notes')), 70)} {pad_start(S(dig(s, 'turns')), 5)}  "
                     f"{pad_end(fmt(dig(s, 'text')), 44)} {pad_end(th, 40)} {workers(dig(s, 'workers'))}")
    return lines


def _table_recall(rs: list) -> list[str]:
    # Is the corpus read? One row per account: sessions in the window, how
    # many opened neither an index nor a slice, the reads by kind, and the
    # slice read most. Paths only, never text.
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_start('sessions', 8)} {pad_start('no recall', 9)} {pad_start('turns', 6)}  "
             f"{pad_start('index', 5)} {pad_start('slice', 5)} {pad_start('search', 6)} {pad_start('identity', 8)}  most read"]
    for r in rs:
        if r["status"] != "ok":
            lines.append(_row(r))
            continue
        c = r.get("recall")
        if not T(c) or dig(c, "status") != "ok":
            lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {S(nullish(dig(c, 'status'), '-'))}")
            continue
        t0 = first(dig(c, "top"))
        most = f"{S(dig(t0, 'path'))} ({S(dig(t0, 'reads'))})" if T(t0) else "-"
        lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_start(S(dig(c, 'sessions')), 8)} {pad_start(S(dig(c, 'sessions_without_recall')), 9)} "
                     f"{pad_start(S(dig(c, 'turns')), 6)}  {pad_start(S(dig(c, 'index')), 5)} {pad_start(S(dig(c, 'slice')), 5)} {pad_start(S(dig(c, 'search')), 6)} "
                     f"{pad_start(S(dig(c, 'identity')), 8)}  {most}")
    return lines


def _G(n: Any) -> str:
    return "-" if n is None or n is UNDEFINED else S(n)


def _table_host(rs: list) -> list[str]:
    # Every daemon on a host reads the same machine, so the table is BY HOST:
    # the first answered row of each host speaks for it, the others only
    # count. A host none of whose accounts answered is a row too.
    by_host: dict[Any, list] = {}
    for r in rs:
        by_host.setdefault(r["host"], []).append(r)
    lines = [f"{pad_end('host', 16)} {pad_end('answered', 9)} {pad_end('load 1/5/15', 17)} {pad_start('cpus', 4)}  {pad_end('mem avail/total MB', 19)} "
             f"{pad_start('swap free', 9)}  {pad_end('balloon cur/max MB', 19)} disks"]
    for host, group in sorted(by_host.items(), key=lambda kv: collate(S(kv[0]))):
        oks = [r for r in group if r["status"] == "ok" and dig(r.get("machine"), "status") == "ok"]
        answered = f"{sum(1 for r in group if r['status'] == 'ok')}/{len(group)}"
        if not oks:
            # Every account failed or stayed silent: the failure text, then each account's own line.
            first = next((r for r in group if r["status"] == "ok"), None)
            f = first["machine"] if first else None
            lines.append(f"{pad_end(host, 16)} {pad_end(answered, 9)} {(S(dig(f, 'status')) + (': ' + S(f['error']) if T(dig(f, 'error')) else '')) if T(f) else 'no answer'}")
            for r in group:
                lines.append(f"{pad_end('', 16)} {pad_end('', 9)} {r['account']}: {S(nullish(dig(r['machine'], 'status'), '-')) if r['status'] == 'ok' else r['status']}")
            continue
        # The balloon's static-max is xenstore's, readable by the operator's
        # login and not by an account's: the row that has it speaks for the host.
        pick = next((r for r in oks if nullish(dig(r.get("machine"), "balloon_mb", "static_max"), None) is not None), oks[0])
        m = pick["machine"]
        loadavg = dig(m, "loadavg")
        load = " ".join(to_fixed(number_of(x), 2) for x in arr(loadavg)) if T(loadavg) else "-"
        mm = dig(m, "mem_mb")
        mem = f"{_G(dig(mm, 'available'))}/{_G(dig(mm, 'total'))}" if T(mm) else "-"
        swap = _G(dig(mm, "swap_free")) if T(mm) else "-"
        bb = dig(m, "balloon_mb")
        bal = f"{_G(dig(bb, 'current'))}/{_G(dig(bb, 'static_max'))}" if T(bb) else "none"
        disks = ", ".join(f"{S(dig(d, 'mount'))} {S(dig(d, 'avail_gb'))}G free ({S(dig(d, 'use_pct'))}%)" for d in arr(dig(m, "disk"))) or "-"
        lines.append(f"{pad_end(host, 16)} {pad_end(answered, 9)} {pad_end(load, 17)} {pad_start(_G(dig(m, 'cpus')), 4)}  {pad_end(mem, 19)} {pad_start(swap, 9)}  {pad_end(bal, 19)} {disks}")

        def lease(l: Any) -> str:
            since = dig(l, "since")
            return (f"{S(dig(l, 'name'))}{' (' + S(l['label']) + ')' if T(dig(l, 'label')) else ''}: {S(nullish(dig(l, 'holder'), '?'))}"
                    f"{' pid ' + S(l['pid']) if T(dig(l, 'pid')) else ''}{' since ' + usub(S(since), 11, 16) + 'Z' if T(since) else ''}")
        leases = "; ".join(lease(l) for l in arr(dig(m, "leases"))) or "none"
        top = ", ".join(f"{S(dig(p, 'comm'))} {S(dig(p, 'user'))} {S(dig(p, 'rss_mb'))} MB" for p in arr(dig(m, "top_rss"))[:5]) or "-"
        lines.append(f"{pad_end('', 16)} {pad_end('', 9)} leases: {leases}")
        lines.append(f"{pad_end('', 16)} {pad_end('', 9)} largest: {top}")
        lines.append(f"{pad_end('', 16)} {pad_end('', 9)} memory: {pressure_text([dig(r['machine'], 'memory_pressure') for r in oks])}")
        for r in group:
            if r["status"] != "ok":
                lines.append(f"{pad_end('', 16)} {pad_end('', 9)} {r['account']}: {r['status']}")
    return lines


def _codex_cell(row: Any) -> str:
    """The Codex review sign-in column of the keys table (ADR-053 rule 8): until when the account can run the review,
    and from which sign-in (own or synced); "-" for an account that did not send the row."""
    if row is None:
        return "-"
    if not T(dig(row, "present")):
        return "none"
    via = esc(nullish(dig(row, "via"), "?"))
    if dig(row, "state") == "unreadable":
        return f"unreadable ({via})"
    until = esc(S(nullish(dig(row, "expires_at"), "?"))[:16].replace("T", " "))
    return f"EXPIRED {until} ({via})" if T(dig(row, "expired")) else f"{until} ({via})"


def _table_keys(rs: list) -> list[str]:
    # One line per account: how many keys it holds, whether git can sign, and
    # whether its store refused a commit (ADR-042 rule 5) — a refusal is a
    # security event and is said until the store is repaired; the absent keys
    # follow, by name. Never a value.
    # The Codex review column (ADR-053 rule 8) appears when an account sent its row: a reply without any, from a daemon
    # that predates it, prints the table as it always was.
    with_codex = any(isinstance(r.get("keys"), list) and any(dig(k, "name") == "codex review sign-in" for k in r["keys"]) for r in rs)
    codex_head = f"{pad_end('codex review', 34)} " if with_codex else ""
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('keys', 8)} {pad_end('signing', 8)} {codex_head}store"]
    for r in rs:
        keys = r.get("keys")
        if r["status"] != "ok" or not isinstance(keys, list):
            lines.append(f"{pad_end(r['account'], 22)} {r['status'] if r['status'] != 'ok' else 'ok         keys ' + S(nullish(dig(keys, 'status'), '-'))}")
            continue
        named = [k for k in keys if dig(k, "name") not in ("signing key secret", "store commits verified", "codex review sign-in", "store relay")]
        codex = next((k for k in keys if dig(k, "name") == "codex review sign-in"), None)
        sign = next((k for k in keys if dig(k, "name") == "signing key secret"), None)
        store = next((k for k in keys if dig(k, "name") == "store commits verified"), None)

        def refused_text(x: Any) -> str:
            return f"REFUSED {esc(dig(x, 'commit'))} at {esc(nullish(dig(x, 'at'), '?'))}: {esc(dig(x, 'reason'))}"
        if store is None:
            st = "-"
        elif T(dig(store, "refused")):
            st = refused_text(store["refused"])
        else:
            st = esc(nullish(dig(store, "state"), "verified" if T(dig(store, "present")) else "unreadable"))
        held = f"{sum(1 for k in named if T(dig(k, 'present')))}/{len(named)}"
        lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(held, 8)} {pad_end(('yes' if T(dig(sign, 'present')) else 'no') if sign is not None else '-', 8)} "
                     f"{pad_end(_codex_cell(codex), 34) + ' ' if with_codex else ''}{st}")
        absent = [esc(dig(k, "name")) for k in named if not T(dig(k, "present"))]
        if absent:
            lines.append(f"{pad_end('', 22)} {pad_end('', 10)} absent: {', '.join(absent)}")
        relay_row = next((k for k in keys if dig(k, "name") == "store relay"), None)
        for ln in (["relay report unreadable"] if dig(relay_row, "state") == "unreadable" else dig(relay_row, "attention") or []):
            lines.append(f"{pad_end('', 22)} {pad_end('', 10)} relay: {esc(ln)}")
        mirrors = dig(store, "mirrors")
        for m in mirrors if isinstance(mirrors, list) else []:
            state = "refusal record unreadable" if T(dig(m, "unreadable")) else esc(m["state"]) if T(dig(m, "state")) else refused_text(m)
            lines.append(f"{pad_end('', 22)} {pad_end('', 10)} mirror of {esc(dig(m, 'agent_id'))}: {state}")
    return lines


def _table_disk(rs: list) -> list[str]:
    # One row per account, the largest home first: what /home is spent on, and
    # by whom; then the failed, then the silent, each by name. A size is
    # formatted only when it is a number; anything else the account sent is
    # shown as it came, escaped.
    def H(kb: Any) -> str:
        if kb is None or kb is UNDEFINED:
            return "-"
        if not _finite(kb):
            return esc(kb)
        return f"{to_fixed(kb / 1048576, 1)}G" if kb >= 1048576 else f"{to_fixed(kb / 1024, 0)}M" if kb >= 1024 else f"{S(kb)}K"
    lines = [f"{pad_end('account', 22)} {pad_end('status', 8)} {pad_start('total', 7)}  {pad_end('largest entry', 28)} {pad_start('target/', 7)}  target/ directories"]

    def rank(r: dict) -> int:
        d = r.get("disk")
        return 2 if r["status"] != "ok" or not T(d) else 1 if dig(d, "status") == "failed" or nullish(dig(d, "total_kb")) is None else 0

    def size(r: dict) -> float:
        return r.get("disk")["total_kb"] if rank(r) == 0 else 0

    def cmp(a: dict, b: dict) -> int:
        ra, rb = rank(a), rank(b)
        if ra != rb:
            return ra - rb
        sa, sb = size(a), size(b)
        sd = _js_sub(sb, sa)
        if sd != 0 and not (isinstance(sd, float) and math.isnan(sd)):
            return -1 if sd < 0 else 1
        ca, cb = collate(a["account"]), collate(b["account"])
        return -1 if ca < cb else 1 if ca > cb else 0
    for r in sorted(rs, key=functools.cmp_to_key(cmp)):
        d = r.get("disk")
        if _unless(r, d):
            lines.append(_row(r))
            continue
        if dig(d, "status") == "failed":
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('failed', 8)} {esc(nullish(dig(d, 'error'), ''))}"))
            continue
        l0 = first(dig(d, "largest"))
        top = f"{esc(dig(l0, 'name'))} {H(dig(l0, 'kb'))}" if T(l0) else "-"
        targets = arr(dig(d, "targets"))
        shown = ", ".join(f"{esc(dig(t, 'path'))} {H(dig(t, 'kb'))}" for t in targets[:3]) + (f", +{len(targets) - 3}" if len(targets) > 3 else "")
        lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end(esc(dig(d, 'status')), 8)} {pad_start(H(dig(d, 'total_kb')), 7)}  {pad_end(top, 28)} "
                              f"{pad_start(H(dig(d, 'targets_kb')), 7)}  {shown or '-'}"))
        for e in arr(dig(d, "errors")):
            lines.append(f"{pad_end('', 22)} {pad_end('', 8)} {esc(e)}")
    return lines


def to_number(v: Any) -> float:
    """ToNumber for a JSON value: undefined is NaN, null 0, true 1, a string
    as Number() reads it, an array or object as Number(String(v))."""
    if v is UNDEFINED:
        return math.nan
    return number_of(v)


def _js_sub(a: Any, b: Any) -> float:
    return to_number(a) - to_number(b)


def js_add(a: Any, b: Any) -> Any:
    """a + b as JavaScript adds JSON values: a string, array or object on
    either side concatenates (their String()), otherwise the numbers add."""
    if any(isinstance(x, (str, list, dict)) for x in (a, b)):
        return S(a) + S(b)
    return to_number(a) + to_number(b)


def js_div(a: float, b: float) -> float:
    """a / b for doubles: x/0 is Infinity (or NaN for 0/0), never an error."""
    if b == 0:
        return math.nan if a == 0 or math.isnan(a) else math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


def js_ge(a: Any, b: float) -> bool:
    """a >= b for a number b: a string a is read as a number, NaN is never >=."""
    n = to_number(a)
    return not math.isnan(n) and n >= b


def _magnitude(n: Any) -> str:
    if js_ge(n, 1e9):
        return f"{to_fixed(to_number(n) / 1e9, 2)}G"
    if js_ge(n, 1e6):
        return f"{to_fixed(to_number(n) / 1e6, 1)}M"
    if js_ge(n, 1e3):
        return f"{to_fixed(to_number(n) / 1e3, 0)}k"
    return esc(n)


USD_HEAD = f"USD ({prices.BASIS})"
NO_DETAIL = "(no per-model detail)"


def _usd_cell(s: Any) -> str:
    """One USD cell from a summary (control/prices.py). `unpriced`: nothing in it has a price; `!` marks a figure that leaves a model
    out, `*` one that priced a cache write of unknown lifetime at the 5-minute rate; `unknown` where the answer carried no figures."""
    if not prices.valid(s):
        return "unknown"
    if s["unpriced"] and not s["priced_models"]:
        return "unknown" if set(s["unpriced"]) == {NO_DETAIL} else "unpriced"
    return f"{s['usd']:,.2f}" + ("!" if s["unpriced"] else "") + ("*" if s["unsplit_cache_write_tokens"] else "")


def _usd_col(on: Any) -> Callable[[str], str]:
    return (lambda cell: f" {pad_start(cell, len(USD_HEAD))}") if on else (lambda cell: "")


def _usd_notes(table: dict, summaries: list) -> list[str]:
    """What stands under every USD table: what the figure is, the table's date (from the table itself, so a run where no login
    answered still says which prices it meant), and what the totals left out."""
    meta = table
    got = [x for x in summaries if prices.valid(x)]
    both = prices.merge(got)
    notes = [f"usd: {prices.BASIS} of the claude path, never a bill (the accounts are flat-rate plans); prices as of {esc(meta['as_of'])}"
             + (f", {esc(meta['source'])}" if meta.get("source") else "")]
    if "age_days" in table:
        age = table["age_days"]
        if age is None:
            notes.append("warning: the table's as_of is not a YYYY-MM-DD date, so how old its prices are is not known")
        elif age > prices.STALE_DAYS:
            notes.append(f"warning: the prices are {age} days old (over {prices.STALE_DAYS}); a price or model changed since is not in them")
    if both["unsplit_cache_write_tokens"]:
        notes.append(f"* includes {_magnitude(both['unsplit_cache_write_tokens'])} cache-write tokens priced at the 5m rate: the record does not say their lifetime")
    if both["unpriced"]:
        notes.append("! left out: " + ", ".join(f"{esc(m)} ({_magnitude(c['requests'])} requests, {esc(c['reason'])})" for m, c in sorted(both["unpriced"].items())))
    return notes


def _table_tokens(rs: list, usd: dict | None = None) -> list[str]:
    # Grouped by Claude account: a login's share is its direct-path
    # equivalents over the account's, from the logins that answered — the
    # meter counts what this host cannot see, so the shares are of the
    # visible spend. The broker column is the login's own key, no share.
    M = _magnitude
    oks = [r for r in rs if r["status"] == "ok" and dig(r.get("tokens"), "status") == "ok"]
    days = nullish(dig(oks[0]["tokens"], "days"), "-") if oks else "-"
    u = _usd_col(usd)
    by_account: dict[str, list] = {}
    for r in oks:
        by_account.setdefault(esc(nullish(r["email"], "(no Claude account)")), []).append(r)

    def hit(f: Any) -> str:
        # a whole percent of the claude path's cache hit; '-' when no prompt tokens (None) or an older answer without the field
        # not finite: a reply integer past a double reads as Infinity (js.json_parse), and no cell may take the table down
        return "-" if isinstance(f, bool) or not isinstance(f, (int, float)) or not math.isfinite(100 * f) else f"{math.floor(100 * f + 0.5)}%"

    def claude(r: dict, key: str) -> Any:
        return dig(r["tokens"], "claude", key)

    def broker(r: dict, key: str) -> Any:
        return dig(r["tokens"], "broker", key)
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('claude account', 30)} {pad_start('share', 6)}  {pad_start('claude equiv', 12)} "
             f"{pad_start('requests', 8)} {pad_start('cache read', 10)} {pad_start('hit', 4)} {pad_start('output', 8)}  {pad_start('broker equiv', 12)} {pad_start('requests', 8)}{u(USD_HEAD)}  top model ({esc(days)} days)"]
    for email, group in sorted(by_account.items(), key=lambda kv: collate(kv[0])):
        total: Any = 0
        for r in group:
            total = js_add(total, claude(r, "equiv"))

        def by_equiv(a: dict, b: dict) -> int:
            d = _js_sub(claude(b, "equiv"), claude(a, "equiv"))
            return 0 if d == 0 or math.isnan(d) else -1 if d < 0 else 1
        group.sort(key=functools.cmp_to_key(by_equiv))   # in place, as the Node's sort is: the sum line below reads the sorted order
        for r in group:
            models = _entries(dig(r["tokens"], "models"))
            top = models[0] if models else None
            if T(total):
                share = f"{pad_start(to_fixed(js_div(100 * to_number(claude(r, 'equiv')), to_number(total)), 0), 5)}%"
            else:
                share = "     -"
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(email, 30)} {share}  {pad_start(M(claude(r, 'equiv')), 12)} "
                                  f"{pad_start(esc(claude(r, 'requests')), 8)} {pad_start(M(claude(r, 'cache_read')), 10)} {pad_start(hit(claude(r, 'cache_hit')), 4)} {pad_start(M(claude(r, 'output')), 8)}  "
                                  f"{pad_start(M(broker(r, 'equiv')), 12)} {pad_start(esc(broker(r, 'requests')), 8)}{u(_usd_cell(dig(r.get('usd'), 'total')))}  {esc(top[0]) + ' ' + M(dig(top[1], 'equiv')) if top else '-'}"))
        if len(group) > 1:
            requests: Any = 0
            for r in group:
                requests = js_add(requests, claude(r, "requests"))
            lines.append(f"{pad_end('', 22)} {pad_end('', 10)} {pad_end('= ' + email, 30)} {pad_start(' 100%', 6)}  {pad_start(M(total), 12)} {pad_start(esc(requests), 8)}"
                         f"{(' ' * 48 + u(_usd_cell(_usd_sum(group))) + '  ') if usd else '  '}{_answered(r2 for r2 in rs if r2['status'] == 'ok' and esc(nullish(r2['email'], '(no Claude account)')) == email)}")
    if rs:
        every: Any = 0
        broker_total: Any = 0
        asked: Any = 0
        for r in oks:
            every = js_add(every, claude(r, "equiv"))
            broker_total = js_add(broker_total, broker(r, "equiv"))
            asked = js_add(asked, claude(r, "requests"))
        lines.append(f"{pad_end('fleet', 22)} {pad_end('', 10)} {pad_end('', 30)} {pad_start('', 6)}  {pad_start(M(every), 12)} {pad_start(esc(asked), 8)} "
                     f"{pad_start('', 10)} {pad_start('', 4)} {pad_start('', 8)}  {pad_start(M(broker_total), 12)}"
                     f"{(' ' + pad_start('', 8) + u(_usd_cell(_usd_sum(oks))) + '  ') if usd else '   '}{_answered(rs)}")
    for r in rs:
        if not (r["status"] == "ok" and dig(r.get("tokens"), "status") == "ok"):
            lines.append(f"{pad_end(r['account'], 22)} {r['status'] if r['status'] != 'ok' else 'ok         ' + pad_end(esc(nullish(r['email'], '-')), 30) + ' tokens ' + esc(nullish(dig(r.get('tokens'), 'status'), '-'))}")
    if usd:
        lines.extend(_usd_notes(usd, [dig(r.get("usd"), "total") for r in oks]))
    return lines


def _usd_sum(rows: list) -> Any:
    """The sum of the USD totals of rows; `unknown` when any one has none, as a sum with a hole is no sum."""
    parts = [dig(r.get("usd"), "total") for r in rows]
    return prices.merge(parts) if all(prices.valid(p) for p in parts) else "unknown"


def _answered(rs: Any, field: str | None = None) -> str:
    """'N of M answered': a login answered when its control agent replied and its tokens section said ok or no-records (a
    known nothing), and, with `field`, carried that field (one that reads "unknown" has not answered it). One that did not
    reply, or whose section failed, is in M and not in N: the total beside it is then of the answering logins only, and says so."""
    rs = list(rs)
    n = sum(1 for r in rs if r["status"] == "ok" and dig(r.get("tokens"), "status") in ("ok", "no-records")
            and (field is None or dig(r.get("tokens"), field) not in ("unknown", "too-large", UNDEFINED, None) or dig(r.get("tokens"), "status") == "no-records"))
    return f"{n} of {len(rs)} answered"


# What a tokens answer carries since j224; an agentd without one has not computed it, which is not a zero.
TOKENS_NEW_FIELDS = ("days_series", "concurrency", "account_log")
# The op adds `codex` whatever the Claude section's status, so a no-records reply of a newer agentd has it and an older one's
# has not: the marker must tell them apart there too, where the fields above are absent in every version.
TOKENS_NEW_FIELDS_ANY_STATUS = ("codex",)


def mark_unknown_tokens(rs: list) -> None:
    """In each answered row whose tokens section lacks a field newer than its agentd, say so as the string "unknown", in the
    JSON and the table alike: absent would read as nothing happened, and 0 as a measured nothing."""
    for r in rs:
        t = r.get("tokens")
        if r["status"] == "ok" and isinstance(t, dict) and t.get("status") in ("ok", "no-records"):
            for k in (TOKENS_NEW_FIELDS if t["status"] == "ok" else ()) + TOKENS_NEW_FIELDS_ANY_STATUS:
                if k not in t:
                    t[k] = "unknown"


def _series(r: dict) -> list | None:
    """A row's per-day entries, None for a login that did not answer with them (older agentd, no records, no answer)."""
    s = dig(r.get("tokens"), "days_series")
    return s if r["status"] == "ok" and isinstance(s, list) else None


CACHE_SUMS = ("requests", "input", "cache_write", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write_unsplit", "cold_requests", "cold_equiv")


def _cache_sum(entries: list) -> dict[str, Any]:
    """The cache counts of the claude path over a login's (or an account's) day entries. A count an entry does not carry as a
    finite number (an agentd older than the split) leaves that sum None, shown as a dash: never a zero that was not measured."""
    out: dict[str, Any] = {k: 0 for k in CACHE_SUMS}
    for e in entries:
        c = e.get("claude") if isinstance(e, dict) else None
        for k in CACHE_SUMS:
            v = dig(c, k)
            if out[k] is None or not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                out[k] = None
            else:
                out[k] += v
    # Recomputed from the sums: a mean of the days' rates would weigh a quiet day like a busy one.
    total = None if None in (out["input"], out["cache_write"], out["cache_read"]) else out["input"] + out["cache_write"] + out["cache_read"]
    out["hit"] = None if total is None else (out["cache_read"] / total if total else None)
    return out


def _cache_cells(s: dict[str, Any]) -> list[str]:
    def n(k: str) -> str:
        return "-" if s[k] is None else _magnitude(s[k])
    hit = "-" if s["hit"] is None else f"{math.floor(100 * s['hit'] + 0.5)}%"
    return [n("requests"), hit, n("cache_write"), n("cache_write_5m"), n("cache_write_1h"), n("cache_write_unsplit"), n("cold_requests"), n("cold_equiv")]


def _usd_entries(answering: list) -> list:
    """The figure of each day entry of the answering logins, for the notes under a --by table: a legend is for every mark a row
    prints, and a row prints its marks from its own entries, so one login's entry without a figure must not take the legends of
    its other entries with it (what a login's figures sum to would read unknown, and the notes would drop all of them)."""
    return [dig(e, "claude", "usd") for r in answering for e in _series(r)]


def _usd_of(entries: list) -> Any:
    """The USD of day entries, summed from the figures each carries; `unknown` when one carries none."""
    parts = [dig(e, "claude", "usd") for e in entries if isinstance(e, dict)]
    return prices.merge(parts) if all(prices.valid(p) for p in parts) else "unknown"


def _cache_rows(rs: list, answering: list, usd: dict | None = None) -> list[str]:
    head = ["requests", "hit", "cache wr", "wr 5m", "wr 1h", "unsplit", "cold req", "cold eq"]
    cols = " ".join(pad_start(h, 8) for h in head)
    u = _usd_col(usd)
    lines = [f"{pad_end('login', 22)} {pad_end('claude account (when asked)', 28)} {cols}{u(USD_HEAD)}"]
    by_acct: dict[str, list] = {}
    logins: dict[str, set] = {}
    for r in answering:
        mine = [e for e in _series(r) if isinstance(e, dict)]
        lines.append(trim_end(f"{pad_end(esc(r['account']), 22)} {pad_end('', 28)} " + " ".join(pad_start(c, 8) for c in _cache_cells(_cache_sum(mine))) + u(_usd_cell(_usd_of(mine)))))
        for e in mine:
            who = e.get("account")
            if who is not None:
                by_acct.setdefault(esc(who), []).append(e)
                logins.setdefault(esc(who), set()).add(r["account"])
    lines.append(f"logins: {_answered(rs, 'days_series')}")
    lines.append("")
    lines.append(f"{pad_end('claude account (when asked)', 51)} {cols}{u(USD_HEAD)}")
    for name in sorted(by_acct, key=lambda n: (n == "unknown", collate(n))):
        lines.append(trim_end(f"{pad_end(esc(name), 51)} " + " ".join(pad_start(c, 8) for c in _cache_cells(_cache_sum(by_acct[name]))) + u(_usd_cell(_usd_of(by_acct[name])))
                              + f"  {esc(','.join(sorted(logins[name])))}"))
    lines.append(f"accounts: {_answered(rs, 'days_series')}; cold = requests whose cache read was 0, cold eq their equivalents")
    if usd:
        lines.extend(_usd_notes(usd, _usd_entries(answering)))
    return lines


def _table_tokens_by(rs: list, by: str, usd: dict | None = None) -> list[str]:
    def M(n: Any) -> str:
        return _magnitude(n)

    def cells(c: Any) -> list[str]:
        return [M(dig(c, "requests")), M(dig(c, "input")), M(dig(c, "cache_write")), M(dig(c, "cache_read")), M(dig(c, "output")), hit_cell(dig(c, "cache_hit")),
                M(dig(c, "equiv"))]

    def hit_cell(f: Any) -> str:
        return "-" if isinstance(f, bool) or not isinstance(f, (int, float)) or not math.isfinite(100 * f) else f"{math.floor(100 * f + 0.5)}%"

    def add(a: dict, c: Any) -> None:
        for k in ("requests", "input", "cache_write", "cache_read", "output", "equiv"):
            v = dig(c, k)
            a[k] = a.get(k, 0) + (v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else 0)
    answering = [r for r in rs if _series(r) is not None]
    silent = [r for r in rs if _series(r) is None]
    lines: list[str] = []
    u = _usd_col(usd)
    if by == "day":
        head = ["requests", "input", "cache wr", "cache rd", "output", "hit", "equiv"]
        lines.append(f"{pad_end('day', 11)} {pad_end('account', 22)} {pad_end('claude account', 22)} " + " ".join(pad_start(h, 8) for h in head) + f" {pad_start('broker eq', 9)}{u(USD_HEAD)}")
        per_day: dict[str, dict] = {}
        for r in answering:
            for e in _series(r):
                if not isinstance(e, dict) or not isinstance(e.get("day"), str):
                    continue
                who = e.get("account")
                lines_key = (e["day"], r["account"], esc(who) if who is not None else "-")
                per_day.setdefault(e["day"], {})[lines_key] = e
        partial = False
        for day in sorted(per_day):
            shown = esc(day)
            if any(isinstance(e, dict) and "partial_from" in e for e in per_day[day].values()):
                shown, partial = shown + "*", True   # the window starts inside this UTC day
            fleet: dict = {}
            fleet_b: dict = {}
            for key in sorted(per_day[day], key=lambda k: (collate(k[1]), collate(k[2]))):
                e = per_day[day][key]
                add(fleet, e.get("claude"))
                add(fleet_b, e.get("broker"))
                lines.append(trim_end(f"{pad_end(shown, 11)} {pad_end(esc(key[1]), 22)} {pad_end(key[2], 22)} " + " ".join(pad_start(c, 8) for c in cells(e.get("claude")))
                                      + f" {pad_start(M(dig(e.get('broker'), 'equiv')), 9)}{u(_usd_cell(dig(e, 'claude', 'usd')))}"))
            if len(per_day[day]) > 1:
                lines.append(trim_end(f"{pad_end(shown, 11)} {pad_end('= all', 22)} {pad_end('', 22)} "
                                      + " ".join(pad_start(M(fleet.get(k, 0)), 8) for k in ("requests", "input", "cache_write", "cache_read", "output")) + f" {pad_start('', 8)} "
                                      + f"{pad_start(M(fleet.get('equiv', 0)), 8)} {pad_start(M(fleet_b.get('equiv', 0)), 9)}{u(_usd_cell(_usd_of(list(per_day[day].values()))))}  {_answered(rs, 'days_series')}"))
        lines.append(f"days: {_answered(rs, 'days_series')}" + ("; * the window starts inside that UTC day" if partial else ""))
        lines.append("")
        lines.append(f"{pad_end('account', 22)} {pad_start('hours worked', 12)} {pad_start('peak req/min', 12)}")
        at_once: dict[str, int] = {}
        for r in rs:
            c = dig(r.get("tokens"), "concurrency")
            if r["status"] == "ok" and isinstance(c, dict) and isinstance(c.get("hours"), list):
                for h in c["hours"]:
                    at_once[esc(h)] = at_once.get(esc(h), 0) + 1
                lines.append(f"{pad_end(esc(r['account']), 22)} {pad_start(esc(len(c['hours'])), 12)} {pad_start(esc(nullish(c.get('peak_per_minute'), 'unknown')), 12)}")
        if at_once:
            peak = max(at_once.values())
            lines.append(f"most logins working in one hour: {peak} ({', '.join(sorted(h for h, n in at_once.items() if n == peak)[:3])}; of {_answered(rs, 'concurrency')})")
    elif by == "cache":
        lines.extend(_cache_rows(rs, answering, usd))
    else:
        head = ["requests", "input", "cache wr", "cache rd", "output", "hit", "equiv"]
        lines.append(f"{pad_end('claude account (when asked)', 30)} {pad_end('logins', 22)} " + " ".join(pad_start(h, 8) for h in head) + f" {pad_start('share', 6)}{u(USD_HEAD)}")
        by_acct: dict[str, dict] = {}
        for r in answering:
            for e in _series(r):
                who = e.get("account") if isinstance(e, dict) else None
                if who is None:
                    continue
                g = by_acct.setdefault(esc(who), {"logins": {}, "sum": {}, "entries": []})
                g["logins"][r["account"]] = True
                g["entries"].append(e)
                add(g["sum"], e.get("claude"))
        total = sum(g["sum"].get("equiv", 0) for g in by_acct.values())
        for name in sorted(by_acct, key=lambda n: (n == "unknown", collate(n))):
            g = by_acct[name]
            sm = g["sum"]
            pct = 100 * sm.get("equiv", 0) / total if total else math.nan
            share = f"{math.floor(pct + 0.5)}%" if math.isfinite(pct) else "-"
            lines.append(trim_end(f"{pad_end(esc(name), 30)} {pad_end(esc(','.join(sorted(g['logins']))), 22)} "
                                  + " ".join(pad_start(M(sm.get(k, 0)), 8) for k in ("requests", "input", "cache_write", "cache_read", "output")) + f" {pad_start('', 8)} "
                                  + f"{pad_start(M(sm.get('equiv', 0)), 8)} {pad_start(share, 6)}{u(_usd_cell(_usd_of(g['entries'])))}   {_answered(rs, 'days_series')}"))
        lines.append(f"fleet: {M(total)} claude equiv, {_answered(rs, 'days_series')}")
        if usd:
            lines.append(f"fleet usd: {_usd_cell(_usd_of([e for g in by_acct.values() for e in g['entries']]))}")
    if usd and by != "cache":
        lines.extend(_usd_notes(usd, _usd_entries(answering)))
    for r in silent:
        if r["status"] == "ok" and dig(r.get("tokens"), "status") == "ok":
            why = ("too large to answer (ask for fewer --days)" if dig(r.get("tokens"), "days_series") == "too-large"
                   else "unknown (its control agent predates the per-day series)")
        else:
            why = esc(r["status"]) if r["status"] != "ok" else f"tokens {esc(nullish(dig(r.get('tokens'), 'status'), '-'))}"
        lines.append(f"{pad_end(r['account'], 22)} {why}")
    if by == "account":
        lines.extend(_codex_rows(rs))
    return lines


CODEX_COUNTS = ("requests", "input", "cache_write", "cache_read", "output")


def _codex_count(v: Any) -> int | None:
    """A reply's count as an int, None for anything else (a bool, a float, a negative, a string): a figure the login did not
    send in the shape the op writes is unknown, and no table cell reads it as 0."""
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _codex_section(r: dict) -> dict | None:
    """A login's `codex` section when it answered it: the op replied and the section says ok or no-records (a known nothing).
    An older agentd has none (mark_unknown_tokens says "unknown"), and a failed one a status: neither is an answer."""
    c = dig(r.get("tokens"), "codex") if r["status"] == "ok" else None
    return c if isinstance(c, dict) and c.get("status") in ("ok", "no-records") else None


def _codex_sum(vals: list) -> int | None:
    """The sum of the logins' counts, None when any login's count is not one: a total with a hole in it is not a smaller total."""
    counts = [_codex_count(v) for v in vals]
    return None if any(c is None for c in counts) else sum(counts)


def window_pct(w: Any) -> str:
    """A usage window's utilization as the op writes it (a number or none); any other value in a reply is not a figure, and
    to_fixed would print `true` as 1% and a word as NaN%."""
    u = dig(w, "utilization")
    return pct(w) if u is None or u is UNDEFINED or (isinstance(u, (int, float)) and not isinstance(u, bool) and math.isfinite(u)) else "unknown"


def _codex_rows(rs: list) -> list[str]:
    """`tokens --by account`, the Codex provider's rows (the op's `codex` section, ops/codex_stats.py), under the Claude
    ones: per ChatGPT account as the op names it (a 12-hex fingerprint, `unknown` when the run or sign-in named none), the
    logins that spent on it, its counts over the window and, beneath, its five-hour and weekly usage windows as the newest
    session log of a login showed them. Counts only. A count a login did not send as a number reads `unknown`, a request whose
    cost the source did not report is counted apart (`unreported`), neither is added into a figure. Nothing is printed when no
    login has a Codex record, every answering login answered the section, no file was skipped and no usage reading failed; otherwise
    the footer (and a line per failed reading no account row carries) says what is missing."""
    answering = [(r, c) for r in rs if (c := _codex_section(r)) is not None]
    by_account: dict[str, list[tuple[dict, dict, Any]]] = {}
    skipped: list = []
    for r, c in answering:
        skipped.append(c.get("skipped", 0))
        accounts = c.get("accounts")
        for name, a in (accounts.items() if isinstance(accounts, dict) else ()):
            if isinstance(a, dict) and isinstance(a.get("total"), dict):
                by_account.setdefault(esc(name), []).append((r, a, dig(c, "usage", name)))
    # A reading the op could not take (`unreadable`, or a status this reader does not know) sits under an account row only when the
    # op named an account; `unknown` has none when the section is a no-records one, and that silence would be the same output as a
    # fleet without Codex. `no-limits` is the op's answer (no rate-limit event in the window), a known nothing, so it stays silent.
    unrowed = [(r["account"], name, u) for r, c in answering for name, u in (c.get("usage").items() if isinstance(c.get("usage"), dict) else ())
               if esc(name) not in by_account and isinstance(u, dict) and u.get("status") not in ("ok", "no-limits")]
    n_skipped = _codex_sum(skipped)
    if not by_account and not unrowed and n_skipped == 0 and all(_codex_section(r) is not None for r in rs if r["status"] == "ok"):
        return []
    head = ["requests", "input", "cache wr", "cache rd", "output", "hit", "unreported"]
    lines = ["", f"{pad_end('codex account', 30)} {pad_end('logins', 22)} " + " ".join(pad_start(h, 10 if h == "unreported" else 8) for h in head)] if by_account else []
    for name in sorted(by_account, key=lambda n: (n == "unknown", collate(n))):
        group = by_account[name]
        sums = {k: _codex_sum([a["total"].get(k) for _, a, _ in group]) for k in CODEX_COUNTS}
        unreported = _codex_sum([a.get("unknown") for _, a, _ in group])
        prompt = [sums["input"], sums["cache_write"], sums["cache_read"]]
        hit = "-" if any(v is None for v in prompt) or not sum(prompt) else f"{math.floor(100 * sums['cache_read'] / sum(prompt) + 0.5)}%"
        cell = lambda v: "unknown" if v is None else _magnitude(v)
        lines.append(trim_end(f"{pad_end(name, 30)} {pad_end(esc(','.join(sorted({r['account'] for r, _, _ in group}))), 22)} "
                              + " ".join(pad_start(cell(sums[k]), 8) for k in CODEX_COUNTS) + f" {pad_start(hit, 8)} {pad_start(cell(unreported), 10)}"))
        # The windows are the account's: the newest reading of its logins' session logs. A reading that is not a mapping, or not ok,
        # says why it has no figures; an older one is not shown beside the newer (its figures would be of a window that has moved on).
        usage = [u for _, _, u in group if isinstance(u, dict)]
        okay = [u for u in usage if u.get("status") == "ok" and isinstance(u.get("as_of"), str)]
        if okay:
            u = max(okay, key=lambda x: x["as_of"])
            lines.append(trim_end(f"{pad_end('', 30)}   5h {window_pct(u.get('five_hour'))} resets {pad_end(esc(at(u.get('five_hour'))), 16)}  "
                                  f"7d {window_pct(u.get('seven_day'))} resets {pad_end(esc(at(u.get('seven_day'))), 16)}  as of {esc(u['as_of'])[:16]}"))
        else:
            lines.append(f"{pad_end('', 30)}   usage windows: {esc(nullish(usage[0].get('status'), 'unknown')) if usage else 'unknown'}")
    for login, name, u in sorted(unrowed, key=lambda x: (collate(esc(x[1])), x[0])):
        lines.append(f"codex usage {esc(name)} ({esc(login)}): {esc(nullish(u.get('status'), 'unknown'))}")
    lines.append(f"codex: {_answered_codex(rs)}" + ("" if not n_skipped else f"; {n_skipped} log lines or files skipped, their requests are in no count")
                 + ("; skipped: unknown" if n_skipped is None else ""))
    return lines


def _answered_codex(rs: list) -> str:
    return f"{sum(1 for r in rs if _codex_section(r) is not None)} of {len(rs)} answered"


ACTIVITY_COLUMNS = ("sessions", "hours", "compact", "dispatch", "limit", "overload", "jobs a/s/b/d/n", "msgs out/in")
UNKNOWN_CELL = "unknown"


def _activity_cells(day: dict) -> list[str]:
    """One day (or a window's sum) as its eight cells; a field the login could not read is `unknown`, never 0."""
    def n(v: Any) -> str:
        return S(v) if isinstance(v, int) and not isinstance(v, bool) else UNKNOWN_CELL

    def group(v: Any, keys: tuple[str, ...], sep: str) -> str:
        return sep.join(n(v.get(k)) for k in keys) if isinstance(v, dict) else UNKNOWN_CELL

    d = day.get("dispatches")
    dispatch = (S(sum(x for x in d.values() if isinstance(x, int) and not isinstance(x, bool)))
                if isinstance(d, dict) and all(isinstance(x, int) and not isinstance(x, bool) for x in d.values()) else UNKNOWN_CELL)
    return [n(day.get("sessions")), n(day.get("active_hours")), n(day.get("compactions")), dispatch, n(day.get("usage_limit")),
            n(day.get("overloaded")), group(day.get("jobs"), ("added", "started", "blocked", "delivered", "done"), "/"),
            group(day.get("messages"), ("sent", "received"), "/")]


def _activity_sum(by_day: dict) -> dict:
    """The window's sum per field; a field unknown on any day is unknown for the window."""
    def total(key: str) -> Any:
        vals = [d.get(key) for d in by_day.values()]
        return sum(vals) if vals and all(isinstance(v, int) and not isinstance(v, bool) for v in vals) else UNKNOWN_CELL

    def total_group(key: str, names: tuple[str, ...]) -> Any:
        vals = [d.get(key) for d in by_day.values()]
        if not vals or not all(isinstance(v, dict) for v in vals):
            return UNKNOWN_CELL
        return {k: sum(v.get(k) for v in vals) if all(isinstance(v.get(k), int) and not isinstance(v.get(k), bool) for v in vals) else UNKNOWN_CELL
                for k in names}
    classes = tuple(k for d in by_day.values() if isinstance(d.get("dispatches"), dict) for k in d["dispatches"])
    return {"sessions": total("sessions"), "active_hours": total("active_hours"), "compactions": total("compactions"),
            "dispatches": total_group("dispatches", tuple(dict.fromkeys(classes))), "usage_limit": total("usage_limit"),
            "overloaded": total("overloaded"), "jobs": total_group("jobs", ("added", "started", "blocked", "delivered", "done")),
            "messages": total_group("messages", ("sent", "received"))}


def _table_activity(rs: list) -> list[str]:
    # Counts only. The window's sum per login, and with a single login its days too; the fleet line says how many answered.
    # A control agent without the op does not reply to it (agentd refuses an op outside its set, silently), so that row
    # reads "no answer" with the reason named; one that answered with no section says "unknown op".
    head = f"{pad_end('account', 22)} {pad_end('claude account', 14)} {pad_end('day', 10)} " + " ".join(pad_start(c, len(c) if c != "jobs a/s/b/d/n" else 14) for c in ACTIVITY_COLUMNS)
    lines = [head]
    answered = 0
    for r in rs:
        a = r.get("activity")
        if r["status"] != "ok":
            lines.append(f"{_row(r)}  (a control agent older than the activity op does not reply to it)")
            continue
        if not isinstance(a, dict):
            lines.append(f"{pad_end(r['account'], 22)} unknown op: activity")
            continue
        if a.get("status") != "ok" or not isinstance(a.get("by_day"), dict) or not a["by_day"]:
            lines.append(trim_end(f"{pad_end(r['account'], 22)} {S(nullish(a.get('status'), 'unknown'))}  {S(nullish(a.get('error'), ''))}"))
            continue
        answered += 1
        acct = a.get("account")
        fingerprint = S(acct.get("fingerprint")) if isinstance(acct, dict) and isinstance(acct.get("fingerprint"), str) else UNKNOWN_CELL
        by_day: dict = a["by_day"]

        def row(label: str, day: dict) -> str:
            cells = _activity_cells(day)
            return trim_end(f"{pad_end(r['account'], 22)} {pad_end(fingerprint, 14)} {pad_end(label, 10)} " + " ".join(
                pad_start(c, len(col) if col != "jobs a/s/b/d/n" else 14) for c, col in zip(cells, ACTIVITY_COLUMNS)))
        lines.append(row(f"{len(by_day)} days", _activity_sum({k: v for k, v in by_day.items() if isinstance(v, dict)})))
        if len(rs) == 1:
            lines.extend(row(day, v) for day, v in by_day.items() if isinstance(v, dict))
    lines.append(f"{answered} of {len(rs)} answered")
    return lines


def _deaf_cell(d: Any) -> str:
    """The deaf section (control/deaf.py) as a status cell: said when the account is deaf or the reading failed, nothing otherwise
    (an older control agent has no section; a not-deaf account has nothing to say)."""
    if not isinstance(d, dict):
        return ""
    if d.get("status") != "ok" or not isinstance(d.get("deaf"), bool):
        why = nullish(d.get("reason"), d.get("error"))
        return f"  deaf ? ({esc(why)})" if T(why) else "  deaf ?"
    if not d["deaf"]:
        return ""
    p = d.get("pending") if isinstance(d.get("pending"), dict) else {}
    unread = p.get("unread")
    counted = f"{S(p.get('queued_requests', '?'))} queued REQUEST" + ("" if unread is None else f", {S(unread)} unread")
    return f"  DEAF {_age(d['age_s']) if _finite(d.get('age_s')) else '?'}: {esc(d.get('watch'))}; {counted}"


def _space_cell(d: Any) -> str:
    """The space section (control/space.py, j206) as a status cell: said when the disk holding the account's home is low or the reading
    failed, nothing otherwise (an older control agent has no section)."""
    if not isinstance(d, dict):
        return ""
    if d.get("status") != "ok" or not isinstance(d.get("low"), bool):
        why = nullish(d.get("reason"), d.get("error"))
        return f"  disk ? ({esc(why)})" if T(why) else "  disk ?"
    if not d["low"]:
        return ""
    return f"  DISK LOW: {S(d.get('free_percent'))}% free of the filesystem holding {esc(d.get('path'))} (alarm under {S(d.get('threshold_percent'))}%)"


def _hold_cell(d: Any) -> str:
    """The fleet hold (control/fleet_hold.py, j293) as a status cell: HELD with its reason, `hold ?` when the account could not say, nothing
    when not held. An older control agent sends no section, and its row stays unmarked: absence is never read as held."""
    if not isinstance(d, dict):
        return ""
    if d.get("status") != "ok" or not isinstance(d.get("held"), bool):
        why = nullish(d.get("reason"), d.get("error"))
        return f"  hold ? ({esc(why)})" if T(why) else "  hold ?"
    if not d["held"]:
        return ""
    return f"  HELD: {esc(d.get('reason'))} (by {esc(d.get('set_by'))}, {esc(d.get('set_at'))})"


def _table_deaf(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} deaf"]
    for r in rs:
        if _unless(r, r.get("deaf")):
            lines.append(_row(r))
            continue
        d = r["deaf"]
        cell = _deaf_cell(d)
        lines.append(trim_end(f"{pad_end(r['account'], 22)} " + (cell.strip() if cell else f"no ({esc(nullish(dig(d, 'why'), '-'))})")))
    return lines


def _table_ssh_agent(rs: list) -> list[str]:
    """One block per account (control/ssh_agent.py): the unit's line, then what was read of the agent process and the keys it holds.
    Everything the account sent is escaped; a field it could not read is `?`, never a guess."""
    def lim(v: Any) -> str:
        return esc(S(v)) if v is not None else "?"

    def more(holder: Any, key: str) -> list[str]:
        """A list the account's reply capped says how many it dropped: a hidden drop-in is what this verb exists to show."""
        n = dig(dig(holder, "truncated"), key)
        return [f"    ... {S(n)} more {key.replace('_', '-')} not shown (--json shows what the account sent)"] if _finite(n) else []
    lines = []
    for r in rs:
        u = r.get("sshAgent")
        if _unless(r, u):
            lines.append(_row(r))
            continue
        if dig(u, "status") != "ok":
            lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {S(dig(u, 'status'))}  {S(nullish(dig(u, 'reason'), nullish(dig(u, 'error'), '')))}")))
            continue
        unit = dig(u, "unit")
        sub = dig(unit, "sub")
        head = f"{S(dig(unit, 'name'))} {S(dig(unit, 'load'))}" if dig(unit, "load") != "loaded" else \
            f"{S(dig(unit, 'name'))} {S(dig(unit, 'active'))}" + (f" ({S(sub)})" if sub not in (None, UNDEFINED) else "")
        agent = u.get("agent")
        if isinstance(agent, dict):
            head += f"  pid {lim(agent.get('pid'))}  tick {lim(agent.get('start_tick'))}  started {lim(agent.get('started'))}"
        lines.append(esc(trim_end(f"{pad_end(r['account'], 22)} {head}")))
        pad = " " * 4
        if isinstance(agent, dict):
            cmd = agent.get("cmdline")
            cg = agent.get("cgroup")
            core = agent.get("core_limit")
            own = agent.get("environ_owner")
            lines.append(esc(f"{pad}cmdline   " + (" ".join(S(a) for a in cmd) if isinstance(cmd, list) else "?")))
            lines += more(agent, "cmdline")
            for ln in (cg if isinstance(cg, list) else ["?"]):
                lines.append(esc(f"{pad}cgroup    {S(ln)}"))
            lines += more(agent, "cgroup")
            lines.append(esc(f"{pad}core      " + (f"soft {lim(core.get('soft'))} hard {lim(core.get('hard'))}" if isinstance(core, dict) else "?")
                             + f"  (unit LimitCORE {lim(dig(unit, 'limit_core') if dig(unit, 'limit_core') is not UNDEFINED else None)})"))
            lines.append(esc(f"{pad}environ   " + (f"owner uid {lim(own.get('uid'))} ({lim(own.get('user'))})" if isinstance(own, dict) else "?")))
        drop = dig(unit, "drop_ins")
        lines.append(esc(f"{pad}unit      {lim(dig(unit, 'fragment') if dig(unit, 'fragment') is not UNDEFINED else None)}"))
        for p in (drop if isinstance(drop, list) else []):
            lines.append(esc(f"{pad}drop-in   {S(p)}"))
        lines += more(unit, "drop_ins")
        k = u.get("keys")
        st = dig(k, "status")
        if st == "ok" and isinstance(k.get("loaded"), list):
            for e in k["loaded"]:
                lines.append(esc(f"{pad}key       {S(dig(e, 'bits'))} {S(dig(e, 'fingerprint'))} {S(dig(e, 'comment'))} ({S(dig(e, 'type'))})"))
            lines += more(k, "loaded")
        elif st == "unknown":
            lines.append(esc(f"{pad}keys      unknown: {S(nullish(dig(k, 'reason'), ''))}"))
        else:
            lines.append(esc(f"{pad}keys      {S(st) if st is not UNDEFINED else '?'}"))
    return lines


def _drift_cells(r: dict) -> str:
    """The harness and inbox cells of a status row (tools/fabric/drift.py), named when they are wrong and
    empty for a control agent that does not answer them: Claude Code installed against the pin, and the
    oldest message the account has not read, when it is over a day old."""
    out = ""
    h = r.get("harness")
    if isinstance(h, dict):
        if h.get("status") != "ok":
            out += "  claude ?"
        elif h.get("drift") is True:
            out += f"  claude {esc(h['installed'])} DRIFT (pin {esc(h['pinned'])})"
        elif h.get("pinned") is None:
            out += f"  claude {esc(h['installed'])} (no pin)"
        else:
            out += f"  claude {esc(h['installed'])}"
    m = r.get("managed")
    if isinstance(m, dict):
        # Said whatever the state: ADR-043 rule 6 reads "in force" off every host before the pin moves.
        st = m.get("state")
        if not isinstance(st, str):
            out += "  managed ?"
        elif st == "in force":
            out += "  managed in force"
        else:
            out += f"  managed {esc(st).upper()}"
    out += _launched_cell(r.get("session"))
    n = dig(r.get("session"), "on_old_sign_in")
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        out += f"  OLD ACCOUNT: {n} session{'s' if n != 1 else ''} (relaunch)"
    n = dig(r.get("session"), "harness_server_replaced")
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        out += f"  HARNESS SERVER OLDER THAN ITS BINARY (fabric-ctl {esc(r.get('account'))} harness-restart)"
    out += _deaf_cell(r.get("deaf"))
    out += _space_cell(r.get("space"))
    out += _hold_cell(r.get("fleet_hold"))
    i = r.get("inbox")
    if isinstance(i, dict) and i.get("status") != "none":
        if i.get("status") != "ok" or i.get("lagging") is None:
            out += "  inbox ?"
        elif i["lagging"]:
            out += f"  inbox LAG {_age(i['lag_s'])} ({S(i['unread'])}{'+' if i.get('capped') else ''} unread)"
        blocked = i.get("blocked")
        if isinstance(blocked, dict) and blocked:
            out += f"  outbox BLOCKED {S(sum(n for n in blocked.values() if isinstance(n, int) and not isinstance(n, bool)))}"
    return out


# launched.NO_LEVEL: a session with no level among several in a joined effort. Repeated, not imported: the reply is
# another host's daemon's, and the client renders what it was sent.
_NO_LEVEL = "-"


def _effort_text(effort: Any) -> str:
    """An effort as the cell says it: no level (null, or NO_LEVEL in a joined list) is "no effort", and the level
    `none` stays "none"."""
    if not isinstance(effort, str):
        return "no effort"
    return ",".join("no effort" if part == _NO_LEVEL else esc(part) for part in effort.split(","))


def _launched_cell(sec: Any) -> str:
    """The session's launched model and effort, and a relaunch notice where routing now resolves otherwise. A cell of
    the row, not a column: the fabric column before it has no fixed width. Nothing for an account with no session or
    a reply of an older daemon, which carries neither key. Where the joined lists of several sessions read the same
    on both sides, the notice names no values rather than two identical ones."""
    if not isinstance(sec, dict) or not isinstance(sec.get("model"), str):
        return ""
    launched = f"{esc(sec['model'])} {_effort_text(sec.get('effort'))}"
    out = f"  {launched}"
    res = sec.get("resolved")
    if sec.get("drift") is True and isinstance(res, dict):
        now = f"{esc(res.get('model'))} {_effort_text(res.get('effort'))}"
        out += "  DRIFT (relaunch)" if now == launched else f"  DRIFT: routing now {now} (relaunch)"
    return out


def _table_status(rs: list) -> list[str]:
    lines = [f"{pad_end('account', 22)} {pad_end('status', 10)} {pad_end('claude account', 30)} {pad_start('5h', 4)}  {pad_end('5h resets (UTC)', 16)} {pad_start('7d', 4)}  "
             f"{pad_end('7d resets (UTC)', 16)} {pad_end('role', 18)} {pad_end('provider', 10)} fabric"]
    for r in rs:
        if r["status"] != "ok":
            lines.append(_row(r))
            continue
        fb = r.get("fabric")
        if dig(fb, "status") == "ok":
            fab = f"{S(fb['head'])}{' (' + S(fb['behind']) + ' behind)' if T(dig(fb, 'behind')) else ''}{' dirty' if T(dig(fb, 'dirty')) else ''}"
        else:
            fab = S(nullish(dig(fb, "status"), "-"))
        usage = (f"{pct(r['five_hour'])}  {pad_end(at(r['five_hour']), 16)} {pct(r['seven_day'])}  {pad_end(at(r['seven_day']), 16)}"
                 if r.get("usage_status") == "ok" else pad_end(S(nullish(r.get("usage_status"), "-")), 42))
        # The provider column is 10 wide and pad_end never truncates, so a joined list
        # ("anthropic,openrouter") would shift the fabric column; the JSON carries the list.
        prov = S(nullish(dig(r.get('session'), 'provider'), '-'))
        prov = "mixed" if "," in prov else prov
        lines.append(f"{pad_end(r['account'], 22)} {pad_end('ok', 10)} {pad_end(S(nullish(r['email'], '-')), 30)} {usage} {pad_end(S(nullish(r['role'], '-')), 18)} {pad_end(prov, 10)} {fab}"
                     + _drift_cells(r))
    return lines


def table(op: str, rs: list, by: str | None = None, usd: dict | None = None) -> str:
    if op == "tokens" and by is not None:
        return "\n".join(_table_tokens_by(rs, by, usd))
    if op == "secrets-selftest":
        lines = _table_selftest(rs)
    elif op == "secrets-sync":
        lines = _table_secrets_sync(rs)
    elif op in ("local", "local-prune"):
        lines = _table_local(op, rs)
    elif op in ("branches", "branches-sweep"):
        lines = _table_branches(op, rs)
    elif op == "drift":
        lines = _table_drift(rs)
    elif op == "jobs":
        lines = _table_jobs(rs)
    elif op == "tools":
        lines = _table_tools(rs)
    elif op == "tools-install":
        lines = _table_tools_install(rs)
    elif op == "clone":
        lines = _table_clone(rs)
    elif op == "worktree":
        lines = _table_worktree(rs)
    elif op == "gateway":
        lines = _table_gateway(rs)
    elif op == "switch":
        lines = _table_switch(rs)
    elif op == "gateway-install":
        lines = _table_gateway_install(rs)
    elif op == CARRIER_NAME:
        lines = _table_carrier(rs)
    elif op == MODE_OP:
        lines = _table_carrier_mode(rs)
    elif op == INSTALL_OP:
        lines = _table_carrier_install(rs)
    elif op == PLUGIN_OP:
        lines = _table_plugin_install(rs)
    elif op in (START_OP, STOP_OP):
        lines = _table_carrier_units(rs, op)
    elif op == EVIDENCE_OP:
        lines = _table_carrier_evidence(rs)
    elif op == "restart":
        lines = _table_restart(rs)
    elif op == "jobs-add":
        lines = _table_jobs_add(rs)
    elif op in ("hold", "unhold"):
        lines = _table_hold(rs, op)
    elif op == "pool-add":
        lines = _table_pool_add(rs)
    elif op == "deaf":
        lines = _table_deaf(rs)
    elif op == "ssh-agent":
        lines = _table_ssh_agent(rs)
    elif op == "presence":
        lines = _table_presence(rs)
    elif op == "state":
        lines = _table_state(rs)
    elif op == "upgrade":
        lines = _table_upgrade(rs)
    elif op == "accounts":
        lines = _table_accounts(rs)
    elif op == "ping":
        lines = _table_ping(rs)
    elif op == "memory":
        lines = _table_memory(rs)
    elif op == "script":
        lines = _table_script(rs)
    elif op == "recall":
        lines = _table_recall(rs)
    elif op == "host":
        lines = _table_host(rs)
    elif op == "keys":
        lines = _table_keys(rs)
    elif op == "disk":
        lines = _table_disk(rs)
    elif op == "tokens":
        lines = _table_tokens(rs, usd)
    elif op == "activity":
        lines = _table_activity(rs)
    else:
        lines = _table_status(rs)
    return "\n".join(lines)


# ── asking ──────────────────────────────────────────────────────────

def _out(m: str) -> None:
    sys.stdout.write(m + "\n")
    sys.stdout.flush()


def _err(m: str) -> None:
    sys.stderr.write(m + "\n")
    sys.stderr.flush()


def _agentd():
    from control import agentd
    return agentd


def main(argv: list[str] | None = None, *, registry: str | None = None, call: Callable[..., Any] | None = None,
         out: Callable[[str], None] = _out, err: Callable[[str], None] = _err, sleep: Callable[[float], None] = time.sleep,
         now: Callable[[], float] = time.time, who: dict | None = None, token: str | None = None,
         units_run: units.Run | None = None, _sink: dict | None = None, prices_path: str | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    asked = help_request(argv)
    if asked is not None:
        kind, word = asked
        if kind == "usage":
            err(USAGE)   # where the whole usage has always gone; only a verb's own help is on stdout
            return 0
        if word is not None and word not in VERB:
            err(f"fabric-ctl: unknown verb {word!r} (fabric-ctl --verbs lists them)")
            return 2
        if kind == "verbs":
            for line in verbs_listing(word):
                out(line)
        else:
            out(render_help(word))
        return 0
    try:
        args = parse_args(argv)
    except CtlError as e:
        err(f"fabric-ctl: {e}")
        return 2
    # A help flag the early scan did not see (after the `--` of a jobs-add title) still stops the run, as it always did: the action is not sent.
    if args.get("help") or (not args["targets"] and args["op"] != "keygen"):
        err(USAGE)
        return 0 if args.get("help") else 2
    if args["op"] == "keygen":
        return keygen(args, registry=registry, who=who, out=out, err=err)
    if args.get("usd"):
        try:
            args["usd"] = prices.load(prices_path if prices_path is not None else os.path.join(FABRIC_ROOT, prices.FILE))
            args["usd"]["age_days"] = prices.age_days(args["usd"]["as_of"], now())
        except prices.PriceError as e:
            err(f"fabric-ctl: --usd: the price table {e}; nothing sent")
            return 2
    agentd = _agentd()
    try:
        placed = placements(registry)
    except (OSError, ValueError) as e:
        # Who is placed is unknown, not nobody: said as such, one line, exit 1 as any registry failure was.
        err(f"fabric-ctl: the hosts registry could not be read ({e}); cannot tell who is placed; nothing sent")
        return 1
    picked = targets_of(args["targets"], placed)
    if "refused" in picked:
        err(f"fabric-ctl: {picked['refused']}")
        return 2
    expected, everyone = picked["expected"], picked.get("everyone", False)
    if args["op"] == units.RESTART_OP:
        who = gz_whoami() if who is None else who
        include_self = args.get("include_self", False)
        if not everyone and not include_self and any(e["login"] == who.get("agent") for e in expected):
            err(f"fabric-ctl: {args['op']} would end this session's own account's session; --include-self says it is meant; nothing run")
            return 2
        reg_path = registry if registry is not None else roots.hosts_registry(empty_is_set=True)

        def probe(op: str) -> Callable[[str], dict]:
            """The row `fabric-ctl <login> <op> --json` prints for one account, asked through this same command (so the
            relay, token and operator checks are its own); what it cannot read is a StepFailed, never an empty row."""
            def ask(login: str) -> dict:
                lines: list[str] = []
                errs: list[str] = []
                rc = main(["--json", "--timeout", str(args["timeout"]), login, op], registry=registry, call=call, out=lines.append,
                          err=errs.append, sleep=sleep, now=now, who=who, token=token)
                try:
                    row = js.json_parse(lines[0]) if lines else None
                except ValueError:
                    row = None
                if not isinstance(row, dict) or (rc not in (0, 1)):
                    raise units.StepFailed(f"{op} could not be read: {(errs or ['no answer'])[-1][:160]}")
                answer = row.get("presence") if op == "presence" else row
                if not isinstance(answer, dict):
                    raise units.StepFailed(f"{op} could not be read: the account gave {row.get('status', 'no row')}")
                return answer
            return ask
        unit_rows = harness_restart.run_all(expected, run=units_run or units.hostexec_run(reg_path), me=who.get("agent"), include_self=include_self,
                                            timeout=args["timeout"], states_of=probe("states"), presence_of=probe("presence"), sleep=sleep, now=now)
        if args["json"]:
            for r in unit_rows:
                out(js.stringify(r))
        else:
            out(units.table(unit_rows))
        return 0 if harness_restart.ok(unit_rows) else 1
    if args["op"] in units.UNIT_OPS:
        # No request, no relay, no token: the agent that would answer is the thing being started or stopped.
        who = gz_whoami() if who is None else who
        include_self = args.get("include_self", False)
        if not units.is_start(args["op"]) and not everyone and not include_self and any(e["login"] == who.get("agent") for e in expected):
            err(f"fabric-ctl: {args['op']} would stop this session's own account's {'agent' if args['op'] == units.STOP else 'session'}; --include-self says it is meant; nothing run")
            return 2
        # The registry the placements came from is the one hostexec reads, however the operator tree is split from the engine.
        reg_path = registry if registry is not None else roots.hosts_registry(empty_is_set=True)
        unit_rows = units.run_units(args["op"], expected, run=units_run or units.hostexec_run(reg_path), me=who.get("agent"),
                               include_self=include_self, timeout=args["timeout"], sleep=sleep)
        if args["json"]:
            for r in unit_rows:
                out(js.stringify(r))
        else:
            out(units.table(unit_rows))
        return 0 if units.ok(args["op"], unit_rows) else 1
    if args["op"] == "restart" and len(expected) > 1:
        # One account at a time: a fleet's sessions are not all down at once, and each row is read before the next is stopped.
        rcs = [main(["--json"] * bool(args["json"]) + ["--timeout", str(args["timeout"]), e["login"], "restart"], registry=registry, call=call,
                    out=out, err=err, sleep=sleep, now=now, who=who, token=token) for e in expected]
        return max(rcs)
    if args["op"] == EVIDENCE_OP and args.get("section") is None:
        return _collect_evidence(args, expected, registry=registry, call=call, out=out, err=err, sleep=sleep, now=now, who=who, token=token)
    if args["op"] == MODE_OP and args["mode"] == mode_mod.CARRIER_ONLY and args.get("via"):
        err(f"fabric-ctl: carrier-only is checked against the fleet's modes, which are read over the relay: --via {args['via']} cannot carry it; nothing sent")
        return 2
    if args["op"] == MODE_OP and args["mode"] == mode_mod.CARRIER_ONLY:
        # Only the operator sees the fleet: an account cannot know that another is still on the relay's record.
        unready = _carrier_only_blockers(args, registry=registry, call=call, out=out, err=err, sleep=sleep, now=now, who=who, token=token)
        if unready:
            err(f"fabric-ctl: carrier-only is refused while a placed account is not past relay-record: {unready}; nothing sent")
            return 2
    if args["op"] == "pool-add":
        holder = pool_holder(agentd.control_config(), registry)
        if not expected or expected[0]["address"] != holder:
            err(f"fabric-ctl: {holder + ' holds the pool, not ' + (expected[0]['address'] if expected else 'undefined') if holder else 'no account holds the pool: several hosts and no pool_holder in runtime/control/config.json'}; nothing sent")
            return 2
    who = gz_whoami() if who is None else who
    me = {"address": f"{who['host']}/{who['agent']}"}
    cfg = agentd.control_config()
    gz = integration_config(who.get("project"))
    tok = None
    if not args.get("via"):   # the break-glass path never touches the relay
        tok = token if token is not None else gz_token(inbox_root(who), gz if gz.get("configured") else None)
        if tok is None:
            tok = synced_token()   # `??`: a token that is empty is a token, and refused as one
    api_call = call or (lambda p, **init: api(tok, p, relay_url=cfg["relay_url"], **init))
    if args["op"] == "states":
        try:
            asker = state_read.asker(cfg, me=me["address"], own_file=os.path.join(state_dir(), state_record.RECORD_FILE), new_id=agentd.new_id,
                                     say=err)
        except RuntimeError as e:   # a misspelt FABRIC_STATE_READ: refused, said, never read as "off"
            err(f"fabric-ctl: {e}")
            return 2
        if asker is not None:
            # The op, not the channel: the relay is not touched, so no token is needed, and a placed account may ask (a public op).
            if me["address"] not in agentd.operator_addresses(registry) and me["address"] not in agentd.account_addresses(registry):
                err(f"fabric-ctl: {me['address']} is not placed in runtime/hosts/registry.json — no agent would answer; not sent")
                return 2
            return states(args, expected, call=None, cfg=cfg, out=out, err=err, now=lambda: now() * 1000, sleep=sleep, ask=asker,
                          reading=states_reading(cfg, agentd.control_config, agentd.control_config_path()))
        # A read of the channel, not a request: no daemon is asked and none
        # answers, so no operator check — the relay token is the gate.
        if not tok:
            err("fabric-ctl: no CLAUDE_BRIDGE_AUTH_TOKEN (fabric-secrets sync)")
            return 3
        # states reads milliseconds (Date.now, Date.parse); this clock counts seconds.
        return states(args, expected, call=api_call, cfg=cfg, out=out, err=err, now=lambda: now() * 1000, sleep=sleep,
                      reading=states_reading(cfg, agentd.control_config, agentd.control_config_path()))
    # What the daemons will answer: an operator anything, a placed account a public op (agentd accept()).
    if me["address"] not in agentd.operator_addresses(registry) and not (args["op"] in PUBLIC_OPS and me["address"] in agentd.account_addresses(registry)):
        err(f"fabric-ctl: {me['address']} is not a host operator in runtime/hosts/registry.json — no agent would answer; not sent")
        return 2
    alone = not carrier_cfg.uses_relay(cfg)
    # The carrier's own read, alone: asked over the carrier, and an account the send never reached or that does not answer by hostexec (ADR-064 rule 14).
    carrier_read = alone and not args.get("via") and args["op"] == CARRIER_NAME
    own_last = _operator_last(args, expected, me, alone)
    asked = [e for e in expected if e not in own_last]
    if alone and not args.get("via") and args["op"] in link.CARRIER_ACTION_OPS:
        return _relay_only_by_hostexec(args, expected, me=me, cfg=cfg, new_id=agentd.new_id, registry=registry, out=out, err=err)
    if not tok and not args.get("via") and not alone:   # the second carrier alone posts and reads nothing at the relay
        err("fabric-ctl: no CLAUDE_BRIDGE_AUTH_TOKEN (fabric-secrets sync)")
        return 3
    rid = agentd.new_id()
    # An action's signed ttl_s is how long an account may still ACCEPT it,
    # capped; how long this command waits for replies is --timeout, which for
    # a queued fleet upgrade is far longer — the last account replies long
    # after every account accepted.
    request = build_request(args, id=rid, from_=me["address"], to="*" if everyone and not own_last else [e["address"] for e in asked], cfg=cfg)
    # One command, one version: the coordinator's pin travels in the signed
    # request. Left to each account, an account that had not pulled the pin
    # bump would read its own older pin and answer `current` (review of #34).
    if args["op"] == "upgrade" and args["piece"] == "fabric" and not T(request["args"]["commit"]):
        err(f"fabric-ctl: could not read origin/main in {FABRIC_ROOT} after a fetch; nothing sent")
        return 2
    if args["op"] == "upgrade" and args["piece"] != "fabric" and not T(request["args"]["version"]):
        err(f"fabric-ctl: no pinned version in {os.path.join(FABRIC_ROOT, 'runtime', 'claude-code', 'harness.json')} and no --version; nothing sent")
        return 2
    # An account whose control agent is known not to be running takes the request and never answers, so waiting the --timeout for it
    # (600 s for an upgrade) held the whole fleet's run, and the operator's own agentd restart behind it (2026-11-30, j292). After the
    # refusals above, which send nothing, so no host is asked for a run that will not go; before the signing, which covers `to`.
    inactive, agent_notes = _inactive_control_agents(args, asked, registry=registry, run=units_run, err=err)
    if inactive:
        asked = [e for e in asked if e["address"] not in inactive]
        request["to"] = [e["address"] for e in asked]
    if args["op"] in ACTION_OPS:
        # An action is signed or not sent: an unsigned one is refused by every
        # daemon, and a silent table would read as agents that did not answer.
        k = signing_key()
        if "error" in k:
            err(f"fabric-ctl: {k['error']} — an action is signed or not sent")
            return 3
        try:
            request = sign_request(request, k["key"])
        except Exception as e:  # noqa: BLE001 — the signer's own words, as the Node said them
            err(f"fabric-ctl: {e}")
            return 3
    if args.get("via"):
        return _via_hostexec(args, request, expected[0], registry=registry, out=out, err=err)
    # The second carrier (ADR-029 rule 18), only when control_carrier says "dual" or names it alone, and the op may go by it: the
    # sends are handed to the operator's own agentd, which holds the lease, and its replies come back here.
    # With the second carrier alone it is the only one: no relay post, no relay read, and no merge, which compares the two.
    dual = carrier_cfg.uses_second_carrier(cfg) and (args["op"] not in link.RELAY_ONLY_OPS or carrier_read)
    merge = link.Merge() if dual and not alone else None
    arrivals = link.ArrivalLog(os.path.join(state_dir(), "control-arrivals.jsonl"), "ctl", log=err) if dual else None
    if arrivals is not None and (asked or not inactive):   # every account stopped: no request went on any carrier
        # What was asked of whom and when, for the control parity computation (gzcoord/carrier/control_parity.py): replies alone
        # cannot show an account that never answered. `sent-alone`: the relay carries no copy, so its absence is no miss.
        arrivals.add("relay", request, "sent-alone" if alone else "sent", me["address"], to=[e["address"] for e in asked],
                     timeout_s=args["timeout"])
    # The relay is the record, so its post comes first and is never held behind the second carrier: a hand-off that
    # waits on a silent child for ttl_s would put the relay copy on the wire already expired.
    relay_up = True
    sent = None
    relay_error = None
    if not alone and asked:
        try:
            sent = api_call("/api/send", method="POST", body=js.stringify({"channel": cfg["channel"], "sender": me["address"], "content": js.stringify(request)}))
        except Exception as e:  # noqa: BLE001 — any failure of the call is said in relay_failure's words, as the Node said it
            relay_error = e
    else:
        relay_up = False
    session, early, attempted, maybe_handed = (_second_carrier(request, asked, args, err, relay_alone=not alone) if dual and asked else (None, [], set(), False))
    if arrivals is not None and session is None and (asked or not inactive):
        # No session at all, and nothing handed over: the accounts' replies on the second carrier reach no waiter, which is no
        # miss of the carrier's own (alone, this run says nothing was sent). A hand-off that failed after it was made may have
        # sent the request (`maybe_handed`): that is a lost session, a miss, as alone it says the outcome is unknown (j160).
        arrivals.add(link.VIA, request, "session-lost" if maybe_handed else "no-session", me["address"])
    # Kept before the session is closed or dropped: it says, per account, whether the send certainly never reached the child.
    # With no session at all there is no per-account reason, and `maybe_handed` says whether anything could have been sent.
    send_why = dict(session.sent) if session is not None else {}
    never_sent_at_all = session is None and not maybe_handed

    def certainly_unsent(address: str) -> bool:
        return link.never_sent(send_why[address][1]) if address in send_why else never_sent_at_all
    if carrier_read and not attempted and session is not None:
        session.close()   # nothing was sent by it: the accounts are asked by hostexec below, with no wait for a silence
        session = None
    if alone and asked and not attempted and not carrier_read:
        # No send is known to have gone, and there is no relay copy to wait for: the whole --timeout would be a silence.
        if session is not None:
            session.close()
        if maybe_handed:
            # The operator's agentd may have taken the request and sent it, or looped it back to this very account: unknown is
            # said as unknown, since a re-run is a new request that the replay floor does not stop.
            err(f"fabric-ctl: control_carrier is {carrier_cfg.SECOND_ONLY}, and whether the request reached an account by {CARRIER_LABEL} "
                f"is unknown (the hand-off to the operator's agentd failed after it was made); read the accounts before sending it again")
        else:
            err(f"fabric-ctl: control_carrier is {carrier_cfg.SECOND_ONLY} and the request reached no account by {CARRIER_LABEL}; nothing sent")
        return 3
    t0 = now()   # after both hand-offs, as it was after the one: --timeout is the wait for answers
    if relay_error is not None:
        if session is None:
            err(f"fabric-ctl: {relay_failure(relay_error, cfg['relay_url'])}")
            return 3
        # The relay is down but the request went by the other carrier: the answer can still come.
        err(f"fabric-ctl: {relay_failure(relay_error, cfg['relay_url'])}; {CARRIER_LABEL} carries alone")
        relay_up = False
    replies: list[dict] = []
    parts: dict[str, dict] = {}
    want = {e["address"] for e in asked}   # no reply yet

    def short() -> int:
        """A memory reply is complete only when every part it announced arrived."""
        if args["op"] != "memory":
            return 0
        return sum(1 for r in replies if len(parts.get(r["from"], {})) < _int(dig(r, "data", "parts")))

    def take(carrier: str, r: dict) -> None:
        frm = dig(r, "from")
        if arrivals is not None:
            arrivals.add(carrier, r, "ok" if carrier == link.VIA else "unauthenticated")
        if T(dig(r, "data", "part")):
            # Distinct parts, keyed by slug and number, the first record for a key winning:
            # a replayed or duplicated part neither completes a reply early nor breaks its reassembly.
            part = r["data"]["part"]
            m = parts.setdefault(S(frm), {})
            k = part_key(frm, part)
            if merge is not None:
                m[k] = merge.add_part(carrier, S(frm), k, part)
            elif k not in m:
                m[k] = part
            return
        if merge is not None:
            if isinstance(frm, str) and frm in expected_addresses:
                first = not merge.has_reply(frm)
                kept = merge.add_reply(carrier, frm, r)
                kept["latency_ms"] = int((now() - t0) * 1000) if kept is r else kept.get("latency_ms", int((now() - t0) * 1000))
                if first:
                    replies.append(kept)
                    want.discard(frm)
                else:
                    replies[next(i for i, x in enumerate(replies) if x.get("from") == frm)] = kept
            return
        if isinstance(frm, str) and frm in want:
            r["latency_ms"] = int((now() - t0) * 1000)
            replies.append(r)
            want.discard(frm)

    expected_addresses = {e["address"] for e in expected}
    grace = [None]

    def lingering() -> bool:
        """Every account has answered, but an answered account's other copy may still be on its way: wait for it a
        moment, so the row can say which carrier counts and whether the relay's copy agreed."""
        if merge is None or want or short():
            return False
        if grace[0] is None:
            grace[0] = now() + DUAL_GRACE_S
        return now() < grace[0] and merge.waiting_for_other([a for a in expected_addresses if merge.has_reply(a)], attempted)

    def second() -> list[dict]:
        nonlocal session
        if session is None:
            return []
        try:
            got = session.poll(0.5)   # the wait of the loop's turn: a reply is read the moment it comes
            if session.ended:
                # agentd's own window is over (it starts when it writes sent-all, ours at t0, after the hand-off has read
                # it): no line, since the close that follows is expected; the loop goes on with the relay if it is up (j249).
                session.close()
                session = None
            return got
        except RuntimeError as e:
            err(f"fabric-ctl: {CARRIER_LABEL}: {e}" + ("; the relay carries alone" if not alone else "; the relay is not used, so no further answer can come"))
            if arrivals is not None:
                arrivals.add(link.VIA, request, "session-lost", me["address"])   # an agentd that left under us: its later replies are real losses
            session.close()
            session = None
            return []
    for ev in early:
        take(link.VIA, ev["record"])
    # The carrier's read: an account the send did not reach cannot answer by it, and one that was reached is given only
    # CARRIER_FIRST_ANSWER_S, since a stopped carrier takes the send and never answers; the rest are asked by hostexec below.
    # With no other carrier to carry the request, an account the send certainly never reached can never answer: waiting for it
    # spends the whole --timeout (the fleet upgrade's is ~50 min) on a silence this command already knows. The relay counts as
    # absent only when its post certainly did not leave (no connection made): a post that timed out may have been stored, and the
    # account's reply then comes by the carrier, so it is still waited for, as is every account under a relay that is up.
    relay_never_took_it = getattr(relay_error, "connection_refused", False) is True
    no_other = alone or relay_never_took_it
    unsent = (expected_addresses - attempted) if carrier_read else ({a for a in want if certainly_unsent(a)} if no_other else set())
    deadline = t0 + (min(args["timeout"], CARRIER_FIRST_ANSWER_S) if carrier_read else args["timeout"])
    since = sent["id"] if sent else None
    while now() < deadline and (want - unsent or short() or lingering()):
        if relay_up:
            try:
                page = api_call("/api/messages?" + js.search_params([("channel", cfg["channel"]), ("since_id", since), ("limit", "500"), ("full", "1")]))
            except Exception as e:  # noqa: BLE001 — the loop ends and the silent accounts are rows; the line says why
                err(f"fabric-ctl: relay read failed ({e})")
                if session is None:
                    break
                relay_up = False
                page = None
            if relay_up and dig(page, "warning") == "since_id_not_found":
                err("fabric-ctl: the relay no longer holds the request (history cleared); the replies cannot be read")
                if session is None:
                    break
                relay_up = False
            messages = dig(page, "messages") if relay_up else None
            for rec in messages if isinstance(messages, list) else []:
                if not isinstance(rec, dict):
                    continue
                if "id" in rec:
                    since = rec["id"]
                try:
                    r = js.json_parse(rec["content"])
                except (ValueError, KeyError, TypeError):
                    continue
                if dig(r, "kind") != "reply" or dig(r, "in_reply_to") != rid:
                    continue
                take("relay", r)
        got = second()
        for ev in got:
            take(link.VIA, ev["record"])
        if not relay_up and session is None:
            break   # both carriers are gone: nothing more can arrive
        if session is None and (want - unsent or short() or lingering()):
            sleep(0.5)
    if session is not None:
        session.close()
    by_hostexec: set[str] = set()
    fallback_rc = 0
    restart_agentd = False
    if inactive:
        got, fallback_rc = _each_by_hostexec(
            args, [e for e in expected if e["address"] in inactive], me=me, cfg=cfg, new_id=agentd.new_id, registry=registry, err=err,
            announce=f"fabric-ctl: control agent inactive on {', '.join(e['login'] for e in expected if e['address'] in inactive)}: "
                     f"asked through hostexec to bin/fabric-op, one account at a time, not waited on by {CARRIER_LABEL if alone else 'the relay' + (' or ' + CARRIER_LABEL if dual else '')}")
        for r in got or []:
            r["latency_ms"] = int((now() - t0) * 1000)
            replies.append(r)
            by_hostexec.add(r["from"])
        want |= set(inactive) - {r["from"] for r in replies}   # a failed run, as for the operator's own account below
    if own_last:
        # After the collection: the account's daemon restarts under the channel that collects (see _operator_last).
        got, rc_last = _each_by_hostexec(
            args, own_last, me=me, cfg=cfg, new_id=agentd.new_id, registry=registry, err=err,
            announce=f"fabric-ctl: control_carrier is {carrier_cfg.SECOND_ONLY}: {', '.join(e['login'] for e in own_last)} is this command's own account, "
                     f"and its {args['op']} {args['piece']} runs last, through hostexec to bin/fabric-op (its daemon restarts under the carrier this command collects by)")
        for r in got or []:
            r["latency_ms"] = int((now() - t0) * 1000)
            replies.append(r)
            by_hostexec.add(r["from"])
        fallback_rc = max(fallback_rc, rc_last)
        want |= {e["address"] for e in own_last} - {r["from"] for r in replies}
    # fabric-op answers and exits: it never restarts the agentd, which the carrier route does after the reply (agentd's
    # `restart_daemon`, set when the checkout moved or a new unit was installed), so that restart is this command's, once the rows are out.
    # The operator's own account answered by hostexec is that case whichever way it came to be asked so.
    restart_agentd = any(dig(r, "data", "upgrade", "restart_daemon") is True for r in replies if r["from"] == me["address"] and r["from"] in by_hostexec)
    if carrier_read and want:
        late = [e for e in expected if e["address"] in want]
        # Three groups, each told what it was given: asked and waited on for `deadline - t0` s; certainly never sent to (the send's
        # own reason says so); and not known either way (a hand-off or a settle that failed after it was made), which is said as unknown. With no connection
        # to the operator's agentd at all, nothing was sent: that is the certain group.
        waited = [e["login"] for e in late if e["address"] not in unsent]
        never = [e["login"] for e in late if e["address"] in unsent and certainly_unsent(e["address"])]
        unknown = [e["login"] for e in late if e["address"] in unsent and e["login"] not in never]
        said = []
        if waited:
            said.append(f"{', '.join(waited)} did not answer by {CARRIER_LABEL} within {int(deadline - t0)} s")
        if never:
            said.append(f"{', '.join(never)} could not be asked by {CARRIER_LABEL} (the send did not reach them)")
        if unknown:
            said.append(f"{', '.join(unknown)} may not have been asked by {CARRIER_LABEL} (whether the send reached them is unknown)")
        got, fallback_rc = _each_by_hostexec(
            args, late, me=me, cfg=cfg, new_id=agentd.new_id, registry=registry, err=err,
            announce=f"fabric-ctl: {'; '.join(said)}: asked through hostexec to bin/fabric-op, one account at a time")
        for r in got or []:
            r["latency_ms"] = int((now() - t0) * 1000)
            replies.append(r)
            want.discard(r["from"])
            by_hostexec.add(r["from"])
    healed: set[str] = set()   # addresses (host/login, as `want` holds them) whose second ask gave a whole answer
    if args["op"] == "memory" and _sink is None:
        # An answer that reached the coordinator while the second carrier's child was being restarted is lost with no trace on the
        # asker's side (j336): a memory read is idempotent, so each account that gave no answer or only some of its parts is asked
        # once more, a fresh request with its own id, over the channel the run is configured for. Not by hostexec: that path is for
        # the read about the channel itself (ADR-064 rule 14, the coordinator's ruling on j336). The second ask is bounded by
        # SECOND_ASK_S, not by --timeout again: the scheduled drain kills this command at --timeout + 60 s and then removes the
        # bundles of every account that did answer.
        unfinished = {r["from"] for r in replies if len(parts.get(r["from"], {})) < _int(dig(r, "data", "parts"))}
        late = [e for e in expected if e["address"] in want or e["address"] in unfinished]
        if late:
            err(f"fabric-ctl: {', '.join(e['login'] for e in late)} gave no whole answer to the memory read: asked once more")
            sink: dict = {"replies": [], "parts": {}}
            main(["--json", "--timeout", str(min(args["timeout"], SECOND_ASK_S)), "--out", args["out"], *[e["login"] for e in late], "memory"],
                 registry=registry, call=call, out=lambda _line: None, err=err, sleep=sleep, now=now, who=who, token=token,
                 units_run=units_run, _sink=sink)
            # The second ask collects and writes nothing: only an account it healed leaves the first ask's state, and its
            # bundles are then written once, below, from that ask alone. One it did not heal keeps what the first ask got.
            for e in late:
                got = next((r for r in sink["replies"] if r["from"] == e["address"]), None)
                if got is not None and len(sink["parts"].get(e["address"], {})) >= _int(dig(got, "data", "parts")):
                    healed.add(e["address"])
                    replies = [r for r in replies if r["from"] != e["address"]] + [got]
                    parts[e["address"]] = sink["parts"].get(e["address"], {})
                    want.discard(e["address"])
    refused = 0
    if args["op"] == "memory" and _sink is not None:
        _sink["replies"], _sink["parts"] = replies, parts   # the first ask's run writes them, once, from whichever ask is whole
    elif args["op"] == "memory":
        write_bundles(args["out"], expected, replies, parts)
        for r in replies:
            mem = dig(r, "data", "memory")
            if T(mem) and dig(mem, "status") != "ok":
                refused += 1
            bundles = dig(mem, "bundles")
            if isinstance(bundles, list):
                refused += sum(1 for b in bundles if dig(b, "status") not in ("ok", "no-working-copy"))
            elif bundles is not UNDEFINED and bundles is not None:
                # The Node walks a string's characters, each one a bundle with no status, and
                # throws on anything else: either way the drain is not a success.
                refused += len(bundles) if isinstance(bundles, str) else 1
    rs = rows(expected, replies)
    if not carrier_read:
        for e, row in zip(expected, rs):
            if row["status"] == "no answer" and e["address"] in unsent:
                row["status"] = "not sent"   # said as it is: never "no answer", which reads as asked and silent
    unused = CARRIER_LABEL if alone else "the relay and " + CARRIER_LABEL if dual else "the relay"
    if merge is not None:
        for e, row in zip(expected, rs):
            if row["status"] == "ok" and e["address"] not in healed:   # the second ask's copies are not in this merge: no verdict to give
                row.update(merge.verdict(e["address"]))
    for e, row in zip(expected, rs):
        if e["address"] in agent_notes:
            row["control_agent"] = agent_notes[e["address"]]
    if carrier_read:
        for e, row in zip(expected, rs):
            if row["status"] == "ok":
                row["carrier"] = "hostexec" if e["address"] in by_hostexec else link.VIA
    else:
        # After the merge's verdict, which would call an account with no copy on either carrier "relay only".
        for e, row in zip(expected, rs):
            if row["status"] == "ok" and e["address"] in inactive:
                row["carrier"] = "hostexec"
    for e, row in zip(expected, rs):
        if e["address"] in healed:
            row["second_ask"] = True
    if args["op"] == "tokens":
        mark_unknown_tokens(rs)
        if args.get("usd"):
            prices.annotate(args["usd"], rs)
    if args["json"]:
        for r in rs:
            out(js.stringify(r))
    else:
        out(table(args["op"], rs, args.get("by"), usd=args.get("usd") or None))
        if healed:
            out(f"answered on the second ask: {', '.join(e['login'] for e in expected if e['address'] in healed)}")
        if by_hostexec:
            out(f"answered through hostexec, not {unused}: {', '.join(e['login'] for e in expected if e['address'] in by_hostexec)}")
        if merge is not None:
            for key, words in (("relay only", "relay only"), ("differs", f"the relay's copy differs from the {CARRIER_LABEL} copy")):
                names = [r["account"] for r in rs if (r.get("carrier") == key if key == "relay only" else r.get("relay_differs"))]
                if names:
                    out(f"{words}: {', '.join(names)}")
    # An action that failed on an account is a failed run, whatever else
    # answered: the first fleet upgrade printed nine failed rows and exited 0.
    action_failed = args["op"] in ACTION_OPS and any(dig(r, "data", args["op"], "status") not in ACTION_OK.get(args["op"], []) for r in replies)
    rc = fallback_rc or (1 if want or short() or refused or action_failed else 0)
    if restart_agentd:
        rc = _restart_own_agentd(err) or rc
    return rc


# How long, once every account has answered, fabric-ctl waits for the other carrier's copy of an answer on a dual
# run: long enough for a copy sent beside the first, short enough that a carrier that is down costs a command
# seconds, not its whole timeout.
DUAL_GRACE_S = 3.0

# The carrier's own read under the carrier alone: how long an account the send reached is given to answer by it before it is
# asked through hostexec. A stopped carrier accepts the send and never answers, so the read's whole budget would be a silence.
CARRIER_FIRST_ANSWER_S = 30.0

# How long a memory read's second ask waits: a responsive account answers within seconds, and the scheduled drain's child
# bound is --timeout + 60 s (drain_due.run_ctl), so the two waits together stay inside it.
SECOND_ASK_S = 30.0


# The bound of each host call that reads an account's control agent before an upgrade is sent: two calls per account, the accounts in parallel.
CONTROL_STATE_TIMEOUT_S = 15.0


def _inactive_control_agents(args: dict, asked: list[dict], *, registry: str | None, run: Any, err: Callable[[str], None]) -> tuple[dict[str, str], dict[str, str]]:
    """(address -> state word of each account whose control agent is stopped, address -> what its row says) for an upgrade: such an
    account is asked through hostexec at once, not waited on. A state that cannot be read leaves the account in the wait, as it was
    before, and its row says so; unknown is never read as stopped."""
    if args["op"] != "upgrade" or args.get("via") or not asked:
        return {}, {}
    if "error" in signing_key():
        return {}, {}   # nothing will be sent: the run says so once, below, and no host is asked first
    states = units.control_states(asked, run or units.hostexec_run(registry if registry is not None else roots.hosts_registry(empty_is_set=True)),
                                  CONTROL_STATE_TIMEOUT_S)
    inactive = {a: st for a, (st, _why) in states.items() if st in units.STOPPED_STATES}
    notes = {a: f"control agent {st}: asked through hostexec" for a, st in inactive.items()}
    unread = {a: why for a, (st, why) in states.items() if st is None}
    for a, why in unread.items():
        notes[a] = f"control agent state unreadable ({why}): waited on"
    if unread:
        err(f"fabric-ctl: the control agent's state could not be read on {', '.join(e['login'] for e in asked if e['address'] in unread)}: {'; '.join(sorted(set(unread.values())))}; waited on, as before")
    return inactive, notes


def _second_carrier(request: dict, expected: list[dict], args: dict, err: Callable[[str], None], *, relay_alone: bool = True) -> tuple:
    """Hand the request to the operator's own agentd for one direct send per target (ADR-029 rule 18): (session,
    replies that came with the sends, the addresses a send went out to, whether a request that went to no account may still have been
    handed to agentd: a session that was made and then failed, or sends whose failure does not say they never left). Any failure to reach agentd is one line
    and `(None, [], set(), handed)`: the relay has the request too, so the run goes on as a relay run and its rows say so. With relay_alone False (control_carrier names the second carrier alone) there is
    no relay copy, and the caller says that nothing was sent, or that it is unknown when `handed`."""
    carries = "; the relay carries alone" if relay_alone else ""
    path = link.socket_path()
    if path is None:
        err(f"fabric-ctl: {CARRIER_LABEL}: XDG_RUNTIME_DIR is not set, so there is no socket to the operator's agentd{carries}")
        return None, [], set(), False
    targets = [e["address"] for e in expected]   # the operator's own account too: its agentd loops the request back (j245)
    ttl = request.get("ttl_s")
    budget = min(args["timeout"], ttl) if isinstance(ttl, (int, float)) and not isinstance(ttl, bool) and ttl > 0 else args["timeout"]
    session = None
    try:
        session = link.Session(path, request, targets, args["timeout"])
        early = session.wait_sent(budget + link.WRITE_WAIT_S + 2)
    except RuntimeError as e:
        err(f"fabric-ctl: {CARRIER_LABEL}: {e}{carries}")
        if session is not None:
            session.close()
        # A refused request, or no connection at all, sent nothing; a session that was made had the request handed to it.
        return None, [], set(), session is not None and not isinstance(e, link.SessionRefused)
    lost = sorted(a for a, (ok, _why) in session.sent.items() if not ok)
    if lost:
        err(f"fabric-ctl: {CARRIER_LABEL}: not sent to {', '.join(f'{a} ({session.sent[a][1]})' for a in lost)}{'; the relay carries those' if relay_alone else ''}")
    sent_to = {a for a, (ok, _why) in session.sent.items() if ok}
    return session, early, sent_to, not sent_to and not all(link.never_sent(session.sent[a][1]) for a in lost)


def _each_by_hostexec(args: dict, targets: list[dict], *, me: dict, cfg: dict, new_id: Callable[[], str], registry: str | None,
                      err: Callable[[str], None], announce: str = "") -> tuple[list[dict] | None, int]:
    """The replies of `targets`, each asked alone by a signed request through hostexec to bin/fabric-op (ADR-029 rule 19, one login
    per request: the target refuses one addressed to everyone), and the exit status of the ones that gave none: 2 refused by
    fabric-op, 3 not sent or failed. None for the replies when there is no signing key: nothing was sent.
    `announce` is said once the key is in hand, so it is never said of a send that did not happen."""
    from control import breakglass
    k = signing_key()
    if "error" in k:
        what = "an action" if args["op"] in ACTION_OPS else f"the {args['op']} read"
        err(f"fabric-ctl: {k['error']} — {what} is signed or not sent")
        return None, 3
    if announce:
        err(announce)
    replies: list[dict] = []
    rc = 0
    for i, target in enumerate(targets):
        # Built and signed here, not for all targets first: a request's `ts` is when it was built, its ttl_s runs from it, and
        # each call below can take the whole --timeout, so a request signed up front would reach a late account expired.
        try:
            request = sign_request(build_request(args, id=new_id(), from_=me["address"], to=[target["address"]], cfg=cfg), k["key"])
        except Exception as e:  # noqa: BLE001 — the signer's own words, as for a relay run
            untried = ", ".join(t["login"] for t in targets[i:])
            err(f"fabric-ctl: {e}; not sent to {untried}")
            rc = max(rc, 3)
            break
        try:
            o = breakglass.via_hostexec(request, target, timeout=args["timeout"], registry=registry)
        except breakglass.JournalError as e:
            err(f"fabric-ctl: {target['login']}: {e}; nothing sent")
            rc = max(rc, 3)
            continue
        if o.kind in ("refused", "failed"):
            err(f"fabric-ctl: {target['login']}: {'refused by fabric-op: ' if o.kind == 'refused' else ''}{o.detail}")
            rc = max(rc, 2 if o.kind == "refused" else 3)
            continue
        if o.kind == "reply" and o.exit and args["op"] not in ACTION_OPS:
            # fabric-op's verdict on a read is its exit: the reply is there, but the target called it a failure (no section for the op).
            err(f"fabric-ctl: {target['login']}: fabric-op exited {o.exit}: the reply holds no {args['op']} section")
            rc = max(rc, 3)
            continue
        if o.reply is not None:
            replies.append(o.reply)
        if o.detail or o.reply is None:
            err(f"fabric-ctl: {target['login']}: {o.detail}")
    return replies, rc


def _restart_own_agentd(err: Callable[[str], None], run: Callable[..., Any] = subprocess.run) -> int:
    """The restart an `upgrade fabric` reply asked of the control agent (`restart_daemon`), for the account this command runs as, after the
    rows are printed: queued (--no-block), because this process may itself live under the unit it restarts. 0 when queued, else 3."""
    argv = ["systemctl", "--user", "--no-block", "restart", units.UNIT]
    try:
        r = run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        err(f"fabric-ctl: the upgrade asked the control agent to restart (restart_daemon) and that could not be asked ({str(e)[:160]}): run systemctl --user restart {units.UNIT}")
        return 3
    if r.returncode != 0:
        why = (r.stderr or "").strip().splitlines()[-1:] or [f"exit {r.returncode}"]
        err(f"fabric-ctl: the upgrade asked the control agent to restart (restart_daemon) and it was refused ({why[0][:160]}): run systemctl --user restart {units.UNIT}")
        return 3
    err(f"fabric-ctl: the upgrade asked the control agent to restart (restart_daemon): queued ({units.UNIT})")
    return 0


def _operator_last(args: dict, expected: list[dict], me: dict, alone: bool) -> list[dict]:
    """The targets whose `upgrade fabric` never rides the carrier: with the second carrier alone, the account this command runs as. A roster change
    restarts the account's carrier daemon, and that account's daemon is the one the command collects every other reply through; a one-record
    reply on it is tried once (control_link.py Carrier.reply), so a restart in the middle loses the replies still to come. It runs by hostexec once
    the others have answered. The others' replies leave by their own agentd after their own daemon passed its check; that they survive
    that daemon's restart is not measured here (a roster-changing run with the second carrier alone would show it).
    Under relay and dual the relay's copy survives the restart, and nothing changes."""
    if not (alone and not args.get("via") and args["op"] == "upgrade" and args.get("piece") == "fabric"):
        return []
    return [e for e in expected if e["address"] == me["address"]]


def _relay_only_by_hostexec(args: dict, expected: list[dict], *, me: dict, cfg: dict, new_id: Callable[[], str], registry: str | None,
                            out: Callable[[str], None], err: Callable[[str], None]) -> int:
    """An action the carrier cannot carry (control_link.CARRIER_ACTION_OPS, ADR-064 rule 14) with the second carrier alone:
    each signed request goes to its own account through hostexec to bin/fabric-op, and the command says so."""
    op = args["op"]
    err(f"fabric-ctl: control_carrier is {carrier_cfg.SECOND_ONLY} and {op} cannot ride {CARRIER_LABEL} (ADR-064 rule 14): sent through hostexec "
        f"to bin/fabric-op, one account at a time")
    replies, rc = _each_by_hostexec(args, expected, me=me, cfg=cfg, new_id=new_id, registry=registry, err=err)
    if replies is None:
        return rc
    rs = rows(expected, replies)
    if args["json"]:
        for r in rs:
            out(js.stringify(r))
    else:
        out(table(op, rs))
    failed = len(replies) < len(expected) or any(dig(r, "data", op, "status") not in ACTION_OK.get(op, []) for r in replies)
    return rc or (1 if failed else 0)


def _carrier_only_blockers(args: dict, **inject: Any) -> str:
    """Who stands in the way of carrier-only: every placed account (not only the addressed ones) that reports relay-record,
    and every one that reports nothing, since an account whose mode is unknown is not known to be past it. "" when none."""
    lines: list[str] = []
    argv = ["--json", "--timeout", str(args["timeout"]), "all", CARRIER_NAME]
    rc = main(argv, **{**inject, "out": lines.append})
    modes: dict[str, str | None] = {}
    for line in lines:
        try:
            r = js.json_parse(line)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("account"), str):
            m = dig(r.get(CARRIER_NAME), "transport_mode", "mode") if r.get("status") == "ok" else None
            modes[r["account"]] = m if isinstance(m, str) else None
    if rc not in (0, 1) and not modes:
        return f"the fleet's modes could not be read (exit {rc})"
    names = [f"{a} ({m})" for a, m in sorted(modes.items()) if m is None or m == mode_mod.RELAY_RECORD]
    return ", ".join(n.replace(" (None)", " (did not report a mode)") for n in names)


def _collect_evidence(args: dict, expected: list[dict], *, out: Callable, err: Callable, **inject: Any) -> int:
    """The whole window of every addressed account: each page is one signed request of its own, sent through
    this same command (so every page is checked, signed and answered as a single one is), and the pages are
    put together here (control/evidence_collect.py). Exit 1 when any account's collection is not complete."""
    hosts = {e["login"]: e["host"] for e in expected}

    def send(logins: list[str], section: str, since: str, until: str) -> dict:
        lines: list[str] = []
        argv = ["--json", "--timeout", str(args["timeout"]), *logins, EVIDENCE_OP, "--section", section, "--since", since, "--until", until,
                *(["--via", args["via"]] if args.get("via") else [])]
        main(argv, out=lines.append, err=err, **inject)
        got: dict = {}
        for line in lines:
            try:
                r = js.json_parse(line)
            except ValueError:
                continue
            if isinstance(r, dict) and isinstance(r.get("account"), str):
                got[r["account"]] = dig(r, f"{CARRIER_NAME}Evidence") if r.get("status") == "ok" else {"status": nullish(r.get("status"), "no answer")}
        return got

    got = evidence_collect.collect([e["login"] for e in expected], args["since"], args["until"], send)
    filed = args["out"] is not None
    rows_ = []
    if filed:
        os.makedirs(args["out"], mode=0o700, exist_ok=True)
        evidence_collect.clear_manifest(args["out"])
    for e in expected:
        login, acct = e["login"], got[e["login"]]
        if filed:
            evidence_collect.write_dir(args["out"], login, acct, args["since"], args["until"])
        rows_.append(evidence_collect.row_of(login, hosts[login], acct, args["since"], args["until"], full=not filed))
    if filed:
        evidence_collect.write_manifest(args["out"], [e["login"] for e in expected])
    if args["json"]:
        for r in rows_:
            out(js.stringify(r))
    else:
        out(table(EVIDENCE_OP, rows_))
    return 0 if all(r[f"{CARRIER_NAME}Evidence"]["complete"] for r in rows_) else 1


def _int(v: Any) -> float:
    """`(r.data?.parts ?? 0)` compared with a count: a number, or what it turns into."""
    v = nullish(v, 0)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else number_of(v)


# ── states ──────────────────────────────────────────────────────────
#
# The state records agentd posts (control/sessions) on the state channel, a
# channel of their own so a burst on the control channel (a drain's hundreds
# of parts) never pushes them out of reach. The snapshot is the newest record
# per expected address among the last STATES_REPLAY there. --follow then
# waits on the channel and prints an account's row whenever it changes: a new
# record that says something new, or a record that has aged past
# STATES_STALE_MS — the account's daemon has not spoken for two heartbeats, so
# its sessions are unknown, not what it last said. Each wait returns within a
# minute and an unreachable relay is retried every five seconds, so a row goes
# unknown within a minute of its deadline, whether or not the relay answers. A
# lost cursor re-reads the snapshot, never skipping what it anchors on. With
# --json, one object per line — what a listening program reads.

STATES_REPLAY = 500
STATES_STALE_MS = 2 * 10 * 60 * 1000
UNREADABLE = "unreadable"       # control/sessions.py's: what a state record's `sessions` says when the account cannot read it
RANK = {"blocked": 3, "working": 2, "idle": 1}


def state_row(address: str, rec: Any, now: float | None = None) -> dict:
    """One account's line: the state that most wants a person, and since when."""
    now = time.time() * 1000 if now is None else now
    if not T(rec):
        return {"address": address, "state": "unknown", "sessions": [], "why": "no state record on the channel"}
    ts = js.string(rec["ts"])
    stale = now - _date_parse(ts) > STATES_STALE_MS
    unreadable = rec.get("sessions") == UNREADABLE
    sessions = rec["sessions"] if isinstance(rec.get("sessions"), list) else []
    top = None
    for s in sessions:
        if RANK.get(dig(s, "state"), 0) > RANK.get(dig(top, "state"), 0):
            top = s
    row = {"address": address, "ts": rec["ts"], "role": nullish(rec.get("role"), None), "project": nullish(rec.get("project"), None), "sessions": sessions,
           "state": "unknown" if stale or unreadable else top["state"] if top is not None else "none", "since": nullish(dig(top, "since"), None)}
    # What the top session adds (fleet-deck-attention s3), each only where agentd said it.
    for key in ("reason", "context", "activity"):
        if not (stale or unreadable) and top is not None and dig(top, key) is not UNDEFINED and dig(top, key) is not None:
            row[key] = top[key]
    # What the deck resumes (docs/fleet-deck/session-recovery.md): carried as
    # agentd wrote it, absent when it wrote none.
    if T(rec.get("last_session")):
        row["last_session"] = rec["last_session"]
        row["resumable"] = rec.get("resumable") is True
    if stale:       # an old record says nothing about now, whatever it said: this why first
        row["why"] = "no record for two heartbeats"
    elif unreadable:
        row["why"] = "the account cannot read its session state"
    return row


def _date_parse(ts: str) -> float:
    from control.ops import util
    ms = util.date_parse_ms(ts)
    return math.nan if ms is None else ms


def _str(v: Any) -> bool:
    return isinstance(v, str)


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _opt(v: Any) -> bool:
    return v is None or _str(v)


def state_record_of(rec: Any, want: set) -> dict | None:
    """The channel takes any relay-token holder's post: a record is shown only
    when every field the row reads has the shape agentd writes, so a forged one
    can mislead a row, never stop the table."""
    try:
        r = js.json_parse(dig(rec, "content"))
    except (ValueError, TypeError):
        return None
    if not isinstance(r, dict) or r.get("kind") != "state" or not _num(r.get("v")) or r["v"] != 1:
        return None
    if not isinstance(r.get("from"), str) or r["from"] not in want:
        return None
    if not (_str(r.get("ts")) and _opt(r.get("role")) and _opt(r.get("project"))):
        return None
    ls = r.get("last_session", UNDEFINED)
    if ls is not UNDEFINED and not (_str(ls) and SESSION_ID.fullmatch(ls)):
        return None
    rb = r.get("resumable", UNDEFINED)
    if rb is not UNDEFINED and not isinstance(rb, bool):
        return None
    dl = r.get("disk_low", UNDEFINED)
    if dl is not UNDEFINED and not isinstance(dl, bool):
        return None
    df = r.get("disk_fs", UNDEFINED)
    if df is not UNDEFINED and not _str(df):
        return None
    sessions = r.get("sessions")
    if sessions == UNREADABLE:
        return r          # the account says it cannot read its session state (j68): a string, nothing to check inside it
    if not isinstance(sessions, list):
        return None
    for s in sessions:
        if not (isinstance(s, dict) and _str(s.get("session")) and _str(s.get("state")) and (s.get("since") is None or _str(s.get("since")))):
            return None
        if not _session_extras_ok(s):
            return None
    return r


def _session_extras_ok(s: dict) -> bool:
    """The optional fields of a session (fleet-deck-attention s3) have the shape agentd writes, or are absent."""
    if s.get("reason") not in (None, "permission", "question") or s.get("activity") not in (None, "recent", "quiet"):
        return False
    c = s.get("context")
    if c is None:
        return True
    # The same time form as fleet's attention_time and sessions.read_contexts: a different one would pass here and be null there.
    return (isinstance(c, dict) and isinstance(c.get("pct"), int) and not isinstance(c.get("pct"), bool)
            and 0 <= c["pct"] <= 100 and _str(c.get("at")) and bool(SAMPLE_TIME.fullmatch(c["at"])))


SAMPLE_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z", re.ASCII)
_PRINTABLE = re.compile("[\u0000-\u001f\u007f-\u009f]")


def printable(v: Any) -> str:
    """A role, project or session id is a forger's text too: in the table it
    reaches a terminal, so control characters (an escape sequence that
    retitles the window or writes the clipboard) never do."""
    return _PRINTABLE.sub("?", S(v))


STATES_ASK_EVERY_S = 5


def states_reading(cfg: dict, reread: Callable[[], dict], path: str) -> Callable[[], str | None]:
    """For a --follow that outlives a change of carrier: None while the config `reread` gives is read the way `cfg` was (the
    op or the relay, and which relay and channel), else the line that says what changed. A follower decides this once at
    its start, so after control_carrier moved to the second carrier alone it kept reading a relay channel nobody posts to: every
    account unknown (j209). agentd ends itself on a config change and its unit restarts it; the follower does the same, its
    parent (the Deck) restarting it, rather than switching readers mid-run, where a half-switched state would be shown as rows.
    `path` is the file control_config reads (FABRIC_CONTROL_CONFIG or the committed one): control_config answers the defaults
    for a committed file it cannot parse, which here would read as "relay" and as no change, so a file that is there and
    cannot be read is a change of its own, said as such: unknown stays unknown. A file that is absent is the defaults, as at start."""
    def decided(c: dict) -> tuple:
        return (state_read.use_op(c, say=lambda m: None), c.get("relay_url"), c.get("state_channel"))
    start = decided(cfg)
    names = ("state readers", "relay_url", "state_channel")

    def changed() -> str | None:
        try:
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    js.json_parse(fh.read())
            except FileNotFoundError:
                pass
            now_ = decided(reread())
        except Exception as e:  # noqa: BLE001 — any failure to re-read is one line, exit 3
            return f"fabric-ctl: control config {path} cannot be read again ({e}) — exiting to be restarted"
        if now_ == start:
            return None
        what = "; ".join(f"{n} {'op' if i == 0 and o else 'relay' if i == 0 else o} -> {'op' if i == 0 and v else 'relay' if i == 0 else v}"
                         for i, (n, o, v) in enumerate(zip(names, start, now_)) if o != v)
        return f"fabric-ctl: the control config changed under control_carrier {cfg.get('control_carrier')!r}: {what} — exiting to be restarted"
    return changed


def states(args: dict, expected: list[dict], *, call: Callable[..., Any], cfg: dict, out: Callable[[str], None] = _out,
           err: Callable[[str], None] = _err, now: Callable[[], float] | None = None, sleep: Callable[[float], None] = time.sleep,
           forever: bool = True, ask: Callable[[list], dict] | None = None, reading: Callable[[], str | None] | None = None) -> int:
    """With `ask` (state_read.ask, bound to this account) the records are asked of the accounts, never read from the
    channel: an account that has given no record is a row of unknown with the reason it gave (a failed ask keeps the last record until
    it ages out by STATES_STALE_MS), and --follow asks again every
    STATES_ASK_EVERY_S, the op having no stream to wait on. `reading` (states_reading) is asked once per cycle of --follow; a
    line from it ends the follow with exit 3."""
    def moved() -> bool:
        why = reading() if reading else None
        if why:
            err(why)
        return bool(why)
    clock = now or (lambda: time.time() * 1000)
    want = {e["address"] for e in expected}
    channel = cfg["state_channel"]

    def line(row: dict) -> str:
        if args["json"]:
            return js.stringify(row)
        n = len(row["sessions"])
        return (f"{pad_end(row['address'], 32)} {pad_end(printable(row['state']), 8)} {pad_end(printable(nullish(row.get('role'), '-')), 18)} "
                f"{n} session{'' if n == 1 else 's'}{'  since ' + printable(row['since']) if T(row.get('since')) else ''}{'  (' + printable(row['why']) + ')' if row.get('why') else ''}")
    latest: dict[str, dict] = {}
    why_missing: dict[str, str] = {}
    shown: dict[str, str] = {}   # address → the key of the row last printed: with --json the whole row, ts included (a heartbeat prints); in text the printed line

    def show(address: str, force: bool = False) -> None:
        row = state_row(address, latest.get(address), clock())
        if latest.get(address) is None and address in why_missing:
            row["why"] = why_missing[address]
        # A program reading --json ages a row by its ts (tab-states.md), so a heartbeat that only advanced ts is a row it needs;
        # text prints neither ts, activity nor the context sample: a row that differs only in them is the same line (line() is the JSON row with --json).
        key = line(row)
        if not force and shown.get(address) == key:
            return
        shown[address] = key
        out(line(row))

    def take(rows_: list) -> None:
        for rec in rows_:
            if not T(rec):
                continue
            r = state_record_of(rec, want)
            if r:
                latest[r["from"]] = r

    def snapshot() -> Any:
        """The newest records on the channel, read into `latest`; the last id, or None on an empty channel."""
        page = call("/api/messages?" + js.search_params([("channel", channel), ("limit", str(STATES_REPLAY)), ("full", "1")]))
        rows_ = page["messages"] if isinstance(dig(page, "messages"), list) else []
        take(rows_)
        return dig(rows_[-1], "id") if rows_ and dig(rows_[-1], "id") not in (UNDEFINED, None) else None
    def asked() -> None:
        for address, said in ask(sorted(want)).items():
            if "error" in said:
                # A failed ask (a fan-out miss when the shared budget is spent) says nothing about the account: the last good
                # record stays and ages out by STATES_STALE_MS in state_row, as on the relay path. The error is the row's
                # only when there is no record at all.
                why_missing[address] = said["error"]
                continue
            # Only a record whose every field the row reads has agentd's shape, as one read from the channel must.
            r = state_record_of({"content": js.stringify(said["record"])}, want)
            if r:
                latest[address] = r
                why_missing.pop(address, None)
            else:
                latest.pop(address, None)
                why_missing[address] = f"{address}'s state record has not the shape agentd writes"
    if ask is not None:
        try:
            asked()
        except Exception as e:  # noqa: BLE001 — the ask's own failure; each account's is a row, this is none of them
            err(f"fabric-ctl: the state op could not be asked ({e})")
            return 3
        for e in expected:
            show(e["address"], True)
        if not args["follow"]:
            return 0 if all(a in latest for a in want) else 1
        while True:
            sleep(STATES_ASK_EVERY_S)
            if moved():
                return 3
            try:
                asked()
            except Exception as e:  # noqa: BLE001
                err(f"fabric-ctl: the state op could not be asked ({e})")
                return 3
            for e in expected:
                show(e["address"])
            if not forever:
                return 0
    try:
        last = snapshot()
    except Exception as e:  # noqa: BLE001 — any failure of the read is the relay's, said as relay_failure says it
        err(f"fabric-ctl: {relay_failure(e, cfg['relay_url'])}")
        return 3
    for e in expected:
        show(e["address"], True)
    if not args["follow"]:
        return 0 if all(a in latest for a in want) else 1
    down = False
    while True:
        if moved():
            return 3
        # Only the relay calls are in the try: an outage is said as one, and
        # nothing a record holds can be mistaken for it.
        w = None
        try:
            if not last:
                last = snapshot()
            if last:
                w = call("/api/wait?" + js.search_params([("channel", channel), ("since_id", last), ("timeout_seconds", "55"), ("limit", "50"), ("full", "1")]))
        except Exception as e:  # noqa: BLE001 — see above
            if not down:
                err(f"fabric-ctl: relay unreachable at {cfg['relay_url']} ({e}) — retrying every 5 s")
                down = True
            # What this side cannot read has grown old all the same: a row past
            # its deadline goes unknown during the outage, not after it.
            for a in expected:
                show(a["address"])
            sleep(5)
            if not forever:
                return 0
            continue
        if down:
            err("fabric-ctl: relay is back")
            down = False
        if dig(w, "warning") == "since_id_not_found":
            last = None
        else:
            rows_ = w["messages"] if isinstance(dig(w, "messages"), list) else []
            for rec in rows_:
                if T(dig(rec, "id")):
                    last = rec["id"]
            take(rows_)
        # Every account, every turn: a record that arrived changes a row, and
        # so does one that has only grown old.
        for e in expected:
            show(e["address"])
        if not last:
            sleep(5)   # an empty channel: nothing to wait after yet
        if not forever:
            return 0


# ── the signing key ─────────────────────────────────────────────────
#
# The operator's signing key, decrypted from this login's own store at the
# moment an action is signed, and never read from the environment: ~/.bashrc
# sourced secrets.env before ADR-038 rule 9, so a synced key sat in every
# shell and subagent of the account, and a reviewer printed its environment
# (key rotated, #95). gpg hands the value to this process on its stdout pipe
# — never argv, never a file — with secret_store.py gpg()'s flags. Each way it
# can fail is its own line, and none of them carries the value.

def _via_hostexec(args: dict, request: dict, target: dict, *, registry: str | None, out: Callable[[str], None], err: Callable[[str], None]) -> int:
    """The signed action sent through hostexec instead of the relay (control/breakglass.py): the row is the one a relay reply makes."""
    from control import breakglass
    try:
        o = breakglass.via_hostexec(request, target, timeout=args["timeout"], registry=registry)
    except breakglass.JournalError as e:
        err(f"fabric-ctl: {e}; nothing sent")
        return 3
    if o.kind in ("refused", "failed"):
        err(f"fabric-ctl: {target['login']}: {'refused by fabric-op: ' if o.kind == 'refused' else ''}{o.detail}")
        return 2 if o.kind == "refused" else 3
    replies = []
    if o.reply is not None:
        replies.append(o.reply)
    if o.detail or o.reply is None:   # a journal line that could not be written is said beside a good row
        err(f"fabric-ctl: {target['login']}: {o.detail}")
    rs = rows([target], replies)
    if args["json"]:
        for r in rs:
            out(js.stringify(r))
    else:
        out(table(args["op"], rs))
    failed = any(dig(r, "data", args["op"], "status") not in ACTION_OK.get(args["op"], []) for r in replies)
    return 1 if not replies or failed else 0


SIGNING_KEY_NAME = "FABRIC_CONTROL_SIGNING_KEY"
DECRYPT_TIMEOUT_S = 30


def store_dir(env: dict[str, str] | None = None, home: str | None = None) -> str:
    """secret_store.py store_dir(), its `or` included: an empty variable is unset."""
    env = os.environ if env is None else env
    home = os.path.expanduser("~") if home is None else home
    return env.get("AGENT_FABRIC_SECRET_STORE") or os.path.join(home, ".local", "share", "agent-fabric", "secrets")


def signing_key(store: str | None = None, run: Callable[..., Any] = subprocess.run) -> dict:
    store = store_dir() if store is None else store
    file = os.path.join(store, "env", f"{SIGNING_KEY_NAME}.gpg")
    try:
        os.stat(store)
    except OSError as e:
        code = _code(e)
        return {"error": f"no secret store at {store} (fabric-secrets store init)" if code == "ENOENT" else f"cannot read the secret store {store} ({code})"}
    if not os.access(file, os.R_OK):
        try:
            os.stat(file)
            code = "EACCES"
        except OSError as e:
            code = _code(e)
        return {"error": f"no {SIGNING_KEY_NAME} in this login's store — fabric-ctl keygen makes it" if code == "ENOENT" else f"cannot read {file} ({code})"}
    cmd = ["gpg", "--batch", "--yes", "--no-tty", "--pinentry-mode", "loopback", "--passphrase", "", "--decrypt", file]
    try:
        r = run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=DECRYPT_TIMEOUT_S, check=False)
    except FileNotFoundError:
        return {"error": "gpg not found; the signing key cannot be decrypted"}
    except subprocess.TimeoutExpired:
        return {"error": f"gpg --decrypt of {SIGNING_KEY_NAME} timed out after {DECRYPT_TIMEOUT_S} s"}
    except OSError as e:
        return {"error": f"gpg --decrypt of {SIGNING_KEY_NAME}: {e.strerror or e}"}
    if r.returncode != 0:
        # gpg's last line names why (no secret key, bad data); its stderr never holds the plaintext.
        lines = (r.stderr or "").strip().split("\n")
        why = lines[-1] or (f"killed by {signal_name(-r.returncode)}" if r.returncode < 0 else f"exit {r.returncode}")
        return {"error": f"gpg --decrypt of {SIGNING_KEY_NAME} failed: {why}"}
    # pass(1)'s layout: the value is the first line.
    key = js.trim((r.stdout or "").split("\n")[0])
    return {"key": key} if key else {"error": f"{SIGNING_KEY_NAME} in this login's store is empty — fabric-ctl keygen --force replaces it"}


def _code(e: OSError) -> str:
    import errno
    return errno.errorcode.get(e.errno or 0, "EIO")


def signal_name(n: int) -> str:
    import signal
    try:
        return signal.Signals(n).name
    except ValueError:
        return str(n)


def keygen(args: dict, *, registry: str | None = None, run: Callable[..., Any] = subprocess.run, who: dict | None = None,
           out: Callable[[str], None] = _out, err: Callable[[str], None] = _err) -> int:
    """The operator's signing key, made once (or rotated): the private half
    goes from this process into the operator's own store on stdin — never
    printed, never a file — and the public half into this host's
    `operator_key` in the registry, to commit like any other change. A key
    already registered is kept unless --force: a rotation invalidates every
    daemon's trust until the registry change is pulled."""
    registry = roots.hosts_registry(empty_is_set=True) if registry is None else registry
    who = gz_whoami() if who is None else who
    with open(registry, encoding="utf-8", errors="replace") as fh:
        reg = js.json_parse(fh.read())
    host = dig(reg, "hosts", who["host"])
    if not T(host) or nullish(dig(host, "operator"), "user") != who["agent"]:
        err(f"fabric-ctl: {who['host']}/{who['agent']} is not this host's operator in the registry; no key made")
        return 2
    if public_key_from(dig(host, "operator_key")) and not args["force"]:
        err("fabric-ctl: this host already has an operator_key; --force to rotate it")
        return 2
    k = generate_operator_key()
    run([os.path.join(FABRIC_ROOT, "bin", "fabric-secrets"), "store", "set", "--managed", "FABRIC_CONTROL_SIGNING_KEY"], input=k["privateKeySpec"],
        text=True, stdout=subprocess.DEVNULL, stderr=None, check=True, timeout=120)
    host["operator_key"] = k["publicKeySpec"]
    with open(registry, "w", encoding="utf-8") as fh:
        fh.write(js.stringify(reg, 2) + "\n")
    out(f"fabric-ctl: signing key made — private half in this login's store (FABRIC_CONTROL_SIGNING_KEY), public half in "
        f"{registry} (operator_key of {who['host']}).")
    # No sync: the key is never written into secrets.env (secrets_sync.py
    # STORE_ONLY); signing decrypts it from the store (review of #96).
    out("  next: commit the registry change; the fleet trusts it once it has pulled that commit.")
    return 0


def cli() -> int:
    try:
        return main()
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001 — the Node's top-level catch: one line, exit 1, never a traceback
        _err(f"fabric-ctl: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(cli())
