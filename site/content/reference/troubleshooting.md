# When something goes wrong

Start with the doctor: `/qz-aidlc:qz-setup doctor` in Claude, or `setup\bootstrap.cmd -CheckOnly` on Windows and
`sh setup/bootstrap.sh --check-only` elsewhere. Every FAIL line has its fix under it, and `doctor-report.json` (beside
the bootstrap) is what to send the AI CoE when something will not pass.

## Installing

| What you see | Why | What to do |
|---|---|---|
| "the guard could not evaluate this call", or every tool call is blocked | uv is missing or not on the PATH | Run the bootstrap again (`-CheckOnly` shows what is missing), then restart Claude Code |
| The marketplace add fails | The laptop cannot reach GitHub | The doctor's network check says whether a company proxy is in the way; a proxy that needs a sign-in takes `gh auth login` and `gh auth setup-git`, or one clone with a sign-in in the browser |
| "invalid peer certificate", "UnknownIssuer", "CERTIFICATE_VERIFY_FAILED" | The company's network re-signs HTTPS | uv: `setx UV_SYSTEM_CERTS true` on Windows (then a new terminal), or `export UV_SYSTEM_CERTS=true` in your shell profile. Python and Claude Code: point `SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS` at the company's root certificate, which IT has |
| WARN: proxy variables set, not in `~/.claude/settings.json` | Background agents would not use the proxy | Copy `HTTPS_PROXY` and `NO_PROXY` into the `env` block of `~/.claude/settings.json` |
| On Windows, `python` opens the Microsoft Store | Windows' app alias | Settings > Apps > Advanced app settings > App execution aliases: turn off python.exe and python3.exe |
| qz tools missing in `/mcp` | The plugin's server did not load | `/reload-plugins`, then the doctor |
| No usage reading under the prompt | It exists only on Pro, Max and Ultra in Claude Code | `/qz-aidlc:qz-setup usage`; on Team, Enterprise and API sign-ins routing goes by the task and says so |

## Running

| What you see | Why | What to do |
|---|---|---|
| A refusal that names a rule, such as `QZ-SH-GIT-PUSH` | The guard's policy | Read the reason in the message. Pushes, pull requests and tracker writes wait for your yes by design |
| "Overrides <id>" asked for on a commit | The change goes against a team decision | Change the code, or, if the team agrees, add `Overrides <id>: <why>` to the commit message |
| A stage stops and asks before going on | Its token budget passed 80%, or its step cap | Say yes to continue, or start a new session in the same folder: the hand-off note carries the run |
| "The pricing workbook is not configured" | The Bid lane needs the SEG workbook | `/plugin` > qz-aidlc > Configure, and set its path |
| A publish says BLOCKED | A secret, a rate or another client's name in a file | It lists each file and why; fix those and publish again |
| A long session lost its thread | The context filled | `.qz/runs/<run>/handoff.md` lets a new session continue where it stopped |

## In a project the Studio created

| What you see | Why | What to do |
|---|---|---|
| The hybrid kit cannot download its models | A company proxy | In `arag.toml`, `embedder = "hash"` under `[dense]` and `reranker = "overlap"` under `[rerank]`, then `uv run -m arag ingest`. Offline it answers less well: ask in the documents' own words |
| An agent starter refuses to start beside a provider key | The gateway's guard: behind the gateway only the gateway holds keys | Remove the provider key from the agent's environment |
| 401 "name a demo user in X-Demo-User" | The HTTP interface on a laptop runs with demo people | Send `X-Demo-User: sam` (or ana, vic); in production set `AGENT_IDENTITY=oidc` |
| 429 with Retry-After | The interface's backpressure: runs at once, the queue, or a person's rate | Wait the seconds it says; the limits are in `agent/policy.py` |
| `npx playwright install` cannot download a browser | A company proxy | `PW_CHANNEL=chrome` (or `msedge`) runs the suite in the browser already installed |
| The hosted console says the desk is not answering | The desk is not running, or does not allow the site | `AGENT_CORS_ORIGINS=https://<owner>.github.io uv run python -m agent.server`, and allow the browser's local-network prompt |
| n8n cannot reach the agent | n8n's protection against calls to private addresses | Add the agent's host to `N8N_SSRF_ALLOWED_HOSTNAMES` |

## Still stuck

Send `doctor-report.json` and the run's `.qz/runs/<run>/handoff.md` to the AI CoE. Neither holds a key: the doctor and
the ledger never record one.
