# Install, in depth

Every way to get the Studio: one person on a laptop, the Claude app on your own plan, a whole organisation that turns
it on for everyone, and many laptops at once. Pick the part that fits; all of them end the same way, with
`/qz-aidlc:qz-setup` inside Claude.

!!! note "What runs where"
    In the Claude app's chat, on the web and the phone, only the skills run. Claude Code, in a terminal, the desktop
    app's Code tab or an editor, adds the hooks, the agents, the tools and the console pane. A cloud session runs the
    lanes, tools, guard and ledger; the console pane needs the desktop app or a terminal.

## What a laptop needs

| What | Why | Installed by the bootstrap |
|---|---|---|
| Git | Claude Code adds the Studio from the repository | No: `winget install --id Git.Git -e` on Windows, `xcode-select --install` on macOS |
| Claude Code 2.1.295 or later | Runs the lanes, the hooks and the agents | Yes, with Anthropic's installer, into your user folder |
| uv | Starts the Studio's Python and every Python starter | Yes |
| Python 3.11 to 3.13 | The Studio's tools; 3.12 is installed when none is found (about 30 MB) | Yes |
| Chrome or Edge | The browser checks (design, web audit, UI runs) | No; optional |
| ffmpeg, LibreOffice | MP4 walkthroughs, slide previews | No; optional |
| Node.js 22, .NET 10 SDK, Go 1.26 | Only for the TypeScript, `maf-dotnet` and `go-anthropic` starters | No |

No GPU, no Docker (the container checks use it when it is there) and no administrator rights. Everything installs
into your user folder.

<!-- include: docs/SETUP-GUIDE.md -->

## Updating, and taking a laptop back to a clean state

- **A new release.** In Claude Code: `/plugin` > Marketplaces > qualizeal > Update, then update `qz-aidlc` and
  `qz-console`, and restart. The doctor's first line names the version you now run.
- **Checking a laptop again**, for example the day before a session: `setup\bootstrap.cmd -CheckOnly` on Windows,
  `sh setup/bootstrap.sh --check-only` elsewhere. Nothing is installed; the doctor runs and writes
  `doctor-report.json`.
- **Removing the Studio.** `/plugin` > qz-aidlc > Uninstall, and the same for `qz-console`. Your projects folder and
  everything in it stay where they are.

## QualiZeal accounts only {#qualizeal-accounts-only}

The Studio is for QualiZeal work, on QualiZeal accounts. There are no exceptions.

- **Claude** must be signed in with your @qualizeal.com account.
- **Git's e-mail** must be your @qualizeal.com address, or your GitHub no-reply address.
- **Mail, calendar and Teams** come only from your QualiZeal Microsoft 365. Gmail, Google Calendar and other personal
  connectors are never used.

What happens when an account is personal:

| Where | What happens |
|---|---|
| Setup | It stops at its first step, says why, and gives the fix |
| The check (`qz.py doctor`) | A FAIL line for each personal account, with the fix under it |
| The guard, in Claude Code | It refuses to set or commit with a personal git e-mail, and refuses every Gmail and Google Calendar tool |
| The daily plan | It checks the Microsoft account first and stops before reading anything if it is not a QualiZeal one |
| Your admin's settings | Gmail and Google Calendar are switched off for the organisation, and denied in Claude Code in a way personal settings cannot undo |

In the Claude app's chat, the Studio's hooks do not run, so the refusal there comes from the skills' instructions to
Claude rather than a lock. The lock is your organisation's connector settings, which only the admin can change.
