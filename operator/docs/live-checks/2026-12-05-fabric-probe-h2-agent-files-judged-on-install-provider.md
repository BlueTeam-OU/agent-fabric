# fabric-probe-h2's agent files are judged on the provider they were installed for (j20; #788)

Measured by fabric-coordinator on 2026-12-05 at about 07:40Z, on fabric-h2, as operator-fabric-h2, with the
control-plane checkout fast-forwarded to 061c7009c (#788 and #789 merged) and `fabric-ctl all upgrade fabric`
answering every account `current 061c7009c`, fabric-probe-h2 included (no session running there).

The observation (python-dev-03, REPLY 01a23f24): a plain-shell `fabric-status` on fabric-probe-h2 printed four
`agent files` lines, the code-review one naming a deepseek model, against the managed snapshot.

The source: fabric-probe-h2 was last launched on openrouter, and its agent files were installed for that
provider. `~/.claude/agents/code-review.md` there reads
`model: deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim`, which is what `routing/capabilities.json`
gives code-review on the broker. That model is correct for the provider the file was written for. Before #788,
`fabric-status` judged the files on the provider `api_path()` reads from `ANTHROPIC_BASE_URL`. That is anthropic
in a shell with no launch, so the files looked wrong. Nothing on the account had drifted. The status check
compared the files against the wrong provider.

1. `runtime/hostexec/hostexec fabric-h2 --as fabric-probe-h2 -- fabric-status`: no `agent files` line,
   `routing clean`, `managed in force (fabric-061c7009)`. This closes j20's read-back.
2. `hostexec ... -- grep '^model:' ~/.claude/agents/code-*.md` as fabric-probe-h2: code-review still names the
   deepseek model. The files did not change. The judgement did.
3. `fabric-ctl fabric-probe-h2 drift`: 25 ok, 0 edited, 0 missing. The files the fabric wrote there are intact.

Left as it is: the `capabilities on anthropic` block of the same output resolves each class on the shell's
provider. It prints `code-review claude-opus-5-5 (the agent file)`, which describes how code-review rides on
anthropic, not what the file on disk says. The header names the provider, so the line is not false, but it
reads like a statement about the file. This was sent to python-dev-03 as an observation.

Not measured: a launched openrouter session on fabric-probe-h2 (AGENT_FABRIC_LAUNCH_PROVIDER set). That mode is
covered by `tests/test_fabric_status.py`.
