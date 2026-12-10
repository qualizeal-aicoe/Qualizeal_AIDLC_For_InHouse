# AI-DLC in three lessons

Three short classes for anyone new to the idea: what AI-DLC is, how it works in the Studio, and why it matters when a
company starts to rely on AI. Each one is a picture that builds as it is narrated, about ninety seconds long. Press
**Play** to hear it, or turn the sound off and step through with **Next** at your own pace. The narration is a
person's voice, recorded line by line. Each lesson is also a video, on [the videos page](../videos.md). Nothing here
needs an install.

<div class="cards trio">
<a class="card" href="#lesson-1-what-ai-dlc-is"><i>Lesson 1</i><b>What AI-DLC is</b><span>Agents do the work of each stage. A person decides at each gate.</span></a>
<a class="card" href="#lesson-2-how-it-works"><i>Lesson 2</i><b>How it works</b><span>One message, a lane, stages, gates, a guard, and a record of all of it.</span></a>
<a class="card" href="#lesson-3-why-it-matters"><i>Lesson 3</i><b>Why it matters</b><span>The step between trying AI and running delivery on it.</span></a>
</div>

## Lesson 1: what AI-DLC is

<section class="lesson" data-lesson data-voice="lesson-1" markdown="1">
<figure class="diagram" aria-label="The stages of delivery, with an agent on each stage and a person at each gate">
<svg viewBox="0 0 960 430" role="img" xmlns="http://www.w3.org/2000/svg">
<title>Six stages from intent to release. An agent works on each stage, a person decides at each gate between them, and every stage leaves evidence.</title>
<defs><marker id="l1a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead"/></marker></defs>
<g data-b="1">
<g class="box"><rect x="16" y="54" width="128" height="62" rx="12"/><text x="80" y="91" class="t">Intent</text></g>
<g class="box"><rect x="174" y="54" width="128" height="62" rx="12"/><text x="238" y="91" class="t">Requirements</text></g>
<g class="box"><rect x="332" y="54" width="128" height="62" rx="12"/><text x="396" y="91" class="t">Design</text></g>
<g class="box"><rect x="490" y="54" width="128" height="62" rx="12"/><text x="554" y="91" class="t">Build</text></g>
<g class="box"><rect x="648" y="54" width="128" height="62" rx="12"/><text x="712" y="91" class="t">Test</text></g>
<g class="box"><rect x="806" y="54" width="128" height="62" rx="12"/><text x="870" y="91" class="t">Release</text></g>
<path class="flow" d="M144,85 L172,85" marker-end="url(#l1a)"/><path class="flow" d="M302,85 L330,85" marker-end="url(#l1a)"/><path class="flow" d="M460,85 L488,85" marker-end="url(#l1a)"/><path class="flow" d="M618,85 L646,85" marker-end="url(#l1a)"/><path class="flow" d="M776,85 L804,85" marker-end="url(#l1a)"/>
</g>
<g data-b="2" data-to="2" class="hand">
<rect x="32" y="130" width="96" height="26" rx="13"/><text x="80" y="148" class="s">by hand</text>
<rect x="190" y="130" width="96" height="26" rx="13"/><text x="238" y="148" class="s">by hand</text>
<rect x="348" y="130" width="96" height="26" rx="13"/><text x="396" y="148" class="s">by hand</text>
<rect x="506" y="130" width="96" height="26" rx="13"/><text x="554" y="148" class="s">by hand</text>
<rect x="664" y="130" width="96" height="26" rx="13"/><text x="712" y="148" class="s">by hand</text>
<rect x="822" y="130" width="96" height="26" rx="13"/><text x="870" y="148" class="s">by hand</text>
<text x="480" y="200" class="s big">People did every step. AI helped a little: a suggestion here, a snippet there.</text>
</g>
<g data-b="3" class="agents">
<rect x="32" y="130" width="96" height="26" rx="13"/><text x="80" y="148" class="s">an agent</text>
<rect x="190" y="130" width="96" height="26" rx="13"/><text x="238" y="148" class="s">an agent</text>
<rect x="348" y="130" width="96" height="26" rx="13"/><text x="396" y="148" class="s">an agent</text>
<rect x="506" y="130" width="96" height="26" rx="13"/><text x="554" y="148" class="s">an agent</text>
<rect x="664" y="130" width="96" height="26" rx="13"/><text x="712" y="148" class="s">an agent</text>
<rect x="822" y="130" width="96" height="26" rx="13"/><text x="870" y="148" class="s">an agent</text>
</g>
<g data-b="4" class="gates">
<path d="M159,71 L173,85 L159,99 L145,85 z"/><path d="M317,71 L331,85 L317,99 L303,85 z"/><path d="M475,71 L489,85 L475,99 L461,85 z"/><path d="M633,71 L647,85 L633,99 L619,85 z"/><path d="M791,71 L805,85 L791,99 L777,85 z"/>
<text x="480" y="32" class="t">A person decides at every gate</text>
</g>
<g data-b="5">
<g class="box"><rect x="16" y="205" width="450" height="72" rx="12" class="stage"/><text x="241" y="236" class="t">Agents</text><text x="241" y="258" class="s">draft · build · test · record</text></g>
<g class="box person"><rect x="494" y="205" width="450" height="72" rx="12"/><text x="719" y="236" class="t">People</text><text x="719" y="258" class="s">set the intent · answer questions · approve</text></g>
</g>
<g data-b="6">
<text x="480" y="308" class="s">Every stage leaves evidence</text>
<g class="box ev"><rect x="16" y="320" width="296" height="60" rx="12"/><text x="164" y="356" class="t">What was asked</text></g>
<g class="box ev"><rect x="332" y="320" width="296" height="60" rx="12"/><text x="480" y="356" class="t">What was done, and checked</text></g>
<g class="box ev"><rect x="648" y="320" width="296" height="60" rx="12"/><text x="796" y="356" class="t">Who approved, and when</text></g>
</g>
<text data-b="7" x="480" y="416" class="t close">The speed of agents. The judgement of people.</text>
</svg>
</figure>

1. Software has always moved through a life cycle. An intent becomes requirements, a design, a build, tests, and a release.
2. For decades, people did every one of those steps by hand. AI helped a little: a suggestion here, a snippet there.
3. AI-DLC, the AI-Driven Development Life Cycle, turns that around. An AI agent does the work of each stage.
4. And a person decides at every gate. Is this requirement right? Is this design sound? Is this ready to merge?
5. So the roles change. Agents draft, build, test and record. People set the intent, answer the questions, and approve.
6. Nothing is taken on trust. Every stage leaves evidence: what was asked, what was done and checked, and who approved.
7. That is AI-DLC: the speed of agents, with a person's judgement at every point that matters.

</section>

## Lesson 2: how it works

<section class="lesson" data-lesson data-voice="lesson-2" markdown="1">
<figure class="diagram" aria-label="A request moves from you to the conductor, through a lane's stages and gates, past the guard, to a record and a pull request">
<svg viewBox="0 0 960 430" role="img" xmlns="http://www.w3.org/2000/svg">
<title>You send one message. The conductor picks a lane. The lane moves in stages with a gate between them. A guard reads every tool call. The run leaves a ledger, a report card and an audit chain, and ends at a pull request that a person merges.</title>
<defs><marker id="l2a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead"/></marker><marker id="l2b" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead2"/></marker></defs>
<g data-b="1" class="box"><rect x="16" y="60" width="124" height="70" rx="12"/><text x="78" y="91" class="t">You</text><text x="78" y="112" class="s">one message</text></g>
<g data-b="2">
<path class="flow" d="M140,95 L178,95" marker-end="url(#l2a)"/>
<g class="box"><rect x="180" y="60" width="160" height="70" rx="12"/><text x="260" y="91" class="t">Conductor</text><text x="260" y="112" class="s">picks the lane</text></g>
<path class="flow" d="M340,95 L382,95" marker-end="url(#l2a)"/>
<g class="box lane"><rect x="384" y="24" width="560" height="160" rx="12"/><text x="664" y="50" class="t">A lane, in stages</text><text x="664" y="70" class="s">Deliver · Test · Build · Architect · and twelve more</text></g>
</g>
<g data-b="3">
<g class="box"><rect x="404" y="92" width="100" height="40" rx="8" class="stage"/><text x="454" y="117" class="s">read</text></g>
<g class="box"><rect x="538" y="92" width="100" height="40" rx="8" class="stage"/><text x="588" y="117" class="s">design</text></g>
<g class="box"><rect x="672" y="92" width="100" height="40" rx="8" class="stage"/><text x="722" y="117" class="s">build</text></g>
<g class="box"><rect x="806" y="92" width="100" height="40" rx="8" class="stage"/><text x="856" y="117" class="s">verify</text></g>
<path class="flow" d="M504,112 L536,112" marker-end="url(#l2a)"/><path class="flow" d="M638,112 L670,112" marker-end="url(#l2a)"/><path class="flow" d="M772,112 L804,112" marker-end="url(#l2a)"/>
</g>
<g data-b="4">
<g class="gates"><path d="M521,99 L534,112 L521,125 L508,112 z"/><path d="M655,99 L668,112 L655,125 L642,112 z"/><path d="M789,99 L802,112 L789,125 L776,112 z"/></g>
<text x="664" y="162" class="s">a gate between stages: Claude stops and asks</text>
<path class="flow slow" d="M521,127 L521,200 L260,200 L260,213" marker-end="url(#l2b)"/>
<g class="box person"><rect x="180" y="215" width="160" height="64" rx="12"/><text x="260" y="243" class="t">Your yes</text><text x="260" y="264" class="s">the work waits for it</text></g>
</g>
<g data-b="5" class="box guard"><rect x="384" y="215" width="560" height="64" rx="12"/><text x="664" y="243" class="t">The guard, on every tool call</text><text x="664" y="264" class="s">deny · ask · allow, by a named rule · keys stay out of the chat</text></g>
<g data-b="6">
<path class="flow slow" d="M470,279 L470,300 L121,300 L121,318" marker-end="url(#l2b)"/><path class="flow slow" d="M520,279 L520,300 L361,300 L361,318" marker-end="url(#l2b)"/><path class="flow slow" d="M601,279 L601,318" marker-end="url(#l2b)"/>
<g class="box ev"><rect x="16" y="320" width="210" height="76" rx="12"/><text x="121" y="351" class="t">Run ledger</text><text x="121" y="373" class="s">stages, gates, tokens, time</text></g>
<g class="box ev"><rect x="256" y="320" width="210" height="76" rx="12"/><text x="361" y="351" class="t">Report card</text><text x="361" y="373" class="s">what ran, what was skipped</text></g>
<g class="box ev"><rect x="496" y="320" width="210" height="76" rx="12"/><text x="601" y="351" class="t">Audit chain</text><text x="601" y="373" class="s">every call, kept in order</text></g>
</g>
<g data-b="7">
<path class="flow" d="M840,279 L840,318" marker-end="url(#l2a)"/>
<g class="box person"><rect x="736" y="320" width="208" height="76" rx="12"/><text x="840" y="346" class="t">Pull request</text><text x="840" y="366" class="s">an agent opens it</text><text x="840" y="383" class="s">a person merges it</text></g>
</g>
</svg>
</figure>

1. You start with one message in Claude: what you want, in your own words, or the key of a Jira story.
2. The conductor reads it and picks a lane. A lane is a way of working for one kind of job: Deliver for a story, Test for test cases, Build for a new agent.
3. A lane moves in stages. In each one an agent does the work: it reads the story, writes the design, builds test-first, and runs the checks.
4. Between stages there is a gate. Claude stops, shows you what it has, and asks. Nothing goes on until you answer.
5. Underneath, a guard reads every tool call before it runs, and denies, asks or allows by a named rule. Keys and secrets stay out of the conversation.
6. Each run leaves a record on your own computer: a ledger of its stages, gates, tokens and time, a report card, and an audit chain of every call.
7. The run ends at a pull request. An agent opens it. A person merges it.

</section>

## Lesson 3: why it matters

<section class="lesson" data-lesson data-voice="lesson-3" markdown="1">
<figure class="diagram" aria-label="Three steps of adopting AI: an assistant, agents, and an AI-driven life cycle">
<svg viewBox="0 0 960 430" role="img" xmlns="http://www.w3.org/2000/svg">
<title>Three steps. An assistant helps one person. Agents do whole tasks but each team has its own rules, and adoption stalls on questions of trust. An AI-driven life cycle is one shared method with a person at every gate, measured quality and repeatable work.</title>
<defs><marker id="l3a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ahead"/></marker></defs>
<g data-b="1" class="box"><rect x="30" y="286" width="280" height="104" rx="12"/><text x="170" y="320" class="t">1 · An assistant</text><text x="170" y="344" class="s">one person, one chat</text><text x="170" y="364" class="s">a faster afternoon</text></g>
<g data-b="2"><path class="flow" d="M310,338 L338,338" marker-end="url(#l3a)"/>
<g class="box"><rect x="340" y="216" width="280" height="174" rx="12"/><text x="480" y="252" class="t">2 · Agents</text><text x="480" y="278" class="s">whole tasks, done fast</text><text x="480" y="298" class="s">every team writes its own rules</text></g></g>
<g data-b="3" data-to="4" class="ask">
<rect x="330" y="46" width="300" height="34" rx="17"/><text x="480" y="68" class="s">Who approved that change?</text>
<rect x="330" y="92" width="300" height="34" rx="17"/><text x="480" y="114" class="s">Where did the key go?</text>
<rect x="330" y="138" width="300" height="34" rx="17"/><text x="480" y="160" class="s">Can we show what was checked?</text>
<text x="480" y="200" class="s big">This is where adoption stalls</text>
</g>
<g data-b="4"><path class="flow" d="M620,300 L648,300" marker-end="url(#l3a)"/>
<g class="box"><rect x="650" y="146" width="280" height="244" rx="12" class="stage"/><text x="790" y="184" class="t">3 · An AI-driven</text><text x="790" y="206" class="t">life cycle</text><text x="790" y="236" class="s">one method every team shares</text><text x="790" y="262" class="s">the same stages</text><text x="790" y="282" class="s">the same gates</text><text x="790" y="302" class="s">the same record</text></g></g>
<g data-b="5" class="box person"><rect x="330" y="46" width="300" height="34" rx="17"/><text x="480" y="68" class="s">A person at every gate</text></g>
<g data-b="6" class="box answer"><rect x="330" y="92" width="300" height="34" rx="17"/><text x="480" y="114" class="s">Quality you can measure</text></g>
<g data-b="7" class="box answer"><rect x="330" y="138" width="300" height="34" rx="17"/><text x="480" y="160" class="s">Repeatable by any team</text></g>
<text data-b="8" x="480" y="420" class="t close">From trying AI to running delivery on it.</text>
</svg>
</figure>

1. Most teams meet AI in three steps. The first is an assistant: one person, one chat, and a faster afternoon.
2. The second is agents that can do whole tasks. The work gets faster, but every team writes its own rules.
3. This is where adoption stalls. Who approved that change? Where did the key go? Can we show a client what was checked?
4. AI-DLC is the third step: one life cycle that every team shares. The same stages, the same gates, the same record.
5. It keeps people accountable. An agent can open a pull request, but only a person can merge it. Every gate is a decision with a name on it.
6. It makes quality something you measure: tests written first, golden questions run on every change, and safety violations held at zero.
7. And it makes the work repeatable. What one team learns becomes a lane that the next team runs on its first day.
8. That is why it matters. It is the difference between trying AI and running delivery on it.

</section>

## Where next

- [See it happen](../index.md#a-real-run-step-by-step): one real run, from a Jira epic to a tested pull request, in six pictures.
- [Watch the videos](../videos.md): the same run recorded, narrated, in four parts.
- [Set it up](quickstart.md): fifteen minutes, most of it downloads.
- [How the Studio works](concepts.md): the same ideas, with every part named.

!!! note "About these lessons"
    The pictures are drawn to explain the idea; they are not recordings. The numbers and names in them are the
    Studio's own: sixteen lanes, a gate between stages, a guard on every tool call. The run they describe is recorded
    in [the videos](../videos.md).
