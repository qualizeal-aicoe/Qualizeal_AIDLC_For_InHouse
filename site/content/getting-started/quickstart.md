# Quickstart: 15 minutes

From nothing to your first piece of work. You need a laptop (Windows 10 or 11, macOS, or Linux), a network that
reaches github.com, and the Claude account you use for work. No GPU, no Docker, no administrator rights.

!!! tip "The short way"
    Paste this into Claude Code, or into the Claude app with code execution on, and Claude does steps 1 to 3 for you:

    > Set up the QualiZeal AI-DLC Studio from https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse for me.

    Claude follows the repository's own setup procedure, installs what is missing into your user folder, runs the
    doctor and asks what you want to build first. It leaves you only what only you can do: restarting Claude Code
    once, or adding the marketplace in the app's settings.

<div class="steps" markdown="1">

### Get the Studio and run the bootstrap

The repository is public: there is no invitation to accept and no sign-in to clone it.

=== "Windows"

    In PowerShell:

    ```powershell
    winget install --id Git.Git -e        # only if Git is missing; then open a new terminal
    git clone https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse.git
    cd Qualizeal_AIDLC_For_InHouse
    setup\bootstrap.cmd
    ```

=== "macOS"

    In Terminal:

    ```sh
    git clone https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse.git    # without Git: xcode-select --install
    cd Qualizeal_AIDLC_For_InHouse
    sh setup/bootstrap.sh
    ```

=== "Linux"

    ```sh
    git clone https://github.com/qualizeal-aicoe/Qualizeal_AIDLC_For_InHouse.git
    cd Qualizeal_AIDLC_For_InHouse
    sh setup/bootstrap.sh
    ```

The bootstrap installs what is missing into your user folder: Claude Code, uv (which starts the Studio's Python), and
Python 3.12 when no Python 3.11 to 3.13 is found. It adds the Studio to Claude Code and runs the doctor. It is safe to
run again after any fix.

### Read the doctor's last line

The doctor checks Claude Code, uv, Python, the guard, the tool server, Git, the network, the browser and ffmpeg, the
guard's red-team and the audit chain. Each line is PASS, WARN, FAIL or a note.

!!! success "What you should see"
    The last line reads `Result: ready for a live session`. This is the real output from a Linux machine with
    Studio 1.9.0 (lines in the middle left out):

    ```term
    QualiZeal AI-DLC doctor 1.9.0 · Linux 6.18.44-fc-v880 · 2026-11-25 18:53
      PASS  Claude Code 2.1.332 (needs 2.1.295 or later)
      PASS  uv 0.11.32
      PASS  Python 3.13.18 with SQLite 3.53.1 full-text search (FTS5)
      PASS  the guard runs as Claude Code starts it and refuses a dangerous Bash and PowerShell command (0.1 s a call)
      PASS  the qz tool server starts as Claude Code starts it
      …
      WARN  proxy variables set: HTTPS_PROXY, https_proxy, NO_PROXY (not in ~/.claude/settings.json)
              fix: copy them into the env block of ~/.claude/settings.json, so background agents use them too
      …
      PASS  guard red-team 186/186
      PASS  audit chain: INTACT: 12 records, head 557f3e15489c
    Result: ready for a live session (1 warning: those lanes are limited until fixed)
    ```

!!! warning "If a line says FAIL"
    The fix is printed under it. Do the fix and run the bootstrap again. The doctor also writes `doctor-report.json`
    beside the bootstrap: send that file to the AI CoE when something will not pass. To check again without
    installing anything: `setup\bootstrap.cmd -CheckOnly` on Windows, `sh setup/bootstrap.sh --check-only` elsewhere.
    [When something goes wrong](../reference/troubleshooting.md) has the common causes: a company proxy, a network
    that re-signs HTTPS, the Microsoft Store's `python`.

### Restart Claude Code and finish the setup

Start Claude Code again (`claude` in a terminal, or the desktop app's Code tab), sign in with the Claude account you
use for work, and type:

```text
/qz-aidlc:qz-setup
```

In one pass it shows what this machine and session have, asks which plan you are on if it cannot tell, offers the
usage reading on Pro, Max and Ultra (it shows the exact change first and does nothing without your yes), adds the
Studio's own Python packages after your yes, and creates your projects folder: `D:\New_Projects` on Windows when
drive D exists, otherwise `New_Projects` in your home folder.

### Start your first piece of work

Type `/qz-aidlc:qz` and say what you want in one line. It picks the lane and starts.

```text
/qz-aidlc:qz a refund assistant for our support team that waits for a person before it pays
```

Or start from something concrete:

| You want | Type |
|---|---|
| An agent project to start from | `/qz-aidlc:qz-build langgraph` (or any [starter](../reference/starters.md)) |
| A crew of agents other agents can call | `/qz-aidlc:qz-build crewai-a2a` |
| A knowledge assistant over documents | `/qz-aidlc:qz-rag adapt hybrid ./handbook` |
| A Jira story to a reviewed pull request | `/qz-aidlc:qz-deliver AICOE-118` |
| A proposal, RFP answers, a SOW, pricing | `/qz-aidlc:qz-bid <prospect>` |
| Every command | `/qz-aidlc:qz-help` |

!!! success "What you should see"
    Before the model answers, one line says which lane, tool and agent fit, the model and effort the work suits, and
    what is in hand. Each stage that changes something outside your computer stops and asks; answer in a word.
    Results are filed in the project folder as they are made, and `/qz-aidlc:qz-report` shows the report card.

</div>

## Where next

- [Your first day](first-day.md): what a run looks like, three common days, and how to spend fewer tokens.
- [Run a live session](../playbooks/live-session.md): the handbook demo, with its video.
- [How the Studio works](concepts.md): lanes, stages, the guard and the evidence it keeps.
- [Install, in depth](install.md): the Claude app, a whole organisation, many laptops, updates.
