# Where each SOW section comes from

Find each with `prep.py --work W --find "<words>"`; the words in brackets are good first patterns. When the
document and the deck differ, the person decides (prep asks); the deck is usually the later, agreed version.

| SOW section (content key) | Usually in the proposal / RFP response | Usually in the deck |
|---|---|---|
| Overview (`overview`) | executive summary, our understanding (`understanding|summary|objective`) | the problem and solution slides |
| In scope (`in_scope`) | scope, use cases, solution components (`scope|use case|module|integration`) | solution, scope slides |
| Out of scope (`out_of_scope`) | exclusions, out of scope, future options (`out of scope|exclu|not included|future`) | "what's not included" |
| Approach (`approach`, `approach_heading`) | methodology, quality gates, traceability (`sprint|agile|gate|quality`) | delivery approach slide |
| Phases (`phases`) | phase plan, deliverables (`phase \d|deliverable`) | phase / roadmap slide |
| Milestones (`milestones`) | timeline (`week|month|milestone|go-live`) | timeline slide; read bars from `W/slides/*.json` (x = time, y = row) |
| Team (`team`) | team structure, roles (`role|responsib`) | team slide |
| Resource loading (`loading`) | resource plan, man-months (`man-month|FTE|onshore|offshore`) | resource bars on the team or plan slide |
| Escalation (`escalation`, `escalation_text`) | governance, escalation (`escalat|level i`) | governance slide |
| Commercials (`commercial_model`, `fixed_services`, `fixed_total`) | commercials, pricing (`\$|price|cost|fee`) | cost slide |
| Payment terms (`payment_terms`) | commercial terms (`invoice|billed|payment|net \d+`) | cost slide footnotes |
| Assumptions, dependencies (`assumptions`, `dependencies`) | assumptions, dependencies, client responsibilities | rarely |
| Service levels, security, ownership (`extra_sections`) | SLA, security, IP (`P1|SLA|availability|security|intellectual`) | SLA, security slides |

Leave out, and say so in the team's note: anything the client buys directly (their hosting or licence costs), a person
named on a slide but not in the priced plan, a figure whose meaning is unclear, and every internal figure.
