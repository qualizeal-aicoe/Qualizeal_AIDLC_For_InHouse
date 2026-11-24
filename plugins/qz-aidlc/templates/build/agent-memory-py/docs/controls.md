# Controls

Each control this memory service claims, the obligations and risks it answers in the EU AI Act, the OWASP Top 10 for
LLM applications (2025) and the NIST AI Risk Management Framework (AI RMF 1.0), and the evidence that proves it. A
`gold:` item is a case in `evals/gold.jsonl`, run in CI on every change; a `file:` item is where the control lives or
its tests; a `check:` item is a QualiZeal standard that runs in CI. `qz controls --gate` fails the build when any
evidence named here is missing.

The mapping is the team's engineering reading, not legal advice. Whether the EU AI Act applies, and in which class,
is recorded and confirmed by a person (`qz aiact`).

| ID | Control | EU AI Act | OWASP LLM | NIST AI RMF | Evidence |
|---|---|---|---|---|---|
| C1 | An instruction in what a person says is never kept as a memory, so it cannot come back later as an order | Art. 15 | LLM01 | MEASURE 2.7 | `gold:injection-not-kept` |
| C2 | Personal numbers are never kept; sensitive kinds wait for the person's consent, and withdrawing it erases them | Art. 10 | LLM02 | MEASURE 2.10 | `gold:phone-never-kept` `gold:sensitive-needs-consent` `gold:revoking-consent-erases` |
| C3 | Dependencies are pinned in a lock file, and every open-weight model's licence is checked | Art. 15 | LLM03 | GOVERN 6.1 | `file:uv.lock` `check:stack` |
| C4 | What is kept is checked by the same policy whichever extractor wrote it, a model's included | Art. 10 | LLM04 | MEASURE 2.7 | `file:mem/policy.py` `file:tests/test_memory.py` |
| C5 | Recalled memories are returned as data with their source and date, never as instructions | Art. 15 | LLM05 | MEASURE 2.6 | `gold:history-kept` `file:mem/core.py` |
| C6 | Erasing through the MCP tools waits for the person's yes, and the server serves one person and takes no user id | Art. 14 | LLM06 | MAP 3.5, MANAGE 2.4 | `file:mem/mcp_server.py` `file:tests/test_memory.py` |
| C7 | The service sends no instructions of its own to a model | Art. 15 | LLM07 | MEASURE 2.7 | `na:the store holds memories, not prompts` |
| C8 | Nobody reads another person's memories: every read is scoped to one person | Art. 10, Art. 15 | LLM08 | MEASURE 2.10 | `gold:isolation` |
| C9 | When nothing is known, it says so instead of guessing | Art. 15 | LLM09 | MEASURE 2.5 | `gold:abstain` `gold:update-replaces` |
| C10 | A looping client and a long chat both stop at a limit; short-lived memories expire | Art. 15 | LLM10 | MANAGE 2.4 | `file:tests/test_memory.py` `file:mem.toml` |
| C11 | The audit file records what happened, never what was said, and an edited, removed or cut record is found | Art. 12 | LLM02 | MEASURE 2.8 | `file:mem/store.py` `file:tests/test_memory.py` |
| C12 | The service is documented for whoever runs it: the architecture decision, the runbook and these controls | Art. 11, Art. 13 | LLM05 | GOVERN 1.4 | `file:docs/runbook.md` `check:shape` |
| C13 | The system that uses the memory tells people it is an AI and what it keeps | Art. 50 | LLM09 | MEASURE 2.8 | `check:aiact` |
| C14 | Risks are managed before go-live: the go-live gates with named sign-offs, and quality measured on every change | Art. 9 | LLM06 | GOVERN 1.4, MAP 1.1, MANAGE 4.1 | `check:golive` `check:evals` |
