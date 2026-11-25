# Build RAG live, story by story

A longer session than [the live session](live-session.md): about 70 minutes in which the Studio takes an epic from
Jira to a working knowledge assistant over the vectorless kit, one story per stage, each stage's tests written before
its code. The plan below is taken from `docs/DEMO-VECTORLESS-RAG.md` when this guide is built.

!!! tip "How the stages work"
    `qz build new vectorless-rag <folder> --stage 0` creates the project with every stage's tests already there and
    skipped. Each story then brings its module in, runs only its own tests, and shows its demo line. A stage still red
    after two tries, or one you would rather show than write, comes in from the tested reference with
    `qz build stage <folder> <n>` (and `--yes` after your agreement). Stage 6 is a hill-climb on the golden questions,
    with a gate that every change must keep.

<!-- include: docs/DEMO-VECTORLESS-RAG.md -->
