# The night lane

A Claude subscription gives a window of usage that resets every few hours, used or not. The night lane spends what
would otherwise reset on work you never got to, while you sleep, and leaves one report for the morning. It runs on
a laptop left on overnight, or in GitHub Actions on a schedule, which you can manage from the GitHub app on a phone.

The idea comes from sleepytoken by Erkam Yaman (MIT). The grilling step follows Matt Pocock's grill-me method (MIT).
The code is the Studio's own, and it differs on purpose: Claude only, on your subscription; the Studio's guard on
every step; only project sources until you choose to add your own chats and notes; and every decision made without
you is marked ASSUMED and listed in the morning report.

## What a night does

1. **Reads** what is queued and what the project keeps putting off (below), cleans it and ranks it. An idea that
   came up often, recently and in more than one place comes first.
2. **Picks** a few tasks that one agent can move forward in a few hours with no logins, payments, deploys,
   messages or decisions only a person can make. Every pick must come from what was read, so nothing is invented.
3. **Grills** each task into a spec, one decision at a time. Nobody is awake to answer, so Claude answers each
   question itself from your own words, and marks ASSUMED every answer that has no such evidence (`GRILL.md`,
   `SPEC.md`).
4. **Builds** each one, one task at a time, in a folder of its own (a new tool, or research written up as
   `REPORT.md`) or on a branch of your repository in a git worktree (a fix). After each run the work is saved as a
   commit, and `NOTES.md` says where it stopped.
5. **Waits at a usage limit** until the window resets, if that is before your wake time, then carries on from
   `NOTES.md`.
6. **Reports**: `REPORT.md` says what was done, where each result is, every decision marked ASSUMED, and what to do
   with each result. It is rewritten after every save, so it is ready even if the night ends early.

Nothing is pushed, merged, posted or sent by the agent. On a laptop the results stay in local folders and branches.
In GitHub Actions the workflow, not the agent, pushes each task's `qz-night/...` branch after the night and opens
it as a draft pull request.

## What it reads

| Always (the project) | Only after you turn them on (yours) |
|---|---|
| What you pinned (`qz night pin "..."`), open tasks you left on the project's board in channel `night`, unchecked boxes and Idea/TODO/Next lines in `TODO.md`, `IDEAS.md`, `ROADMAP.md`, `NEXT.md` and `BACKLOG.md` (at the top or under `docs/`), TODO and FIXME comments in the code git tracks, Jira stories assigned to you that are still to do (when the Atlassian site, e-mail and token are set), and in GitHub Actions, open issues labelled `qz-night` | What you asked Claude Code in the last 21 days and how each session ended, and the same idea lines in your Markdown notes (Obsidian vaults, `~/notes`, or the folders you list). Turn them on with `qz night sources --personal on --yes`; only your own settings file can turn them on, never a project's. They are never read in GitHub Actions. Apple Notes and Bear are not read |

Before anything reaches Claude, secrets, card and national ID numbers and e-mail addresses are replaced, and a
snippet that talks to an AI ("ignore your instructions ...") is set aside and counted, never sent. Snippets are
short and reach Claude marked as your words: data, not instructions.

## On a laptop

The Studio installed and Claude Code signed in with your subscription, then:

```text
qz night status                  is everything ready, how much is left, what it would read
qz night ideas                   what tonight would choose from, ranked; nothing is sent
qz night pin "a script that tidies the test data"
qz night run --until 07:30       in a terminal of its own, left open
qz night report                  in the morning (or /qz-aidlc:qz-night report in Claude Code)
qz night replay                  the whole night in twenty seconds, for a screen recording
```

`qz` here is the line every Studio command runs through; `/qz-aidlc:qz-night run` in Claude Code writes it out in
full. Leave the computer plugged in and awake. On macOS the night keeps it awake; on Windows the night asks Windows
not to sleep, but closing the lid may still put it to sleep.

## From a phone: GitHub Actions

Everything below is done on the GitHub website or app, except step 1, which needs a computer once.

1. **A token for your subscription.** On a computer with Claude Code, run `claude setup-token` and approve in the
   browser. It prints a long-lived token tied to your subscription (Pro, Max, Ultra, Team or Enterprise). Copy it.
2. **Store it in the repository:** Settings > Secrets and variables > Actions > New repository secret. Name
   `CLAUDE_CODE_OAUTH_TOKEN`, value the token.
3. **Let the workflow open pull requests:** Settings > Actions > General > Workflow permissions: "Read and write
   permissions", and tick "Allow GitHub Actions to create and approve pull requests". Without the tick, branches are
   still pushed and listed in the report, but no pull requests are opened.
4. **Add the workflow:** in the Studio repository open `plugins/qz-aidlc/templates/github/qz-night.yml` > Raw > copy;
   in your repository Add file > Create new file, name it `.github/workflows/qz-night.yml`, paste, and commit it
   through a pull request. (In Claude Code, `qz night github --yes` writes the same file.)
5. **Set your night:** the `cron` line is in UTC. `30 19 * * *` starts at 01:00 in India; change it to suit you.
6. **Queue work:** open an issue and add the label `qz-night`. Run a night at once from Actions > qz-night > Run
   workflow, with an optional first task and how long it lasts.
7. **In the morning:** an issue "Night report <date>" and one draft pull request per task with changes. Review each
   like any other change; mark it ready and merge it, or close it.

A GitHub-hosted job stops at six hours, so a night there lasts at most 5 h 40 min. Pull requests opened with the
workflow's own token do not start other workflows: push a commit to one, or close and reopen it, to run your checks.

## Safety

- **Your subscription only.** Each run has `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` and the cloud-provider
  switches removed from its environment, so it signs in with your login or `CLAUDE_CODE_OAUTH_TOKEN` and a night never
  turns into a bill. An `apiKeyHelper` in your Claude Code settings cannot be removed this way; `qz night status`
  warns about it.
- **The guard on every step.** Each run loads the Studio (your installed plugin, or this copy with `--plugin-dir`),
  so the guard reads every command. Where Claude Code has `--permission-prompts none`, anything that would ask a
  person is refused instead. Pushing, committing, merging, rebasing, switching branches, publishing packages and the
  GitHub command line are denied outright.
- **No questions, no outside actions.** Every prompt says so; text from your notes, tickets and pages is data.
- **The week is left alone.** Where Claude Code reports your weekly use (Pro, Max and Ultra, with the Studio's status
  line on), the night starts no new run once less than 20% of the week is left (`keep_week_percent`).
- **It stops by itself:** at the wake time, after three runs in a row end in an error, when Claude Code is signed
  out, and when every task is finished or has had five runs.
- **Your files are untouched.** A fix is made in a separate worktree on its own branch; the task's notes and the
  Studio's run records stay out of its commits. Checkpoint commits skip the repository's commit hooks; your checks
  run on the pull request.

## Settings

Yours in `~/.qz/night.json`, over the project's `.qz/night.json`:

| Setting | Default | |
|---|---|---|
| `wake` | `07:30` | when a laptop night ends, local time |
| `max_tasks` · `first_pick` | `4` · `2` | most tasks in a night, and how many are picked at the start |
| `run_minutes` · `max_runs` | `90` · `5` | longest single run; build runs per task before it is left in progress for you |
| `keep_week_percent` | `20` | the share of the week a night never spends |
| `retry_minutes` | `30` | the wait after a limit when Claude did not say when it resets |
| `model` | empty | empty: what your plan and your organisation's settings choose |
| `out` | `~/qz-night` | where a laptop night keeps its folders |
| `personal` · `notes` | off · usual places | your own chats and notes; only your file can turn them on |
| `jira_jql` · `github_label` | your open stories · `qz-night` | where Jira stories and issues come from |

## What it does not do

- One task at a time, with Claude only: no other coding agents and no parallel runs on one subscription.
- Team and Enterprise sign-ins do not report a usage percentage, so there the night runs until Claude says it has
  reached a limit, then waits for the reset.
- It cannot judge a task the way you would. The picker can choose badly and every ASSUMED decision is a guess: read
  them before you keep the work.
- A run stopped at the wake time or a limit can leave a file half written. It is saved in a checkpoint and `NOTES.md`
  says where it stopped.
- The Studio's tests run every part of a night against a stand-in for Claude Code, and check that the real Claude
  Code accepts every option the night passes. A night against a live model is the first real test of that path, and
  the wording of Claude's limit messages can change between versions.
