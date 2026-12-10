# The legal screen: contract and AI-law checks before anything goes out

Every SOW the Studio builds is screened for contract and AI-law risk before the team sees it, and any proposal or
RFP answer can be screened the same way. The screen flags what could cost money or break a law, asks about what it
cannot judge in one message, and records who decided each item. It is a basic screen, not legal advice: a RED item
goes to a named person, and to counsel when in doubt.

| You want | In the Claude app | In Claude Code |
|---|---|---|
| A SOW, screened | "make a SOW" (the screen runs at the end) | `/qz-aidlc:qz-sow` |
| A proposal or RFP answer screened | Attach it and say "screen this for legal risk" | `/qz-aidlc:qz-sow legal <file>` |
| To record a decision | Tell Claude the decision and your name | Approve the `--decide` command the Studio asks about |

## What it looks for

| Level | Means | Examples |
|---|---|---|
| RED | Can cost money or break a law. The SOW is not ready to send until the text is fixed or a named person decides | "we guarantee", "error-free", "100% coverage", an AI accuracy figure, unlimited liability, a penalty, "fully compliant with", a certification nobody listed, the MSA date left as a placeholder, health data with no business associate agreement, an AI use in a high-risk area of the EU AI Act |
| AMBER | A question to answer or a term to confirm | no review window for acceptance, personal data with no agreement named, offshore work with no transfer terms, who reviews AI output, who holds the AI provider contract, whether the AI or its output is used in the EU, disclosure to people who meet the AI |
| GREEN | In place | the MSA named and dated, out of scope, change control, payment terms, our pre-existing materials staying ours |

![The legal screen at the end of the sample SOW's build: one RED item, two AMBER questions, not ready to send](../media/legal-screen.jpg)

*The end of the sample SOW's build, on the invented Kestrel Freight bid. The accuracy figure is RED, so the SOW is
not ready to send; the two AMBER questions join the one message.*

The AI checks run only when the work includes AI. They use the same EU AI Act tables as the Studio's own `qz aiact`
record, and the Texas and Colorado AI laws, India's data protection law and the standards to align with (the
National Institute of Standards and Technology (NIST) AI Risk Management Framework, ISO/IEC 42001 and the OWASP Top
10 for LLM applications).

## Who decides

- **Fix it, or a person decides.** Claude fixes what the text should not say. A RED item that stays is decided by a
  named person; Claude records their name and their own words, never its own. In Claude Code the Studio asks the
  person before a RED decision is recorded.
- **The team's positions, set once.** The standards file gets a "Legal positions" section: the certifications
  QualiZeal holds (with certificate number and expiry), who may decide legal items, the governing law, and whether
  SOWs carry the "reviewed against" line. Any certification not listed there is flagged when a document claims it.
- **A record for every run.** `legal-review.md` lists each finding, its status and each decision in the person's
  words, the date of the law register, and what the screen does not cover. It stays inside QualiZeal.

## What the client sees

When the work includes AI, no RED item is open and the team's positions allow it, the SOW carries one line in its
Work Compliance assumptions: QualiZeal reviewed the engagement against applicable AI laws, including the EU AI Act,
and against recognized AI standards, before signature. It never says "compliant" or "certified", and it adds that
the review is not a certification.

## Laws move, so the register is dated

What the screen knows is in one file, `law-register.json`, with the date each law was last checked, its sources and a
review date. In 2026 alone the EU moved its high-risk AI deadlines and Colorado replaced its AI law, so after the
review date every screen says the register is due and asks you to re-check dates before quoting them.

## Limits

- It screens what QualiZeal writes. It does not review the MSA or a contract a client sends us.
- It reads English .docx, .pdf (with text), .pptx and text files.
- Patterns find words, not meaning: a risk in unusual wording can pass, and a harmless sentence can be flagged. The
  team's review of the SOW still applies.
- It covers the laws the register lists and says which it does not: other US states, sector regulators, export
  control, employment law and tax among them.
