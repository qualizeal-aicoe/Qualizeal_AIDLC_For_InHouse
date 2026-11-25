# A page for an agent (CopilotKit and AG-UI)

When the front end is an agent's own page (a chat, the steps the agent took, the actions waiting for a person), start
from the crew starter's `copilot/` (`qz build new crewai-a2a`): Next.js with CopilotKit's chat in front of the agent's
AG-UI endpoint, and story RD-15's Playwright suite beside it. What it gets right, and what to keep when you adapt it:

- **The agent speaks AG-UI** (`POST /agui`, Server-Sent Events): `RUN_STARTED`, a `STEP_STARTED`/`STEP_FINISHED`
  pair per agent, a `STATE_SNAPSHOT` with what the page shows beside the chat (agents, outcome, what waits), the reply
  as `TEXT_MESSAGE_*`, `RUN_FINISHED`. The agent's own rules, limits and schema check run first; AG-UI is only how the
  result travels. Python: `agent/agui.py` is about 150 lines and needs no AG-UI package.
- **Only the page's server calls the agent.** CopilotKit's runtime route holds the agent's address
  (`HttpAgent({ url })`); the browser never learns it. Forward an allowlist of headers (`forwardHeaders: { allow:
  ["authorization"] }`), never every header.
- **Who is asking is checked by the agent, every request.** Demo users only where the agent accepts them (never in
  production); otherwise the sign-in's bearer token. The page decides nothing.
- **A person's approval is a frontend tool** (`useHumanInTheLoop`), sent only to someone who may answer it: never to
  the person who asked. The answer comes back as the tool call's result, and the agent applies it with the same rules
  as its approve endpoint (approver only, never your own request, once). Send one approval card per run: CopilotKit
  runs frontend tools one after another, so a second card waits for the first.
- **What waits is the agent's records, not a model's answer.** "What is waiting for my approval?" is answered from
  the state store, deterministically.
- **Replies are text.** Replace the chat's Markdown renderer (`messageView.assistantMessage.markdownRenderer`) with
  plain text, so a document the agent quotes cannot put a link, an image or markup on the page; hide affordances that
  do nothing (the add button with no attachments).
- **The page calls its own site only**: a Content-Security-Policy with `connect-src 'self'` and `img-src 'self' data:`.
- **Prefix your CSS variables** (`--desk-accent`, not `--accent`): CopilotKit sets `--accent`, `--muted` and the like
  inside the chat, and anything of yours drawn there (the approval card) picks up its colours instead. A test that
  checks the Approve button's computed colour catches it.
- **No usage data**: run Next.js through a script that sets `NEXT_TELEMETRY_DISABLED=1`,
  `COPILOTKIT_TELEMETRY_DISABLED=true` and `DO_NOT_TRACK=1`; `ignore-scripts=true` in `.npmrc` stops install-time
  reports; pin every version.
- **Tests**: one Playwright test per approved case, the suite starting the agent (offline stub, scratch state), any
  stand-in service and the built page itself; check the reply's exact text, the steps, the card, a second answer from
  another tab, and that the browser requested nothing from another site.
