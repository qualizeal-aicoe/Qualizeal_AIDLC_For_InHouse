# Videos

Every video here is a screen recording of the Studio as it ran: a real terminal, real commands, real output, and a
real browser on the pages they built. Nothing is drawn, mocked or replayed. Each has captions and no sound, so it
works in a meeting room and on a phone.

## The full-stack demo, with its tests

<!-- video: refund-desk | The Refund Desk: created from one command, its unit tests, story RD-12's test cases and their Playwright suite run on their own, the package and the Pages site, then the console: ask, wait for a person, approve once -->

What it shows, in order: the backend and frontend created from the CrewAI starter; 98 unit tests; 11 test cases for
5 acceptance criteria, READY; the TypeScript Playwright suite on its own in Chrome, 11 of 11; the run packaged with
29 of 29 steps evidenced; the GitHub Pages site put together and served; one case opened to its steps, screenshots,
recording and script; and the console on the site calling the desk: sam asks, a refund waits, ana approves it once.
The playbook: [A full-stack demo, with its tests](playbooks/fullstack-demo.md).

## The handbook demo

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
