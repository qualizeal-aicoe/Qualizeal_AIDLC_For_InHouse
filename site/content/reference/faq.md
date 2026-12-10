# Questions people ask

**Do I need to know how to code?**
Not to start. You say what you want in a sentence, and Claude asks for what it cannot know. What matters is reading
what it shows you at each gate: a design, a list of test cases, a pull request. To merge code, be able to review it,
or ask someone who can.

**Does it work on a Mac, or only on Windows?**
On Windows 10 or 11, macOS and Linux. The plugins also load in the Claude app on a phone, for the work that needs no
laptop.

**How long does the setup take?**
About fifteen minutes on a laptop, most of it downloads. In the Claude app, adding the marketplace and installing the
two plugins takes a few minutes. [Set it up](../index.md#setup).

**Does it cost anything?**
There is nothing to buy: the Studio is QualiZeal's own. Running it uses your Claude plan, as any work in Claude does,
and the report card shows the tokens each stage used. The starters' own tests and gold sets run offline, on a stub
model, for free.

**Where do I download it?**
From [Download](../index.md#download) on the home page: two zips, the Studio and the console, for the current
release. On a laptop with Claude Code you do not need them; the setup fetches everything.

**Does it need a GPU, Docker or administrator rights?**
No. Everything installs into your user folder. The hybrid RAG kit runs two small open models on the CPU. Docker is
used only by the container checks, when it is there.

**Which Claude account?**
The one you use for work. The Studio runs on Claude Code (a terminal, the desktop app's Code tab or an editor); in the
Claude app's chat only its skills run. It works on Pro, Max, Ultra, Team, Enterprise and API sign-ins; the usage
reading under the prompt exists only on Pro, Max and Ultra.

**Can I use my Gmail or a personal account?**
No. The Studio works with QualiZeal accounts only, for everyone. Setup stops, the check fails and the guard refuses
when Claude, git or a mail connector uses a personal account. [QualiZeal accounts only](../getting-started/install.md#qualizeal-accounts-only).

**What does the daily plan read, and how do I stop it?**
Your QualiZeal calendar, mail and Teams chats, through the Microsoft 365 connector, read-only, at the time you choose.
It never sends, replies or deletes anything and keeps nothing. `/qz-aidlc:qz-day off` stops it at any time, and
Customize > Connectors > Microsoft 365 > Disconnect removes Claude's access altogether. [Your day](../playbooks/your-day.md).

**Can I make QualiZeal decks in the Claude app, not only in Claude Code?**
Yes. Ask for a pitch, project status or architecture plan deck in chat; it is built on the QualiZeal template with code
execution, and refuses rates or costs in a client deck. [Decks, plans and status](../playbooks/office.md).

**Does it send our code or documents anywhere?**
The Studio's own tools call no model. Model traffic stays on the hosts your Claude plan already uses. A starter calls a
model only when you give it a key, and the RAG kits read documents on your computer.

**Can an agent merge, push or write to Jira on its own?**
No. Pushes, pull requests and every write to Jira, Confluence, GitHub and Azure DevOps wait for a person's yes, and
agents never merge. An unattended run answers yes only to questions a person signed for, in a file that expires.

**Where do my results go?**
Into a project folder on your computer: `code`, `docs`, `ppts`, `guides`, `architecture`, and an `index.html` that
links them. Putting work on GitHub is a separate step, after the local copy is saved.

**What is "the stub", and why do the starters pass without a key?**
Each starter has an offline stub model that follows fixed rules, so its tests and gold set run anywhere, for free. A
green stub run proves the wiring and the checks, not how a model answers; the live gold set measures that.

**Can we use another framework, or our own cloud?**
Fourteen starters cover LangGraph, the OpenAI Agents SDK, the Claude Agent SDK in Python and TypeScript, CrewAI with
A2A, Strands on AgentCore, the Microsoft Agent Framework and Go, plus RAG, memory, text-to-SQL, an MCP server and a CLI
harness. `qz cloud add` writes OpenTofu files for AWS, Azure, Google Cloud or Kubernetes; a person applies them.

**Is it only for Claude Code?**
No. In Claude Code it is a plugin. For Cursor, Codex, GitHub Copilot, opencode and Kiro, `qz harness install <tool>` puts the same lanes, agents, guard and MCP server into the project. [The Studio in other tools](other-tools.md).

**How do we know a release works?**
Every release lists what was run and what was not, with the counts. [What was run, and what was not](../governance/evidence.md).
