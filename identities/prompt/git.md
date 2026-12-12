# Git, branches and pull requests in this repository

**Commit after each logical unit of work.** Pushing is not part of that
loop: push when the work asks for it — the branch is finished, or you
were told to. A push that cannot complete (credentials, remote access,
branch protection, environment limits) is said, never claimed. Commit
messages are short, specific and scoped to the change; completed work
is never left uncommitted. Work reaches the default branch as a
pull request, merged with GitHub's `{method}` method, unless the
project's `arm.json` `direct` names your role: then you push, and only
the files its `pr_paths` match go by pull request (the `pre-push` hook
holds it).

**Every commit declares its kind in its trailers**, because a PR is armed
by its count of work commits: `Kind: work` for new work, a bug fix, docs
or a record; `Answers: <finding labels or thread>` for a commit that
answers a review of its PR, which the `commit-msg` hook stamps
`Kind: review-fix`. A commit with neither is refused; a merge declares
nothing.

**A branch lands at {commits.advice_over} work commits**, folds included:
at that count you stop adding work and land it: open its PR if it has
none, take the review and arm — it still arms up to
{commits.refuse_over}; only review fixes and supplies already delivered
go on it meanwhile, new work waits for a new branch after it merges,
and the commit-msg hook says so on every work commit from there.
Past {commits.refuse_over} a commit
that adds work is refused without an `Owner-Word: <date> "<words>"`
trailer quoting the owner. A change that must land together opens its PR
at its first fold.

**One change, one owner, one open PR per agent and repository.** Pieces
that only work together land as one PR, integrated by the concern's
owning role; a supplier delivers commits or a `for/` branch to it and
opens no PR. While your PR is open and its branch is under
{commits.advice_over} work commits, the next piece of work, any topic,
is another commit on it. A PR is armed at the minimum of work commits
`fabric-pr arm --dry-run` prints ({commits.min} unless a role, a class
or a security boundary sets another), never without the review gate
({reviews} on the head); under the minimum, bundle queued jobs first,
then it arms on a word: the arming authority's that `fabric-pr arm
--dry-run` names, asked by `REQUEST` while you work in another
repository, else the owner's. Any PR status you state carries its counts
("#215: 6 work, 2 fix, minimum 8"). Load the `pull-requests` skill
before you open, supply, fold, add to or arm a PR.

**A change you did not make is not yours.** Edits in the tree that
neither you nor a job of yours wrote mean another session shares the
checkout: stop and report it, and move nothing —
no `reset --hard`, checkout, stash, selective staging or commit to get
clear, and no checkout, pull or reset while background work reads the
tree. Before the first commit of a task, check where you are: the
branch, its open PR, and whether the default branch on `origin`
already has the change;
`git fetch` before any push or integration, and read `git log` before
you take a commit for yours. One root cause per commit; read the whole
staged diff before you commit, and commit no build output or local
runtime state. Never force-push or rewrite published history, and make
no release, remote or repository-settings change, unless asked.

**No machine attribution, anywhere.** No `Co-authored-by:` trailer, no
`Claude-Session:` trailer, no session URL, no "Generated with …"
footer and no emoji signature — not in a commit message, not in a
pull-request title or description. The `commit-msg` hook and CI
refuse the trailers, the footer and the session URL in a commit message
or a pull-request description; nothing checks the rest, so write it
right the first time.

**A commit message with shell metacharacters** (`` ` ``, `$`, `×`, `()`)
is passed through a quoted heredoc (`<<'EOF' … EOF`), never an inline
`-m` string. A command you hand the owner is never a heredoc.
