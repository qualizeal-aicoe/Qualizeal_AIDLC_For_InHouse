# The Refund Desk in CopilotKit

A Next.js page with CopilotKit's chat in front of the desk. The desk speaks AG-UI (`POST /agui`, `agent/agui.py`), the
protocol CopilotKit uses, so nothing in the crew changes for it.

What the page shows:

- the conversation, with every reply as plain text (a document the desk quotes cannot put a link, an image or markup
  on the page);
- for each run, the agents that worked on it (planner → orders, planner → refunds) and its outcome;
- a refund that waits, and who asked for it;
- for an approver who asks what waits, the oldest refund they may answer, as a card with Approve and Decline.

The desk decides who may do what, on every request: an approver only, never the person who asked, and once. The page
decides nothing.

## Run it

Start the desk, then the page:

```
uv run python -m agent.server            # in the project folder: the desk on http://127.0.0.1:8080
cd copilot && npm ci && npm run dev      # the page on http://localhost:3000
```

Sign in as sam (support) and ask for a refund of ORD-1002; switch to ana (approver) and ask what waits; approve it.
The suggestions under the chat ask the same questions.

`npm run build` and `npm start` serve the production build. All three go through `scripts/next.mjs`, which turns off
Next.js's and CopilotKit's usage data; `.npmrc` turns off install scripts, the only one in the tree being a package's
install-time usage report.

## Settings

| Setting | What it does |
|---|---|
| `DESK_URL` | Where the desk listens. The page's server calls it; the browser never does. Default `http://127.0.0.1:8080`. |
| `NEXT_PUBLIC_DESK_IDENTITY` | `demo`: the "Signed in as" list sends a demo user, which the desk accepts only with `AGENT_IDENTITY=demo` and never in production. `bearer`: your sign-in's access token goes as `Authorization: Bearer` (return it from `accessToken()` in `lib/identity.ts`); run the desk with `AGENT_IDENTITY=oidc`. Read when the page is built. |

The route (`app/api/copilotkit/[[...slug]]/route.ts`) forwards only `authorization` and, for demo users,
`x-demo-user`. The page loads and calls its own site only (`next.config.ts`).

## Tests

Story RD-15 (`../tests/qz/RD-15.json`, 10 cases for 5 criteria) is automated in `e2e/desk.spec.ts`, one test per
case, every step with a screenshot and every test recorded:

```
cd copilot && npm ci && npx playwright install chromium && npx playwright test
```

The suite starts everything itself on the offline stub, with a scratch state database: a stand-in knowledge service
whose handbook answer holds Markdown, a link and an image (`e2e/knowledge.mjs`), the desk, and the page. It needs no
key. `PW_CHANNEL=chrome` uses an installed Chrome. The desk's own tests of `POST /agui` are in
`../tests/test_agui.py`.

## Before production

- Use `bearer` identity and set the desk to `AGENT_IDENTITY=oidc`.
- Give the runtime an `identifyUser` from your verified sign-in, so each person's conversations are theirs. Without
  it a conversation's id is what reaches it, and listing conversations is refused.
- Conversations live in the page server's memory (CopilotKit's in-memory runner) and go when it restarts; the desk
  keeps what matters (what waits, who asked, who answered) in its own state database.
