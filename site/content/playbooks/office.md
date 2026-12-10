# Decks, plans and status

The Office lane produces the documents delivery runs on, each shaped for the person who reads it: five kinds of deck,
planning and status workbooks, estimates, and status mail and minutes for anyone from a lead to a CEO or a client.

| You want | Type | You get |
|---|---|---|
| A deck for a reader | `/qz-aidlc:qz-office status deck for Thursday's steering committee` | One of five decks (technical architecture, architecture with estimate, demo, pitch, status) built from the plan and status; gaps marked before it builds; no rates in a client deck |
| A plan or status workbook | `/qz-aidlc:qz-office plan workbook for Refund Portal` | WBS, Gantt, team, RAID, status and burndown sheets, within 13 weeks and 6 people; bigger work becomes phases |
| A status mail or minutes | `/qz-aidlc:qz-office status mail to the delivery head` | A draft shaped for its reader, saved as .md and .eml; never sent |
| A deck that gets its decision | `/qz-aidlc:qz-deck CIO, approve a 6-week pilot, 20 minutes` | The storyline first, the built deck, a story and build review, and the hard questions to expect |

## The three decks asked for most

| Deck | Ask | What it is for |
|---|---|---|
| **Pitch** | "a pitch deck for Acme Health's claims team" | Sales: their problem, what we would build, how we would run it, the ask |
| **Project status** | "a status deck for Thursday's steering committee" | Internal or client updates: RAG by dimension, milestones, risks, the decisions needed |
| **Architecture plan** | "an architecture deck for the claims portal, with the estimate" | The shape of the solution, its options, phases and effort in person-days |

Every deck is on the QualiZeal AI CoE template, and its cover names the person who presents it. A client deck never
carries a rate, a cost, a margin or pay: the build refuses it.

**In Claude Code**, the `office` tool builds the deck. **In the Claude app's chat**, the same deck code, template and
icons come with the skill, and Claude builds the deck with code execution (Settings > Capabilities > code execution
on). You get the .pptx to download either way.

## A weekly status, in three asks

1. `/qz-aidlc:qz-office status for Refund Portal` with the week's notes: the plan workbook gets a dated status row.
2. "A status mail to the delivery head and one to the CEO": two drafts, each shaped for its reader, saved as .eml.
3. "A status deck for Thursday's steering committee": built from the workbook; every gap is marked before it builds.

Mail, minutes and look-ups go to agents on a light model; you see one line saying so. Nothing is sent: sending waits
for your yes on the exact file and recipients.
