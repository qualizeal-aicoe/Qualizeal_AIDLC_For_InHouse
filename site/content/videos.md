# Videos

Start with the real run: one piece of work, from a Jira epic to a tested pull request, in four narrated parts. Then
how the Studio releases itself, and the two-minute overview. Every video has captions, so it works in a meeting room
and on a phone. Each says how it was made: the real-run and release videos are pictures of the real pages with a
person's narration, the overview is an animation, and the two earlier recordings at the end are silent screen
recordings of a terminal and a browser.

## A real run: a Jira epic to a tested pull request

One run, on 10 December 2026, in four videos: the handbook chatbot of
[Build RAG live, story by story](playbooks/vectorless-live-build.md), taken in a Claude chat from a Jira epic to a
tested pull request, with a person deciding at each gate. Each video is made from pictures of the real pages (Jira,
GitHub, and the run's chat in Claude) taken in a browser on the laptop that ran it. People's names and photos are
blurred. The recording of a test in the third video is the test's own, played at a quarter of its speed.

<!-- video: real-run-design | 1 · From a Jira story to an approved design: the backlog, the whole job in one message, five reviewers that never saw the chat, 43 findings, and the first gate -->

<!-- video: real-run-build | 2 · The build, the gate and the pull request: stages 1 to 3 written to their tests, stages 4 to 8 from the tested reference, 40 of 40 golden questions, a Windows failure found by CI and fixed, five checks green -->

<!-- video: real-run-tests | 3 · Test cases to Playwright evidence: seven cases designed, two gaps found, the second gate, nine cases run on the real chat page, and the evidence for every step -->

<!-- video: real-run-record | 4 · The record kept in Jira, GitHub and CI: nothing posted until a person agrees, a comment on each story, every run and its artifacts, the audit trail, and the merge left to a person -->

The numbers in them, each from its own record: 43 review findings, of which 39 were fixed, 2 declined and 2 decided
by a person; 40 of 40 golden questions with no safety violation; 85 tests passed and 1 skipped on GitHub, on Linux
and on Windows; 9 of 9 acceptance cases, with 20 of 20 steps evidenced.

!!! note "What these are not"
    They are not live screen recordings: a page is shown as a picture, and nothing on it is redrawn. The run's Jira
    project and repository are QualiZeal's own demo ones and are private, so the videos are the record others can see.
    The narration was recorded afterwards, read line by line, and tidied: false starts and repeated words are cut,
    long pauses are shortened, the room's steady background noise is filtered out and the loudness is evened. No word
    is synthesised or moved. Where the voice and a caption differ by a word, the caption is the line as written.

## How the Studio releases itself

<!-- video: studio-release | How the Studio releases itself: version 1.14.0's release pull request and its checks, the release with its SHA-256 list and signed provenance, and a check that failed on the tag, traced to its cause -->

Captured on 10 December 2026 from the Studio's public pages on GitHub, with no sign-in; people's names and photos
are blurred. What it shows, in order: pull request #21, merged with 198 of its 199 checks passed (the other, a macOS
job cancelled for want of a runner, passed on the same commit in its other run); the run on main, then the release
workflow; the release with its zips, SHA256SUMS and provenance bundle; the attestation; the whole suite run again on
the tag, where one job failed with exit code 141; pull request #22 with the cause and a test; and the job run again,
green.

## AI-DLC in two minutes

<!-- video: aidlc-overview | AI-DLC in two minutes, from QE Conclave 2026: why delivery needs it, agents at every stage with a person deciding at each gate, and how QualiZeal brings it to clients on Claude and on Kiro -->

Made for QE Conclave 2026 by the AI Center of Excellence: an animation, drawn to explain the idea, with narration and
captions in the picture. It shows the method, not the Studio running; the recordings below do that. To learn the
Studio phase by phase: [Learn at your own pace](getting-started/learning-path.md).

## Earlier recordings

Two silent screen recordings from release 1.9.0, with captions: a real terminal, real commands, real output, and a
real browser on the pages they built.

### The full-stack demo, with its tests

<!-- video: refund-desk | The Refund Desk: created from one command, its unit tests, story RD-12's test cases and their Playwright suite run on their own, the package and the Pages site, then the console: ask, wait for a person, approve once -->

What it shows, in order: the backend and frontend created from the CrewAI starter; 98 unit tests; 11 test cases for
5 acceptance criteria, READY; the TypeScript Playwright suite on its own in Chrome, 11 of 11; the run packaged with
29 of 29 steps evidenced; the GitHub Pages site put together and served; one case opened to its steps, screenshots,
recording and script; and the console on the site calling the desk: sam asks, a refund waits, ana approves it once.
The playbook: [A full-stack demo, with its tests](playbooks/fullstack-demo.md).

### The handbook demo

<!-- video: handbook-demo | The handbook knowledge assistant: built with the hybrid kit and indexed on the CPU, a cited answer and its trace, access checked before search, the golden-question gate, the chat page, and a repeat question from the cache -->

The use case of the [live session](playbooks/live-session.md): a knowledge assistant over a fictional company's
handbook, built with the hybrid kit. The playbook: [A knowledge assistant](playbooks/knowledge-assistant.md).

## The test recordings

Each browser test in the Refund Desk's acceptance suite records itself. The recordings are in the packaged suite,
one per case beside its steps and screenshots, and on the project's Pages site under `/tests/`. They are made by the
run that produced the result, so a failing case's recording shows the failure.

## Recording your own

The recordings above were made with Playwright driving a browser: a terminal page for the commands and the real
pages for the rest, encoded to H.264 with captions from the steps. For a live session, record the same commands on
the laptop you will present from; a recording made on another machine shows another machine's paths.

!!! note "Not recorded yet"
    The project's own GitHub Actions runs and a GitHub Pages deployment: they need the project in a repository with
    Pages turned on. The playbook says what to click on GitHub.
