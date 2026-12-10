# A proposal and its pricing

The Bid lane drafts proposal decks, RFP or discovery answers, a SOW and pricing from the SEG workbook. A bid writer
drafts and a solution architect designs, so the conversation stays on decisions. Internal cost, pay rates and margin
never reach a client document: the builders check every client file before it leaves.

!!! tip "Only a SOW, from the RFP response and the defence deck?"
    Use [A SOW in one ask](sow.md): it checks both files, asks for everything missing in one message, then builds once.

```text
/qz-aidlc:qz-bid Northwind, RFP for an agentic customer-support platform, due Friday
```

<div class="steps" markdown="1">

### The brief

The client, the industry, the ask (proposal, RFP response, discovery answers, SOW), the deadline, the audience and
what each stakeholder cares about, the decisions needed, the constraints and the commercial model. An RFP you attach
is read by a sub-agent into a one-page brief.

### The solution

Problem, requirements, architecture, implementation strategy, proof of concept, production path. Weak requirements are
challenged, and the places where AI is not needed are named. Comparable work is described anonymously ("a global
airline"), never by a client's name, and never as reuse: the bid says what we will build for them.

### Pricing

The staffing plan uses the roles exactly as the workbook names them, and every role is offshore unless the client has
asked for an onshore PMO or manager role. `price_run` reports the client totals, the staffing check and a PASS or
REVIEW margin check. Cost, pay rate and margin are never asked for or shown.

### Draft, render, review

The governing message and the slide titles are agreed before drafting; 8 to 12 slides, every title a claim, every
number with its source, speaker notes as the spoken narrative. The deck and the SOW are built, then reviewed for story,
slide build and client voice; any rate card, any rate that is not a priced role's rate, and any internal pricing term
fails the check. A rehearsal plays the most sceptical decision-maker, and every question it asks is answered on a
slide, in a backup slide or in the notes.

### Close

The final deck, SOW and client view of the pricing are sealed; `meeting-prep.md` (internal only) has the stakeholders,
the decisions, the assumptions to validate, the questions to ask and the commitments to avoid.

</div>

!!! warning "The pricing workbook"
    The lane needs the SEG workbook's path: `/plugin` > qz-aidlc > Configure. Without it, it says "The pricing workbook
    is not configured" and prices nothing.
