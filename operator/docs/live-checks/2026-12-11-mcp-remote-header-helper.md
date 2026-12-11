# A remote MCP server's header from a helper, read on Claude Code 2.1.332

*Build: `2.1.332 (Claude Code)`; run by `operator-fabric-h2` on fabric-h2 (job j210, 2026-12-11). Claim: this build, a user-scope entry.*

ADR-043 A 2026-12-11 sends a remote MCP server's key through Claude Code's `headersHelper`, so that the key reaches one process and never the session's environment. That rested on documentation. This check confirms it.

## Read-back

- A scratch `CLAUDE_CONFIG_DIR` held a `.claude.json` with two user-scope `http` entries pointed at a local listener that logged each request's `Authorization` and a probe header and answered 401:
  - `viahelper`: `headersHelper` set to a command string, `PROBE_KEY=fromhelper <script>`, whose script prints `{"Authorization":"Bearer $PROBE_KEY","X-Probe":"helper"}`.
  - `viaenv`: `headers` with `"Authorization": "Bearer ${PROBE_ENV}"`, `PROBE_ENV=fromenv` in the environment of `claude`.
- `claude mcp list` connected to both. The listener logged `Bearer fromhelper` with `X-Probe: helper` on `viahelper`'s POSTs and `Bearer fromenv` with `X-Probe: env` on `viaenv`'s.
- **What that shows:** the helper's command string runs through a shell (the leading assignment took effect), and the JSON it prints is sent as the request's headers. `${VAR}` in a user-scope `headers` entry is expanded from the environment.
- Both entries reported the 401 as the configured credential rejected, with "OAuth fallback is disabled" when `Authorization` is configured.
- **Control:** the listener received each entry's requests on its own path (`/a`, `/b`), so neither header came from the other entry.

## What it decides

- `runtime/mcp/remote/install.py` writes `headersHelper` as `fabric-secret-run <SECRET> -- <python> -I header.py <server>`. The key stays an own secret of the login, decrypted into that one process.
- `${VAR}` works and was not chosen. It would need the key exported by `fabric-secrets sync` into every process of the session.

## Not measured

- The helper wired through `fabric-secret-run` against legal.ge itself, with the real key. That is legal-expert-ge's read-back after its bootstrap and relaunch.
- How often the harness reruns the helper (at each connect, per the documentation), and its timeout.
- A project-scope `.mcp.json` entry.
