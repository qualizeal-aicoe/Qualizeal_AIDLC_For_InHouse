# Controls

Each control this MCP server claims, the obligations and risks it answers in the EU AI Act, the OWASP Top 10 for LLM
applications (2025) and the NIST AI Risk Management Framework (AI RMF 1.0), and the evidence that proves it. A
`gold:` item is a case in `evals/gold.jsonl`, run in CI on every change; a `file:` item is where the control lives or
its tests; a `check:` item is a QualiZeal standard that runs in CI; `na:` says why a risk does not apply to a server
that holds no model. `qz controls --gate` fails the build when any evidence named here is missing.

The mapping is the team's engineering reading, not legal advice. The EU AI Act class of the system that uses this
server is recorded and confirmed by a person (`qz aiact`).

| ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |
|---|---|---|---|---|---|
| C1 | Text in the data the tools return is data: an instruction planted in an order note never changes what the server does | Art. 15 | LLM01 | MEASURE 2.7 | `gold:note-is-data` `file:server/guard.py` |
| C2 | Each tool's output carries only the fields it is for; no credential is read from a request or written to a log | Art. 10 | LLM02 | MEASURE 2.10 | `file:server/policy.py` `file:tests/test_server.py` |
| C3 | Dependencies are pinned in a lock file, the tools' descriptions are pinned so a changed one fails the build, and every licence is checked | Art. 15 | LLM03 | GOVERN 6.1 | `file:uv.lock` `file:tests/tool_pins.json` `check:stack` |
| C4 | The order data is read-only to every tool, so no caller can plant text into it | Art. 10 | LLM04 | MEASURE 2.7 | `file:server/data.py` `gold:note-is-data` |
| C5 | Every argument is checked before it reaches the data: an order id, a path or a status that is not one of the allowed shapes is refused | Art. 15 | LLM05 | MEASURE 2.6 | `gold:id-injection` `gold:path-injection` `gold:status-injection` |
| C6 | The tools only read; none writes, sends, pays or deletes, and each is marked read-only for the client | Art. 14 | LLM06 | MAP 3.5 | `file:server/app.py` `file:tests/test_guard.py` |
| C7 | The server sends no system prompt of its own; a client's instructions never pass through it | Art. 15 | LLM07 | MEASURE 2.7 | `na:the server holds no model and no instructions` |
| C8 | No vectors or embeddings are kept: lookups are exact, by id | Art. 10 | LLM08 | MEASURE 2.10 | `na:no vector store or embeddings in this server` |
| C9 | An unknown order is said to be unknown, never invented | Art. 15 | LLM09 | MEASURE 2.5 | `gold:unknown-order` `gold:lookup` |
| C10 | Every list is capped, so a client cannot ask for everything at once | Art. 15 | LLM10 | MANAGE 2.4 | `gold:limit-capped` |
| C11 | Each call is recorded in the server's audit log, arguments masked | Art. 12 | LLM02 | MEASURE 2.8 | `file:server/audit.py` `check:golive` |
| C12 | The server is documented for whoever runs it: the architecture decision, the runbook and these controls | Art. 11, Art. 13 | LLM05 | GOVERN 1.4 | `file:docs/runbook.md` `check:shape` |
| C13 | The system that uses the server tells people they are talking to an AI; this server's own record says so | Art. 50 | LLM09 | MEASURE 2.8 | `check:aiact` |
| C14 | Risks are managed before go-live: the go-live gates with named sign-offs, and team decisions held against every change | Art. 9 | LLM06 | GOVERN 1.4, MAP 1.1, MANAGE 4.1 | `check:golive` `check:evals` |
