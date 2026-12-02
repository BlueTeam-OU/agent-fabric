# ADR-009 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — A fresh marker is not a resume

Rule 4 said the launcher resumes the stopped session from the restart
marker. Since `fabric-fresh` (ADR-022 rule 10) the marker can say
`fresh`, and then the launcher starts a new session with no `--resume`;
the blind review of that pull request found this rule still describing
only the upgrade case. The upgrade path is unchanged.

### Amendment 2026-09-30 — Doppler is retired: the stores replace it

Doppler is removed (ADR-038, agent-fabric #69): the signing key lives in the operator's own store.

### Amendment 2026-12-02 — A resume never starts in $HOME

On 2026-12-01, 14 of 31 accounts were restarted by the control plane
and their sessions sat at Claude Code's "do you trust this folder"
prompt for their home directories until the owner answered each one by
hand ("this should not happen again"). Rule 4 said where a resume
comes from, the marker, but not where it starts. The launcher re-ran
`--resume` in its own folder, and a launcher started from a login shell
stands in `$HOME`. python-dev-04 built the fix (#746, #749 and
python-dev-01's #751). A resume now starts in the folder its
transcript last names, else the binding's working copy, else
`~/projects`. A launch that would start in `$HOME` starts in
`~/projects` instead, and a `~/projects` this account does not own
refuses the launch rather than starting where the prompt waits. The
`launch:` line names the folder. Read back live on 2026-12-01
(`harness-restart`) and on 2026-12-02 (the `restart` action, on main
with all three).
