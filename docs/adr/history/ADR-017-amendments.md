# ADR-017 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2027-01-02 — A read-back moves nothing it reads

What changed: §5 gains rule 8. `runtime/openrouter/launch --print`, the
read-back of rule 5 and of new-agent's step 10
(`tools/fabric/provisioning/verify.py`), no longer brings the account's
checkouts current: it fetches and judges as a launch does, refuses what
a launch refuses (a malformed operator pin, an engine that cannot
fast-forward), and says on stderr what a launch would move, but merges
nothing, re-executes nothing, and does not rewrite the
`launch-prompt.md` a live session was stamped with.

Why: the live check of 2026-12-15
(`docs/live-checks/2026-12-15-new-agent-batched-calls-663.md` §3, job
j982) ran step 10 against accountant-ee-blueteam-ou while that login
had a live Claude session. Its two `launch --print` lines fast-forwarded
the account's operator checkout by 19 commits and its project checkout
by 6. `verify.py` said "nothing here changes the account", and the
fabric's git rules say no pull while background work reads the tree.
Reading the launcher (j1533) found the same shape in three places and a
fourth write: `fabric_verdict` runs the operator checkout's
`--ff-only` sync; `keep_fabric_current` fast-forwards the engine and
re-executes; `keep_working_copy_current` fast-forwards the working copy
on its default branch; and the render before the `--print` branch
writes `<state>/launch-prompt.md`, the file `fabric-status` compares
with the running session's digest, so a read-back could make a live
session report its prompt rewritten. All four ran before `print_only`
was consulted. The launcher's frozen contract (ADR-040 §5 rule 3) said
only "Fast-forwards the fabric checkout and the launch working copy
when they are behind", with no exception for `--print`.

Considered and not taken: fixing only `verify.py`'s docstring (it
leaves step 10 moving a live agent's tree); an environment switch for
step 10 alone (every `--print` caller, rule 5's author and
`fabric-resume --print` included, reads the flag as a dry run); a
`--print` that skips the fetch too (it would then report a currency it
had not checked, and a fetch moves no working tree).

Out of the rule: the locale record (`launch-locale.json`, written with
the same answer for the same store, as `launch_locale.py` says) and the
TMPDIR prune, which every launch makes. The launcher's contract header
and `verify.py`'s docstring name what `--print` still writes.

The code is python-dev's entry (`policies/authority.json`): the
contract went to its holder as a REQUEST under j1533. The rule binds
the launcher once that change is on `main`; until then `--print` still
moves checkouts, and a step 10 against a login with a live session is
run only with its owner told.
