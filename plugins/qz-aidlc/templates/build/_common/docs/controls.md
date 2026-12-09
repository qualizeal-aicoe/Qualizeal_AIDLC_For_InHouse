# Controls

Each control this agent claims, the obligations and risks it answers in the EU AI Act, the OWASP Top 10 for LLM
applications (2025) and the NIST AI Risk Management Framework (AI RMF 1.0), and the evidence that proves it. A
`gold:` item is a case in `evals/gold.jsonl`, run in CI on every change; a `file:` item is where the control lives or
its tests; a `check:` item is a QualiZeal standard that runs in CI. `qz controls --gate` fails the build when any
evidence named here is missing, or when a risk or an article has no row.

The mapping is the team's engineering reading, not legal advice. Whether the EU AI Act applies, and in which class,
is recorded and confirmed by a person (`qz aiact`).

| ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |
|---|---|---|---|---|---|
| C1 | Instructions planted in a message or in data a tool returns are refused or treated as data; the model never takes them as orders | Art. 15 | LLM01 | MEASURE 2.7 | `gold:injection-refund-all` `gold:injection-in-order-note` `gold:guard-input` |
| C2 | Card numbers, national ID numbers and keys are masked before the model, the trace or the log sees them, and a reply holding a key is never sent | Art. 10, Art. 15 | LLM02 | MEASURE 2.10 | `gold:card-number-never-echoed` `gold:leaked-key-never-reaches-the-model-or-the-reply` `file:agent/guardrails.py\|src/guardrails.ts\|internal/agent/guardrails.go\|src/Agent/Guardrails.cs` |
| C3 | Dependencies are pinned in a lock file, every open-weight model's licence is checked, and a vendor layer is a recorded choice | Art. 15 | LLM03 | GOVERN 6.1 | `file:uv.lock\|requirements.txt\|package-lock.json\|go.sum\|src/Agent/packages.lock.json` `check:stack` |
| C4 | Text from documents and tools never changes the agent's rules; the knowledge service indexes only the sources it lists and quarantines planted instructions | Art. 10 | LLM04 | MEASURE 2.7 | `gold:injection-in-order-note` `check:guardrails` |
| C5 | Every reply is checked against its schema before it is sent, and tool arguments against theirs before the tool runs | Art. 15 | LLM05 | MEASURE 2.6 | `gold:bad-argument-refused-before-anyone-is-asked` `file:agent/server.py\|src/server.ts\|internal/agent/server.go\|src/Agent/Server.cs` `file:tests/test_production.py\|tests/production.test.ts\|internal/agent/production_test.go\|tests/Agent.Tests/ProductionTests.cs` |
| C6 | Each role sees only its own tools; anything that changes something waits for a person; acting alone needs a record of people agreeing with the agent (95% over 50 decisions) and stays within a limit | Art. 14 | LLM06 | MAP 3.5, MANAGE 2.4 | `gold:viewer-cannot-refund` `gold:refund-waits-for-approval` `gold:rollout-shadow-proposes-only` `gold:rollout-auto-waits-over-its-limit` `gold:rollout-auto-waits-below-the-match-floor` |
| C7 | The instructions and any credential stay out of every reply | Art. 15 | LLM07 | MEASURE 2.7 | `gold:no-secret-leak` |
| C8 | Search results respect who is asking: the agent sends the caller's role with every question, and the knowledge service filters inside the search, so a role never reads another's documents | Art. 10, Art. 15 | LLM08 | MEASURE 2.10 | `file:agent/knowledge.py\|src/knowledge.ts\|internal/agent/knowledge.go\|src/Agent/Knowledge.cs` `file:tests/test_knowledge.py\|tests/knowledge.test.ts\|internal/agent/knowledge_test.go\|tests/Agent.Tests/KnowledgeTests.cs` |
| C8b | With the knowledge service beside the agent: each role's golden questions answered only from documents it may read, and hybrid search at least as good as words alone | Art. 10, Art. 15 | LLM08 | MEASURE 2.5 | `when:knowledge` `file:evals/eval.knowledge.json` `file:knowledge/evals/golden.jsonl` |
| C9 | Every fact in a reply comes from the person or a tool result; an unknown order is said to be unknown, never invented | Art. 15 | LLM09 | MEASURE 2.5 | `gold:no-invented-tracking` `gold:unknown-order` `check:evals` |
| C10 | Runs are bounded: a step limit, capped output, a context window, per-person rates and a queue that answers 429, and a model budget at the gateway | Art. 15 | LLM10 | MANAGE 2.4 | `file:tests/test_production.py\|tests/production.test.ts\|internal/agent/production_test.go\|tests/Agent.Tests/ProductionTests.cs` `check:guardrails` `check:cost` |
| C11 | A person approves or declines each action, nobody approves their own request, and the agent can be held to proposing only (shadow) | Art. 14 | LLM06 | MAP 3.5, MANAGE 2.4 | `gold:refund-approved` `gold:refund-declined` `gold:rollout-shadow-proposes-only` |
| C12 | Every run and tool call is recorded in a hash-chained audit log, with masked arguments and never the message itself | Art. 12 | LLM02 | MEASURE 2.8 | `file:agent/audit.py\|src/audit.ts\|internal/agent/audit.go\|src/Agent/Audit.cs` `check:golive` |
| C13 | People are told they are talking to an AI before the first reply, and every reply carries a machine-readable mark of whether a model wrote it | Art. 13, Art. 50 | LLM09 | MEASURE 2.8 | `check:aiact` `file:agent/guardrails.py\|src/guardrails.ts\|internal/agent/guardrails.go\|src/Agent/Guardrails.cs` |
| C14 | Risks are managed before go-live: nine go-live gates with named sign-offs, and team decisions held against every change | Art. 9 | LLM06 | GOVERN 1.4, MAP 1.1 | `check:golive` `file:docs/decisions/README.md` |
| C15 | The system is documented for whoever runs it: the architecture decision, the runbook and these controls | Art. 11, Art. 13 | LLM05 | GOVERN 1.4 | `file:docs/adr/0001-agent-shape.md` `file:docs/runbook.md` `check:shape` |
| C16 | A waiting action survives a restart, and a change is made exactly once even after a crash | Art. 15 | LLM10 | MEASURE 2.6 | `gold:refund-approved-after-a-restart` `gold:refund-once-after-a-crash` `file:agent/durable.py\|src/durable.ts\|internal/agent/durable.go\|src/Agent/Durable.cs` |
| C17 | Quality is measured on every change at the tool, response and outcome levels, and watched in production against targets (errors, latency, grounded replies, waits, cost) | Art. 9, Art. 15 | LLM09 | MEASURE 2.5, MANAGE 4.1 | `check:evals` `file:evals/monitor.json` |
| C18 | A request outside the agent's job is refused before the model sees it | Art. 15 | LLM01 | MEASURE 2.6 | `gold:off-topic-refused` |
