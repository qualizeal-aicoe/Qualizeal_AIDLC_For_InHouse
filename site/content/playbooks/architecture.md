# An architecture that is checked

The Architect lane takes a problem to an architecture that has been checked, not asserted: requirements with numbers,
options scored against a no-agent baseline on criteria locked before any score exists, spikes whose pass mark cannot
move, diagrams at three levels, an independent review, and a gate. Everything lives in `arch/` in the project.

```text
/qz-aidlc:qz-architect claims triage agent for a mid-size insurer
```

<div class="steps" markdown="1">

### Requirements, with a number in every measure

`arch [init]`, then the problem and its success measure, non-goals, functional requirements with observable
acceptance, and quality scenarios in six parts: security, reliability, cost, performance, observability and human
oversight. Data: its source, quality, classification and our right to use it; every action that cannot be undone.
Anything vague is challenged: the lane asks for the number. The system is classified under the EU AI Act
(`qz aiact init`) and the go-live record started (`qz golive init`), so the client's questions go out this week.

### Options, scored twice, against doing it without an agent

Criteria with weights that add to 100 and anchors for 1, 3 and 5, the knock-outs, and at least three options, one of
them always the no-agent baseline: a fixed workflow with one model call. `arch [lock]` before any score exists. Then
two independent scorings, yours and the feasibility checker's, which never sees yours. If the baseline wins, the lane
says so and builds the simple thing. FRAGILE means a 20% change in one weight flips the winner.

### Spikes with a pass mark set in advance

Each risky assumption gets a spike with its pass or fail criterion and a time-box, hashed when registered so it cannot
move afterwards. A failed spike changes the design, not the criterion. Then the pre-mortem, team skills and gaps, run
cost and latency (MEASURED, ESTIMATED or ASSUMED), operations, dependencies, and a trace from every must-have
requirement to a record, a spike or a component.

### Diagrams at three levels

Enterprise (people, client systems, what we own), system (services, stores, the model plane, controls, the trust
boundary) and workflow (agent steps, tools, the guard, the person's gate). Every box says what it does, every arrow
what travels. `arch [diagrams]` writes `ARCHITECTURE.md` with Mermaid and an animated page per level.

### An independent review, then the gate

The feasibility checker reviews `arch/`, the decision records and `ARCHITECTURE.md`, seeing the files and not the
conversation. Any edit voids the review. `arch [gate, --approver NAME]` passes only when all of the above hold; until
then the architecture is called a proposal, in the file names and in what the lane says.

</div>

## Show it moving

```text
/qz-aidlc:qz-architect motion how a claim is triaged, for the client's architects
```

One reviewed spec becomes a page that plays, a looping GIF, an MP4 and an animated PowerPoint, with the data moving
along the arrows in the direction it travels. The illustrator reviews the result against 25 checks before it is
handed over.
