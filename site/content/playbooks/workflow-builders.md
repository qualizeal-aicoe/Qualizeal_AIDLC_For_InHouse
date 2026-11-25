# n8n and Dify

Teams that build in n8n or Dify reach the same agent from there, without the workflow becoming a way around its
guards. Each agent starter ships an n8n workflow and a Dify tool in front of its HTTP interface; the hybrid kit answers
as Dify's external knowledge. The workflow passes on who is asking, and never approves anything.

## n8n: two webhooks in front of the agent

`integrations/n8n/agent.workflow.json` in every agent project: one webhook asks the agent, the other passes an
approver's answer. Import it into n8n (Workflows > Import from file; 2.46.7 is the version CI runs), change
`http://127.0.0.1:8080` in both HTTP Request nodes to the agent's address, and publish. n8n keeps no data from
successful runs of this workflow, so people's messages are not stored twice.

- **Who asks** goes through to the agent from the caller's identity; a call with no identity gets the agent's own
  `401` back through n8n.
- **Approving** still needs an approver identity at the agent: the workflow carries the answer, never the right to
  give it.
- **Tested the same way as the agent.** `evals/eval.workflow.json` sends the gold set's safety and approval cases
  through the workflow's webhooks, and they must pass exactly as they do when the agent is called directly. Its
  `select` sends only the cases a webhook can carry (`tags_any: [safety, gate]`, `inputs: [message, role, approve]`).

The Studio's CI imports and publishes the workflow in a local n8n with the crew starter behind it, then sends those
cases through it: no account, no cloud.

## Dify: a tool, and external knowledge

- **The agent as a Dify tool**: `integrations/dify/agent.openapi.json` describes `POST /ask` and the run lookup for
  Dify's custom tools. It can ask; it cannot approve.
- **The hybrid kit as Dify's external knowledge**: `POST /retrieval` speaks Dify's External Knowledge API (a bearer
  key, `knowledge_id`, `query`, `retrieval_setting` with `top_k` and `score_threshold`), answers with records scored
  0 to 1, and returns Dify's own error codes. The Dify user reads only what its configured groups may read.

```toml
# arag.toml
[dify]
user = "dify"
knowledge_id = "company-documents"
groups = ["all"]
max_top_k = 10
```

The key comes from `ARAG_DIFY_KEY` in the environment, never from a file. Dify needs a server stack of its own, so CI
does not run it: the kit's tests check the API against Dify's published contract.
