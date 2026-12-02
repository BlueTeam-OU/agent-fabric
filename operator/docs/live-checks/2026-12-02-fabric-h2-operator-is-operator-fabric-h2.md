# 2026-12-02 — fabric-h2's operator is operator-fabric-h2: coordinator's line proved, op out

**Decides:** ADR-048's A 2026-12-02 (an operator that is also a placed
login has one keys file, the coordinator's line first) and ADR-010
rule 14 (a host of more than one agent has an operator of its own named
`operator-<host id>`) are live on fabric-h2. The coordinator reaches
fabric-h2 as `operator-fabric-h2` with its own key from 10.10.10.2, with
passwordless sudo; `op` is no longer admitted by sshd. The registry change
that names the new operator (this PR) is what the fleet reads from main.

**Who, from where:** the owner ran the root steps from develop-qzapp
(`/run/user/1000/j1216/h2-operator.sh`, fabric-coordinator's j1216).
fabric-coordinator (`user`) made the dry run, the re-key and the
read-back. The provision ran from operator-fabric-h2's checkout of this
branch at 67746a5f1, on top of main 54b843cad, which holds #752.

## Before

- step 11 of new-agent was done: operator-fabric-h2's keyring held its
  signing key (uid `operator-fabric-h2 <01a233dd-…@agents.agent-fabric>`).
- `ssh_host.py provision --dry-run`, run as operator-fabric-h2 without
  root, printed `AllowUsers operator-fabric-h2 fabric-probe-h2` and the
  operator's keys file as two lines, `from="10.10.10.2",restrict` with
  the coordinator's key, then the deck's line forced to `enter-ssh`.
- Control: `fabric-host fabric-h2 check` through this branch's registry
  (`AGENT_FABRIC_HOSTS_REGISTRY`) was refused, `operator-fabric-h2@…:
  Permission denied (publickey)`. `fabric-ssh-hosts check fabric-h2`, run
  on fabric-h2, printed `match`.
- `fabric-ctl keygen --force`, run as operator-fabric-h2 against the
  branch's registry, put the private half in its own store
  (`FABRIC_CONTROL_SIGNING_KEY`, listed by name) and the public half in
  `operator_key` (c65298a52). Its checkout was restored afterwards.

## The run

1. Managed settings installed through op at 54b843cad, `in force`.
2. `/etc/sudoers.d/agent-fabric-operator-fabric-h2`
   (`operator-fabric-h2 ALL=(ALL) NOPASSWD: ALL`, root, 0440); `visudo -c`
   parsed every file OK.
3. `ssh_host.py provision` as root waited for a fresh login of
   operator-fabric-h2 from 10.10.10.2 with key
   `SHA256:1M6QTE3I9ObbSSE05ofRLBihOIMQHFvvOdoVniM8GR8` (the coordinator's);
   the script's own `fabric-host fabric-h2 check` at +30 s was that login.
   `provision exit 0`; host keys untouched.

## After (read back 2026-12-02 ~08:40Z, through the branch's registry)

- `fabric-host fabric-h2 check`: `answers as fabric-h2`.
- `run -- sudo -n true`: ok. `id -un`: `operator-fabric-h2`.
- The drop-in reads `AllowUsers operator-fabric-h2 fabric-probe-h2`;
  `/etc/ssh/authorized_keys/operator-fabric-h2` has 2 lines, read with
  `sudo -n` and the keys cut after their type: first
  `from="10.10.10.2",restrict ssh-ed25519 …`, then
  `command="/usr/local/libexec/agent-fabric/enter-ssh",restrict,pty ssh-ed25519 …`.
  `sshd -T`: `passwordauthentication no`.
- `bin/fabric-secrets store names` as operator-fabric-h2 (~08:52Z, names
  only, no value read): `AGENT_HOST`, `AGENT_LOGIN`,
  `CLAUDE_BRIDGE_AUTH_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN`,
  `CODEX_CHATGPT_ACCESS_TOKEN`, `CODEX_CHATGPT_ACCOUNT_ID`,
  `FABRIC_CONTROL_SIGNING_KEY`, `GH_TOKEN`, `GIT_GPG_PROGRAM`,
  `GIT_SIGNING_KEY`, `GIT_USER_EMAIL`, `GIT_USER_NAME`, `OPENAI_API_KEY`,
  `OPENROUTER_API_KEY`, `SSH_PRIVATE_KEY`, `SSH_PUBLIC_KEY`; and
  `ssh-keygen -lf ~/.ssh/id_ed25519.pub` there gives the coordinator's
  key's fingerprint, `SHA256:1M6QTE3I…`. Whether the API keys are its
  own or copies was not compared.
- `fabric-ssh-hosts check fabric-h2` on fabric-h2: `match`.
- Control: `fabric-host fabric-h2 check` through main's registry (still
  `op`) is refused, `op@192.168.200.79: Permission denied (publickey)`.

## Not verified

- A signed control action from operator-fabric-h2's new `operator_key`:
  every daemon trusts it only after this PR is on main and pulled.
- The deck's line: no deck pane has entered `operator-fabric-h2`, nor
  `fabric-probe-h2` since this re-apply.
- hostexec does not yet pass `IdentitiesOnly` (REQUEST 01a235e6, queued
  as python-dev-01's j285). Read on develop-qzapp the same morning: the
  shell that ran these checks had no `SSH_AUTH_SOCK` and no
  `~/.ssh/config`, and the deck key is not under a default identity
  name, so ssh offered only the coordinator's key, as the proof's
  fingerprint shows. The fleet deck's own agent
  (`/run/user/1000/fabric-deck/agent.sock`, `ssh-add -l`) holds the deck
  key, and the deck server carries that socket: a `fabric-host
  fabric-h2` run from a shell that inherits it offers the deck key
  first and meets the forced `enter-ssh` line. That case was not run.
- op's account, sudoers entry and store are untouched; its retirement is
  a later step.
