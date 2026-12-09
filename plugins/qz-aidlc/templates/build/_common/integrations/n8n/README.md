# The agent behind n8n

`agent.workflow.json` puts two n8n webhooks in front of this agent's HTTP interface, so an n8n workflow (or anything
that can call a webhook) can use the agent:

| Webhook (POST) | Goes to | Body |
|---|---|---|
| `/webhook/__SLUG__-ask` | `POST /ask` | `{"message": "..."}` |
| `/webhook/__SLUG__-answer` | `POST /runs/<thread>/approve` or `/decline` | `{"thread": "<thread_id>", "approve": true}` (anything but `true` declines) |

The workflow holds no key and decides nothing. It passes on who is asking (the `Authorization` header, or `X-Demo-User`
for a demo agent) and the agent's own answer and status code, 202, 401, 403 and 429 included. Every guard stays in the
agent: the input and output filters, the caller's role, the approval gate, the limits and the audit log. A refund the
agent asks for waits until a person who may approve calls the answer webhook (or the agent's API) with their own
identity; an n8n node cannot approve anything for them.

## Use it

1. In n8n: **Workflows**, **Import from file**, choose `agent.workflow.json`. Or on the n8n host:
   `n8n import:workflow --input=agent.workflow.json` then `n8n publish:workflow --id=QzAgentAskFlow01`.
2. In both HTTP Request nodes, change `http://127.0.0.1:8080` to the agent's address.
3. Publish the workflow. Call `/webhook/__SLUG__-ask` with the caller's token in `Authorization`.

n8n keeps no data from successful runs of this workflow (`saveDataSuccessExecution: none`), so people's messages are
not stored in n8n twice; failed runs are kept for debugging. If n8n blocks calls to private addresses
(`N8N_SSRF_PROTECTION_ENABLED=true`), add the agent's host to `N8N_SSRF_ALLOWED_HOSTNAMES`.

## Checked

`evals/eval.workflow.json` sends the gold set's safety and approval cases through these webhooks
(`evals/adapter_http.py`); they must pass as they do when the agent is called directly. The QualiZeal Studio's CI runs
it against a real n8n (2.46.7) for the crew starter: import, publish, a call with no identity answered by the agent's
own 401, then the cases, with each caller's name in the agent's audit log.
