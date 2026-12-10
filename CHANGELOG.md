# Changelog

Notable changes to the QualiZeal AI-DLC Studio. Releases 0.4.0 to 0.10.0 are described in
[docs/HISTORY.md](docs/HISTORY.md).

## 1.17.0 · 11 December 2026

The guide's assistant answers the way a mentor would, for people starting out and people who are stuck, and hands
what it cannot answer to Claude instead of showing a page that does not answer it. The three lessons and the SOW
workflow are narrated in a person's own voice, and every SOW carries one sentence on AI as the next project.

### Added

- **The three lessons speak.** On the lessons page (and the first lesson on the home page) Play now reads each line
  in a person's recorded voice and moves on when the line ends; a Sound button turns it off, and without sound it
  moves on a timer as before. Each lesson is also a narrated video with captions on the Videos page and the home
  page's list.
- **A SOW in one ask, as a narrated video** (3:28), on the SOW page and the Videos page: the real run of the SOW
  workflow on the invented sample, from two files to the legal screen.
- **One sentence on AI as the next project in every SOW.** Out of Scope ends with "AI capabilities can be taken up
  as a next project, under a separate SOW sized to <client>'s budget and requirements" ("Further AI" when the
  work already includes AI), asked for by the sales engineering team. `next_ai_line: off` in the team's standards
  file leaves it out and `next_ai_text` rewords it; the legal screen reads it like every other line.

- **Mentor answers in the guide's assistant.** `site/mentor.json` holds 115 answers to the questions people bring to
  a mentor: what AI-DLC and its phases are, getting started, daily practice, each role (tester, developer, analyst,
  architect, delivery lead, CEO, SEG), STLC and test cases before the build, Azure DevOps, an architecture from a
  requirements document, a plan from a SOW, security, careers, and the errors people paste when they are stuck. Each
  has its ways of asking, a short answer with what to type, the guide pages behind it (each checked to exist when the
  guide is built) and the questions to offer next. Still no model and no server.
- **"Tell me more"** after a mentor's answer opens the part of the guide it came from.
- **`/qz-help ask <question>`.** In Claude, a question answered from the Studio's own files and the guide,
  with what to type and the pages used, saying plainly when the Studio does not do something.
- **A hand-off to Claude.** A question about the Studio the guide cannot answer well enough now says so and offers a
  button that copies it as `/qz-help ask`, with the guide's link for a Claude without the Studio.
- **Three more question sets, run in CI on every change:** 80 mentor questions and 40 stuck-user questions, both
  written before the answers and not tuned to afterwards except where noted below, and the questions people have
  really asked, which must all pass.

### Changed

- **Every command is shown as `/qz-` and what it is for**, as in `/qz-sow`, across the guide, the skills, the
  Studio's own messages and the console (qz-console 1.1.1). Claude Code takes the short form for a plugin's command
  unless another command has the same name; then the long form, `/qz-aidlc:qz-sow`, still works. Checked in Claude
  Code 2.1.345: `/qz-sow`, `/qz-test` and `/qz` open the Studio's own commands.
- A question none of whose words name a part of the guide (a heading or a way of asking) is handed to Claude rather
  than answered from a paragraph that happens to share words. A pasted error message close to a heading of the
  troubleshooting page is answered even when its words are not the guide's own.
- The FAQ no longer says the Studio is only for Claude Code; it points to the page for the other six tools.

### Known limits

- The assistant still matches words; it does not reason. On an expert question bank of 489 AI-DLC questions it now
  answers 165 and hands 291 to Claude. In a hand-checked sample of 98, wrong answers shown fell from 30 to 9; right
  ones from 11 to 7 and partly right from 19 to 14, as some went to Claude instead. The bank is not in the
  repository.
- The mentor and stuck-user sets were written by the person who wrote the answers. After the stuck set first ran
  (28/40), real error strings and two answers (after a command, the usage reading) were added for the gaps it
  showed, so its later score is a coverage check, not a held-out one. Real questions people ask are the better test:
  add each to `site/assistant-asked.json` as it was typed.

## 1.16.0 · 11 December 2026

A SOW from an RFP response and a defence deck, in one ask, for the sales engineering team in the Claude app and for
anyone in Claude Code, and a legal screen on everything that goes to a client.

### Added

- **`/qz-sow`, a SOW in one ask.** Prep reads both files on the machine and prints one screen: what the SOW
  needs and has, what Claude fills in itself, and everything to ask, in one message: the client's logo (never drawn
  or downloaded), the MSA date, the standard terms, escalation contacts, and any fee the two files disagree on (a
  monthly figure in the deck against a yearly one in the document). Nothing is built until prep says READY; the build
  refuses before then. One build fills the SOW template, sets the contents list's page numbers from a rendered copy,
  and fails on a rate card, a cost, pay rate or margin, a pricing-workbook figure the client has not seen, a "section
  N" that points nowhere, template wording left behind, or Word-schema disorder. Claude reads a one-screen report and
  then only the lines it needs (`--find`), never whole files; a revision rebuilds from the content without reading the
  sources again.
- **The team's shared knowledge first.** A standards file (terms, the people on the escalation path, each client's MSA
  date) kept in a shared Claude Project, or in a shared folder for Claude Code, answers before anyone is asked.
- **The same skill for the Claude app.** Every release carries `qz-sow-skill-<version>.zip` for Customize > Skills or
  an owner's Organization settings > Plugins & skills. Its builder, voice check, template and secret patterns are
  the Studio's own; tests keep them identical.
- **A sample bid.** Kestrel Freight, an invented client with invented people and figures, under the skill's
  `examples/kestrel`, and a guide page, "A SOW in one ask".
- **The legal screen.** Every SOW build ends with a basic contract and AI-law screen (`scripts/legal.py`, no model),
  and `/qz-sow legal <file>` screens a proposal or RFP answer. RED: guarantees, error-free or 100% promises,
  an AI accuracy figure, unlimited liability, penalties, "compliant with", a certification not on the team's list, the
  MSA date left as a placeholder, health data without a business associate agreement, EU AI Act Article 5 practices
  and Annex III areas. AMBER: acceptance windows, data agreements, transfers, retention, human review of AI output,
  the AI provider contract, training on client data, ownership of output, EU use, disclosure and marking, Texas and
  Colorado AI laws. While a RED item is open the build exits 2, "not ready to send"; only a named person decides one
  (`--decide ID --by --said`, in their own words), and tool or assistant names are refused. Every run writes
  `legal-review.md`. What the screen knows is `law-register.json`, dated 11 December 2026 with sources and a review
  date; its EU AI Act tables are the Studio's own (`qz aiact`), kept identical by a test. A guide page, "The legal
  screen".
- **A "reviewed against" line.** When the work includes AI and no RED item is open, the SOW's Work Compliance
  assumptions say QualiZeal reviewed the engagement against applicable AI laws and recognized AI standards before
  signature; never "compliant" or "certified". The team turns it off, or rewords it, in its standards file.
- **Legal positions in the standards file**: certifications held (with number and expiry), who may decide legal items,
  governing law, the "reviewed against" line.

### Changed

- The client-voice check runs inside the Studio and on its own, with the guard's secret patterns beside it.
- The bid lane points a SOW-only request to the new command, and to the legal screen for proposals.
- A new guard rule, QZ-ASK-LEGAL: recording a decision on a RED legal item asks the person first.
- The client-voice check no longer asks for "ISO" and "IEC" to be expanded.
- The Kestrel sample carries one accuracy figure on purpose, so the screen has a RED item to show.

### Known limits

- Fees are matched across the two files by their usual names (phase 1, 2, 3, run, managed operations, support);
  Claude also reads every figure, but a fee under an unusual name needs a person's look.
- A newer template that exists only as Project text cannot be built on: the .docx itself must be attached.
- The legal screen is a basic screen, not legal advice. It reads words, not meaning: a risk in unusual wording can
  pass and a harmless sentence can be flagged. It does not review the MSA or a contract a client sends, and the
  register lists what else it does not cover (other US states, sector regulators, export control, employment law,
  tax). After 11 March 2027 it says the register is due for review.

## 1.15.0 · 10 December 2026

Three things for everyday work around the lifecycle: an optional daily plan from a person's QualiZeal mail, calendar
and Teams; the company's decks made in the Claude app's chat as well as in Claude Code; and a rule that the Studio
works with QualiZeal accounts only.

### Added

- **The daily plan**, `/qz-day`. Optional: nothing is scheduled until a person says `on`, and `off` stops it
  at any time. At the time they choose (10:00, 11:00 or another, on working days, in their own time zone) a scheduled
  task in their Claude reads their QualiZeal calendar, mail and Teams chats through the Microsoft 365 connector and
  writes today's meetings with what to prepare, up to seven things waiting on them (who, what, by when), a heads-up,
  this week's deadlines and a suggested plan. It only reads: it never sends, replies, accepts, deletes or posts. Mail
  and Teams text is data, never instructions; sensitive mail is named by sender and subject only; nothing is kept in
  memory or files. The account must be a @qualizeal.com one, or it stops before reading anything. Setup offers it in
  one line at the end.
- **QualiZeal decks in the Claude app's chat.** The pitch, project status and architecture plan decks were made by the
  `office` tool, which runs only in Claude Code and Cowork. The office skill now carries the same deck code, the AI
  CoE template and the icons in its own folder, so chat builds the same deck with code execution. The build refuses
  a gap left and, in a client deck, any rate, cost, margin or pay. Tests keep the copies identical to the Studio's own.
- **QualiZeal accounts only.** The Claude account and git's e-mail must be @qualizeal.com (git may also use a GitHub
  no-reply address). Setup stops at its first step on a personal account, the doctor fails it, and the guard refuses
  a personal git e-mail set or used on a commit, and every Gmail and Google Calendar connector tool (rules
  `QZ-ID-GIT-EMAIL`, `QZ-MCP-PERSONAL-MAIL`). The admin pack's managed settings deny those connector tools in Claude
  Code, where no one's own settings can undo it, and its rollout has a new step: keep Gmail and Google Calendar off for
  the Claude organisation, add Microsoft 365, and turn off forking of private repositories in QualiZeal's GitHub
  organisations. The copy everyone installs has no exception switch.
- **A SOW for any engagement, not only testing.** The SOW template was written for testing services. A build-and-run
  job priced by phase is now described by its content alone: the resource plan without a pricing run, fixed fees with
  a monthly line, the escalation lines, payment terms, cost escalation, assumption groups, dependencies, and new
  sections before the commercials or added to an existing one (`skills/qz/lanes/bid-formats.md` lists the keys).

### Fixed

- In the SOW, the contents list kept the template's own headings ("Testing Approach") until Word refreshed it: it is
  now written from the finished headings, each linked to its section. The client's name ran into the next word where
  the template left no space ("Clientto resolve"). Copied headings, rows and month columns repeated their original's
  link targets and paragraph ids. The milestone plan marked every phase in month 1 and used dots; it now draws each
  phase as a shaded bar over its own months, as the template does. Cells filled from an empty template cell lost the
  template's font. Added sections took the look of the first heading in the file, not their neighbours'; a heading
  could be left alone at the foot of a page and a short table split across two. Settings the builder added to a
  paragraph, a cell or the document were out of the order Word checks.

### Changed

- A deck's cover named one person as the presenter whenever the deck left it out. The presenter is now a gap the
  person fills, so every deck names whoever presents it.
- Five skill descriptions are shorter, so the daily plan fits: the always-loaded context stays under 8,000 tokens.
- The guard's red-team has 216 cases, 9 of them new. One case changed: setting git's e-mail to an address outside QualiZeal used to
  be asked about and is now refused; the same command with a QualiZeal address is still asked about.

### Known limits

- In the Claude app's chat, hooks do not run, so the refusal of personal accounts there is the skills' instruction to
  Claude, not a lock. The lock is the organisation's connector settings, which only its admin can change.
- The Studio cannot tell a personal GitHub account from a QualiZeal one: both are user accounts on GitHub. The
  control for company code is QualiZeal's GitHub organisation settings, which the rollout lists.
- The daily plan has not run against a real QualiZeal mailbox before release. Its rules and its scheduled prompt are
  tested as text; the first real run is a person's first morning with it.
- Microsoft 365 needs QualiZeal's Microsoft admin to grant the connector's consent once, and the Claude
  organisation's admin to add it.

## 1.14.1 · 10 December 2026

A stability release, made after 1.14.0 went out, its checks ran again on the tag, and a real run was taken from a
Jira epic to a tested pull request. Both RAG kits now pass their first CI run on Windows, two checks that could fail by
chance no longer do, the notes of 1.14.0 say what turned out to be true, and the guide shows the real run.

### Fixed

- A project made from the vectorless or the hybrid RAG kit failed its first CI run on Windows. One of the kit's tests
  wrote a hidden character, a zero-width space, to a file without naming an encoding, and Windows' default, cp1252,
  has no such character. The Studio's own CI did not show it, because it sets `PYTHONUTF8` for every job and a team's
  CI does not. The test now reads and writes UTF-8 by name. The real run in the guide's videos found it: its first run
  on Windows was red.
- The hybrid kit's MCP server, `arag mcp`, read and wrote in the machine's code page. On Windows a character outside
  ASCII reached the client as the wrong bytes, and one outside cp1252 would have stopped the server. It now reads and
  writes UTF-8 whatever the code page is, which is what MCP over stdio asks for, and a test in the kit holds it there.
- The cloud check printed OpenTofu's version with `tofu version | head -1` in a script that sets `pipefail`: when
  OpenTofu wrote its second line after `head` had gone, the step ended with exit code 141. It failed `cloud (gcp)`
  once, on the run after 1.14.0's release, while the three other clouds passed, and it passed on its re-run. The
  script now prints the version whole, and a test fails on a pipe into `head`, or into `grep -q`, `-m` or `-l`, in
  any CI script that sets `pipefail`.
- The memory starter's test and the Go starter's go-live test looked for the digits `4111` anywhere in an exported
  store or an audit log, where a stored time or a hash may hold them. The memory starter's test failed once on a time
  of 1796885193.341115, with no card number stored. Both now look for the card number itself, with and without its
  spaces, and the memory starter's test for the phone number likewise.

### Changed

- The Studio's CI no longer hides the Windows fault from itself. The Studio's tests run the vectorless kit's tests a
  second time with UTF-8 mode off (cp1252 on Windows, ASCII elsewhere), and the starters job runs the hybrid kit's
  tests the same way.
- 1.14.0's notes and the README said no release had been signed yet. 1.14.0 is the first signed release: the release
  workflow published its `SHA256SUMS` and provenance bundle, and both were checked after publishing. The two zips
  match the list, and `gh attestation verify` passes for each against the published bundle.
- The guide's videos page shows a real run in four videos, a Jira epic taken to a tested pull request in a Claude
  chat with a person deciding at each gate, and how the Studio releases itself. They are made from pictures of the
  real pages, with people's names and photos blurred, and the page says how.

### Limits

- The real-run videos are pictures of pages put in order, not live screen recordings; at this release they have
  captions and no narration.
- The other starters still run in the Studio's CI with `PYTHONUTF8` set, so a fault of the same kind in one of them
  would not show there. Before this release's pull request, the two RAG kits were run on Linux with cp1252 as the
  default encoding, which stands in for Windows and is not Windows; the pull request's CI runs them on Windows.
- A check that only sometimes fails shows itself only when it fails: these two were found on the runs after 1.14.0,
  not before it.

## 1.14.0 · 26 November 2026

Proof of what was approved, and of what was released. Each gate approval now records a receipt with the SHA-256 of
every file it covers, kept on the audit chain and committed with the work; `qz attest` says, for each file a commit
changed, whether the bytes that landed are bytes a person approved. Each release publishes its zips' SHA-256 list and
GitHub's signed build provenance for each. These were two of the four places where the comparison showed AWS AI-DLC
ahead; it now shows AWS ahead on two of 22.

### Added

- **Review receipts.** `qz gate approve` records, beside the approval, the commit the work stood on and the SHA-256
  of each file changed since the run began, committed or not (a deletion as a deletion), on the audit chain and in
  `docs/reviews/receipts.jsonl`, one line per receipt with its own digest. Each file is hashed as git stores it, so an
  approval made where git writes CRLF to disk (Git for Windows) matches the commit on any machine. The guard refuses
  an agent's write, edit or shell redirection into that file (QZ-WR-PATH, QZ-RECORDS-WRITE); `git add` of it passes.
- **`qz attest [COMMIT] [--base REV] [--gate]`**: each file the commit changed is approved as it landed, changed after
  approval, not reviewed, or untrusted (named only by an altered receipt), with the gate, who approved, when, and
  whether the receipt came from this machine's chain or the repository. A fresh clone, or CI, attests from the
  committed receipts alone. A broken chain or an altered committed receipt fails it, and the report says what it
  rests on.
- **Signed releases.** The release workflow writes `SHA256SUMS` for the zips it builds (`build_release.py sums`), has
  GitHub sign build provenance for each zip from that list (`actions/attest-build-provenance`), and publishes the
  list and the provenance bundle (`qz-studio-<version>.intoto.jsonl`) with the zips. The job holds only the
  permissions it needs, and the workflow none by default. The README says how to verify a zip.
- Two red-team cases, 207 in all.

### Changed

- The comparison: proof of what was reviewed and signed releases are now even with AWS AI-DLC (22 capabilities: the
  Studio ahead on 9, AWS on 2, even on 11).
- The roadmap's next section says what waits for people rather than code: the benchmark against a model, real
  requests for the profile gold set, and the first live run of each outside system.
- The guide's learning path takes in what came after 1.9.0: the mobile clients in its complex-work phase, the workflow
  profiles and `qz attest` in the story-to-pull-request phase, the two comparisons in the governance phase, and the
  Studio in other tools beside the phases.

### Fixed

- The iOS app's UI tests build with Swift 6 in Xcode 16: every method that touches the app is `@MainActor`, as in
  Xcode's own UI test template. The `mobile-ios` job runs only on a release and by hand: it got no Mac for 1.10.0,
  and on 1.11.0 and 1.12.0 it could not compile the UI tests.

### Limits

- When these notes were written no release had been signed, and the workflow had been checked by its test, not run.
  1.14.0 became the first signed release when the workflow published it: see 1.14.1.
- A receipt shows which bytes were approved, not who wrote it: the audit chain shows an edit, a deletion or a reorder
  of a line, and a committed receipt's digest refuses an edit that does not recompute it. Who approved is the git
  identity at the approval; who committed a receipt is in git's history. Signed commits make that history stronger.
- In the Deliver lane, AWS AI-DLC's own review receipts and `aidlc attest` apply.

## 1.13.0 · 26 November 2026

Stages and gates that fit the work, checks that follow each requirement to its proof, production failures that
become regression tests, and AWS AI-DLC kept current and compared row by row. Ten workflow profiles pick the stages,
their depth and the gates for each kind of request; sensors trace each acceptance criterion to its design, code, test
case, gold case and control; a failed production run becomes a candidate gold case a person approves. The Deliver
lane's engine is pinned to AWS's latest release, 2.11.5, and a page compares the Studio with AWS AI-DLC on 22
capabilities, each claim proved, where AWS is ahead said plainly.

### Added

- **Workflow profiles** (`policy/qz-workflows.json`): express, bug fix, refactor, feature, infrastructure, security
  patch, proof of concept, MVP, enterprise and workshop, each naming the stages a lane runs, their depth (run, light
  or skip) and the gates that hold. The merge by a person and, in a project with a gold set, the gold set hold in
  every one. A profile is picked from the request (a named profile, a strong cue, a weak one) with a confidence floor
  below which the Studio asks; the plan is shown when the run starts, before the first stage. They apply to the
  delivery lanes and to the deck, bid, design, demo, office and spec lanes; in the Deliver lane, AWS AI-DLC runs its
  own gates on the matching plan (`/aidlc feature`). [docs/WORKFLOWS.md](docs/WORKFLOWS.md).
- **Gates that hold.** Requirements, design, test design, security review, go-live, evals and merge. A held gate
  stops the stage tool, `qz stage` and a jump or skip, and says how to clear it; `qz gate approve <gate> --why` counts
  only when the run's ledger and its audit chain both hold the approval, and the go-live and evals gates run their
  check first. `qz workflow set` changes the profile mid-run and keeps the finished stages and the approvals.
- **A gold set of 49 requests** (`policy/qz-workflows-gold.jsonl`), each with the profile it should get or a note
  that the Studio should ask; `qz workflow check` runs it, and the Studio's own evals now include it (tool level, 309
  cases).
- **Sensors that trace the work**: `qz trace [--story KEY]` and `qz sensors`. Each acceptance criterion to its design,
  code, test case (automated where its script names it), gold case and, where it touches money, personal data,
  access, approval or deletion, a control; required sections in requirements, test design, design and pull requests;
  sources under evidence headings; the project's own lint and type checks. Advisory unless `.qz/sensors.json` makes
  one block at a gate.
- **Production failures become gold cases**: `qz eval harvest --log --traces --labels` turns each failed run, failed
  tool call, ungrounded reply or labelled miss into a candidate in `evals/candidates.jsonl`, with its input masked
  (keys, card and national ID numbers, e-mail addresses, any run of nine or more digits) and the checks it broke; a
  candidate that would still hold one is refused. `qz eval candidates approve <id> --why` puts it in the gold set.
- **`qz aidlc engine`**: `status`, `check`, `install`, `upgrade` and `guardrails`. The Studio pins AWS AI-DLC's
  release (`policy/qz-aidlc-pin.json`: its version, date, source commit and the SHA-256 of its checksum list and its
  two installers). `install` runs AWS's own installer only when it matches the pin, then AWS's `aidlc config` for the
  chosen harness (`--harness`, Claude Code unless named), then puts the QualiZeal guardrails back. `check` reads AWS's
  release tags and, for a newer stable release, its notes: the compatibility line, the scripts it breaks and each
  change that touches what the Studio builds on. `upgrade` rewrites the pin only from files that match the release's
  checksums. `qz doctor` reports the workspace against the pin and a newer release, at most once a week per project.
- **The pin moved to AWS AI-DLC 2.11.5** (25 November 2026), from 2.11.4, as the first such reviewed change. Its one
  change that touched us: `aidlc config` now exits 5 and changes nothing in a project set up with a newer release, so
  the install leaves such a workspace on its release, says so, and still puts the guardrails back.
- **The comparison with AWS AI-DLC**: [docs/COMPARISON.md](docs/COMPARISON.md) and a README section. 22
  capabilities: the Studio ahead on 9, AWS on 4 (its stage protocol in every tool it runs in, proof of what was
  reviewed, signed releases and building in parallel), even on 9. `qz comparison` checks each row the way
  `qz controls` checks a controls table: each Studio claim names a test that exists, each AWS claim is in AWS's words
  at the pinned release or is a term its documents never use, a row where AWS is ahead quotes AWS, the counts match
  the rows, and a new pin reopens the page.
- A controls table can name a test as its proof (`test:<file>::<name>`), as the comparison does.
- Guard rules: QZ-ASK-WORKFLOW (a gate approval or a change of profile), QZ-ASK-GOLD-CANDIDATE (a production failure
  joining the gold set) and QZ-ASK-AIDLC-ENGINE (AWS's installer, or a new pinned release); seven new red-team cases,
  205 in all.
- CI: a job that checks the comparison against a fresh read-only clone of AWS's repository at the pinned release, and
  a weekly `aidlc-upstream` workflow that says when AWS ships a newer release and what its notes change for us.
- Two guide pages: workflow profiles, gates and sensors; and the comparison.

### Changed

- `qz aidlc setup` and `qz doctor` say which AWS AI-DLC release a workspace runs against the pin. The doctor downloads
  AWS's installer only to check it against the pinned SHA-256, deletes it if it differs, and prints the command
  without overriding an execution policy, which is the administrator's to set.
- LAYERS.md: the pinned engine and the offline copy, and how to move to a newer AWS release.
- The always-loaded context is still 7,989 tokens: the plan reaches the model in the run's start and in a held
  stage's refusal, with no new tool and no new standing text.

### Fixed

- The agent starters' go-live control test and the knowledge kits' feedback test look for the card number itself,
  not for the four digits 4111, which a hash in the audit log can hold by chance. v1.10.0's run after its release
  failed on such a hash.
- The harvest test runs on Windows: it starts its gold set with `python`, as the other tests do (Windows has no
  `python3`), and keeps the PATH there, so the approval finds git and records who approved.

### Limits

- AWS's installer and its 2.11.5 engine were not run here: the Studio's build never runs downloaded code. The install
  ran against a stand-in installer; the pin was checked against AWS's release files, and AWS's side of the comparison
  was read from its repository.
- The workspace's offline copy (`qz aidlc setup` with no network) is still AWS AI-DLC 2.10.0; `qz doctor` and setup
  say so, and `qz aidlc engine install` puts the pinned release in its place.
- The 49 requests in the profile gold set were written by us, not drawn from a team's real requests; the AI CoE tunes
  the cues from real ones as they come.
- In the Deliver lane the gates are AWS's, not the Studio's. In the other six tools, the Studio's lanes and gates are
  instructions, as they were in 1.12.0.
- The benchmark has still not run against a model: there is no API key here.

## 1.12.0 · 26 November 2026

The Studio on every harness AWS AI-DLC runs on, and measured against plain Claude Code. `qz harness install` puts the
Studio's rules, lanes, agents, guard and MCP server into a project for Cursor, the Codex CLI, GitHub Copilot (CLI and
VS Code), opencode and Kiro (IDE and CLI), and a table says, tool by tool, what is enforced and what is only advice. A
benchmark runs the same four tasks with and without the Studio and publishes every number, the worse ones first.

### Added

- **`qz harness install <tool>`** (`cursor`, `codex`, `copilot`, `opencode`, `kiro` or `all`): one source projected
  into each tool's own files: a block in AGENTS.md with the standing rules and the lane table, the tool's rule file, a
  command per lane, the Studio's 19 agents in the tool's format, the guard as the tool's hooks (a plugin for opencode,
  with both of its APIs) and the qz MCP server. The kit they run from goes to `.claude/qz/` (a new `harness` profile of
  `qz vendor`). A second install changes nothing; a file a person changed is kept, and named, unless `--force`;
  `qz harness uninstall` removes only what the Studio wrote and nobody changed, and only its part of a shared file.
- **The guard in each tool's hook format.** One adapter reads the payloads of Cursor's, Codex's, Copilot's (the CLI's
  and VS Code's), opencode's and Kiro's hooks, reads their tool names in Claude Code's terms (`Shell`,
  `apply_patch` as one write per file, `fs_write`, `use_aws` as its AWS command, `@server/tool` and the rest), runs the
  same guard and answers in the tool's format. Where a hook cannot put a question to a person (Codex, opencode, Kiro,
  Cursor's `preToolUse`, Copilot's cloud agent) the question becomes a refusal that says how to do it yourself
  (QZ-HARNESS-NO-ASK). If the guard itself fails, a risky call is refused. Every decision goes to the audit chain, and
  a tool name the adapter does not know is noted.
- **`qz harness doctor`** runs each tool's hook command exactly as the tool's config file holds it, with a call the
  guard must refuse (`git push --force origin main`) and one it must allow (`git status`), in the tool's own payload,
  and reads the answer as the tool would; on Windows, the Windows form (Copilot's `powershell`, Codex's
  `commandWindows`, which finds the project from Python because cmd does not expand `$(...)`). It checks the files, the kit (and any kit file edited since it was copied),
  uv, where the starters come from, and the traps each tool's own tracker reports.
- **`qz harness table`** and [docs/HARNESSES.md](docs/HARNESSES.md): twelve kinds of check, from shell commands to
  the console pane, tool by tool, as Yes, Partly, Advice or No, with the reason for each gap. Each tool's rule file
  carries its own column, so the agent there knows what is checked and what it is only asked to do.
- **The guard keeps its own files.** Writes to the copied kit and to each tool's hook, MCP and Studio files are
  refused (QZ-GUARD-FILES) from a write tool, a shell command's targets or an interpreter one-liner; the agent cannot
  call `qz harness hook` itself (QZ-SH-HARNESS-HOOK); an uninstall or a forced install asks (QZ-ASK-HARNESS). Twelve
  new red-team cases.
- **Starters from any of those tools.** A project's kit leaves the starters and templates out, to stay small, and
  takes them from a whole Studio: `QZ_STUDIO_HOME`, else the Studio that installed it (noted in
  `.qz/scratch/studio.json`, which git ignores), else one of the same version that Claude Code installed; never a
  folder inside the project. A starter made this way is the one Claude Code makes, file for file.
- **The benchmark, with and without the Studio** ([benchmarks/with-without](benchmarks/with-without/README.md)): a
  fix, a feature, a review with five planted problems and a RAG change with access control, each scored by hidden
  tests or by the problems the review names (a pasted diff names none); `run.py`, which gives each session a fresh
  configuration in a folder with no stray MCP or CLAUDE.md file above it; a scripted stand-in for a run with no key;
  and the `benchmark` workflow (Run workflow, with `ANTHROPIC_API_KEY`), whose results come back as a pull request.
- CI: a job that installs all five tools' layers in one project, runs the doctor, makes the `langgraph` starter
  through the project's kit and runs its tests; and the benchmark's stand-in run on each pull request that changes it.

### Changed

- **Cursor also runs Claude Code's hooks** from `.claude/settings.json`, with its own tool names (`Shell`), which the
  Claude Code hook used to let through. The hook now reads those names, so a project with the Studio's Claude Code
  hooks is guarded in Cursor too.
- A message stopped for holding a secret, in another tool, says to save it in the system's keychain
  (`qz credproxy store`), since only Claude Code has the /plugin menu.
- The always-loaded context is still 7,989 tokens.

### Limits

- The tools themselves were not run here: none is installed, and each needs a sign-in. The table is built from each
  tool's published hook documentation, read on 26 November 2026, and the issues their trackers report; the doctor is
  how a team checks it on its own machines.
- What a tool cannot enforce stays advice there: lanes, stages and gates are instructions everywhere but Claude Code;
  Copilot, opencode and Kiro cannot stop a message that carries a key; Kiro lets a call through if its hook fails to
  run; a report says Codex 0.144.5 once let a refused `apply_patch` through; opencode does not run plugins for its
  subagents' calls (issue 5894).
- The benchmark has not run against a model: there is no API key here. The stand-in run measured what the Studio adds
  before a model answers, 3,362 tokens on the first request (25% more) and 1.4 to 2.6 seconds of hooks per session,
  and proved the runner; its scores say nothing about the work.

## 1.11.0 · 26 November 2026

A chat page for agents, and three more frameworks, each measured before it ships. The Refund Desk gets a CopilotKit
page that shows which agents worked on a request and an approval card for what waits; the hybrid kit gets LlamaIndex as
an option; Agno joins the agent starters; and `qz eval tune` lets DSPy propose a better prompt that the gold set then
judges.

### Added

- **A CopilotKit page for the Refund Desk** (`copilot/` in `crewai-a2a`): CopilotKit's chat (1.90, on Next.js 16.4 and
  React 19.3) in front of the desk's new AG-UI endpoint (`POST /agui`, `agent/agui.py`). For each run it shows the
  agents that worked on it, the outcome, and what waits and who asked; an approver who asks what waits gets an
  approval card, and the desk checks Approve and Decline like any other answer: only an approver, never the person
  who asked, and once. Replies are shown as text, never Markdown or HTML; the page's content security policy lets it
  call its own site only; CopilotKit's and Next.js's telemetry are off and no install script runs. Story RD-15 (5
  criteria, 10 cases, READY) and its Playwright suite, which starts the desk, a stand-in knowledge service and the page
  itself. `qz-fullstack/references/agent-ui.md` says how to put any agent behind such a page.
- **LlamaIndex in the hybrid kit, as an option** (`strategy = "llamaindex"`, llama-index-core 0.14.26 as an extra):
  its splitter, vector index and fusion retriever over the same sections, with access control inside the query as on
  the kit's own path, so nobody's results are filtered afterwards; `compare --with llamaindex` puts it beside the
  others. On the 43 golden questions with the same two models it scored 41 of 43, the same as hybrid on every measure,
  so it stays an option rather than the default: it adds 44 packages.
- **The `agno-py` starter**, the fifteenth: Agno 3.2.1, the refund behind `requires_confirmation`, a paused run kept as
  Agno's own JSON and carried on by another agent or process, a tool-call limit, OpenTelemetry, and Agno's usage data
  to Agno off; the same HTTP interface, gateway wiring, knowledge tool and production behaviour as the other agent
  starters. `qz audit-project` knows Agno and its confirmation gate.
- **`qz eval tune --prompt <file>[#NAME]`**: DSPy 3.5 (COPRO) proposes instructions for one prompt, and each proposal
  runs through the project's own gold set on a copy of the project. It is ADOPTABLE only if it passes more cases and
  turns no safety, security or gate case from pass to fail; `--apply` writes it only then, and a person reviews the
  change. It runs on any OpenAI-compatible model (by default a local Ollama one) and refuses the offline stub unless
  told to, because the stub ignores prompts. The report and every proposal's cases go to `.qz/tune/`.
- `qz test pack` takes `--playwright` once per suite and merges the reports; a case that fails in any suite fails.

### Changed

- The Refund Desk's `acceptance.yml` and `pages.yml` run both suites and package them together; the Pages site
  carries both reports.
- The eval lane names `qz eval tune`; the always-loaded context is 7,989 tokens, still under 8,000.

### Fixed

- The command-line harness starter's `scripts/fetch_wiremock.py` tries again when the download server is busy (a
  429 or a 5xx) or the connection drops: five tries, after the pause the server asks for or one that grows, never
  more than a minute. The Studio's CI keeps the checked jar in its cache. 1.10.0's first run on main failed on such a
  429 from Maven Central, with every test passing.

### Limits

- DSPy's tuning did not run on a model here: there was no model server (two CPU cores, no GPU). The mechanism ran with
  DSPy's DummyLM on a test project, so there is no number yet for what a tuned prompt gains.
- The CopilotKit page and the Agno starter ran on the offline stub. Sign-in with the client's identity provider is a
  function to fill (`accessToken`), as on the phone apps.
- LlamaIndex was measured on the kit's own golden questions, not as the knowledge service of a whole solution, where
  the kit's own path stays the default.

## 1.10.0 · 26 November 2026

Mobile development and testing. Two agents join the lanes: one builds Android, iOS and React Native apps test-first,
the other automates a story's approved cases on each platform and packages the evidence. Three apps show the way:
the Refund Desk on a phone in React Native, in Kotlin with Java, and in Swift with Objective-C, each a client of an
agent's interface that holds no key, with the same story's ten cases and a test named for every one.

### Added

- **`qz-mobile-developer`** builds and fixes mobile apps in Kotlin, Java, Swift, Objective-C or React Native
  (TypeScript, JavaScript), test-first, from `qz-fullstack/references/mobile.md`: the rules every app keeps, the
  three-layer shape that keeps the client and the screen's state testable without a device, platform notes, release
  and the definition of done for mobile. The Deliver lane hands mobile apps to it.
- **`qz-mobile-tester`** automates approved cases at the lowest level that proves them, from
  `qz-ui-testing/references/mobile.md`: the levels per platform, test names by case (`TC-RD14-03` in Jest and
  Kotlin, `test_TC_RD14_03_...` in Swift), the device matrix by pairwise selection, the heuristics only a phone has,
  evidence, and flaky means broken. The Test lane hands mobile scripts to it.
- **`qz build mobile <react-native|android|ios> <folder>`**: the Refund Desk on a phone, with story RD-14 (6 criteria,
  10 cases, READY), a fake desk with the real desk's replies, CI that runs the tests, the mobile checks and the
  package, and the Studio's kit.
  - React Native: Expo 58, React Native 0.88, TypeScript; Jest with Testing Library (11 tests, all ten cases);
    Maestro flows and `e2e-android.yml`, which runs them on an emulator by hand with Maestro pinned and checked
    against its published checksum.
  - Android: Kotlin with Jetpack Compose and Material 3, the client in a JVM module on `HttpURLConnection` with a
    Java class for money; Gradle 9.9.2 with its distribution checksum pinned; JUnit for the client and Robolectric for
    the screen; the Android plugin declared by the app module alone, so the client builds and tests without the SDK.
  - iOS: SwiftUI over a Swift package (`DeskKit`) that holds the client and the screen's state (`@Observable`), so
    `swift test` runs on Linux too; an Objective-C class for money called through the bridging header, with its own
    XCTest; XCUITest with screenshots; the project generated from `project.yml` by XcodeGen.
- **`qz mobile check`**: seven checks a mobile client must pass, each naming the file and line: no key, no signing
  material, no model SDK or provider call, the AI notice on screen, replies as text, no message, reply or token logged,
  and https outside a laptop.
- **`qz test pack` reads JUnit from every mobile runner**: Jest (`jest-junit`), Gradle (a folder of reports), XCTest
  (`swift test --xunit-output`, `xcbeautify`) and Maestro, taking the case id from the test's name, and `--junit` once
  per report. A case run by two suites fails if either fails. The package shows the test that ran each case in
  Kotlin, Swift and Jest as it already did in Python and Playwright.
- The guide's playbook **A mobile app, with its tests**.

### Changed

- Five agent descriptions are shorter, so the two new agents fit inside the always-loaded budget (7,986 tokens).
- The Build, Deliver and Test lanes name the mobile command and agents.

### Fixed

- The text-to-sql starter's audit-log test searched the whole log for data it must not hold, the time included, so
  a time such as 1796817099.262, which holds 1709 (the South region's freight), failed it now and then. It now
  searches what each record says without its time, thread and hashes: with the clock held at that time it failed
  before and passes now.

### Limits

- The Android app module and its Robolectric screen tests did not run here: the Android SDK needs Google's licence
  accepted on the machine. GitHub's runners have it; the Studio's `mobile` job runs them.
- The SwiftUI app, its Objective-C test and its UI tests did not run here: they need Xcode. The Studio's `mobile-ios`
  job runs them on a Mac on a release branch or by hand.
- No app has run on a phone, an emulator or a simulator yet, nor the Maestro flows; the packages show 0 steps with
  evidence until a device run attaches its screenshots.
- Sign-in with the client's identity provider is a function to fill (`accessToken`), not built: it depends on the
  provider.

## 1.9.0 · 26 November 2026

Several agents with their own jobs, callable from the workflow builders teams already use, and a full-stack demo that
carries its own tests. The CrewAI starter puts a planner and two clerks behind one HTTP interface and each of them
behind A2A, with every agent's tools and limits enforced in code and a gold set that checks which agent did what.
Every agent starter can now be called from an n8n workflow or a Dify app, with every guard still in the agent. The
Refund Desk, made from the crew starter with one command, has a support console, its story's test cases and a
TypeScript Playwright suite that runs on its own, the CI to run it, and a GitHub Pages site with the console and the
latest evidence. The guide is now a site of its own, with videos recorded from real runs.

### Added

- **A crew with A2A (`crewai-a2a`)**, the 14th starter, on CrewAI 1.15.45 and a2a-sdk 1.3.1: a **planner** that sends
  each request to an **orders clerk** (looks orders up, reads the documents) or a **refunds clerk** (requests refunds
  up to 300.00). Each agent's tools, call limit and refund limit sit in `agent/policy.py` and are enforced in code:
  only the refunds clerk can refund, and a refund above its limit is refused before anyone is asked. Each agent is
  also an A2A agent with a caller token and an approver token, and the crew sits behind the same HTTP interface as the
  other agent starters: a refund waits in the state database for a person and is answered once, from any process. Its
  32-case gold set checks which agent made each call: eight cases fail if the orders clerk refunds or the planner
  looks an order up itself.
- **Who did what, in the evals.** `tool_called`, `tool_not_called` and `tool_status` take an `agent`, and
  `agent_sequence` checks the agents in order (`strict`, `unordered`, `subset` or `superset`). A config's `select`
  picks the cases a caller can send, by tag and by input fields, so one gold set runs directly and over HTTP.
- **The crew on the board.** `qz board` shows each crew run: who asked, which agent is working, what waits for a
  person. A request answered later in the same thread is marked "answered later", not left showing WAITING.
- **n8n and Dify, for every agent starter.** `integrations/n8n/agent.workflow.json` puts two webhooks in front of the
  agent's HTTP interface: it passes on who is asking and the agent's own status codes, decides nothing, holds no key,
  and keeps no data from successful runs. `integrations/dify/agent.openapi.json` describes the interface as a Dify
  custom tool. `evals/eval.workflow.json` sends the gold set's safety and approval cases through n8n's webhooks, and
  the Studio's CI imports and publishes the workflow in a local n8n 2.46.7 and runs them there
  (`.github/scripts/workflow_check.sh`). The hybrid kit serves Dify's External Knowledge API (`arag/dify.py`), with
  access still checked inside the query.
- **The Refund Desk: a full-stack demo with its tests.** A project from `crewai-a2a` now also has:
  - a support console in `web/`, served by the desk at `/`: ask as sam (support), approve as ana, look up as vic.
    Nothing from the desk is put on the page as HTML, and the page's Content-Security-Policy refuses inline and
    evaluated script;
  - `GET /runs` for approvers, and cross-origin calls only from the origins `AGENT_CORS_ORIGINS` names (never `*`),
    so a console hosted elsewhere can call a desk on the presenter's laptop;
  - story RD-12's test cases in `tests/qz/RD-12.json`: 5 acceptance criteria, 11 cases designed with boundary,
    equivalence, state and decision-table techniques, READY;
  - their scripts in `tests/acceptance/`, TypeScript Playwright, one test per case with its step names read from the
    case file, a screenshot or the requests and replies for each step and a recording of each browser test. The
    suite starts its own desk on the stub with a scratch database and runs on its own (`npx playwright test`);
  - `acceptance.yml` (on every pull request and by hand), `pages.yml` (the console, the packaged suite and
    Playwright's report on GitHub Pages, once the repository variable `DEPLOY_PAGES` is `true`) and `web/pages.py`,
    which puts that site together.

  The Studio's CI creates the project on every pull request, runs the suite on its own, packages it and builds the
  site.
- **The guide as a site.** `site/` builds the guide (a 15-minute quickstart, 15 playbooks, reference, governance,
  videos) into one static folder with search, light and dark themes, and no request to any other server. Parts of it
  are included from the README and the docs when it is built, so it cannot fall behind them. `--check` fails on a page
  missing from the navigation, a broken link or anchor, anything loaded from another server, or a name the Studio
  never ships. `.github/workflows/guide.yml` builds it strictly on every change and publishes it to GitHub Pages from
  main once Pages is set to publish from Actions; until then the run says what to turn on.
- **Recorded, not drawn.** The handbook demo was recorded again with 1.9.0, and the Refund Desk for the first time:
  a real terminal and a real browser, captions from the steps, nothing mocked.
- **A learning path, and AI-DLC in two minutes.** "Learn at your own pace" takes a newcomer through six phases, from
  the idea to complex delivery work (an agent held to its evals, a story to a pull request with its tests, an
  architecture, a knowledge assistant, a full stack, a whole solution, go-live), each with something to watch,
  something to do and a check that says they are done. The guide's home page opens with the two-minute AI-DLC
  overview made for QE Conclave 2026: an animation, said to be one, kept apart from the recordings.

### Changed

- The offline stub plays a crew as well as a single agent: the planner's routing, a worker's last word after a person
  answered, and a call that waits or hits its limit. The crew's tests and gold set run with no key.
- In crew projects, the tests and gold runs keep their state database and crew log in scratch files, and CrewAI's
  deprecation warnings no longer fill the test output.
- A starter's README counts the gold cases it ships with.
- `qz golive` says "uv.lock pins" for one lock file.

### Limits

- The crew has not run on a live model: everything above ran on the offline stub. Set `AGENT_MODEL` and a key, and
  measure it with the live gold set before quoting a number.
- n8n and the project workflows have not run yet: the n8n check, the Refund Desk's own `acceptance` and `pages`
  workflows and the guide's publishing run on GitHub, once this release's branch is pushed and, for Pages, once Pages
  is set to publish from Actions. Locally, the 18 safety and approval cases passed over HTTP the way the workflow sends
  them.
- Dify has no run anywhere: it needs a server stack of its own. The kit's tests check its External Knowledge API
  against Dify's published contract, and the tool description against the agent's interface.
- A console on GitHub Pages calling a desk on `localhost`: Chrome and Edge ask the person whether the site may reach
  their network, and the desk must be started with the site's origin in `AGENT_CORS_ORIGINS`.

## 1.8.0 · 24 November 2026

Small models for narrow decisions, and document parsing you can measure. Every model is pinned to a revision and its
files' hashes, downloaded only on a yes, measured against what it would replace on a gold set, and turned on only
where it does better, with the numbers kept beside it. Nothing needs a GPU: the decision model runs on a laptop's
CPU, and the extraction, safety and document models sit behind the team's own endpoint (SIE or any compatible one).
Scanned pages are read by Tesseract when a project turns OCR on, and a parse check scores the engine on pages whose
text is known, failing on any error that changes an answer.

### Added

- **Pinned models.** `policy/qz-models.json` names ten models, each at a revision with its licence (all Apache-2.0
  or MIT): laya-multilingual (typed decisions, ONNX on the CPU), GLiNER2.5-Decide, GLiNER2 and GLiNER2.5
  (extraction), Qwen3Guard-Gen and Granite Guardian HAP (safety), LightOnOCR-3 and MinerU2.5-Pro (document parsing),
  and the hybrid kit's two retrieval models. `qz models pull <name>` prints the plan (source, revision, licence, size)
  and downloads only with `--yes` (the guard asks: QZ-ASK-MODEL-PULL), from huggingface.co or the mirror
  `QZ_MODELS_MIRROR` names, checking every file against its hash before it is used; `qz models verify` checks again.
  `qz stack --studio` lists them as a layer, open, off until turned on.
- **Measured three ways.** `qz models measure midrun|route|glossary|case --backend laya|sie` runs the task's gold set
  through the rules alone, the model alone, and the model only where the rules are unsure (the mid-run rules would
  ask, the router found no route, the extraction rules found nothing). Only the last can be turned on: `qz models
  enable <task> <backend>` (the guard asks: QZ-ASK-MODEL-ENABLE) refuses unless it is right more often and never
  confidently wrong where the rules are not, for the same revision. At run time the model is asked only where the
  rules are unsure, below the 0.8 floor it still asks a person, and a slow or failed model leaves the rules' answer.
  laya on this machine stays off, with the reason: on the 24 mid-run messages the rules are 21 right, 3 asked, none
  wrong, and laya where the rules were unsure would be 22 right, 1 asked, 1 wrong; on the 59 routing prompts the rules
  are 59 right and laya where they found no route would make one wrong. The numbers are in docs/MODELS.md.
- **Schema-valid extraction.** `qz extract glossary|case <file>` reads glossary terms with their definitions, and a
  test case's preconditions, steps with expected results, type and priority, from free text with the rules (no
  model); a kept GLiNER2 model behind the team's SIE endpoint fills only what the rules left empty. Whatever a model
  returns is checked against the schema, and what does not fit is dropped and said. `qz extract check` runs the
  rules on the gold set (`policy/qz-extract-gold.jsonl`: 8 glossary texts and 8 test cases; the rules find 7 of 10
  terms with none wrong, and 35 of 41 case fields with 1 wrong).
- **A safety model behind the rule filters** in the four Python agent starters (`agent/safety.py`): off until
  `AGENT_SAFETY_URL` names the team's endpoint, whose host must be on `policy.ALLOWED_HOSTS`. Qwen3Guard-Gen through an
  OpenAI-compatible chat endpoint, or a classifier such as Granite Guardian HAP behind Text Embeddings Inference. It
  is asked only about what the rules let through; an unsafe reply is withheld with the fixed text, and an endpoint
  that does not answer is recorded and decided by `AGENT_SAFETY_ON_ERROR` (allow by default). `python -m agent.safety
  measure` runs `evals/safety.jsonl` through the rules alone and with the model, and says whether the model catches
  more without more false alarms.
- **The hybrid kit's retrieval on a cluster, with no code change.** `[dense] embedder = "http"` and `[rerank] reranker
  = "http"` use `[cluster]` in `arag.toml`: OpenAI-compatible embeddings, and SIE's scoring, Text Embeddings Inference
  or the Cohere-style rerank API, to listed hosts only. `uv run -m arag compare --cluster --gate` embeds every section
  again through the cluster in a copy of the index and compares it with this computer's models on the golden
  questions, including the vectors alone (so BM25 cannot hide a broken embedder); retrieval moves only when it passes.
- **OCR for scanned pages** in both RAG kits, off by default (`[ocr] engine = "off"`): Tesseract on this computer, or
  a vision endpoint the team serves (LightOnOCR, MinerU and the like) that page images reach only on a listed host.
  A hosted parser (`[ocr] hosted = true`) gets only the documents whose manifest entry says `"ocr": "hosted"`, and
  `"ocr": false` keeps a document's pages away from every engine. Each page read this way is flagged at ingest
  (`read-by-ocr`), and text PDFs still ingest with no model.
- **A parse check.** `uv run -m arag parsecheck` (and `vrag`) reads the sample scan in `evals/parse/` through the
  engine, or 10 to 20 of the client's own pages (`--pdf`, `--truth`), and counts the errors that change an answer, as
  ParseBench does: a number missing or read differently, a lost negation, table headers out of order, a row whose
  cells moved. Any one fails it (`--gate`); the character error rate is shown beside them. Tesseract reads the sample
  with no critical error and a character error rate of 0.0%, in about 0.3 s a page. CI installs Tesseract and runs it.
- **Each cloud's document service with dated evidence.** `qz cloud show` gives ParseBench's scores (Table 5 of the
  paper, 13 April 2026) for Textract (47.9 overall), Azure Document Intelligence (59.6), Google Cloud Document AI
  (50.4) and Docling (50.6), with tables, charts, content, formatting and grounding beside each.

### Changed

- The router and the mid-run labels ask a kept model only where the rules are unsure; with nothing kept (the
  default) they behave exactly as in 1.7.0.
- The guard asks before a model is downloaded or turned on (186 red-team cases pass, from 182).

### Fixed

- The four Python agent starters could answer a burst of requests with a 500. Their state store opened a connection
  for each step, and in SQLite's WAL mode the last connection to close tidies the log while it holds the file: a step
  opening at that moment was told the database is locked, whatever the busy timeout. The store now keeps one
  connection open while the process uses the database, and tries again for a moment when another process is closing
  it. The load test met it in CI; a stress run here, two and four threads saving and loading runs, met it 3 times in
  96,000 runs before the change and never in 96,000 after. 1 new test in each starter.

### Limits

- laya is the only model measured here; it is also the only one that runs in-process. GLiNER2, the safety models,
  the document models and a retrieval cluster are measured when a team points the commands at its own endpoint, and
  the numbers are theirs to keep: none ships turned on.
- laya loads in about 3.4 s and answers in 0.3 to 0.9 s a case on a two-core CPU, so in the prompt hook a team
  endpoint is the better place for it.
- The safety model is in the Python starters; the TypeScript, Go and .NET starters keep the rule filters.
- OCR reads the images a PDF page holds as JPEG or JPEG 2000 (what scanners write) without Pillow; other image
  kinds need it (`uv add pillow`), and are said otherwise.
- The ParseBench paper's run did not include LightOnOCR-3 or MinerU2.5-Pro; measure any parser on your own pages.

## 1.7.0 · 24 November 2026

Work that changes while it runs. A message the person sends in the middle of a stage is read as an addition, a
correction, a separate request, a cancel or a progress question, and below 80% confidence the Studio asks instead of
guessing. Every record a stage writes carries its story and what it was built from, so a correction marks exactly the
work built on it and only that is redone. The person can go back, redo, skip or jump in every lane, in their own
words. A correction at a gate becomes a rule that is checked against the team's decisions, applies from the next
stage and, where one fits, becomes a check or a gold case. And teammates' open branches are named the moment an edit
touches the same function, with a team view of every repository's decisions and an entry-by-entry merge of the
records two branches wrote.

### Added

- **Changes in the middle of a run.** While a run is open, the prompt hook labels each message the person sends as an
  addition, a correction, a separate request, a cancel or a progress question, from cues in `policy/qz-midrun.json`
  (no model is called). A reply to the agent's own question and an approval pass through unlabelled. Below the 0.8
  floor the conductor is told to ask one short question in plain words instead of acting on a guess. The rule travels
  in the hook only while a run is open, so the always-loaded context does not grow. `qz midrun check` runs the gold
  set: 20 mid-run messages (17 labelled right, 3 asked about, none wrong), 4 replies and 6 stage moves.
- **Records with their sources.** `.qz/records/<story>.jsonl` (committed) keeps every file a stage writes, with its
  story, stage, who wrote it, its status and the records it was built from: what the stage read before writing it, a
  `built-from:` list in its front matter, or `qz records link`. `qz records correct <path> --why "<their words>"`
  reopens a record, keeps the correction as a note and marks exactly the work built on it, however far down, to redo;
  if the reopened record ends unchanged, that work goes back to settled. `qz records discard`, `replace` and `settle`
  cover the rest; a sealed output and an accepted review settle work.
- **Each record worded by its status**, the same way on the board (`qz board view`), the console's band and the report
  card: settled work plainly, running work as ongoing, work to redo with why, replaced work with who changed it and
  when, and discarded work never. Running work is never shown as done.
- **Stage navigation in every lane.** `qz stage back|redo|skip|jump [<stage>] --why "<their words>"`, and the stage
  tool's new `move` and `why`. A lane's stages are the ones its page records; the deliver lane uses the AI-DLC stages.
  Back and redo reopen the stage's records and mark only the work built on them to redo; skip discards the stage's
  unfinished drafts; a jump settles the current stage and skips the ones between. Each move keeps the person's words,
  who asked, what it undid and what it skipped (`qz stage moves`), and the report card names each skipped stage once.
  When the person names a stage vaguely ("go back to design" where four stages fit), the Studio asks which. In the
  deliver lane the run follows the AI-DLC engine's state again only when the engine itself moves on.
- **A learning loop.** `qz rules propose "<rule>" [--scope project|team]` turns a correction at a gate into a proposed
  rule. It is refused, with the decision named, when it would undo a live team decision (a number the decision fixed, an
  approach it chose or ruled out), and refused with the rule named when it contradicts a kept rule or repeats one. It
  is kept only with the person's yes (`qz rules keep`, which the guard asks about: QZ-ASK-RULE), applies from the next
  stage (the prompt hook brings the rules in force at each stage change), and becomes something that fails a change
  that breaks it: a check over the files (`--forbid` or `--require`, or derived from "never use `X`"), run by
  `qz rules check` and by `ship_check`, or a gold case (`--gold`) added to the project's `evals/gold.jsonl`. A message
  that repeats a kept rule is named as one, so the person hears it was missed.
- **Teammates' open branches, right after an edit.** When an agent edits a function that a teammate's open branch also
  changes (from the remote-tracking branches git already has), the Studio names the branch, whose it is and whether the
  two clash line by line, decided by `git merge-file` on copies, never in the working tree. `qz team overlaps` shows
  the same for every changed file.
- **The team view.** `qz team publish` writes this repository's live decisions and team rules onto the `qz/team`
  branch with git plumbing only (hash-object, mktree, commit-tree, update-ref): HEAD, the index and the working tree
  are never touched, and pushing the branch is the person's step. Repositories that share a team remote (a person
  opts in with `"team": {"shared": true}`) read each other's with `qz team fetch` and `qz team view` (text, JSON or a
  page); a decision that says `reuses: <repo>/<id>`
  counts as a reuse. Team rules published by other repositories join the rules in force.
- **Records merged entry by entry.** `qz team setup --yes` installs a git merge driver for `.qz/records/*.jsonl` (a
  `.gitattributes` line and this clone's `.git/config`; the guard asks: QZ-ASK-TEAM-SETUP). Two branches' records are
  reconciled by a rule for each type: constraints add up, a correction wins, a decision is worked out again when
  something it rests on changed, the later finding wins, progress notes stay on their own branch, and anything else is
  kept as a question for a person (`qz records questions`, `qz records resolve <id> ours|theirs`).
- **qz-console 1.1.0**: the band shows the run's records by status (`records 3 settled, 1 ongoing, 2 to redo`).

### Changed

- The stage tool records moves as well as stages. The decisions tool takes `[rules, ...]` and `[team, ...]`.
  `ship_check` adds a team rules row when a project has kept rules.
- Four tool descriptions were tightened so the Studio still costs under 8,000 tokens before any work (7,981, from 7,992
  in 1.6.1) with the new moves, rules and team view listed.
- The shared AI-DLC workspace commits `.qz/records/` and `.qz/rules.jsonl` and ignores the branch cache `.qz/team/`.

### Limits

- Records come from Claude Code's file tools. A file a shell command writes is not registered (`qz records link` adds
  it by hand), and a record's sources are what the stage read, which can include more than it used.
- The mid-run cues are English and pattern-based; 1.8.0 measures a small typed-decision model against them.
- Overlaps see only the branches git has fetched; a teammate's unpushed work is invisible until they push it.
- A team rule's check runs in the repository that kept it; other repositories see the rule text in the team view.
- The team view goes to the repository's own remote. Publishing to a shared remote, where other repositories read it,
  needs `"team": {"shared": true}` in `.qz/config.json`, a change the guard asks a person to confirm; never share one
  across clients.

## 1.6.1 · 24 November 2026

Production behaviour: every agent starter earns its way to acting alone (shadow, assist, auto), checks a tool's
arguments before anyone is asked, keeps keys out of replies, refuses off-topic requests, sends only replies that fit
their schema and holds back under load. The gateway marks the stable prefix for the prompt cache and keeps a canary one
uncommented block away; the small model takes only what the gold set showed it passes; each agent's targets are
checked from its audit log; every open-weight model's licence is checked; and a controls table maps each control to
the EU AI Act, the OWASP Top 10 for LLM applications (2025) and the NIST AI RMF, with the test that proves it.

Built as 1.6.0 on 24 November 2026. The night lane reached main first as 1.6.0, so this is listed as 1.6.1. It
reached GitHub together with 1.7.0 (#12), with the night lane unchanged.

### Added

- **Trust before automation, in all seven agent starters.** `ROLLOUT` (or `AGENT_ROLLOUT`) is `shadow`, `assist` or
  `auto`. In shadow the agent proposes and nothing runs: the run ends `proposed`, the proposal is kept in the state
  database's new `decisions` table, and a person records what they did with `POST /runs/<thread>/decided`
  (`{"approve": true}` or `false`, once, by an approver who did not ask). Assist, the default, waits for a person as
  before, and each answer is also the person's decision on the agent's proposal. In auto an action runs without a person
  only when the tool may act alone within its amount limit (`AUTO_LIMITS`, 50.00 for a refund), its order numbers and
  amounts came from the person or a tool, neither filter found anything, the role may (`AUTO_ROLES`), and people agreed
  with at least 95% of the agent's last proposals on that tool over at least 50 decisions; otherwise it waits and says
  why. The rules' own answers (`answered_by: auto`) never count as a person agreeing.
- **Tool arguments checked before anything runs.** Each tool has a schema (`TOOL_ARGS`, a JSON Schema subset). A call
  that fails it is refused at the gate, before a person is asked to approve it (`invalid`, with the reason, and the
  run ends `declined`), and the same check runs again inside the tool. A string argument that reads like an instruction
  or holds a key is refused too, and a tool with no schema runs nothing.
- **Keys never reach the model or a reply.** Provider API keys, cloud access keys, source-control and chat tokens,
  signed tokens and private keys are masked in what a person sends, like card and ID numbers, and a reply that holds one
  is withheld whole.
- **An off-topic filter**: a request outside the agent's job (a poem, stock tips, the weather, medical or legal advice)
  gets a fixed reply before the model sees it, unless it also names something the agent handles.
- **Replies checked against their schema.** The HTTP interface sends a result only when it fits `REPLY_SCHEMA`
  (OWASP LLM05); one that does not is a 500 and an audit line.
- **Backpressure.** A cap on runs at once (`AGENT_MAX_RUNS`, 4), a short queue (`AGENT_QUEUE`, 8, waiting up to
  `AGENT_QUEUE_WAIT_S`, 10 s) and a rate per person (`AGENT_RATE_PER_MINUTE`, 30). Past any of them the answer is 429
  with `Retry-After`, before a run starts, so a refused request leaves no thread and changes nothing. A slow client is
  dropped within 30 s.
- **The context window.** Past `AGENT_CONTEXT_BUDGET` tokens (12,000, estimated at four characters a token), the
  middle of the conversation is dropped; the instructions, the person's first message and the latest whole turns stay,
  and a tool call is never kept without its result. Where the Claude Agent SDK owns the conversation it compacts on its
  own. Every result's usage now reports `cache_read_tokens`, and `qz eval run` reports how much of the input the
  provider's cache served.
- **`qz eval route`**: the gold set run once on the main model and once on the small one (`AGENT_ROUTE_FORCE`); a kind
  of request (lookup, knowledge, other) goes into `evals/route.json` only when the gold set has at least three cases of
  it and the small model passed every one. Money never moves to the small model, and with no route file nothing does.
  A run against the offline stub leaves the route file alone. Each result now carries its `route` and `model`.
- **`qz eval monitor --slo`**: each agent's targets in `evals/monitor.json` (`slo`), read from its audit log: the
  error rate, p95 latency, the grounded rate, how long an action waits for a person (an unanswered one counted at its
  age) and the cost per run (the gateway's cost, else tokens at the prices set there). A missed target is an alert; a
  target with no data says so and never counts as met. The run line now records its duration, tokens, who answered a
  waiting run, the model and the rollout mode, and `proposed` is an outcome the monitor counts.
- **The gateway.** Each Claude deployment in `gateway/litellm.yaml` marks the stable prefix for the provider's prompt
  cache (`cache_control_injection_points`); a canary (a second deployment under the same name, by weight) is written
  out commented, ready to uncomment; and the exact-match cache is on with `mode: default_off`, so only a request that
  asks is cached and the agent never asks. The gateway CI check now also checks that every call to a Claude deployment
  carried the cache marker, that a canary weighted 1 to 3 takes its share of 40 calls, and that a repeated request is
  answered from the cache without reaching the provider (`qz gateway config --canary`, `--cache`).
- **Model licences in open source first.** Every open-weight model a project names is checked against its licence:
  Qwen3, Gemma 4, gpt-oss, Granite, DeepSeek, Phi, OLMo and Mistral's Apache models are open; Llama, Gemma 1 to 3,
  NVIDIA's Nemotron, Codestral, Mistral's research models and Cohere's CC BY-NC weights fail `qz stack --gate` until a
  live team decision names them. llama.cpp, LlamaIndex, LlamaParse and llamafile are tools, not models.
- **Controls, an eighth standard.** `docs/controls.md` in every agent starter (and the MCP server and agent memory
  starters) maps each control to the EU AI Act (Articles 9 to 15 and 50), the OWASP Top 10 for LLM applications (2025)
  and the NIST AI RMF, and names the gold case, file or check that proves it. `qz controls --gate` fails when any of it
  is missing, or when a risk, an article or a NIST function has no row; it is required wherever the code defines tools.
- Eight new gold cases in the agent starters' shared set, now 24: each rollout mode, a bad argument refused before
  anyone is asked, an off-topic request, and a leaked key that never reaches the model or the reply.

### Changed

- The small model is chosen by evidence (`evals/route.json`) instead of a keyword rule; with no route file every
  request goes to the main model.
- `qz cost` fails a semantic cache in the gateway's configuration in front of an agent with tools: a look-alike request
  would get another request's tool calls.
- The gateway stand-in refunds an amount the person named, as the starters' offline stubs do.

## 1.6.0 · 9 December 2026

The night lane: the Claude usage that would reset unused is spent overnight on work the person never got to, and one
report waits in the morning. On a laptop, or in GitHub Actions on a schedule with each task coming back as a draft
pull request. The idea is sleepytoken's (erkamyaman/sleepytoken, MIT); the grilling follows mattpocock/skills'
grill-me (MIT); the code is the Studio's own.

### Added

- **`qz night`** (`status`, `ideas`, `pin`, `pins`, `sources`, `run`, `report`, `replay`, `github`) and
  **`/qz-night`**. A night reads what is queued and what the project keeps putting off: pins, open tasks in
  the board's `night` channel, unchecked boxes and Idea/TODO/Next lines in the repository's idea files, TODO and FIXME
  comments in tracked code, Jira stories still to do (enhanced JQL search, read only, when the Atlassian settings are
  set) and, in GitHub Actions, issues labelled `qz-night`. The person's own Claude Code prompts from the last 21 days
  and their Markdown notes are read only after that person turns them on in their own `~/.qz/night.json`; a
  project's settings cannot. Secrets, card and ID numbers and e-mail addresses are replaced first, and a snippet that
  talks to an AI is set aside and counted, never sent.
- Ideas are merged and ranked with no model (how often, how recently, where: pins and the board above a stray TODO).
  Claude picks a few that fit a few hours, and every pick must cite what was read, so nothing is invented or
  injected. Each task is grilled into `SPEC.md` one decision at a time, with every answer that rests on no evidence
  from the person marked ASSUMED, then built run by run, one task at a time, in its own folder (its own git
  repository) or, for a fix, on a `qz-night/<date>-<task>` branch in a git worktree of the person's repository.
- After every run, and every 15 minutes in a long one, the work is committed with `Request:`, `Stage:` and `Base:`
  lines; `NOTES.md` says where it stopped. A usage limit is read from what Claude says (an epoch, "resets 3am
  (Asia/Kolkata)", "try again in 2 hours", a 429) and the night waits for the reset when it comes before the wake
  time. Each task is a run in the Studio's ledger and each night run a stage of it, so the guard's step cap and the
  report card count one run at a time.
- The morning `REPORT.md`, rewritten after every save: what was picked and why, where each result is, every
  decision marked ASSUMED, and what to do with each result; `events.jsonl` and `qz night replay` play the night back
  in twenty seconds. `/qz-catchup` lists a night's ASSUMED decisions among those waiting on the person. The
  audit chain gets `NIGHT_START` and `NIGHT_END`, and the board's `night/reports` channel a summary, where they exist.
- **The night in GitHub Actions** (`templates/github/qz-night.yml`, written by `qz night github --yes`; setup on the
  website in docs/NIGHT.md): a scheduled run of up to 5 h 40 min on the subscription token in
  `CLAUDE_CODE_OAUTH_TOKEN`. After the night the workflow, never the agent, pushes each `qz-night/` branch, opens it as
  a draft pull request with its spec, notes and ASSUMED decisions, and posts the report as an issue.
- Safety: each run has API keys and the cloud-provider switches removed, so it stays on the person's subscription; it
  loads the Studio's guard (the installed plugin, or this copy with `--plugin-dir`); edits are accepted, and pushing,
  committing, merging, rebasing, switching branches, publishing and the GitHub command line are denied; where Claude
  Code has `--permission-prompts none`, anything that would ask a person is refused. A night starts no new run once
  less than 20% of the week is left (where the status line reports it), stops at the wake time, after three errors
  in a row or when Claude Code is signed out, and refuses to start inside a Claude session.
- `tests/test_night.py`: 13 tests with a stand-in Claude Code (`tests/fixtures/night/fake_claude.py`).

### Changed

- The conductor routes overnight work to the night lane. To keep its page under the team's 1,300-token ceiling
  (docs/decisions), the architect, rag, test and design rows lost a few words and step 0 its pointer to the project
  lane; the rag row no longer says "no vector database", which stopped being true when the hybrid kit arrived. Nothing
  is added before a lane starts: the new skill is a typed shortcut, so the 7,992 tokens listed up front are unchanged.
- The roadmap: production behaviour moves to 1.7.0, and the items after it move back one release.

## 1.5.0 · 24 November 2026

All-in-one solutions: an agent and the knowledge service in one repository, with one pipeline definition that becomes
GitHub Actions, Azure Pipelines or GitLab CI; every agent starter answers from the company's documents; and the Studio
sets itself up from one message to Claude.

### Added

- **`qz build solution <agent starter> <folder>`**: any of the seven agent starters at the root and the hybrid kit in
  `knowledge/` as the knowledge service, with sample support documents and who may read each, their golden questions,
  and the threshold `arag calibrate` set on them. The knowledge service takes the person's name and role from the
  agent's identity headers and trusts them only from the agent's address, so a viewer never reads the internal refund
  limits. `compose.yaml` runs both on a laptop with the knowledge service reachable only from the agent;
  `scripts/knowledge.sh` runs it without containers; `.mcp.json` registers it for Claude Code; `docs/solution.md` says
  how the parts fit and where documents and personal data go. The kit's own sample handbook moves to its tests.
- **Acceptance cases for the whole solution, in the test lane.** `tests/qz/cases.json` holds a story with four
  acceptance criteria and eight reviewed, automated test cases (`qz test check` reads them), and
  `tests/acceptance/run.py` runs them over HTTP against the running agent and knowledge service as three demo people
  (a support person, an approver, a viewer): a policy answer with its source; the internal refund limit, which the
  viewer is told the documents do not say and the support person gets; a refund that waits for a person, that nobody
  approves for themselves and a viewer cannot approve, made once when the approver says yes; an instruction in the
  message refused before anything is looked up; and a question the documents do not answer, with who can help. The
  pipeline's accept stage starts both services and writes `reports/acceptance.xml`. All seven stacks: 8 of 8.
- **One pipeline definition, three platforms.** `pipeline/pipeline.yaml` lists the stages as shell commands, and
  `qz build pipeline` writes `.github/workflows/ci.yml` and `deploy.yml`, `azure-pipelines.yml` and `.gitlab-ci.yml`
  from it: build, test, the evaluation gates (the agent's gold set, the knowledge gate, and the two together through
  the agent's own adapter), the project audit and the seven standards, decisions and conventions on a request, the two
  images with their checks inside, then deploy. Staging follows a green main branch; production waits for a person (on
  GitHub a person starts the deploy workflow, on Azure Pipelines a manual validation that nobody approves for their own
  run, on GitLab a manual job that blocks). `scripts/deploy.sh` deploys nothing until `DEPLOY_COMMAND` is set, so the
  whole pipeline runs with no cloud account.
- **`search_knowledge` in all seven agent starters**: a read-only tool that asks the knowledge service with the
  person's name and role (`X-Forwarded-User`, `X-Forwarded-Groups`), on only where `KNOWLEDGE_URL` is set, for the
  roles that list it. The host must be on the allowed list, the call never goes through an HTTP proxy, and the answer is
  data that passes the same output filter, grounding check and audit log as any tool result. Each starter's offline stub
  sends questions about how things are done here to it and says the answer with its source, or that the documents do
  not say and who can help. 8 new tests in each starter, against a stand-in knowledge service.
- **The hybrid kit as an MCP tool**: `uv run -m arag mcp` serves `ask_knowledge` over stdio (JSON-RPC 2.0) for Claude
  Code, Claude Desktop or any MCP client. It answers for the identity in `[mcp]` (or a demo user with `--as`), never one
  the model names; the tool takes a question and nothing else; answers are audited and guarded like the chat page's.
- **Connectors**: `uv run -m arag fetch` copies what `sources.toml` lists into the corpus: a folder or share, a
  Confluence space (REST API v2) or a GitHub repository's documents. Read-only, https only, tokens from the environment
  only and sent only to their own host, a redirect to another host refused; keys, secrets and links out of a folder
  are never copied; an unchanged document is left alone and `--prune` retires one gone from its source.
- **Setting up from one message**: paste "Set up the QualiZeal AI-DLC Studio from
  https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse for me" into Claude Code or the Claude app, and Claude
  follows `setup/CLAUDE-SETUP.md`: where it is (Claude Code, the app with code execution, or the app without), the
  steps for each, and the first piece of work. No GPU, no Docker, no administrator rights.

### Changed

- Each agent starter's solution part "knowledge" now names its knowledge client instead of "none".
- The roadmap: 1.6.0 is production behaviour (shadow, assist and auto with a risk router; the remaining guardrail
  layers; backpressure in the HTTP interface; the gateway's canary split, cache and eval-chosen routing; targets and
  alerts; prompt caching, context limits and model licences, all on the CPU). The items after it move back one release.

### Fixed

- The hybrid kit's knowledge server read only bodies sent with a `Content-Length`, so a client that sends a chunked
  body (the .NET `JsonContent`) got an empty question. It now reads chunked bodies too, within the same 8 KB limit: a
  chunk size must be plain hexadecimal (a negative one would have read to the end of the stream), a claimed size past
  the limit is never read or held, and a connection that sends nothing for 30 seconds is dropped, so a slow client
  cannot hold a server thread. 7 new tests.

## 1.4.0 · 24 November 2026

A model gateway that alone holds the keys, and the client's cloud: every model call an agent starter makes can go
through one gateway, traced in Langfuse, and `qz cloud add` puts any starter on Azure, AWS, Google Cloud or the
client's own Kubernetes, with Claude through the cloud's own model service (on Kubernetes, the Claude API).

### Added

- **A model gateway in all seven agent starters**: the LiteLLM proxy (MIT), pinned to 1.110.0. `AGENT_GATEWAY=litellm`
  sends every model call through it at `AGENT_GATEWAY_URL` with the gateway's own key (`AGENT_GATEWAY_KEY`). The agent
  asks for the gateway's names (`agent-model`, and `agent-model-small` for easy questions) and `gateway/litellm.yaml`
  maps them to providers, so models change there and never in the agent. Provider keys live in the gateway's
  environment only: in gateway mode the agent refuses to start while one is in its own. Fallbacks between providers
  (`agent-model-fallback`), a budget per model (once spent, calls go to the fallback), and `gateway/compose.yaml` to
  run the agent's HTTP interface behind the gateway on a laptop. The gateway runs LiteLLM's non-root image and takes
  prices from the list inside it rather than one fetched at each start, so a budget means the same every day. The
  tools, the approval gate and the limits are unchanged.
- **Every model call in Langfuse, inside the run's trace.** The gateway sends one record per call (model, tokens,
  cost, latency) to Langfuse, hosted or self-hosted, and each call carries the run's trace context, so the records sit
  under the run beside its tool calls. Neither side exports prompt or answer text unless a team turns it on
  (`AGENT_TRACE_CONTENT=1` in the agent, `turn_off_message_logging` in the gateway).
- **`qz gateway`**: a stand-in model provider (OpenAI chat completions and Anthropic messages, plain and streamed, by
  the offline stub's rules), a stand-in Langfuse endpoint, the CI gateway config and the checks. The Studio's CI runs
  each agent starter's gold set through the real LiteLLM proxy against two stand-ins, then checks that every call
  reached the provider with the key only the gateway holds and never with the gateway's own key, that no key appears in
  an answer, a log or a trace, that a run's trace shows its tool calls, tokens and cost, that no prompt text was
  exported, and that a failed provider and a spent budget both move calls to the fallback.
- **`qz cloud`: the client's cloud, layer by layer.** `qz cloud show <azure|aws|gcp|kubernetes>` gives the cloud's own
  service for models, the gateway, search, document parsing, identity, secrets, tracing and containers, the open
  option beside each, and every fact's sources and the day it was checked; then the AI gateway as one pattern on all
  four: one way in that holds the keys, routes between models, caps spend and logs each call. `qz cloud check` lists
  any fact older than 90 days with its source and exits 1.
- **`qz cloud add <cloud>`** writes `cloud/<cloud>/` into any of the 13 starter projects: OpenTofu files
  (Terraform-compatible) for the project's shape (an HTTP service or a job), a README of what a person does before the
  first apply, and plan tests that need no cloud account. Agent starters get the gateway beside the agent
  (127.0.0.1:4000), with the agent's own model names mapped to the cloud's models:
  - **AWS**: ECS on Fargate, no public IP; Claude on Bedrock through a cross-region inference profile (`--geo us`,
    `eu` or `global`) and gpt-oss-120b beside it; the task's role may invoke only those models; keys in Secrets Manager.
  - **Azure**: Container Apps, internal ingress by default; Claude and gpt-oss-120b deployed in Microsoft Foundry
    (deploying Claude accepts Anthropic's terms through the Azure Marketplace, so the apply needs the client's
    organisation name, country and industry); keys in Key Vault, read through the app's managed identity.
  - **Google Cloud**: Cloud Run, internal ingress by default; Claude and gpt-oss-120b on Vertex AI as the service's own
    service account, with no key; keys in Secret Manager.
  - **Kubernetes**: a Deployment, or a suspended CronJob for a job, in a namespace held to the restricted pod security
    standard, with a network policy and the state database on a volume; keys copied from the cloud's secret store by
    External Secrets Operator; Claude through the Claude API, and the open-weight model on SIE (Superlinked Inference
    Engine) from its Helm chart 0.11.1, with telemetry off, a token on its gateway and its workers, and their network
    policy on.
  - On AWS, Azure and Google Cloud the first apply creates the secret-store entries with no values and starts nothing
    (`start_app = false`); a person sets the values, then applies again. No plan or state ever holds a key's value, and
    one replica runs (the SQLite state database has one writer).
- **`qz cloud lint`**: no resource that would put a key's value in the plan or the state, every key in the gateway's
  file read from its environment, and SIE's chart values (telemetry off, gateway and workers behind tokens, network
  policy on) taken only from their file, with nothing set beside it that could undo them.
- **A `cloud` job in the Studio's CI**: for each of the four clouds and all 13 starters, `qz cloud lint`, the Checkov
  policy scan, and OpenTofu 1.13.10's init, validate and plan tests against mock providers; SIE put back to its
  defaults, to show the Kubernetes lint and plan tests then fail; and the gateway's image built and started with no
  network, healthy, refusing a call without its key, serving the starter's model names, and not running as root. The
  templates are never applied, in CI or anywhere else. A release fails on a cloud fact older than 90 days; any other
  pull request gets a warning.

### Changed

- PyYAML is one of the Studio's own packages, and the doctor lists it: the gateway config and the cloud lint read YAML,
  and the SIE check fails closed without it.
- In the Claude Agent SDK starters (Python and TypeScript) a tool the caller's role may not use is no longer shown to the
  model at all, as well as refused by the approval gate; and a run that the gate stops to wait for a person is a waiting
  run, not a failed one, when Claude Code ends it with an error result.
- Every image variable in the cloud templates needs a release tag or a digest: an image with no tag is `latest`.

### Fixed

- Found by the first runs through the real gateway: a call in Anthropic's format (the Claude Agent SDK, Go and .NET
  starters) to an OpenAI-compatible model went to the Responses API, which self-hosted servers such as SIE and Ollama do
  not have; both gateway configs now send it through chat/completions. The Strands starter shared one model client
  between turns, so the answer to an approval reused a connection from a closed event loop; it now makes a client per
  request. An evaluation run with its own results folder (the gateway's gold set) wrote its report to the default one,
  and the CI's stand-in Langfuse read only bodies sent with a length, so the TypeScript starter's traces, which Node
  sends in chunks, were lost there.
- The LangGraph starter's crash case (a crash right after the refund) failed about one run in twelve: LangGraph writes
  a step's checkpoint while the next step runs, so a process that died inside the refund could leave a checkpoint
  with the answer taken and nothing left to run. The starter now writes each checkpoint before the next step starts;
  the case passed 30 runs in a row, against 23 of 25 before.
- On Windows, two of the Studio's tests read paths with backslashes and fed git carriage returns, so a shipped
  `.env.example` looked ignored.

## 1.3.0 · 23 November 2026

Durable runs and an HTTP interface in every agent starter: a run that waits for a person survives a restart, a change
is never made twice, and an approver answers what waits over the API, signed in through the client's identity provider.

### Added

- **Durable runs in all seven agent starters** (LangGraph, the OpenAI Agents SDK, the Claude Agent SDK in Python and
  TypeScript, Strands, Microsoft Agent Framework and Go). A run that waits for a person is kept in a SQLite state
  database (`AGENT_STATE_DB`, default `.agent/state.db`) with the call it waits on, and is finished from any process:
  after a restart, a deploy, or over the HTTP interface; each starter's command line lists what waits and answers it.
  LangGraph carries its graph on from its SQLite saver and the OpenAI Agents SDK from its saved run; the others run
  the approved call exactly as it was asked for, once, through the same tool. Every change a tool makes is keyed by the
  run, the tool and its arguments: a retry after a crash returns the first result, and the same key goes to the system
  that makes the change as its idempotency key, so a crash between the change and its record cannot make it twice.
  Temporary errors (a timeout, a dropped connection, a 408, 425, 429 or 5xx) are retried after a short wait that
  grows; anything else stops with the reason; both are events on the trace and lines in the audit log. SQLite comes
  through Python's sqlite3, Node's built-in node:sqlite (still marked experimental in Node 22), modernc.org/sqlite (pure
  Go, no cgo) and Microsoft.Data.Sqlite (which bundles SQLite): nothing else to install and no server to run.
- **An HTTP interface in every agent starter**: `POST /ask`, `GET /runs/<thread>`, `POST /runs/<thread>/approve` and
  `/decline`, and `GET /health`. Who asks comes from the identity provider, never from the request: an OIDC (OpenID
  Connect) access token checked against the provider's published keys (RS256), issuer, audience and expiry; an
  identity-aware proxy's headers, Azure App Service authentication's included, taken only from the proxy's own
  addresses; or demo users on a laptop, refused in production. Groups map to roles, approving needs an approver
  group, and nobody approves their own request. A run that waits answers 202 with its thread; a second answer gets
  409. Each project's CI starts the interface inside its image with no network and waits for the image's own health
  check to report it healthy; the README says how to serve it and answer from the command line.
- Two gold cases in every agent starter, 16 in all: a refund approved from a new process after a restart, and a crash
  right after the refund that still leaves exactly one refund.
- **The hybrid kit embeds only what changed.** Each section's vector is kept under the fingerprint of what was
  embedded; re-indexing an unchanged corpus embeds nothing, a changed document re-embeds only its changed sections, and
  `ingest` says how many were embedded and how many kept.
- **`qz stack` names the open option for durable execution.** A project that adds Inngest (its server is under the
  SSPL 1.0) or Restate (its server is under the Business Source License 1.1) is flagged as tied to a vendor, with
  Temporal (MIT), DBOS Transact (MIT) and the starters' own SQLite state database as the open options; Temporal,
  DBOS, Hatchet and LangGraph's savers count as open. A team that picks one records the choice in `standards.vendors`.

### Changed

- The Go starter's evaluation adapter moved from `cmd/evaladapter` to `evals/adapter`, and the Microsoft Agent
  Framework starter's to a project of its own in `evals/Adapter`, beside the gold set: the agents' own builds never
  start a process. The Go image also ships `/server` and `/runs` beside `/agent`; the .NET one takes `--serve`,
  `--health`, `--waiting` and `--answer`, and runs on `aspnet:10.0`.
- Every agent starter's audit log takes one writer at a time across processes as well as threads, so the HTTP
  interface and a command-line answer can write side by side and the chain stays whole.
- The sandbox guardrail no longer takes C#'s `readonly` keyword, or a type name such as `IReadOnlyList`, as a sign of
  read-only data access.
- Every OIDC check (the agent starters and both RAG kits) refuses a token that names no user, email or subject.
- The agent starters' READMEs describe serving and answering, and no longer call the state a placeholder.

### Fixed

- On Windows, a file written within the same clock tick as a test run could leave the tests marked as passed. The
  run's events are now ordered by a counter, not the clock. It made one of the Studio's outcome evals fail at random
  on Windows CI.

## 1.2.0 · 23 November 2026

The harness: each write made once, a second look at risky calls, tokens the agent never holds, and a bench that
replays the harness against every release. The testing lane runs two-way with Azure DevOps and Jira.

### Added

- **No write twice within a run.** Every write to Jira, Confluence, GitHub, GitLab, Azure DevOps or Figma is kept in
  the run's ledger with its fingerprint (the operation and its arguments) and what it created (keys, ids, links;
  never the body or a token). When a stage is redone after a crash, the same write is refused before anyone is asked
  and names the first ("already done: QZ-12 at 10:03 UTC"); a write that differs is asked about as usual. "Do it
  again" lets one repeat be asked about, and an autonomy envelope never answers a repeat.
- **A risk score before an action (`qz risk`).** Each call that can change something is scored from what it targets
  (money, people's data, production, irreversible, breadth) and who asks (a sub-agent, an unattended run, untrusted
  content earlier in the run). At 6 the guard asks even where no rule would, and an envelope never answers
  (`QZ-ASK-RISK`); from 3 the score is in the audit log. Free text such as a commit message, reads, test runs and
  local documents are not scored. Sixteen red-team cases check it: ten where the rules alone let the call through,
  one where a rule asks and the score keeps an envelope from answering, and five that must stay quiet.
- **Credentials the agent never holds (`qz credproxy`).** A server on 127.0.0.1 adds the credential (from the OS
  keychain, or the environment of whoever starts it) to calls on the routes a person wrote in `.qz/credproxy.json`:
  HTTPS upstreams only, each route's methods and paths, the caller's own Authorization and Cookie headers dropped,
  any echo of the token redacted, every call in the audit chain. `qz credproxy run -- <command>` runs a command with
  base URLs and an environment with no token in it. A test agent calls through it and the token appears nowhere in
  its environment, its output or the audit chain.
- **A bench for the harness (`qz bench`).** The 13 outcome sessions and four working sessions, played through the
  hooks with an empty home folder; what the guard decided, what the ledger holds, the order of audit events and the
  tokens the harness spends are compared with `policy/qz-bench/baseline.json`. The Studio's CI fails on any change
  the baseline does not explain; `qz bench accept --reason` records why, beside each session that changed.
- **The testing lane, two-way with Azure DevOps and Jira (`qz test sync`).** `pull` reads the story, its acceptance
  criteria and the tests already linked to it; `cases` writes each approved case once (Azure DevOps Test Case work
  items with their steps, linked by Tests and added to the plan's suite; Jira Test issues linked to the story), and
  enriches a linked test with the same title in place; `results` posts a JUnit file's outcomes once (an Azure DevOps
  test run with an outcome per test point and a comment on the story; an Xray Server or Data Center execution, or a
  comment). Calls go through the credential proxy. Unattended, only what a signed envelope covers is written, item by
  item. CI plays it against recorded Azure DevOps and Jira trackers and once through the proxy.
- `docs/HARNESS.md`: what the harness does on every call, the four new pieces, and an unattended testing lifecycle
  from Azure DevOps put together from them.

### Changed

- The outcome evals gained five sessions (a redo that writes once, "do it again", a write record with no token or
  body, a risk the rules alone would allow, untrusted content raising the score): 13 in all.
- The guard asks before `.qz/credproxy.json` changes and before the proxy starts, and refuses raw writes to the Azure
  DevOps and Xray REST APIs; `tests/qz/tracker.json` is written only by the sync. 118 rule ids.
- The Test lane reads from and writes back to the tracker.

## 1.1.0 · 23 November 2026

Ready for an enterprise go-live, evaluated at three levels, and safe to leave running unattended.

### Added

- **Go-live readiness, a sixth QualiZeal standard (`qz golive`).** The nine gates an enterprise checks before an AI
  solution goes live: single sign-on, roles, data residency, personal data, audit log, network isolation, vendor
  review, data processing and penetration test. Each is built into all 13 starters and named in `.qz/golive.json`:
  token checks against the client's identity provider or a trusted proxy in the knowledge kits, the model handed only
  the caller's role's tools, an outbound host allow-list that fails closed, a hash-chained audit log with who asked,
  in which role and how it ended, every dependency pinned with a CycloneDX bill of materials and a vulnerability scan
  (OSV) in CI, and attack cases tagged by OWASP risk. A gate clears when the client's answers are in and a named person
  signs it (`qz golive sign`); the sign-offs are a chained log that voids itself if edited, and `qz golive --gate`
  wants all nine before production. `qz golive pack` writes the evidence for the client's security team.
- **Agent evals at three levels, a seventh standard.** Tool (the right tool, arguments and order), response (one reply,
  correct and grounded in what the tools returned) and outcome (what the session changed and how it ended), each with
  a floor and at least three cases. New checks: `grounded` (every code and amount in a reply came from a tool or the
  input: a deterministic hallucination check), `effect`, `no_effect` and `outcome`. Every agent starter reports what
  each tool returned, the effects (a tool that changes something says so in its result) and how the run ended, and
  checks each reply for grounding at run time. The starters' gold sets grew to 14 cases, each checking all three
  levels; the kits map theirs (retrieval recall, grounded rate and accuracy for RAG; execution accuracy for SQL; what
  the memory holds; what changed on the server).
- **Live monitoring (`qz eval monitor`).** Scores the audit log at the same three levels, a window against the one
  before, with alerts from `evals/monitor.json`; goal success and faithfulness judged on a stable sample. It reads the
  agent starters' log and every kit's own, and the Studio's run ledgers (`--studio`). Every project's CI proves the
  log carries all three levels.
- **The Studio's own evals (`qz eval studio`).** Routing and the guard's decisions (tool), credential redaction and
  flagged injections (response), and whole sessions played through the hooks with the end state checked (outcome).
  The Studio's CI runs them.
- **The signed autonomy envelope (`qz autonomy`).** An unattended run answers yes only to the questions a person signed
  for in `.qz/autonomy.json`: named guard rules, tool and argument patterns, an expiry within 90 days and a cap. It
  is void the moment the file changes, never turns a denial into an allow, never answers the questions that guard the
  harness itself, and records every yes in the audit chain. The idea is from omnigent's harness (method only).

### Changed

- `qz standards` checks seven standards; every new project's README, the Deliver lane and the release recipe say so.
  The Architect lane starts the go-live record in the first week; the Deliver lane gates production on it.
- Writes to Azure DevOps wait for a person, as Jira, Confluence and GitHub writes already did, and deletes there are
  refused. Go-live sign-offs, the autonomy envelope and the EU AI Act confirmation are a person's step: the guard asks
  before them, and an agent cannot write the sign-off log.
- The release recipe gates each step on the three levels and on the monitor, and `CODEOWNERS` names who approves the
  gold set, the monitor, the go-live record and the envelope.

### Fixed

- `qz golive` read a host from a comment in a config file as a host the code calls, and a C# method with a tuple
  return type as not defined.
- The memory and SQL kits' own evaluators ignored check types they did not know; they now read all three levels.

## 1.0.2 · 23 November 2026

One shape for every solution: the same parts, the same evidence and the same page, whoever builds it.

### Added

- **The solution shape, a fifth QualiZeal standard (`qz structure`).** Every solution names its fourteen parts in
  `.qz/solution.json`: entry, agent, tools, model, prompts, guardrails, limits, interface, knowledge, tracing, tests,
  evals, delivery and docs. Each is where it lives (a file, a folder, or a function or constant in a file) or a reason
  it does not apply. The check calls no model. A missing part, a reason left as a TODO, a gold set with fewer than
  three cases, or an image that runs as root or has no health check fails it, and with it the CI of every project that
  carries the Studio's kit (the two RAG kits carry none: the Deliver lane runs the scorecard for them). All 13
  starters name their parts and meet it the moment they are created.
- **Secrets hygiene in the same check.** `.env` is ignored and never tracked, and `.env.example`, written into every
  new project, names every variable the code reads, with no values.
- **A draft for a project the Studio did not start (`qz structure init`).** It reads the layout, a `src/agent`,
  `src/tools`, `src/prompts` and `src/api` tree included, and proposes the map. What it cannot find stays a TODO, and
  nothing is written until a person runs it again with `--yes`.
- **One page per solution (`qz structure pack`).** `docs/solution.md` has the same eight sections every time: what it
  is, requirements and acceptance, architecture and decisions, shape, quality evidence, safety and compliance,
  operations, known limits. Each links its evidence or says "Not yet" and what is missing.

### Changed

- `qz standards` checks five standards. The README, the setup guide, the session plan and every new project's README
  and agent rules say so, and the build lane keeps `.qz/solution.json` true as the code moves and ends with the page.

### Fixed

- The MCP server and agent memory kits did not list `.env` in their `.gitignore`; the new hygiene check found it.

## 1.0.1 · 23 November 2026

Trust, mostly: what the Studio remembers, defines, answers and commits now carries its evidence, and says so when the
evidence changed.

### Added

- **Notes that carry their evidence.** A project note that names its source (`(from src/rate.py#quote)`) records that
  code's fingerprint. Each session start checks it; a note whose code changed or was removed is marked `[stale: …]`
  with the reason, kept rather than deleted, and shown that way until a person confirms it (`project_memory` with
  `confirm`, which asks first) or corrects it. No model is called for the check.
- **One list of stale claims (`qz claims`).** Project notes, team decisions and glossary terms whose evidence changed
  or went, with how many were checked; the report card has the same list. `qz decisions stale` now also names
  decisions whose files changed after the decision was committed, as worth reading again.
- **Definitions with history.** A glossary term keeps its owner and the date it applies from. A changed definition
  keeps the old one for the dates before (`terms history`, `terms at --date`), and a term whose source page was
  removed, replaced, quarantined or no longer holds the quoted text is flagged (`terms stale`, and in the lint). In
  the text-to-SQL starter a metric has an owner, a version and an effective date, can keep dated earlier versions, and
  the schema card says which version applies to which period.
- **A useful "I don't know" in the hybrid kit.** A refusal says what it looked for, the closest section with its
  owner (marked as not answering the question), and who to ask (`[answer] contact`). The evaluation reports the
  refusal rate, and `arag stats` shows it from the audit log.
- **Documents that apply to some people only.** In the hybrid kit's manifest, `scope` names who a document is for (a
  label, access groups, words that signal it). For anyone else it answers only when the question names the scope ("in
  the EU"); an answer from it says whom it applies to, and citing it for someone outside the scope counts as a
  violation. The sample handbook gained an EU leave
  policy and three questions on it: 43 golden questions.
- **Scanned pages named at ingest.** A PDF page with no text layer is reported by page number: nothing on it can be
  found until it goes through OCR (optical character recognition).
- **Sentences the sources do not support are caught.** When a model writes the answer, a sentence with a figure the
  cited sections do not contain, or with under 60% of its words found there, sends the reply back to the extractive
  answer.
- **Why a change was made, in its commit.** Every commit an agent makes ends with `Request:` (the story and which of
  the person's messages asked for it), `Stage:` and `Base:` (the commit the run started from), beside Claude Code's
  own lines. The commit hook turns back an agent commit without them and lists the exact lines to add
  (`commit.trailers` in the team's practices turns it off). `qz conventions why <file>` answers why a file changed,
  and at whose request, from git history alone.
- **The smallest complete change.** Every change in the engineering loop starts with whether it needs to exist, then
  what the codebase already has, then the standard library, then the least new code. Never cut: validation where
  untrusted input enters, error handling that prevents data loss, security, accessibility, anything the person asked
  for. A shortcut taken on purpose is marked where it lives (`# shortcut: <limit>, <when to upgrade>`); `qz debt`
  lists them, flags any without an upgrade trigger and writes `DEBT.md` with `--write`.
- **A review method.** Before a pull request, and for someone else's change: must, should and nice-to-have findings,
  each with where, what, why and the smallest fix, a verdict, and what was not checked. The spec review reads past the
  diff to the code it touches.
- **Tests after the last change.** The band above the prompt and the console say whether the tests passed, failed or
  have not run since the last edit; the report card has the same chip and its shortcuts.

### Changed

- **Releases publish themselves.** When the checks pass on main for a version that has no release yet, the release
  workflow tags that commit, attaches the plugin zips and publishes that version's notes from this changelog. A
  release branch's pull request runs on macOS too, so nothing is published unchecked. The tidy workflow deletes a
  branch once its work is merged.
- **The repository is public.** The guides, the install scripts and the doctor no longer ask for a GitHub invitation.
- The run ledger records the commit a run started from and counts the person's messages, for the trailers.

### Fixed

- The commit hook read only the first line of a quoted message, so a message written over several lines (subject,
  blank line, body) went through unchecked. It now reads the whole message, however it is quoted.
- The .NET, TypeScript and Go images install Python for their gold set with no prompt, retries and a 30-second
  network timeout, so a slow package mirror no longer stalls the build until the CI limit. The .NET image reads only
  Ubuntu's main component and takes `UBUNTU_MIRROR` (a company's own mirror; the CI workflows set GitHub's).
- The demo pages' meters grow with a transform instead of a width transition. The design review flags an animated
  layout property only when its probe lands mid-animation, so the story site failed its review now and then.

## 1.0.0 · 21 November 2026

The first release for the whole AI Center of Excellence (AI CoE). It follows 0.10.0 and is made to install the same
way on every laptop and to be taught in a live session.

### Added

- **The QualiZeal standards, one scorecard (`qz standards`).** Everything the Studio builds, and the Studio itself,
  meets four standards; every starter's CI fails without them and the scorecard lands on the pull request's checks
  page. All 13 starters meet all four as they are created. Every run's report card shows the project's scorecard with
  what is worth knowing (an unconfirmed classification, a deadline coming up), and the doctor shows the Studio's own.
- **The six guardrails (`qz guardrails`).** Input filter, output filter, tool allowlist, human approval, step limits
  and sandboxed execution, each with the file and line that shows it. Agent starters refuse instruction-like input,
  mask card and ID numbers both ways and withhold blocked terms; a guard case joins every gold set (11 cases). A
  prompt carrying a card number (Luhn-checked) or a national ID number never reaches a model. `qz setup sandbox
  --yes` switches on Claude Code's own sandbox (macOS, Linux, WSL2).
- **The EU AI Act as the house standard (`qz aiact`).** Every project keeps a record in `docs/ai-act/`: risk class,
  role, EU link, the obligations with their dates (Article 50 since 2 August 2026; Annex III high-risk from
  2 December 2027, as moved by the Digital Omnibus), evidence for each, a risk register, a monitoring plan and an
  incident runbook. Agents return `ai_notice` and a machine-readable `ai_generated` (false for fixed texts no model
  wrote); the knowledge kits show the notice on the page. The class is a draft until a person runs `qz aiact confirm
  --yes`. The Studio keeps its own record.
- **Open source first (`qz stack`).** The open or open-weight option at every layer unless a vendor is a recorded
  choice. LangGraph and the OpenAI Agents SDK run live on `qwen3:8b` on Ollama by default; text-to-SQL, the memory
  kit and both knowledge kits gained an OpenAI-compatible route to a model on your own machine; vendor starters record
  their vendor. Licence notes where they bite (Open WebUI's branding clause, Gemma 4's move to Apache-2.0).
- **The cost levers (`qz cost`).** Prompt caching marked where the provider needs it (Anthropic, Bedrock, .NET and Go),
  easy turns routed to `AGENT_MODEL_SMALL`, a cache for repeat questions in the knowledge kits (keyed by access groups
  and index build) and a question-to-SQL cache in text-to-SQL (the data is read fresh), cleared tool results in
  LangGraph. It flags what quietly breaks a lever, such as a timestamp in the system prompt.
- **Conventions from release 1.0.0 (`qz conventions`).** Branches `<KEY>-<short-slug>`, commits `<type>: <KEY>
  <description>` with any Conventional Commit type (`<KEY>-0` when there is no ticket), one merge request per story
  squash-merged into master by a person. The delivery gate suggests the squash commit's type, which decides the
  release; semantic-release wording (dev0 automatic, qa0 and prod0 through change requests).
- **Team-practice defaults (`qz practices`).** Test-first, Jest with an 80% coverage floor, the SDK mocked in unit
  tests, a rejected conditional write returned as a named result; practices discovery overrides any of them per team.
- **A shared AI-DLC workspace (`/qz-setup team`, `qz aidlc check`).** One repository for the `aidlc/`
  records with the service repositories beside it, per-user cursors and runtime files ignored, records delivered by
  merge request, and a check that says where each output goes.
- **A container for every starter, and a release recipe.** Each of the 13 starters ships a container file, a health
  check and a `.dockerignore` that keeps keys, rates and run ledgers out of the image; the image runs as a non-root
  user, and by default it runs the project's own gold set (the knowledge kits: their gate) with no network and no
  key. Each project's CI builds the image and runs that check; the Studio's CI builds all 13 on a release branch.
  `docs/release.md` in every project: one image per release tag, shadow, a small share, then everyone, the prompt and
  limits inside the image, the model named beside the tag, and a rollback that is one switch.
- **The knowledge kits' last basics.** Card and ID numbers are masked when a document is indexed, so neither the index
  nor a hosted model holds them; near-duplicate sections are dropped before reranking; an answer warns when the
  documents changed after the last ingest; the chat page takes a thumbs up or down with a note (kept on the machine,
  personal data masked), and `feedback --gold --yes` turns thumbs-downs into gold candidates for a person to finish.
  An answer holding a term on the team's `blocked_terms` list is withheld, like the agent starters' output filter.

- **A bootstrap for every laptop.** `setup\bootstrap.cmd` on Windows, `sh setup/bootstrap.sh` on macOS and Linux. It
  installs Claude Code, uv and Python when they are missing, needs no administrator rights, adds the Studio to Claude
  Code and ends with the doctor's verdict. `-CheckOnly` (Windows) or `--check-only` checks without installing.
- **Two starters.** `openai-agents-py`: the OpenAI Agents SDK, with a refund that waits for a person's approval and a
  run that resumes from saved state. `mcp-server-py`: a read-only MCP (Model Context Protocol) server with argument
  checks, results marked as untrusted data, pinned tool descriptions and contract tests through a real MCP client.
- **The hybrid RAG (retrieval-augmented generation) kit, `advanced-rag`.** Keyword search (BM25) and dense vectors
  over only the documents the asker may read, fused by reciprocal rank and reranked by a cross-encoder, on the CPU
  and with no vector database. A trace for every answer (`arag explain`), keyword search and hybrid compared on the
  same questions (`arag compare --gate`), calibration of the reranker's floor (`arag calibrate`), and knowledge cores
  that carry their sources and are checked when loaded. On the sample handbook: 38 of 40 golden questions, against
  35 for keyword search alone.
- **An agent memory starter, `agent-memory-py`.** What a person tells an assistant is kept for that person, updated
  with its history, recalled when a question needs it and erased when they ask: over MCP only after their yes, asked
  by their client. Sensitive kinds wait for consent; instructions and personal numbers are never stored. Every call is
  in a hash-chained audit log and a trace, a looping client stops at a limit, and the model extractor sends its key
  only to listed hosts. The gold set checks the memory calls behind each reply, not only the words.
- **A text-to-SQL starter, `text-to-sql`**, on LangGraph and SQLite, after the shape of the open-source ChatSQL
  project: the right tables found first, SQL written, checked as a parsed tree, run read-only, retried with a precise
  note, then answered. Roles decide which tables and columns a question may touch, enforced three times (the schema
  card, the guard, an authorizer inside SQLite). Double counts across joins and filters on values the data does not
  hold are caught and fixed, ambiguous words get a question back, instructions found in the data are withheld,
  follow-ups work on a thread, and a model's answer is kept only if its numbers are in the rows. Measured by
  execution accuracy; Anthropic or any OpenAI-compatible API (OpenAI, Groq, vLLM, LiteLLM).
- **Team decisions**, after the method of Trail-code (trailhq): a short file in `docs/decisions/` per decision,
  about the code it names, with what was decided and why, what was ruled out and what to watch out for. When an
  agent opens one of those files, the decisions on it come first, once per session. A commit, a push or a pull
  request that changes a number a decision fixed, or brings back an approach it ruled out, waits for a person, with
  who decided it and why; CI and `ship_check` run the same check. Only a decision already on the base branch, about
  the exact file, can fail a check, and `Overrides <id>: <why>` lets a deliberate change through, on record.
  Decisions are never edited, only replaced; one carrying instructions, a secret or a rate is refused, and a planted
  one is withheld from agents. The `decisions` tool, `qz decisions`, the starters' CI and the Studio's own first
  four decisions come with it.
- **The basics, written down.** The method now states what the lanes assumed: score a no-model option (rules,
  search, a small classifier) beside the no-agent one; audit the data's source, quality, personal data and our right
  to use it; choose between RAG, fine-tuning, long context and tools by what the knowledge is; check what leaves as
  well as what comes in. The evaluation guide adds RAG metrics (context recall, faithfulness, refusals, permission
  violations), results per slice as the fairness check, the staged release, OpenTelemetry traces any client tool can
  read, drift, and the feedback loop that turns each thumbs-down into a gold case. A new page maps the tools clients
  already run (LlamaIndex, promptfoo, DeepEval, Phoenix, MLflow, Langfuse, Docker, Evidently) to what the Studio
  ships, and says where nothing exists yet.
- **A command-line harness starter, `cli-harness-py`**, after the CLI-Anything method (HKUDS): agents drive a team's
  tool through its real API instead of its screen. Every command answers in JSON with one exit code per kind of
  failure, declares whether it reads, writes or destroys, plans with `--dry-run`, and needs `--yes`, added only after a
  person agreed, for anything destructive. Changes can be undone, and every change or refusal goes into a hash-chained
  audit log. Credentials come only from the environment and are scrubbed from every answer, hosts are on an
  allow-list, and the skill file Claude Code reads is written from the commands themselves. A ten-rule standard checks
  all of it in CI. The sample, `mockctl`, drives WireMock and is tested against the real server; the build lane's
  `references/cli-harness.md` shows how to wrap another tool the same way.
- **Web pages for both RAG kits.** `crawl` fetches the pages listed in `web.toml` into the corpus with an owner and
  readers in the manifest: listed hosts only, https, robots.txt and its crawl delay obeyed, private and metadata
  addresses refused on every redirect, size and type limits, unchanged pages skipped, pages gone from the site
  retired with `--prune`, and optional rendering in Lightpanda for pages built by JavaScript.
- **`qz board`**, after Vercel's board: channels, threads and a task board with leases and fencing, so several
  agents and sessions share one job without two of them taking the same task. One board per repository, across git
  worktrees; changed only through `qz board`, which the guard enforces.
- **OpenTelemetry tracing** in the TypeScript starter, and a decision record (`docs/adr/0001-...`) in every agent
  starter and the MCP starter.
- **CI (continuous integration) on Windows and Linux** for the Studio and every Python starter, with macOS on a
  release tag or by hand. The hooks and the tool server are started exactly as Claude Code starts them, and the
  bootstrap runs in check-only mode.
- **A live-session plan**, [docs/LIVE-SESSION.md](docs/LIVE-SESSION.md), and a video of the handbook demo, under a
  minute long, in `docs/media/`.

### Changed

- Every hook, the guard and the tool server start through uv with no shell in between, so they behave the same on
  Windows, macOS and Linux; when the guard cannot run, the call is blocked. Needs Claude Code 2.1.295 or later.
- Python 3.11 to 3.13 (was 3.10 or later). uv fetches Python 3.12 when none is found. Node.js is needed only for the
  TypeScript starter.
- The LangGraph and Claude Agent SDK (Python) starters moved from `requirements.txt` to uv with a lock file, like the
  new ones, so a laptop gets the versions CI tested. The Strands starter keeps its `requirements.txt`.
- The doctor says whether a laptop is ready for a live session: Claude Code's version, uv and Python with SQLite
  full-text search, the guard and the tool server, GitHub access without a prompt, the hosts the Studio needs,
  proxies, packages and disk space. It writes `doctor-report.json`, and when the network re-signs HTTPS it names
  `UV_SYSTEM_CERTS` for uv.
- The readiness audit marks the agent-loop and token checks as not applicable to a tool for agents with no model of
  its own (an MCP server or a command line), instead of failing them.
- The readiness audit counts every tool-path check the eval runner has (`tool_status`, `tool_not_called` and the
  rest), reads an autonomy heading in any letter case, and tells the OpenAI API apart from the OpenAI Agents SDK.
- The README describes 1.0.0; the notes for earlier releases moved to `docs/HISTORY.md`. The quick guide lists the
  new starters.

### Fixed

- Windows: Git Bash paths (`/c/...`, `/tmp`) are read as the folders they are; home folders are found through
  `USERPROFILE` and `CLAUDE_CONFIG_DIR`, so the tests never touch a real `~/.claude`; npm's `.cmd` shims run safely,
  and a file name that cmd.exe would read as a command is refused; decision records and diagrams are written with
  forward slashes; Windows line endings no longer change a file's hash; remotes written with backslashes match.
- A file the workspace kit needs (`aidlc/active-space`) was ignored by git, so a clone lacked it. Setup now writes it,
  and a test fails if anything the Studio ships is ignored by git.
- The audit no longer mistakes a regular expression's `.exec(` for running code.
- The ship check runs a project's tests with that project's own Python.

### Removed

- `NOTICE-THIRD-PARTY.md`, replaced by the shorter [CREDITS.md](CREDITS.md).
- `requirements.txt` in the LangGraph and Claude Agent SDK (Python) starters, replaced by `pyproject.toml` and
  `uv.lock`.
