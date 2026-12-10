# QualiZeal AI-DLC Studio · quick guide

Version 1.17.0. Prepared by Prashobh Paul, QualiZeal AI Center of Excellence (AI CoE).

AI-DLC is the AI-Driven Development Life Cycle. The Studio is two Claude Code plugins: `qz-aidlc` (the lanes, tools and harness) and `qz-console` (a live map of the run, desktop only). Inside Claude, `/qz-aidlc:qz-help` shows any section of this page.

## Commands

Type a command, then one line saying what you need. Every command starts a run, so time, tokens and approvals are recorded against it.

| You want | Type | You get |
|---|---|---|
| Not sure where to start | `/qz-aidlc:qz` and say it in one line | The conductor picks the lane and starts |
| A home for the work | `/qz-aidlc:qz-project Claims Triage Agent` | A project folder with `code`, `docs`, `ppts`, `guides`, `architecture`; results are filed there as they are made |
| An architecture | `/qz-aidlc:qz-architect claims triage agent for a mid-size insurer` | Requirements, stack decision with reasons, feasibility check, diagrams at three levels, decision records |
| An architecture that moves | `/qz-aidlc:qz-architect motion how a claim is triaged, for the client's architects` | One reviewed spec, then a page that plays, a looping GIF, an MP4 video and an animated PowerPoint |
| An agent project to start from | `/qz-aidlc:qz-build langgraph` (or `openai-agents-py`, `agno-py`, `claude-agent-sdk-py`, `claude-agent-sdk-ts`, `strands-agentcore`, `maf-dotnet`, `go-anthropic`) | A runnable project with an approval gate, limits, tracing, a gold set and CI (continuous integration) |
| A crew of agents other teams' agents can call | `/qz-aidlc:qz-build crewai-a2a` | A CrewAI planner and two workers, each with its own tools and limits in code, each an A2A (Agent2Agent) agent with a caller token and a separate approver token; the gold set checks which agent did what |
| The agent from n8n or Dify | In any agent project: `integrations/n8n/agent.workflow.json` (import it into n8n) · `integrations/dify/agent.openapi.json` (a Dify custom tool) · a hybrid kit's `POST /retrieval` (Dify's external knowledge) | Webhooks and a tool that pass on who is asking and never approve; `evals/eval.workflow.json` sends the safety and approval cases through the workflow and they must still pass |
| A mobile app for an agent, with its tests | `qz build mobile react-native <folder>` (or `android`: Kotlin and Java; `ios`: Swift and Objective-C) | The Refund Desk on a phone, a client of the agent's interface with no key: story RD-14's ten cases, a test per case, CI, and `qz mobile check` (no key, no model SDK, the AI notice, replies as text, https) |
| An agent and the documents it answers from, with a pipeline | `qz build solution langgraph <folder>` (any agent starter) | One repository: the agent, the knowledge service in `knowledge/` with who may read each document, an MCP tool, `compose.yaml`, the test lane's cases automated over HTTP, and one pipeline written out for GitHub Actions, Azure Pipelines and GitLab CI; production waits for a person |
| A tool server other agents can call | `/qz-aidlc:qz-build mcp-server-py` | A read-only MCP (Model Context Protocol) server: checked arguments, results marked as untrusted data, pinned tool descriptions, contract tests through a real MCP client |
| Memory for an agent | `/qz-aidlc:qz-build agent-memory-py` | Kept per person with its history, recalled when it helps, erased after the person's yes; sensitive kinds only with consent; a library, a command line and an MCP server |
| Questions answered from a database | `/qz-aidlc:qz-build text-to-sql` | A read-only, role-scoped LangGraph agent: SQL checked as a parsed tree, double counts and wrong values caught and retried, follow-ups, execution accuracy on a gold set |
| A shared AI-DLC workspace for a team | `/qz-aidlc:qz-setup team` · `qz aidlc check` | One repository for the records (intents, memory, code knowledge, team knowledge) with the service repositories beside it; per-user cursors and runtime files ignored; a check that says where each output goes and whether git agrees |
| AWS AI-DLC's engine, kept current | `qz aidlc engine status` · `qz aidlc engine check` · `qz aidlc engine install` · `qz aidlc engine upgrade <version> --from <folder>` | The release the Studio pins and the one the workspace runs; a newer AWS release and each change in its notes that touches us; AWS's own installer, run only when it matches the pin, then the QualiZeal guardrails put back. Install and upgrade ask you first |
| The branch, the commits and the merge request | `qz conventions` on a story branch (also inside `ship_check`) | Whether the branch (`<KEY>-<short-slug>`) and commits (`<type>: <KEY> <description>`) fit, the squash commit to use as the merge request's title, and what merging releases: the next version, dev0 on its own, qa0 and prod0 through change requests |
| The six guardrails | `qz guardrails` on a project · `qz guardrails --studio` | Input filter, output filter, tool allowlist, human approval, step limits and sandboxed execution, each PASS, PARTIAL, MISSING or not applicable, with the file and line that shows it. Every starter and the Studio pass all six in CI |
| The QualiZeal standards | `qz standards` on a project · `qz standards --studio` | One scorecard: the six guardrails, the EU AI Act, open source first, the cost levers, the solution shape, go-live readiness, agent evals and controls, MET or NOT MET with the evidence for each. The CI gate in every starter; it also lands on the pull request's checks page |
| Controls and their proof | `qz controls` · `qz controls --gate` | `docs/controls.md`: each control mapped to the EU AI Act, the OWASP Top 10 for LLM applications (2025) and the NIST AI RMF, each naming the gold case, file or check that proves it; fails on missing evidence or an uncovered risk, article or NIST function |
| The comparison with AWS AI-DLC | `qz comparison` · `qz comparison --aws <checkout> --gate` | `docs/COMPARISON.md` checked row by row: each claim for the Studio names its test, each claim for AWS is in AWS's words at the pinned release; where AWS is ahead, the page says so |
| Ready for an enterprise go-live | `qz golive` · `qz golive init` · `qz golive sign <gate> --by --role --ref --yes` · `qz golive pack` | The nine gates (single sign-on, roles, residency, personal data, audit log, network, vendor review, data processing, penetration test): built in, answered, signed by a named person; `--gate` before production; `pack` writes the security evidence |
| Unattended runs | `qz autonomy` · `qz autonomy init` · `qz autonomy sign --by --role --ref --yes` | The questions an unattended run may answer yes to, signed by a person: rules, patterns, expiry and cap; void when the file changes; every yes in the audit chain |
| Tokens the agent never holds | `qz credproxy init` · `qz credproxy store <name>` · `qz credproxy check` · `qz credproxy run -- <command>` | A proxy on this machine adds the credential (from the OS keychain) to each call on the routes a person wrote in `.qz/credproxy.json`; the command gets base URLs and an environment with no token; every call in the audit chain |
| How risky a call is | `qz risk "<command>"` (or `--tool mcp__… --input '{…}'`) | The score and each factor: money, people's data, production, irreversible, breadth, and who asks. At 6 the guard asks even where no rule would, and an envelope never answers |
| The harness, checked against the last release | `qz bench run` · `qz bench accept --reason "…"` · `qz bench show` | The same scripted sessions played through the hooks; a change in decisions, the ledger, the audit order or tokens is a finding until the baseline is updated with its reason (CI runs it) |
| Evals at three levels, and live | `qz eval run` · `qz eval lint` · `qz eval monitor` · `qz eval monitor --slo` · `qz eval route` · `qz eval studio` | Tool, response and outcome, each with a floor and at least three cases; the monitor scores the audit log at the same levels and alerts on a drop, and with `--slo` checks each agent's targets (errors, latency, grounded rate, approval wait, cost per run); `route` writes `evals/route.json`, the kinds of request the small model passed on the gold set; `studio` runs the Studio's own |
| Production failures as regression tests | `qz eval harvest --log <audit> --traces <export> --labels <labels>` · `qz eval candidates` · `qz eval candidates approve <id> --why "…"` | Each failed or ungrounded run as a candidate gold case, masked, with the checks it broke; it joins the gold set only with your yes, then fails the build until the fix |
| The same shape in every solution | `qz structure` · `qz structure init` · `qz structure pack` | The fourteen parts every solution has (entry, agent, tools, model, prompts, guardrails, limits, interface, knowledge, tracing, tests, evals, delivery, docs), each where it lives or why it does not apply, and the secrets hygiene; `init` drafts the map for a project the Studio did not start; `pack` writes `docs/solution.md` with the same eight sections every time |
| The EU AI Act record | `qz aiact init` · `qz aiact` · `qz aiact confirm --yes` | The system's risk class (prohibited, high-risk, limited or minimal), its role, the obligations with their dates (Article 50 since 2 August 2026; Annex III high-risk from 2 December 2027) and evidence for each; a draft until a person confirms it |
| Open source first | `qz stack` | Each AI layer (model, runtime, framework, vector store, evals, tracing) as open, vendor by recorded choice, or tied to a vendor with the open option; every open-weight model's licence, a non-OSI one (Llama, Gemma 1 to 3, Nemotron, Codestral, CC BY-NC) failing until a team decision names it; licence notes such as Open WebUI's branding clause |
| A gateway that alone holds the model keys | In an agent starter: `docker compose -f gateway/compose.yaml up`, then `AGENT_GATEWAY=litellm` (its `gateway/README.md`) · `qz gateway` checks it | Every model call through LiteLLM: the agent holds only the gateway's key and refuses to start beside a provider key; fallbacks and budgets; the stable prefix marked for the prompt cache; a canary ready to uncomment; the answer cache off by default; each call's tokens and cost in Langfuse inside the run's trace, with no prompt text |
| The client's cloud | `qz cloud show azure` (or `aws`, `gcp`, `kubernetes`) · `qz cloud add aws` · `qz cloud check` · `qz cloud lint` | Each layer's service with the open option beside it, every fact with its source and date; OpenTofu files that put the starter there, with Claude through the cloud's own model service, the gateway beside the agent and the keys named in the cloud's secret store, never their values; plan tests that need no cloud account. Nothing is applied |
| The cost levers | `qz cost` | Prompt caching, model routing, batch, semantic cache, trimmed context and smaller models: evidence for each, or why it does not fit, and what quietly breaks one (a timestamp in the system prompt) |
| The team's practices | `qz practices` · `qz practices discover` | What applies (test-first, Jest with an 80% floor, the SDK mocked in unit tests, named results for rejected conditional writes, the release flow) and where each value came from; discovery proposes a team's own choices, recorded only after a person's yes |
| Team decisions on the code | "Record that as a team decision" in any lane | A short file in `docs/decisions/` with what was decided, ruled out and to watch out for, about the files it names. Agents see it when they open those files, and a commit, push or pull request that goes against it waits for a person; `Overrides <id>: <why>` lets a deliberate change through |
| Claims whose evidence changed | `qz claims` · `qz decisions stale` | Project notes, team decisions and glossary terms whose code or source page changed or went, each with why; a stale note stays marked until a person confirms or corrects it |
| Work that changes while it runs | Just say it ("actually, make it 30 days") · `qz records` · `qz records correct <file> --why "…"` | Each message read as an addition, a correction, a separate request, a cancel or a progress question, or one plain question when it is unclear; every record a stage writes kept with what it was built from, so a correction marks only the work built on it to redo |
| A stage again, skipped or skipped to | `qz stage back requirements --why "…"` (or `redo`, `skip`, `jump`) · `qz stage moves` | The move in your words, what it undid and what it skipped, on the report card; only the work built on that stage is marked to redo |
| The stages and gates for this kind of work | `qz workflow pick "<request>"` · `qz workflow plan` · `qz workflow set enterprise --why "…"` · `qz gate list` · `qz gate approve design --why "…"` | One of ten profiles (express to enterprise): each stage's depth and where each gate holds, shown before the first stage. A change of profile or a gate approval asks you first, and an approval counts only when the ledger and the audit chain both hold it |
| Each acceptance criterion traced | `qz trace` · `qz trace --story PAY-12` · `qz sensors` | Each criterion to its design, code, test case, gold case and control, with the gaps named; required sections, sourced claims and the project's own lint. Advisory unless `.qz/sensors.json` makes one block at a gate |
| What was approved, proved byte for byte | `qz attest` · `qz attest <commit> --base main --gate` | For each file a commit changed: approved as it landed, changed after approval, or not reviewed, from the receipts each gate approval records (on this machine and committed in `docs/reviews/receipts.jsonl`) |
| A correction that holds next time | `qz rules propose '<rule>' --scope project` · `qz rules keep <id>` · `qz rules check` | Checked against the team's decisions and rules first (refused with the one it would undo named); kept after your yes; applied from the next stage; a check or a gold case that fails the change that breaks it |
| Teammates' branches and decisions | `qz team overlaps` · `qz team publish` · `qz team view` · `qz team setup --yes` | Which open branch changes the function you edited and whether the two clash; every repository's decisions on one `qz/team` branch, written without a checkout; records from two branches merged entry by entry, asking you only where no rule applies |
| Small models, measured first | `qz models list` · `qz models pull laya-multilingual` · `qz models measure midrun --backend laya` · `qz models enable midrun laya` | Every model pinned with its licence, downloaded only after your yes and checked against its hashes; measured on the gold set against the rules; turned on only where the rules are unsure, and only when it does better |
| Fields from free text | `qz extract glossary notes.md` · `qz extract case case.txt` · `qz extract check` | Glossary terms with their definitions, and a test case's preconditions, steps, type and priority, checked against their schema; a kept GLiNER2 model fills only what the rules left empty |
| Scanned PDFs in a RAG kit | `[ocr] engine = "tesseract"` in `arag.toml` (or `vrag.toml`), then `uv run -m arag parsecheck --gate` | Pages with no text layer read on this computer and flagged; the parse check fails on a changed number, a lost negation or moved table cells |
| Retrieval on the team's cluster | `[cluster]` in `arag.toml`, then `uv run -m arag compare --cluster --gate` | Embeddings and reranking from SIE, Text Embeddings Inference or any compatible endpoint, measured against this computer's models (the vectors alone too) before anything moves |
| A safety model behind an agent's filters | `AGENT_SAFETY_URL=…`, then `python -m agent.safety measure` (Python starters) | Qwen3Guard or Granite Guardian on the team's endpoint, asked only about what the rules let through, and measured on `evals/safety.jsonl` before it is kept |
| Why a file changed, and at whose request | `qz conventions why src/rate.py` | Each commit that touched it, newest first, with the request, the stage and the commit the work started from, read from the lines every agent commit ends with |
| Shortcuts taken on purpose | `qz debt` (`--write` saves `DEBT.md`) | Every `shortcut: <limit>, <when to upgrade>` comment in the code, and the ones with no upgrade trigger |
| A command line agents drive a tool through | `/qz-aidlc:qz-build cli-harness-py` | A governed CLI over a team tool's real API (the sample drives WireMock): JSON on every command, effects declared, dry runs, `--yes` for anything destructive, undo, a hash-chained audit log, its own Claude Code skill and permission rules, checked against its standard in CI |
| Web pages in a RAG kit | list them in `web.toml`, then `uv run -m arag crawl` (or `vrag`) and `ingest` | Pages from listed hosts only, robots.txt obeyed, each with an owner and readers in the manifest; unchanged pages skipped |
| To know if the agent is good enough | `/qz-aidlc:qz-eval` | Gold set, regression gate, judged scores |
| Test cases from a story | `/qz-aidlc:qz-test NW-214` | Cases by technique, every acceptance criterion covered, export to Xray, Gherkin or Playwright; UI (user interface) scenarios with screenshots and video |
| The testing lane two-way with the tracker | `qz test sync pull --tracker ado --project Payments --story 12` · `qz test sync cases --plan 7 --suite 8 --yes` · `qz test sync results --junit reports/junit.xml --yes` | The story and its criteria from Azure DevOps or Jira; approved cases written back once each (a linked test enriched in place); results posted on the plan and on the story, once per file. Unattended, only what a signed envelope covers |
| A test suite to hand over | `/qz-aidlc:qz-test pack Knowledge Desk` | One folder and zip: each case with its script, result and a screenshot or the request and reply for every step, plus coverage |
| A page designed or reviewed | `/qz-aidlc:qz-design review demo/index.html` | Measured review at four screen widths, an independent critique, fixes, evidence |
| A prospect demo | `/qz-aidlc:qz-demo ops dashboard for a logistics prospect` | Demo from a starter, visual check, one-file bundle, recorded walkthrough |
| A deck | `/qz-aidlc:qz-deck CIO, approve a 6-week pilot, 20 minutes` | Storyline, built deck, story and build review, the hard questions to expect |
| A proposal | `/qz-aidlc:qz-bid` with the RFP (request for proposal) or brief | Answers, staffing plan, pricing, SOW (statement of work), deck. Rates never appear |
| A SOW from a proposal and a deck | `/qz-aidlc:qz-sow` with the RFP response and the defence deck | Checks every input first and asks for all that is missing in one message (logo, MSA date, conflicts); then one build on the SOW template, checked, and a legal screen (contract and AI-law risk; a named person decides each RED item). `legal <file>` screens a proposal or RFP answer. Rates never appear |
| A deck for a reader | `/qz-aidlc:qz-office status deck for Thursday's steering committee` | One of five decks (technical architecture, architecture with estimate, demo, pitch, status) built from the plan and status; gaps marked; no rates in a client deck |
| A plan or status workbook | `/qz-aidlc:qz-office plan workbook for Refund Portal` | WBS, Gantt, team, RAID, status and burndown sheets, within 13 weeks and 6 people; bigger work becomes phases |
| A status mail or minutes | `/qz-aidlc:qz-office status mail to the delivery head` | A draft shaped for its reader (lead to CEO, or the client), saved as .md and .eml; never sent |
| Work on GitHub | `/qz-aidlc:qz-publish existing your-org/refund-portal` | The local copy first, files screened, the ship check run, then a branch and a pull request you merge (or a new private repository) |
| A Jira story shipped | `/qz-aidlc:qz-deliver NW-214` | Story, design, code, tests, code-impact report, pull request. Each write waits for your yes; you merge |
| A repository audited | `/qz-aidlc:qz-audit` | Readiness scores against the OWASP lists for LLM and agentic applications |
| Knowledge added or searched | `/qz-aidlc:qz-kf add confluence:AICOE` | Short cited excerpts that meet the trust floor |
| The numbers for this run | `/qz-aidlc:qz-report` | Report card: time, tokens, approvals, what filled the context, what to do next |
| A design doc or spec, reviewed with fresh eyes | `/qz-aidlc:qz-spec new webhook delivery` (or `review docs/designs/x.md`) | A spec drafted section by section, reviewers that never saw the chat, merged findings, your approval, then writes held to the spec's file boundary |
| Docs checked against the code | `/qz-aidlc:qz-spec drift` | Files and symbols the specs name that the code no longer has, then what behaves differently |
| The last turn undone | `/qz-aidlc:qz-undo` (or `redo`) | What the turn changed, including files commands changed; put back after your yes |
| Work until the tests pass | `/qz-aidlc:qz-goal "refund API done" --check "npm test"` | Claude carries on each time it would stop, until the check passes or 5 tries are used |
| A knowledge chatbot over documents, no vector database | `/qz-aidlc:qz-rag live ./handbook-assistant` (or `adapt`, `measure`) | A tested kit scaffolded at stage 0: stories, tests, a sample handbook and 40 golden questions; one stage per story; `qz build stage <folder> <n>` restores a stage from the reference if a live step goes wrong |
| A knowledge chatbot for questions in people's own words | `/qz-aidlc:qz-rag adapt hybrid ./handbook` | Keyword search and vectors over only what the asker may read, fused and reranked on the CPU; a trace for every answer; a refusal that says what it looked for and who to ask; 41 of 43 golden questions on the sample handbook against 38 for keyword search alone |
| A measured number improved, one change at a time | `qz hillclimb start --metric "<command>" --better higher --gate "<tests>"`, then `try`, `judge`, `revert` | Each change kept only when the number improves and the gate stays green; a decision log of every attempt |
| What happened while you were away | `/qz-aidlc:qz-catchup` | What changed since your last message, in plain words, and every decision waiting on you |
| Your day, at 10 or 11 every working day (optional) | `/qz-aidlc:qz-day on` | Today's meetings and the mails and Teams messages waiting on you, from your QualiZeal Microsoft 365, read-only; `/qz-aidlc:qz-day off` stops it any time |
| Several agents on one job, and questions that wait for you | `qz board tasks create work "<task>" --as lead`; each worker `qz board tasks claim --ready work --as worker-1` | A task queue with leases, held questions and one log of who did what, shared by every session and worktree on this computer; `qz board view` shows it as a page |
| Who in a crew of agents did what | `qz board crew` in a crewai-a2a project (`--post approvals` puts each run that waits for a person on the board, once) | Each agent's runs and tool calls by status, the runs waiting for a person with the command that answers them, the latest runs in order; the log holds names and statuses only |
| An agent on GitHub | `/qz-aidlc:qz-setup github-agent` | Comment `/qz ...` on an issue or pull request; Claude works on a branch of its own and opens a pull request |
| Work done overnight on the usage that would reset | `/qz-aidlc:qz-night` · `qz night pin "<text>"` · `qz night ideas` · `qz night run --until 07:30` in a terminal of its own · `qz night report` | Claude picks a few tasks from your pins, idea files, TODO comments, Jira and the board (your own chats and notes too, once you turn them on), grills each into a spec, builds each on a branch or in a folder of its own, saves at every usage limit and goes on after the reset; a morning report lists what was done and every decision it made for you. Your subscription only; nothing is pushed or sent |
| The night from your phone | `qz night github --yes`, then docs/NIGHT.md | A scheduled GitHub Actions run on your subscription: each task comes back as a draft pull request and the report as an issue; label an issue `qz-night` to queue work |
| A plan questioned until it holds | `/qz-aidlc:qz-grill the refund design` | One question at a time with a recommended answer; settled terms in a glossary, open questions with an owner |
| Lessons from this run | `/qz-aidlc:qz-retro` | Up to five rules drawn from errors, takeovers and corrections; kept only where you say |
| A note this project keeps | `/qz-aidlc:qz-remember tests run against the QA tenant only` | The exact text shown first, then read at the start of every later session here |
| Shorter replies | `/qz-aidlc:qz-terse` (or `grunt`, or `off`) | Fewer words in chat; approvals, warnings and client text stay in full sentences |
| Set up in one pass | `/qz-aidlc:qz-setup` | Your plan recorded, the usage reading turned on with your yes, packages and the projects folder |
| The organisation rollout | `/qz-aidlc:qz-setup org` | Managed settings (models, effort cap, the marketplace) and the admin's steps |
| Setup checked | `/qz-aidlc:qz-setup doctor` | What works, the one fix for each gap, the context footprint |
| This guide | `/qz-aidlc:qz-help` then `tokens`, `names` or `recipes` | One section at a time |
| A question, answered like a mentor | `/qz-aidlc:qz-help ask can I write test cases before the build is done` | A short answer from the Studio's own files and the guide, with what to type and the pages it used; it says plainly when the Studio does not do something |
| The Studio in another tool | `qz harness install cursor --dest <project>` (or `codex`, `copilot`, `opencode`, `kiro`, `all`) · `qz harness doctor` · `qz harness table` | The rules, a command per lane, the agents, the guard as that tool's hooks and the qz MCP server, from the same files as the plugin; the doctor runs each tool's hook for real; the table says what each tool enforces and what is advice |
| The live map (desktop app) | `/qz-console` | A pane beside the chat showing the run as it happens |

You can also just say it:

- "Write the minutes of today's call with the PMO." The router sends it to the comms writer on a light model; you see one line saying so.
- "How much usage is left this week?" The five-hour and weekly use (Pro, Max and Ultra, with the usage reading on), the context and the stage budget.
- "How does checkout reach the payment service?" The code graph answers in one call instead of opening files.
- "What have we done before on claims triage?" The Knowledge Fabric answers with sources and dates.
- "Review this page" or "review this deck". The measuring tools run and return findings by id.
- "File this under the project" or "save it to my laptop". It goes to the right folder.
- "Where did the tokens go?" You get the per-stage count and the largest tool results.
- "Run the tests and tell me what failed." The run is kept on disk; you see the failures, and `ctx` brings back any other line on request.

## Spend fewer tokens

Biggest saving first. Figures marked ~ are estimates at 4 characters per token; per-stage counts in the report card are measured from the transcript.

1. **One piece of work per session.** Every turn re-reads the whole conversation, so a long session pays for its history again and again. When a stage ends and the next one is a different kind of work, start a new session and type the same command. The hand-off note written at the end of every session (lane, stage, pending approvals, the next items in the run map, files written, the last error, at most ~500 tokens) is read back automatically when the next session starts in the same folder, for a week or until the run is accepted. When the context is past half full and will fill within a few turns at the current pace, you are told once, with the turns left.
2. **Let the router pick the model and the effort.** Before the model answers, each request gets one line: the lane, tool and agent that fit, the model and effort the work suits, and what is left. Mail, minutes and look-ups go to agents on Haiku; decks, plans and routine code suit Sonnet; features, refactors and debugging suit Opus; architecture, security, reviews and bids suit Opus at high effort. When the five-hour or weekly use passes 75% the tier drops one step, past 90% two. When the line says `/model`, switch; otherwise the agent already runs on its own model. `route [budget]` shows what is in hand.
3. **Switch off what the session does not need.** Every installed plugin and connector adds its tools, skills and start-up text to every session. The Studio costs ~7,975 tokens before any work. A session with many other plugins switched on can carry several times that before you type a word, and plugins that print a first-run setup script add it at every start. For Studio work keep qz-aidlc, GitHub and Atlassian on; switch the rest off for that session.
4. **Start with the command, not a description.** A lane page is ~209 to ~1,094 tokens and loads only when its command is typed. The shortcut commands cost nothing until typed.
5. **Ask before opening files.** "How does X work" goes to `code_explore`, which returns the relevant source and the call path in one result. Reading the same code file by file costs many times more. The ledger tells you the first time one result passes ~15,000 tokens.
6. **Keep noisy output on disk.** Test runs, builds, installs, logs and long listings over ~1,500 tokens come back shortened to the failures, errors and summary; the full text stays on your computer for 14 days. `ctx [get, <id>, --lines, a-b]` brings back any part. Never re-run a command to see more of it. A full read of a large data file is turned into a peek at its columns, ranges and errors.
7. **Search, do not paste.** Add a document to the Knowledge Fabric once (`/qz-aidlc:qz-kf add`), then ask. A search returns a few cited excerpts; a pasted document stays in the conversation for every later turn.
8. **Let the tools look.** `design_review`, `web_audit`, `deck_review` and `demo_check` open the page or deck themselves and return findings by id. Do not paste HTML or screenshots into the chat; ask for the failing findings only.
9. **Answer approvals in a word.** "yes", "no", or "change X to Y". A paragraph of reasoning is re-read on every later turn.
10. **Reviews run in their own context.** The critic, rehearsal and reviewer agents read the work separately and return a verdict, so their reading does not fill your session.
11. **Watch the stage budget.** Each stage has a token budget in `.qz/config.json`. You are told at 80% and asked before going over. `/qz-aidlc:qz-report` shows where the tokens went and what to do next.
12. **Do not pause mid-run or change model mid-run.** The conversation so far is served from a cache at a fraction of the cost. A long pause or a model change empties the cache and the next turn pays full price for all of it.
13. **Let GitHub Actions do the repeatable checks.** Say "add the code-impact workflow" once per repository and every pull request reports what it touches without a session. The same vendored kit can run the evaluation replay, the test coverage check and the guard's red-team suite in CI (continuous integration); those workflows are yours to add.
14. **Tools profile, where it applies.** Listing all 55 tools costs ~5,995 tokens. `/qz-aidlc:qz-setup tools lean` lists 22 (~2,341); `sales` lists 41; `delivery` lists 42. This only helps where the app loads every tool up front. With many connectors on, Claude loads tools on demand and the saving is small.
15. **Shorter replies.** `/qz-aidlc:qz-terse` (or the Voice setting) asks for fewer words in chat. Approvals, warnings and anything a client reads stay in full sentences. The report card compares reply length by voice.

What the Studio already does without being asked: the status line is added only when the stage or the budget step changes; reference skills load only inside the lane that needs them; the hand-off note is capped; a result over ~15,000 tokens gets one short nudge per tool, not one per call; large shell and connector results are shortened with the full text kept.

What it cannot do: it can ask the model for shorter replies but cannot enforce them, it does not shorten code you read, and it cannot see the tokens other plugins add. Check your own total with `/context` in Claude Code.

## QualiZeal names

The plugins, commands, agents, tool server, policy files, scripts, settings (`QZ_...`) and records folder (`.qz/`) all start with `qz`. Every guard rule id starts with `QZ-`, so a refusal reads `[qz-guard] ... (rule QZ-SH-ENV-CREDS)`.

| Part | What it does | Where it lives |
|---|---|---|
| `qz-guard` | checks every tool call against the policy before it runs; rule ids start with QZ- | `hooks/hooks.json, lib/qz/guard.py, policy/qz-policy.json` |
| `qz-audit` | hash-chained record of what happened in a run | `.qz/audit/` |
| `qz-ledger` | run ledger: lane, stage, gates, tokens and time per stage; hand-off note between sessions | `.qz/runs/<run>/` |
| `qz-report` | report card for a run: the five AI-DLC measures and where the tokens went | `.qz/runs/<run>/report-card.html` |
| `qz-kf` | knowledge fabric: search earlier work instead of pasting it | `.qz/kf/` |
| `qz-graph` | code graph: ask what calls what instead of reading files | `.qz/graph/graph.db` |
| `qz-craft` | measuring tools for pages, decks and user-interface flows | `lib/qz/craft/` |
| `qz-workspace` | local projects folder with code, docs, ppts, guides, architecture per project | `D:\New_Projects (Windows)` |
| `qz-mcp` | the tool server the lanes call | `.mcp.json, scripts/qz_mcp.py` |
| `qz-console` | live map of the run beside the chat (desktop, separate plugin) | `plugins/qz-console` |
| `qz-context` | shortens large tool output before the model reads it and keeps the original searchable | `.qz/ctx/ctx.sqlite` |
| `qz-memory` | project notes a person confirmed, read at the start of each session, with history and undo | `.qz/memory/` |
| `qz-decisions` | team decisions tied to the code they are about: shown when an agent opens that code, checked before a commit and in CI | `docs/decisions/, lib/qz/decisions.py` |
| `qz-conventions` | branch, commit and merge-request conventions checked at the commit, the push and the merge request; the delivery gate suggests the squash type and says what it releases | `lib/qz/conventions.py` |
| `qz-practices` | the team's practices: QualiZeal defaults, overridden per team at practices discovery | `policy/qz-practices.json, .qz/practices.json` |
| `qz-aidlc-workspace` | the team's shared AI-DLC workspace: the records in one repository, the service repositories beside it under services/ | `qz aidlc setup, qz aidlc check, lib/qz/aidlcws.py` |
| `qz-guardrails` | the six gates every agent passes (input filter, output filter, tool allowlist, human approval, step limits, sandboxed execution), checked with evidence on the Studio and on any project | `qz guardrails, lib/qz/auditkit/gates.py` |
| `qz-aiact` | the EU AI Act record every project keeps: risk class, role, the obligations they bring and evidence for each; a person confirms the class | `qz aiact, docs/ai-act/, lib/qz/auditkit/aiact.py` |
| `qz-stack` | open source first: which layers of an AI stack are open, which are tied to a vendor by recorded choice, and the open option for each | `qz stack, lib/qz/auditkit/oss.py` |
| `qz-cost` | the six cost levers (prompt caching, model routing, batch, semantic cache, trimmed context, smaller models), checked with evidence | `qz cost, lib/qz/auditkit/cost.py` |
| `qz-standards` | one scorecard for the seven house standards: the six guardrails, the EU AI Act, open source first, the cost levers, the solution shape, go-live readiness and agent evals; the CI gate in every starter | `qz standards, lib/qz/auditkit/standards.py` |
| `qz-writes` | no write twice within a run: every tracker, wiki and source-control write is kept with what it created, and the same write is refused with its key | `lib/qz/writes.py, the run ledger` |
| `qz-risk` | a risk score before each action from what it touches (money, people's data, production, irreversible) and who asks; a high score asks even inside an envelope | `qz risk, lib/qz/risk.py` |
| `qz-credproxy` | a proxy on this machine that adds the credential to a call, so the agent, its context and its logs never hold the token | `qz credproxy, .qz/credproxy.json, lib/qz/credproxy.py` |
| `qz-bench` | the same scripted sessions against every release: a change in the guard's decisions, the ledger, the audit order or the tokens is a finding | `qz bench, policy/qz-bench/, lib/qz/bench.py` |
| `qz-tracker` | the testing lane two-way with Azure DevOps or Jira: the story read, enriched cases and results written back once each | `qz test sync, tests/qz/tracker.json, lib/qz/stlc/tracker.py` |
| `qz-route` | reads each request without a model call and names the lane, tool, agent, model and effort that fit, with what is in hand | `policy/qz-routes.json, lib/qz/router.py` |
| `qz-office` | decks, planning and status workbooks, estimates and e-mails written for each reader | `lib/qz/office/` |
| `qz-publish` | saves locally first, then pushes to a new, existing or team repository after a person's yes | `lib/qz/ws/publish.py` |

Agents QualiZeal wrote: `qz-arch-illustrator`, `qz-auditor`, `qz-bid-writer`, `qz-comms-writer`, `qz-deck-rehearsal`, `qz-deck-writer`, `qz-demo-builder`, `qz-demo-judge`, `qz-design-critic`, `qz-eval-judge`, `qz-feasibility-checker`, `qz-fullstack-developer`, `qz-goldfish`, `qz-kf-curator`, `qz-mobile-developer`, `qz-mobile-tester`, `qz-reviewer`, `qz-scout`, `qz-solution-architect`.

The Deliver lane also uses the 14 agents of AWS AI-DLC. Their file names stay as AWS ships them, because the AI-DLC engine finds each agent by that name and a renamed file would not be found. What you see on screen is the QualiZeal name:

| You see | Name in QualiZeal records | AWS file name |
|---|---|---|
| QZ Product Lead | `qz-product-lead` | `aidlc-product-lead-agent` |
| QZ Product | `qz-product` | `aidlc-product-agent` |
| QZ Design | `qz-design` | `aidlc-design-agent` |
| QZ Architect | `qz-architect` | `aidlc-architect-agent` |
| QZ Architecture Reviewer | `qz-architecture-reviewer` | `aidlc-architecture-reviewer-agent` |
| QZ AWS Platform | `qz-aws-platform` | `aidlc-aws-platform-agent` |
| QZ Developer | `qz-developer` | `aidlc-developer-agent` |
| QZ Quality | `qz-quality` | `aidlc-quality-agent` |
| QZ DevSecOps | `qz-devsecops` | `aidlc-devsecops-agent` |
| QZ Compliance | `qz-compliance` | `aidlc-compliance-agent` |
| QZ Delivery | `qz-delivery` | `aidlc-delivery-agent` |
| QZ Pipeline & Deploy | `qz-pipeline-deploy` | `aidlc-pipeline-deploy-agent` |
| QZ Operations | `qz-operations` | `aidlc-operations-agent` |
| QZ Composer | `qz-composer` | `aidlc-composer-agent` |

The 55 tools sit under the `qz` tool server, so a tool's full name is `mcp__plugin_qz-aidlc_qz__<tool>`. Two things do not carry the prefix on their own: the tool names, because the server name already does, and the four demo starters (`story-site`, `ops-dashboard`, `agent-console`, `arch-flow`), which are template folders inside the plugin.

## Three common days

**A prospect demo by tomorrow**
1. `/qz-aidlc:qz-project <prospect> demo`
2. `/qz-aidlc:qz-demo <one line: who it is for and what it must show>`. Approve the brief, then the build.
3. New session. `/qz-aidlc:qz-design review <the demo folder>`. Fix what fails.
4. New session. `/qz-aidlc:qz-deck <audience, decision, minutes>`.
5. `/qz-aidlc:qz-report`. Everything is already in the project's `docs`, `ppts` and `guides` folders.

**A Jira story to a pull request**
1. Once per repository: `/qz-aidlc:qz-setup doctor`, then `workspace` and `engine` if the doctor asks.
2. `/qz-aidlc:qz-deliver NW-214`. Answer each approval in a word.
3. Read the code-impact report before saying yes to the pull request. You merge; the agents never do.

**A proposal**
1. `/qz-aidlc:qz-bid` with the RFP or brief attached.
2. Approve the staffing plan before pricing runs.
3. New session. `/qz-aidlc:qz-deck review <the deck>`, then `rehearse`.

**A weekly status update**
1. `/qz-aidlc:qz-office status for Refund Portal` with the week's notes. The plan workbook gets a dated status row.
2. "A status mail to the delivery head and one to the CEO." Two drafts, each shaped for its reader, saved as .eml.
3. "A status deck for Thursday's steering committee." Built from the workbook; every gap is marked before it builds.

**Put the work on GitHub**
1. `/qz-aidlc:qz-publish` and choose: a new private repository, an existing one, or the team's.
2. Say yes to the push and to the pull request. You merge on GitHub; the agents never do.
