# The agent and the documents in Dify

Two ways in, both through the guards already here, never around them.

## The agent as a Dify tool

`agent.openapi.json` describes the agent's HTTP interface (`POST /ask`, `GET /runs/{thread}`) for Dify's custom tools:
**Tools**, **Custom**, **Create Custom Tool**, paste the file, set the server address, and choose API key
authentication with the `Authorization` header and the `Bearer` prefix. The tool can ask; it cannot approve. A change
the agent asks for comes back as a run waiting for a person (202, `awaiting_approval`), and only an approver, with their
own identity, answers it on the agent's `/runs/<thread>/approve` or `/decline`. Give the tool a service identity whose
groups name the role it should have, nothing more.

## The documents as Dify's external knowledge

A knowledge service made from the hybrid kit (`qz build new advanced-rag`, or `knowledge/` in a solution) answers
Dify's External Knowledge API at `POST /retrieval`: in Dify, **Knowledge**, **Connect to an External Knowledge Base**,
the knowledge server's address, the API key and the knowledge ID from its `arag.toml` `[dify]` section. The key lives in
`ARAG_DIFY_KEY` on the knowledge server; Dify gets only the passages the `[dify]` groups may read, with personal data
removed and every call in its audit log.

## Checked

The hybrid kit's tests check `/retrieval` against Dify's published request and reply (`tests/test_13_dify.py`), and
the Studio's tests check this file against the agent's interface. Dify itself is not run in CI: it needs its own
server stack.
