# ADR-054 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-13 — the review engine starts Codex behind the gateway as a session will

§5 rule 7 gains two sentences. The Codex review engine already reaches
ChatGPT through a gateway of its own (ADR-053 rule 3); the owner asked
that it do so "as if we use it as principal harness" — by the session's
launcher path, so a review is also a running check of the route a Codex
session will take — and that the reviewer's gateway-local key stay
different from the main harness's, because "gateway must know in the
long run who is using it". The owner's words, in the coordinator's
session.

### Amendment 2026-12-20 — the session-start hook reads a link only to a tracked regular file of the tree

§5 rule 11 is new: it records what the hook already did since #706 —
give a working copy's `AGENTS.md` when Claude Code would not load it,
beside the role's remit, and never follow a link out of the tree — and
closes the question #706's round-3 review left open (j1097). A link
that stays inside the tree could still reach a file the repository
never shipped: `.env`, `.git/config`, a key kept beside the checkout.
The committed link is the repository's say-so; the target is the
owner's, and reading it would put it in session context. So a followed
link must reach a file git tracks in that working copy, and a git call
that fails or times out refuses it. A file named directly stays read
tracked or not: a project's `AGENTS.md` written before its first commit
is the owner's own text. The same review found that no case pinned the
regular-file check, which is what keeps an in-tree link to a FIFO from
blocking the hook's open until its timeout; the cases arrive with the
code, supplied by python-dev on a `for/` branch.

### Amendment 2026-12-20 — a dispatched subagent gets `AGENTS.md` from a SubagentStart hook; an unresolved binding still gives it

§5 rule 11 gains two sentences. architect-cto-01 found that two cases
were left without a project's rules, and neither said so (OBSERVATION
01a214c0, 2026-11-25, from removing InterWeave's `CLAUDE.md` import):
a subagent the session dispatches, and a session whose binding the
hook could not resolve, where the error path gave only its one
"could not resolve" line. Measured on Claude Code 2.1.332, in a fresh
print-mode session with a user hook on each event: SessionStart ran
once, for the session, and never for a subagent. A SubagentStart
hook's `additionalContext` reached all three dispatch shapes, which
were a writing class in a worktree, the read-only search type and the
review class. That was read from each subagent's transcript. No
subagent transcript held the SessionStart text or an `agent-fabric:`
line, and the parent's held both. Claude Code loads only `CLAUDE.md`
for a subagent, so a project that keeps its rules in `AGENTS.md` alone
gave its workers none of them. The workspace settings
register `session-start.sh` on SubagentStart. In that mode the hook
gives the worker only `AGENTS.md`, never to the review class, which
stays without the project's instruction files (ADR-020 §5 rule 9;
review of #915, F5), and never from a directory outside a repository
(F6). Only git's own "not a git repository" answer is no working
copy: any other git failure is said with its reason, in the context on
the refused-binding path and on stderr on SubagentStart, never read as
silence (F9). It is found from the payload's cwd
without the identity resolver, so a binding refusal cannot cost the
worker the file, and it writes nothing. The code and its cases come
from python-dev on a `for/` branch. A project removes its import only
after a launched session's worker is read back holding the file.

### Amendment 2026-12-22 — the SubagentStart hook is registered at user scope, where every session loads it

Found by a read-back after #915 was distributed (j1615, 2026-12-22,
Claude Code 2.1.332). A print-mode session in a scratch copy under
`~/projects` dispatched a search agent and a review agent. Neither was
given `AGENTS.md`, and the debug log named no SubagentStart hook at
all; the hook, run by hand, returned the file. A session reads project
settings only from its own root's `.claude/`, beside the user and
managed settings. #915 had registered the hook in agent-fabric's
`.claude/settings.json` and in the workspace template, so it reached
only sessions rooted in agent-fabric or in `~/projects` itself, and
no session started in a managed project's copy, InterWeave's included,
whose committed settings carry SessionStart but no SubagentStart.
`runtime/claude-code/user-settings.py` now writes one SubagentStart
entry, `session-start.py` on the pin by its path, found again by that
path under `hooks/`, so an account's own hook of the same name is kept; bootstrap writes it, and a
fabric upgrade runs bootstrap. The two project entries are removed in
the same change: a different command string is not merged by the
harness, and with both a worker would be given `AGENTS.md` twice.
Bootstrap's merge of the workspace settings now drops the fabric's
hook, hook by hook, from the events it names as retired, so the rendered
`~/projects/.claude/settings.json` loses its copy as well. A
managed project registers none of its own for the same reason. The
managed settings were not chosen: they need the host's operator as
root to move, and the start context is a convenience, not a guard
(ADR-043 rule 2).
