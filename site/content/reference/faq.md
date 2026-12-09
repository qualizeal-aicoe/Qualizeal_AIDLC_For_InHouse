# Questions people ask

**Does it need a GPU, Docker or administrator rights?**
No. Everything installs into your user folder. The hybrid RAG kit runs two small open models on the CPU. Docker is
used only by the container checks, when it is there.

**Which Claude account?**
The one you use for work. The Studio runs on Claude Code (a terminal, the desktop app's Code tab or an editor); in the
Claude app's chat only its skills run. It works on Pro, Max, Ultra, Team, Enterprise and API sign-ins; the usage
reading under the prompt exists only on Pro, Max and Ultra.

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
For now. Cursor, Codex, GitHub Copilot, opencode and Kiro are on the roadmap, with the same lanes and checks.

**How do we know a release works?**
Every release lists what was run and what was not, with the counts. [What was run, and what was not](../governance/evidence.md).
