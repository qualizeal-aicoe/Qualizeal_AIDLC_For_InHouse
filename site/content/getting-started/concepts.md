# How the Studio works

The Studio is two Claude Code plugins and the repository they come from. `qz-aidlc` holds the lanes, the starters,
the tools, the agents and the harness around them; `qz-console` draws the harness at work in a pane beside the
conversation. Everything they write stays in your project folder and in `.qz/` inside it.

<figure class="diagram" aria-label="How a request moves through the Studio">
<svg viewBox="0 0 960 470" role="img" xmlns="http://www.w3.org/2000/svg">
<title>A request goes from you to the conductor, then a lane's stages call tools through the guard; the guard asks you when it must; every call leaves evidence</title>
<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead"/></marker><marker id="ah2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead2"/></marker></defs>
<g class="box"><rect x="20" y="70" width="120" height="70" rx="12"/><text x="80" y="101" class="t">You</text><text x="80" y="121" class="s">one line, or a</text><text x="80" y="135" class="s">lane command</text></g>
<g class="box"><rect x="190" y="70" width="160" height="70" rx="12"/><text x="270" y="101" class="t">Conductor</text><text x="270" y="121" class="s">/qz-aidlc:qz picks the</text><text x="270" y="135" class="s">lane, model and effort</text></g>
<g class="box lane"><rect x="400" y="40" width="250" height="130" rx="12"/><text x="525" y="66" class="t">A lane, in stages</text>
<rect x="418" y="84" width="62" height="34" rx="8" class="stage"/><text x="449" y="106" class="s">intake</text>
<rect x="494" y="84" width="62" height="34" rx="8" class="stage"/><text x="525" y="106" class="s">design</text>
<rect x="570" y="84" width="62" height="34" rx="8" class="stage"/><text x="601" y="106" class="s">build</text>
<text x="525" y="150" class="s">a gate between stages: your yes</text></g>
<g class="box"><rect x="700" y="40" width="240" height="130" rx="12"/><text x="820" y="66" class="t">Tools and agents</text><text x="820" y="92" class="s">55 tools on the qz server</text><text x="820" y="112" class="s">17 agents, each on its model</text><text x="820" y="132" class="s">Jira, GitHub, Confluence</text><text x="820" y="152" class="s">through your connectors</text></g>
<g class="box guard"><rect x="400" y="215" width="540" height="64" rx="12"/><text x="670" y="242" class="t">The guard, on every call</text><text x="670" y="264" class="s">deny · ask · allow by a named rule · risk score · each write made once · secrets redacted</text></g>
<g class="box"><rect x="190" y="215" width="160" height="64" rx="12"/><text x="270" y="242" class="t">Your yes</text><text x="270" y="264" class="s">push, PR, tracker writes</text></g>
<g class="box"><rect x="20" y="215" width="120" height="64" rx="12"/><text x="80" y="242" class="t">Decisions</text><text x="80" y="264" class="s">docs/decisions</text></g>
<g class="box ev"><rect x="20" y="330" width="210" height="110" rx="12"/><text x="125" y="358" class="t">Audit chain</text><text x="125" y="382" class="s">every call, hash-chained;</text><text x="125" y="400" class="s">qz audit proves nothing</text><text x="125" y="418" class="s">was removed or edited</text></g>
<g class="box ev"><rect x="260" y="330" width="210" height="110" rx="12"/><text x="365" y="358" class="t">Run ledger</text><text x="365" y="382" class="s">stage, gates, tokens and</text><text x="365" y="400" class="s">time per stage; the</text><text x="365" y="418" class="s">hand-off note</text></g>
<g class="box ev"><rect x="500" y="330" width="210" height="110" rx="12"/><text x="605" y="358" class="t">Report card</text><text x="605" y="382" class="s">what ran, what waited,</text><text x="605" y="400" class="s">what was skipped and</text><text x="605" y="418" class="s">what to do next</text></g>
<g class="box ev"><rect x="740" y="330" width="200" height="110" rx="12"/><text x="840" y="358" class="t">Project folder</text><text x="840" y="382" class="s">code · docs · ppts</text><text x="840" y="400" class="s">guides · architecture</text><text x="840" y="418" class="s">and index.html</text></g>
<path class="flow" d="M140,105 L188,105" marker-end="url(#ah)"/>
<path class="flow" d="M350,105 L398,105" marker-end="url(#ah)"/>
<path class="flow" d="M650,105 L698,105" marker-end="url(#ah)"/>
<path class="flow" d="M820,170 L820,213" marker-end="url(#ah)"/>
<path class="flow" d="M400,247 L352,247" marker-end="url(#ah)"/>
<path class="flow" d="M140,247 L188,247" marker-end="url(#ah)"/>
<path class="flow" d="M270,215 L270,180 L525,180 L525,172" marker-end="url(#ah)"/>
<path class="flow slow" d="M560,279 L560,305 L125,305 L125,328" marker-end="url(#ah2)"/>
<path class="flow slow" d="M600,279 L600,305 L365,305 L365,328" marker-end="url(#ah2)"/>
<path class="flow slow" d="M640,279 L640,305 L605,305 L605,328" marker-end="url(#ah2)"/>
<path class="flow slow" d="M680,279 L680,305 L840,305 L840,328" marker-end="url(#ah2)"/>
</svg>
<figcaption>A request, from your words to the evidence it leaves. The arrows move in the direction work travels.</figcaption>
</figure>

## Lanes, stages and the conductor

A **lane** is a way of working for one kind of job: [Architect](../playbooks/architecture.md),
[Build](../playbooks/agent-from-starter.md), [Deliver](../playbooks/story-to-pr.md),
[Test](../playbooks/test-lifecycle.md), [Bid](../playbooks/bid.md) and eleven more ([all lanes](../reference/lanes.md)).
Each lane is a page of instructions that loads only when its command is typed, and each moves in **stages** with a
gate where a person decides. `/qz-aidlc:qz` is the **conductor**: it reads what you asked, picks the lane, and says in
one line which model and effort the work suits.

## Starters and kits

A **starter** is a small project that runs on the first day: an agent on LangGraph, the OpenAI Agents SDK, the Claude
Agent SDK, CrewAI, Strands, the Microsoft Agent Framework or Go, a tool server, agent memory, text-to-SQL, a
command-line harness, or a RAG kit. Each has what teams tend to skip: an approval gate, limits in one file, traces,
an offline stub model, a gold set of evaluation cases, CI, a container and a runbook. [The starters](../reference/starters.md).

## The guard

The **guard** sees every tool call before it runs and reads it against the policy: deny, ask or allow, each by a
named rule such as `QZ-SH-GIT-PUSH`. It reads every command on a shell line, not only the first. It refuses a write
already made in this run, scores each call for risk (money, people's data, production, something irreversible,
breadth, who asks) and asks at 6 or more even where no rule would. After a call, it redacts secrets from the output
before the model sees them and flags text that tries to give the model instructions. [The harness](../reference/harness.md).

## The evidence a run leaves

| Record | What it holds | How to read it |
|---|---|---|
| Audit chain, `.qz/audit/` | Every person's turn, every guard decision, every write, hash-chained | `qz audit` verifies nothing was removed or edited |
| Run ledger, `.qz/runs/<run>/ledger.json` | The lane, the stage, the gates, tokens and time per stage | The band above the prompt; the console pane |
| Hand-off note, `.qz/runs/<run>/handoff.md` | Where an unfinished run stopped, in at most about 500 tokens | Read back automatically by the next session in that folder |
| Records | Every file a stage wrote, with its story and what it was built from | `qz records`; a correction marks only what was built on it |
| Report card | What ran, waited, was skipped, and what to do next | `/qz-aidlc:qz-report` |

## Team decisions and rules

A **team decision** is a short file in `docs/decisions/` about the code it names: what was decided and why, what was
ruled out, what to watch for. When an agent opens one of those files, the decisions on it come first; a commit, push
or pull request that goes against one waits for a person, quoting who decided it and why. `Overrides <id>: <why>` in
the commit message lets a deliberate change through, on record. A **rule** is a correction you made at a gate that
should hold next time (`qz rules propose`): it is checked against the team's decisions first, kept only after your
yes, and where it can be, turned into a check or a gold case. [Work as a team](../playbooks/team.md).

## Several agents on one job

Agents that share a repository keep in step through `qz board`: channels and threads for messages, and a task board
where a worker claims a task with a lease, renews it while it works, and marks it done, failed or blocked. In a
CrewAI starter, `qz board crew` shows which agent did what in each run and which runs wait for a person.

## Where your work lives

One folder per project in your workspace (`D:\New_Projects` on Windows when drive D exists, otherwise `New_Projects`
in your home folder), always with the same five folders: `code`, `docs`, `ppts`, `guides` and `architecture`, and an
`index.html` that links everything. Nothing you need exists only in a conversation. Putting work on GitHub is its own
step, after the local copy is saved, and every push and pull request asks first.
