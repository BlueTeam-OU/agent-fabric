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

On 2026-12-01, 14 of 31 accounts' sessions came back from a restart
sitting at Claude Code's workspace-trust prompt for their home
directories, until the owner answered each one by hand ("this should
not happen again"). One of them, web-dev-02, answered a control-plane
`restart` request; what restarted the other 13 was not traced. Rule 4
said where a resume comes from, the marker, but not where it starts.
The launcher ran `--resume` in its own folder, and a launcher started
from a login shell stands in `$HOME`.

python-dev-04's #746 is the launcher's fix (`launch_folder`,
`settle_start_folder`). A resume starts in the folder its transcript
last names. When that folder is gone or not this account's, or no
transcript names one and the launcher stands in `$HOME`, it starts in
the binding's working copy, else `~/projects`. A resume with no
transcript launched from any other folder stays there. A launch that
would start in `$HOME` starts in `~/projects`, and a `~/projects` this
account does not own refuses the launch rather than starting where the
prompt waits. With no absolute `HOME`, or for a help read, the folder
is left as it is. The `launch:` line names the folder the session
starts in. #749 made `fabric-resume` (the `harness-restart` path) read
the transcript's latest folder rather than its first.

Read back live on 2026-12-01 through `harness-restart`, and on
2026-12-02 through the `restart` action. The 12-02 run takes #746's
launcher path, unchanged since the first read-back; it does not read
back #749.
