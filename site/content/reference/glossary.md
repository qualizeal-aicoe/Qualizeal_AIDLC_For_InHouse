# Glossary

A2A (Agent2Agent)
:   The protocol agents use to call each other. The CrewAI starter serves each of its agents over it.

AI-DLC
:   The AI-Driven Development Life Cycle: the stages from an intent to a released change, with people deciding at
    each gate. The Deliver lane runs AWS's AI-DLC workflow with QualiZeal's conventions on top.

Audit chain
:   `.qz/audit/`: every person's turn, guard decision and write, each record chained to the one before by its hash, so
    `qz audit` proves nothing was removed or edited.

Conductor
:   `/qz-aidlc:qz`: reads what you ask, picks the lane, and says which model and effort the work suits.

Envelope
:   `.qz/autonomy.json`: the questions an unattended run may answer yes to, signed by a person, with an expiry and a cap.

Gate
:   A point in a lane where a person decides before the work goes on: approving requirements, a design, a pull request.

Gold set
:   A project's evaluation cases, each checked at the tool, response and outcome levels, run on every change.

Guard
:   The hook that reads every tool call against the policy before it runs: deny, ask or allow, by a named rule.

Hand-off note
:   `.qz/runs/<run>/handoff.md`: where an unfinished run stopped, read back by the next session in the same folder.

Lane
:   A way of working for one kind of job, in stages: Architect, Build, Deliver, Test, Bid and the others.

Package (test suite)
:   The folder `qz test pack` writes: the story, its criteria, and each case with its steps, evidence, recording and
    script. It opens with no tool.

RAG (retrieval-augmented generation)
:   Answering from documents found for the question, with the source cited. The Studio's kits refuse when the
    documents do not say or the asker may not read them.

Report card
:   The summary of a run: its stages, approvals, tokens per stage, what was skipped and why, and what to do next.

Run ledger
:   `.qz/runs/<run>/ledger.json`: the lane, the stage, the gates, and the tokens and time of each stage.

Starter
:   A small tested project the Build lane creates, with an approval gate, limits, traces, an offline stub, a gold set,
    CI, a container and a runbook.

Stub
:   An offline model with fixed rules, so tests and gold sets run with no key. It proves wiring, not a model.

Team decision
:   A short file in `docs/decisions/` about the code it names; a change that goes against it waits for a person.
