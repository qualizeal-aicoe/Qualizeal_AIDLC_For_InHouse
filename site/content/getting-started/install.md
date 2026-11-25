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
