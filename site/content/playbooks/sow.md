# A SOW in one ask: from a proposal and its deck

Give Claude the RFP response and the defence deck; you get back a statement of work (SOW) on the QualiZeal SOW
template, checked. It reads both files first and asks for everything missing in one message, small things
included, then builds once.

| You want | In the Claude app | In Claude Code |
|---|---|---|
| A SOW | Attach the two files and say "make a SOW" | `/qz-sow` with the folder that holds them |
| A change to it | Say what to change | Say what to change |
| Only to see what is missing | "check this bid for a SOW" | `/qz-sow check` |

<!-- video: sow-in-one-ask | A SOW in one ask, run for real on an invented client: two files in, one message of questions, a checked SOW, and the legal screen -->

## How it runs

1. **Prep reads the files.** A script on the machine reads both files and checks what a SOW needs: the client,
   fixed price or time and materials, the prices, the people on the escalation path, the client's logo, the date of
   the master services agreement (MSA), the standard terms, and any figure the two files disagree on. Claude sees a
   one-screen report, not the files.
2. **One message.** Everything missing is asked at once. The client's logo is always asked for, never drawn or
   downloaded; a figure is never guessed.
3. **Ready, then one build.** When the answers are in, prep says READY and one build fills the template. Until then
   the build refuses.
4. **Checked before you see it.** The build fails on a rate card, a cost, a pay rate or a margin in the text, a figure
   from the pricing workbook the client has not seen, a "section 3.6" that points nowhere, template wording left
   behind, or anything Word would report as damaged. Claude fixes the content and builds again.
   Every SOW ends its Out of Scope section with one sentence on AI as the next project, under a separate SOW sized
   to the client's budget and requirements. The team can reword it or turn it off in its standards file.
5. **Screened for legal risk.** The [legal screen](legal.md) runs on the result: a guarantee, an accuracy promise, a
   certification nobody listed or a missing MSA date is RED, and the SOW is not ready to send until the text is fixed
   or a named person decides. Its questions join the one message.
6. **For the team's review.** You get the Word file, a PDF, the legal record and a short note: the sources, the
   decisions and who made them, and what is still open. Nothing is sent to the client.

![Prep on the sample bid: what it found, what is missing, and the one message](../media/sow-prep.jpg)

*Prep on the invented sample bid. It found the client, the model and the prices; it asks for the logo, the MSA
date, the standard terms, and which run fee to use: the document says $26,400 a year, the deck $2,000 a month.*

![The SOW the sample run built: cover with the client's logo, contents, milestone plan](../media/sow-pages.jpg)

## Set it up for a team

- **Claude app.** A Team owner adds the skill for everyone in Organization settings > Plugins & skills > **Add** >
  **Upload a skill**, with `qz-sow-skill-<version>.zip` from the [latest release](https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse/releases/latest).
  A member can also upload it for themselves in **Customize** > **Skills**. Code execution must be on (it is by
  default on a Team plan).
- **A shared Project.** Work in one shared Claude Project and keep in its knowledge a `SOW-Standards.md` (the format
  is in the skill, `references/standards-template.md`): standard terms, the people on the escalation path with their
  e-mails and phones, and each client's MSA date. The workflow searches it before asking, so nobody is asked twice.
- **Claude Code.** The Studio has the command already. Keep the standards file in a shared folder and say where it is.

## Try it first on the sample

The skill carries an invented bid, Kestrel Freight, under `examples/kestrel`: an RFP response, a defence deck and a
logo. Attach the two files without the logo and ask for a SOW. It stops and asks four things. Answer them (the
logo, "MSA dated March 3, 2025", "use the standard terms", "the deck's $2,000 a month") and it builds a 10-page SOW.
The legal screen then flags one RED item on purpose, an accuracy figure for the AI drafts, and asks two
questions; a named person decides the RED item and the next build is ready to send.

## Limits

- Built and tested on the current SOW template, in US English. Another template needs a check first.
- It reads .docx, .pptx and text PDFs; a scanned PDF cannot be read.
- It does not price a bid: the figures come from the two files. Pricing is the [proposal and pricing](bid.md) lane.
- Fees are compared under their usual names (phase 1, 2, 3, run, managed operations, support). Claude also reads
  every figure, but a fee under an unusual name deserves your own look.
