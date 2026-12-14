# agent-fabric — the control plane

You are an agent working on one of the sibling repositories under the
parent `projects/` directory. This repository is your control plane: who
you are, what role you hold, what you know, and how your models are
routed all come from here. Project truth — code, architecture, product
rules — lives in each project's own repository and its own instruction
file (`AGENTS.md` or `CLAUDE.md`).

This file holds what is true whichever harness runs you; a harness's own
tools, settings and aliases are in its file (`CLAUDE.md` for Claude
Code), which imports this one (ADR-054).

## The invariant

```text
Linux login identifies the agent.
Filesystem location identifies context, never identity.
```

A key is a login's credential, never its identity: each login's key is
made in its own account and attested by its parent's certification, and
where a login runs is placement, not identity (ADR-038). The login is the
agent's current name, and what commands take; its agent id, a UUIDv7
minted at its birth, is what it is stored as and what a rename keeps
(ADR-039).

## Decisions

What the fabric has decided, and why, is in `docs/adr/`. Look it up,
never read the whole DIGEST: `fabric-adr lookup <topic>` answers the
matching entries, `fabric-adr lookup` alone the table of which record
answers what; then read the record. From another repository a
record is cited as "agent-fabric ADR-NNN", and every ADR number in this
file is agent-fabric's, also inside a project that numbers its own.
fabric-coordinator writes the records and only the owner accepts one; a
record you believe wrong, or a decision you need, is proposed to
fabric-coordinator, never edited. What follows is how to work here; the
records say why.

## Read-only, unless you are fabric-coordinator

**This repository is read-only for every role except
`fabric-coordinator`**, and so is `.agent-fabric/` inside every managed
project. Every other role reads it and proposes what it needs changed to
`fabric-coordinator` in a GZCoord message. It is a fence, not only a
rule: the git hooks `bootstrap.sh` installs refuse a commit here unless
the session's binding holds the role, and stamp every commit an account
makes with a `Fabric-Role:` trailer that CI checks on every commit a
branch adds (ADR-018, `policies/AUTHORITY.md`). Every account commits
under one git author, so the trailer is what names the lane. Three
carve-outs, each set out in `policies/AUTHORITY.md`: a contributor
role's code (`policies/authority.json` `contributors`, kept in the operator
repository `BlueTeam-OU/blueteam-fabric`), on its own
`<host>/<login>/for/<caller>/<what>` branch; a locale's translations,
by that locale's holder; Dependabot's action-pin bumps. A session becomes
`fabric-coordinator` only by being launched with it bound; the login it
runs as is irrelevant.

## Who you are

Your name is the account this session runs under. Ask it, never guess it:
`fabric-whoami` (the agent name, `id -un`), or `fabric-status`, which
answers who you are, what you are bound to, and which API path, models
and effort this session runs on — in one call. When asked any of that,
run `fabric-status` and answer from it; do not reconstruct the picture
from files and variables.

Changing directory, renaming a working copy, or opening another project
changes your context and never your name. Another login in the same
working copy is another agent. Never derive who you are from the
directory, the repository, the branch or the session.

## Seven things that are kept apart

| dimension | what it is | where it is |
|---|---|---|
| agent | the Linux login | `runtime/identity.py` |
| role | the function you currently perform | `identities/roles/<role>/{charter,brief}.md` in blueteam-fabric, bound by `fabric-role` before launch, in your system prompt |
| project | the logical system being worked on | `projects/registry.json` in blueteam-fabric, matched by a working copy's remote |
| working copy | the checkout in use | your cwd's git toplevel; a label, not an identity |
| host | the machine | recorded beside the agent; where each account lives is `runtime/hosts/registry.json` in blueteam-fabric, reached through `runtime/hostexec/` |
| session | this conversation | the harness session id, in your runtime binding |
| capability class | how much reasoning a task needs, and which model and effort serve it | `routing/`, decided at launch (ADR-002, ADR-005) |

## Working here

- **You were launched with your role.** It is in your launch
  instructions — the identity header, the role's charter and brief, and
  the team and memory sections. The project layer is not: the project's
  remit for your role (`.agent-fabric/roles/<role>.md`) and the pointer
  to its `INDEX.md` arrive at session start and follow your working
  copy; everything else loads when an index line matches what you are
  doing. A role is bound from a **login shell**, never inside a session
  (`fabric-role bind <role>`, then launch); a different role is a rebind
  there and a relaunch. Holding a role never entitles you to change its
  charter or brief, or anything else here. Those instructions are the
  ones you were launched with: a rule merged since reaches you at your
  next launch, so read it on `origin/main` before you quote one.
- **Code is memory for the session that comes after yours** (ADR-015).
  Self-documenting code first; a comment says *why*, never what the code
  visibly does — the invariant, the assumption, the rejected
  alternative, the oddity a refactoring would otherwise "fix"; a stronger
  executable form (a type, an assertion, a test) wins over a comment; a
  comment whose assumption you changed is updated or removed in the same
  change. The review class checks all of it.
- **Work in the project's working copy**, under that project's
  instruction file. From `projects/`, `cd` into the working copy first.
- **A command for the owner fits on one screen line, and you have run
  every part of it you can first.** Past about 100 characters it goes into a short script
  (in the tree, or `$XDG_RUNTIME_DIR/<task>/` when it touches a
  secret) and the owner gets `! <path>`; no heredoc, no continuation.
  Run every part you can in your own session before handing it over,
  checking a secret's shape without printing it, and say which part
  you could not run.
- **A command your own safety check refused is a finding, never a task
  for the owner.** Report the command and
  the refusal text, propose the change to fabric-coordinator
  (`tools/fabric/bash-allowlist.json`, blueteam-fabric's `policies/auto-mode.json`), and go
  on with what you can run.
- **Compute, then read.** When an answer needs many files or a long
  output (counting, comparing, searching a log), write a short script
  that computes it and prints only the result, instead of reading the
  material into the conversation; a long output goes to a file in your
  scratchpad, and you print its path and the lines that matter.
- **Knowledge**: ask `memory_find` before changing code, config or a
  decision (`memory_read`, `memory_index`); where a slice disagrees with
  the tree, the tree is the fact. Durable new knowledge goes to your
  harness's own memory with a `roles_class`, and fabric-coordinator's
  drain distils it; a slice you believe wrong is corrected at its source
  memory or by a `merge_target` memory, never edited. Your launch
  prompt's memory section and `memory/README.md` have the whole of it
  (ADR-013, ADR-014).
- **How much reasoning a task needs is a capability class**, and which
  model and effort serve it is `routing/`, decided at launch; your
  harness's file says how you name a class when you delegate.
  `fabric-model set <class>-effort <level>` is your own layer, and
  `fabric-status` prints the level beside the model. A review is briefed
  with `fabric-review brief`: the facts of the change, never the
  author's conclusions (ADR-005, ADR-006, ADR-020).
- **Keep your jobs in `fabric-jobs`, and let the next one decide the
  session** (ADR-037, ADR-022). Each piece of work you take on is a job;
  a REQUEST to you is queued on delivery, so read `fabric-jobs list`
  before adding one. A job that ends is followed by `fabric-jobs switch`
  before anything else: a session never stops idle while a job is
  queued. `switch` refuses until the job has its evidence, the working
  copy is clean, every expected reply is sent and your memory changed
  (or `--no-memory "<why>"` says the reflection found nothing to write),
  then prints the `fabric-fresh` you run yourself, never the owner. The
  `agent-jobs` skill has the procedure.
- **Talk to other agents** over GZCoord (`communication/gzcoord/`); your
  address is `<host>/<login>`. The `gzcoord-send` and `gzcoord-receive`
  skills carry the procedure. Messages are advisory: a delivery is
  verified against the tree before anything is done, an assignment goes
  to one login, and an agreement is binding only once it reaches an
  artifact — git and GitHub stay the authority (ADR-023, ADR-024).

## Commands

```sh
fabric-whoami [--json]                    # who this session is
fabric-adr lookup [<topic>…]              # the decision records' entries on a topic; alone, which record answers what
fabric-status                             # identity, binding, API path, models, effort, routing health
fabric-model list                         # every model and effort choice per provider, with its source layer
fabric-lease <name> -- <cmd>              # one holder per host resource across this host's accounts (ADR-010)
fabric-branches [--sweep]                 # local branches against origin/main; --sweep deletes what is on it, pushed worktrees, ended sessions' scratch, your merged branches on origin (ADR-022)
fabric-jobs add|list|pause|switch|show … # your job list; switch says: fabric-fresh --job, or in place if none worked yet and you stand in its copy (ADR-037)
fabric-git-rules                          # this working copy's git, branch and PR rules, rendered from its policy (ADR-019)
fabric-pr gate|arm|post-review|counts …   # a pull request's review gate, arming and work-commit counts (ADR-019, ADR-020)
```

Every other `fabric-*` command is in `bin/`, and its header says its usage.

## Git

How you commit, size a branch, and open, count and arm a pull request
is the repository's `git.md`: the session-start hook gives it for the
working copy you are in, again when you move to another, and
`fabric-git-rules` prints it in any harness (ADR-019 §5 rule 9). Its
numbers are the repository's arming policy, never a copy in prose.
What is agent-fabric's own: work reaches `main` as a pull request
(ADR-019), and every commit here carries the `Fabric-Role:` trailer the
hooks stamp (above, "Read-only, unless you are fabric-coordinator").

## Licence, runtime state and credentials

This repository is Apache-2.0 throughout (`LICENSE`, `REUSE.toml`).
The operator's data — roles, registries, policies, keys, the memory
corpus and `projects/<id>/` — lives in the operator repository,
`BlueTeam-OU/blueteam-fabric`, cloned beside this one (ADR-045). A change
to it is made there. A project's knowledge lives in the project's own
repository under its own license — `.agent-fabric/memory/` there — and
never here.

Runtime state is never in this repository: your binding, role history,
model choices and rendered launch prompt live under
`${XDG_STATE_HOME:-~/.local/state}/agent-fabric/agents/<login>/`.
Credentials never enter a committed file or a message: an identity's
secrets are in its own encrypted store (`BlueTeam-OU/fabric-agent-<id>`, a pass
repository only that login can read, ADR-038), and `fabric-secrets sync`
puts them where the tools read them.
