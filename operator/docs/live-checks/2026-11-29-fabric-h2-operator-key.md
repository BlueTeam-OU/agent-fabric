# fabric-h2's operator gets its own store and signing key (2026-11-29, j1073)

**Measured by:** fabric-coordinator from develop-qzapp, through
`bin/fabric-host fabric-h2 run`, as `op` on fabric-h2.
**Decides:** that fabric-h2's `operator_key` in the hosts registry is the
public half of a key held only in `op`'s own store (ADR-069 A 2026-11-29).

## Before

- `op`'s checkout was at 5e5eb53bc. It had no store, gnupg2 was not
  installed, and `fabric-secrets` and `fabric-whoami` were not on its
  PATH. `sudo -n true` succeeded.
- `/usr/local/bin/fabric-python` was 3.14.9, the fleet's pin.

## Steps

1. **Packages.** `runtime/provisioning/platform/packages.sh almalinux`'s
   list (without `--operator`, so no kitty) was installed with `sudo -n
   dnf` after `epel-release`.
2. **Checkout.** `op`'s checkout was pulled, fast-forward, to bb0d74c2a.
3. **Enrolment.** `python3 tools/fabric/store_enroll.py op --host
   fabric-h2 --born-now`, from the coordinator, gave:
   - agent 01a22669-2548-7963-b348-e7b680d2f946;
   - key A367C7F71187C167FD318FE0AF523446C0B67ECD, made on fabric-h2 and
     certified by the coordinator;
   - store `BlueTeam-OU/fabric-agent-01a22669-…`, seeded through the
     parent.

   This was the first enrolment over the ssh backend on an EL host, and
   it ran with no porting failure. It wrote `operator/identities/keys/`
   into the control plane's root checkout, not the worktree it ran
   from. The files were moved to the branch and merged with #730.
4. **Identity entries.** `fabric-secrets provision identity op --host
   fabric-h2` wrote `AGENT_LOGIN` and `AGENT_HOST`. Nothing else was
   provisioned: no `share`, and no issued API key.
5. **GitHub credential.** `op` made `~/.ssh/id_ed25519`. GitHub's host
   keys from `runtime/provisioning/github-host-keys` went into its
   `known_hosts`.
   - `gh repo deploy-key add … --allow-write` was first refused with
     HTTP 422, "Deploy keys are disabled for this repository", an
     enterprise policy.
   - The owner enabled deploy keys at the enterprise. The key was then
     added, read-write, to op's store repository only.
6. **Writer check.** `fabric-secrets sync` and `fabric-ctl keygen` both
   refused with "agent … is not yet on the fabric's main (lineage.json
   at origin/main)" until #730 merged (f32b179f2). Nothing was written
   by either refusal.
7. **Sync and keygen.** After a pull to f32b179f2, `fabric-secrets sync`
   ran clean. It listed the shared names as missing, by design.
   `fabric-ctl keygen` then answered "signing key made — private half in
   this login's store (FABRIC_CONTROL_SIGNING_KEY), public half in
   operator/runtime/hosts/registry.json (operator_key of fabric-h2)".

## Read-back

`op` ran a script on fabric-h2 that prints verdicts only, never a key.
It decrypted the stored key (`ctl.signing_key()`) and signed a request
with it (`sign.sign_request`). It then verified the signature twice:
against the registry's `operator_key` for fabric-h2, and, as the
control, against a freshly generated, unrelated key.

```text
stored private half signs; registry operator_key verifies: True
control, a fresh unrelated key verifies: False
```

The `operator_key` line in op's checkout and the one committed from
develop-qzapp are the same diff. op's checkout was then reset to clean.

A second run passed in the value committed on the branch instead,
`git show 989622837:operator/runtime/hosts/registry.json` on develop-qzapp
(sha256 of the spec
a70e2716d6df126d…), as an argument. It printed the same two lines:
`True`, then `False` for the control.

## Not measured

- No control daemon has yet accepted an action signed by `op`. The
  daemons trust the key once they pull the registry commit, and no
  action has been sent.
- `op`'s store has no recovery copy. `fabric-secrets store
  recovery-copy` as `op` refused: "paperkey is not installed (…
  almalinux, which has no package: build it by hand)". Until paperkey
  is built on fabric-h2, the key behind fabric-h2's `operator_key` has
  no copy outside that host. A lost host means `keygen --force` on a
  rebuilt one and a new registry commit.
