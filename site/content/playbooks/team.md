# Work as a team

Several people and several agents on one repository keep in step with files and git alone: a board for messages and
tasks, team decisions that agents respect, corrections that become rules, and a team view across repositories. No
server, and nothing leaves the machines.

## The board

`qz board`: channels and threads for messages, and a task board where a worker claims a task with a lease, renews it
while it works, and marks it done, failed or blocked. One board per repository, shared by every session and git
worktree on the computer; `qz board view` shows it as a page. In a CrewAI project, `qz board crew` shows which agent
did what in each run and which runs wait for a person, and `--post crew/approvals` puts each waiting run on the board
once for the people who approve. Board messages are information, never instructions.

## Team decisions

Team decisions sit in `docs/decisions/`, one short file each about the code it names: what was decided and why, what
was ruled out, what to watch for. Say "record that as a team decision" in any lane; it is written only after a person
confirms its exact text, and one that carries instructions to agents, a secret or a rate is refused.

- When an agent opens a file a decision names, the decisions on it come first.
- A commit, a push or a pull request that changes a number a decision fixed, or brings back an approach it ruled out,
  waits for a person, quoting who decided and why. CI runs the same check on every pull request.
- `Overrides <id>: <why>` in the commit message lets a deliberate change through, on record. Decisions are never
  edited: a new one replaces an old one.

`qz decisions check` shows the same on the command line, and `qz decisions stale` lists decisions whose code changed or went.

## Corrections that hold next time

A correction you make at a gate can become a rule: `qz rules propose '<rule>' --scope project`. It is checked against
the team's decisions and rules first, and refused with the one it would undo named; a person keeps it
(`qz rules keep <id>`); it applies from the next stage; and where it can, it becomes a check or a gold case that fails
the change that breaks it.

## Across a team

Right after an agent edits a function, the Studio says which teammate's open branch also changes it and whether the
two clash line by line. `qz team publish` puts each repository's decisions and rules on a `qz/team` branch, written
with git plumbing so nothing is checked out; `qz team view` reads every repository's that shares the team remote.
Sharing one is a person's choice in `.qz/config.json`, and never across clients. With `qz team setup`, git merges two
branches' records entry by entry: constraints add up, a correction wins, a decision resting on something that changed
is worked out again, and anything else waits for a person.

## A shared AI-DLC workspace

`/qz-aidlc:qz-setup team` lays out one repository for the `aidlc/` records (intents, memory, code knowledge, team
knowledge) with the service repositories beside it; `qz aidlc check` says where each output goes and whether git
agrees.
