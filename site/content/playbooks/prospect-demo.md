# A prospect demo

The Demo lane builds a prospect demo or a proof of concept at reference quality in days, from tested demo starters:
story sites, dashboards, consoles, architecture animations, decks and working POCs. The quality bar, the starters and
the rubric live in the demo-craft skill; a builder agent builds and a judge agent scores, so the conversation stays
on decisions.

```text
/qz-aidlc:qz-project Northwind demo
/qz-aidlc:qz-demo for Northwind's support leads: how a refund agent waits for a person, live, 5 minutes
```

<div class="steps" markdown="1">

### The brief

The prospect, the industry, the 3 to 5 minute story, who watches and what each cares about, live or recorded, and the
deliverables. The client's logo only if you supply it, with "Demonstration by QualiZeal". Anything missing is asked,
one question at a time.

### The design, on one screen

The starters picked from the demo-craft table (`demo_list`), and a one-screen plan: sections or slides in story order,
the data each needs, and the one interaction that proves the point. For a named prospect meeting, you see the plan
before anything is built.

### The build

Each starter is created in the project and only its data file is edited, following the data-realism rules. Decks are
built from slide kinds; architecture is recorded as an animated flow and placed in the deck. A working POC gets a
demo page that reads the POC's real output.

### Verify it like a release

`demo_check` on every output with the main interaction exercised, a design review for pages, one UI scenario for the
click path the presenter will take (so the recording can stand in if the live run fails), a deck review, then the
judge on the contact sheets. Two fix rounds at most; what is left is said.

### Deliver

One HTML file per demo (`demo_bundle`), a recorded walkthrough when the demo will be shown without us, and the
presenter path: click by click, with what to say. A new private repository or a Jira project only after your yes.

</div>

!!! tip "For a technical audience"
    [A full-stack demo, with its tests](fullstack-demo.md) shows the whole life cycle on a real project in 15 minutes:
    backend, frontend, test cases and scripts made in parallel, the pipeline, and the Pages site.
