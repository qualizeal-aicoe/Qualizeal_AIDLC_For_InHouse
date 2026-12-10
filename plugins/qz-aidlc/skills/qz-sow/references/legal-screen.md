# The legal screen

`scripts/legal.py` reads a SOW, a proposal or an RFP answer (.docx, .pdf, .md) with patterns, no model, and prints
one screen. It is a basic screen for contract and AI-law risk, **not legal advice**. What it knows, and the date each
law was last checked, is in `scripts/law-register.json`; past that file's `review_by` date it says so.

| Level | Means | What happens |
|---|---|---|
| RED | a promise or gap that can cost money or break a law | the SOW is not ready to send until the text is fixed or a named person decides |
| AMBER | a question to answer or a term to confirm | asked in the one message; answers recorded with the person's words |
| GREEN | in place | listed in the record |

## What it checks
- **Risky promises (RED):** guarantee, error-free or zero defects, 100% of anything, an AI accuracy figure,
  unlimited liability, penalties or liquidated damages, "time is of the essence", "compliant with". A negation
  ("no guarantee") is not flagged. Service credits, indemnities and exclusivity are AMBER (they belong in the MSA).
- **Claims (RED):** a certification claimed (ISO/IEC 27001, SOC 2, ISO/IEC 42001, CMMI and others) that is not on the
  team's list in its standards file. Naming a standard without a claim ("reviewed against ISO/IEC 42001") is fine.
- **SOW basics:** the MSA named and dated (a placeholder is RED), which document prevails, out of scope, change
  control, payment days and taxes, termination, client duties, acceptance with a review window, pre-existing
  materials staying QualiZeal's; payment days and governing law are compared with the team's positions.
- **Data:** personal data and which agreement covers it, return or deletion at the end, offshore work and the
  transfer, health data without a business associate agreement (RED), card data and PCI DSS scope.
- **AI (when the work includes AI):** EU AI Act Article 5 practices and Annex III areas (RED, a named person records
  the class: `qz aiact` in the Studio), whether the system or its output is used in the EU, human review of AI
  output, a line that AI output can be wrong, who holds the AI provider contract, no training on client data,
  ownership of output, disclosure and marking for people who meet the AI, Texas and Colorado AI laws.

What it does not cover is listed in the register and in every record: the MSA itself and contracts a client sends
us, other US states, sector regulators, export control, employment law and tax among them.

## Decisions
`legal.py FILE --work W --decide ID --by "Name" --said "their words"` records a person's decision in
`W/legal/decisions.json`. It refuses a decision without a person's name, a tool's or an assistant's name, or a
name not on the team's `legal_decider` list when the team keeps one. In the Studio, deciding a RED item asks the
person first (policy rule QZ-ASK-LEGAL). A decision belongs to the exact text it was made on: change the text and
the screen asks again.

## The record
Every run writes `W/legal/legal-review.md`: each finding with its status, each decision in the person's own words,
the register's date, and what the screen covers and does not. It stays inside QualiZeal with the SOW.
