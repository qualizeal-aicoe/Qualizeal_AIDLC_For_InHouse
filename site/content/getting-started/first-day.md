# Your first day

What a piece of work looks like from the inside, what the Studio asks you and why, and the habits that keep a day's
work cheap. Read this once after the [quickstart](quickstart.md).

## The shape of a run

Every command starts a **run**: time, tokens and approvals are recorded against it, and everything it writes is filed
in the project folder as it is made.

<div class="steps" markdown="1">

### You say what you want

`/qz-aidlc:qz` and one line, or a lane's own command (`/qz-aidlc:qz-build`, `/qz-aidlc:qz-deliver`, ...). The lane
pages load only when their command is typed, so a session carries only what it uses.

### One line of routing comes first

Before the model answers, one line says which lane, tool and agent fit, the model and effort the work suits, and what
is in hand. Mail, minutes and look-ups go to agents on Haiku; decks, plans and routine code suit Sonnet; features,
refactors and debugging suit Opus; architecture, security, reviews and bids suit Opus at high effort. A plugin cannot
switch your session's model: when the line says `/model opus`, you switch.

### The lane works in stages

Each lane has stages. The Deliver lane, for example: intake, the AI-DLC gates for scope, requirements and design,
building test-first, proving the change, sealing what was approved, the merge request, and the close. Each stage has a
token budget; you are told at 80% and asked before it goes over. A stage that would change something outside your
computer stops and asks. Answer in a word: "yes", "no", or "change X to Y".
You can go back, redo, skip or jump: `qz stage back requirements --why "the scope changed"`.

### Results file themselves

Decks go to `ppts`, reviews, test evidence and report cards to `docs`, decisions and diagrams to `architecture`, code
to `code`. When the run has a story key they go under a folder named for it. Every project has an `index.html` that
links it all.

### The report card closes the run

`/qz-aidlc:qz-report` shows the stages, the approvals, the tokens each stage used, what was skipped and why, and what
to do next.

</div>

!!! tip "When you change your mind mid-run"
    Just say it ("actually, make it 30 days"). Each message during a run is read as an addition, a correction, a
    separate request, a cancel or a progress question; when it is unclear, the agent asks one plain question instead of
    guessing. A correction marks only the work built on what changed to redo, and nothing else.

## When Claude asks for your yes

The guard asks before a push, a pull request, creating a repository, any write to Jira or Confluence, installing a
package, changing your status line or your Git identity, a write outside the project folder, an undo, a goal check and
approving a spec. It also asks when a call scores 6 or more for risk, and names what the call touches: money,
people's data, production, something that cannot be undone. When it blocks something, the message names the rule (for
example `QZ-SH-GIT-PUSH`) and why. A write already made in this run is not asked about again: the guard says it was
done; say "do it again" if you want it twice.

## Three common days

<!-- include: docs/QUICK-GUIDE.md#Three common days -->

## Spend fewer tokens

<!-- include: docs/QUICK-GUIDE.md#Spend fewer tokens -->
