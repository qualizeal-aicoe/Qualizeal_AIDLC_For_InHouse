# Videos

New to AI-DLC? Start with the three lessons, about ninety seconds each. Then the real run: one piece of work, from a
Jira epic to a tested pull request, in four narrated parts. Then the SOW workflow, how the Studio releases itself,
and the two-minute overview. Every video has captions, so it works in a meeting room
and on a phone. Each says how it was made: the real-run and release videos are pictures of the real pages with a
person's narration, the overview is an animation, and the two earlier recordings at the end are silent screen
recordings of a terminal and a browser.

## AI-DLC in three lessons

What AI-DLC is, how it works in the Studio, and why it matters. Each is the picture on
[the lessons page](getting-started/classes.md), built one step at a time while it is narrated.

<!-- gallery
class-what-is-aidlc | Lesson 1 · What AI-DLC is | Agents do the work of each stage; a person decides at each gate
class-how-it-works | Lesson 2 · How it works | One message, a lane, stages, gates, a guard and a record
class-why-it-matters | Lesson 3 · Why it matters | The step between trying AI and running delivery on it
-->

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

## A SOW in one ask

<!-- video: sow-in-one-ask | A SOW in one ask: an RFP response and a defence deck in, every missing item asked in one message, one build on the SOW template with its checks, and the legal screen stopping on a RED item until a named person decides -->

A real run of the SOW workflow's own scripts on Kestrel Freight, an invented client with invented people and
figures, recorded in a terminal on 11 December 2026; the SOW's pages are shown as pictures of the document it built.
The last recording, a person deciding the RED item, is played at 1.6 times its speed. How to set it up for a team:
[A SOW in one ask](playbooks/sow.md).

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
