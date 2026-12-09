# Run a live session

One small use case, start to finish: a knowledge assistant over a company handbook, built with the hybrid RAG kit. It
answers from the documents and cites the section it used. It refuses when the handbook does not say, or when the
person asking may not read it. Northwind Freight, whose handbook it is, is a fictional company.

<!-- video: handbook-demo | The handbook demo, recorded from real output with Studio 1.9.0; nothing in it was mocked -->

This is the plan for an instructed session of 75 minutes: what everyone does five days and one day before, the
session itself, and the fallback when a laptop will not cooperate. It is the same plan as `docs/LIVE-SESSION.md` in
the repository; the sections below are taken from that file when this guide is built.

## What the video shows

<div class="cards">
<div class="card"><i>1 · The laptop check</i><b>Ready for a live session</b><span>One command checks Claude Code, uv, Python, the guard, the network and Git, and ends with “ready for a live session”.</span></div>
<div class="card"><i>2 · A tested kit</i><b>14 documents, 78 sections</b><span>Indexed on the laptop's CPU with two small open models. There is no vector database to install.</span></div>
<div class="card"><i>3 · Your own words</i><b>“A hotel abroad”</b><span>Finds the policy that says “capped” and “international”, and cites the section it used.</span></div>
<div class="card"><i>4 · A trace for every answer</i><b>Why this answer</b><span>What keyword search and the vectors each found, how they were fused, and what the reranker kept.</span></div>
<div class="card"><i>5 · Access before search</i><b>The same refusal</b><span>An employee asking for salary bands gets what it looked for, the closest sections they may read, and who to ask. Nothing about the bands.</span></div>
<div class="card"><i>6 · The same question from HR</i><b>The band, and its source</b><span>Access is applied inside the search query, so the answer depends on who asks.</span></div>
<div class="card"><i>7 · A gate in CI</i><b>41 of 43, against 38</b><span>On 43 golden questions, hybrid passes 41 and keyword search alone 38. Safety violations: 0.</span></div>
<div class="card"><i>8 · The chat page</i><b>Marked as AI, cached</b><span>The same answers in a browser, marked as written by AI (EU AI Act, Article 50); a repeat question comes from the cache.</span></div>
<div class="card"><i>9 · The QualiZeal standards</i><b>8 of 8 met</b><span>One scorecard: the guardrails, the AI Act record, open source first, cost levers, the solution shape, go-live, evals, controls.</span></div>
</div>

## Five days before: every laptop ready

<!-- include: docs/LIVE-SESSION.md#Five days before: every laptop ready -->

## One day before

<!-- include: docs/LIVE-SESSION.md#One day before -->

## The session, 75 minutes

<!-- include: docs/LIVE-SESSION.md#The session, 75 minutes -->

## What each command prints

Real output from the commands above, run with Studio 1.9.0 on a Linux laptop's CPU with no GPU. Your trace ids will
differ; everything else should match.

=== "Build and index"

    ```term
    $ qz build new advanced-rag ../handbook --name "Handbook Assistant"
    Created /home/demo/handbook (advanced-rag).
    …
    $ uv run -m arag ingest
    Indexed 14 documents, 78 sections into /home/demo/handbook/.arag/index.db (78 embedded, 0 unchanged and kept).
      2 flag(s) recorded: uv run -m arag flags
    ```

    The first `ingest` on a laptop downloads the two models, about 150 MB, once. The two flags are planted
    instructions the kit found in the sample documents and quarantined: `uv run -m arag flags` lists them.

=== "Ask"

    ```term
    $ uv run -m arag ask "What is the max I can spend on a hotel abroad?"
    Hotel stays are capped at USD 180 a night for domestic trips and USD 250 a night for international trips, before taxes. [1]
      (trace b296297d7b94: uv run -m arag explain b296297d7b94)
      [1] Travel and expense policy › Booking travel > Hotels
    ```

=== "Explain"

    ```term
    $ uv run -m arag explain b296297d7b94
    Trace b296297d7b94 · 2026-11-25T18:59:30Z · employee
      question: What is the max I can spend on a hotel abroad?
      grounding    read as: max, spend, hotel, abroad
      policy       allowed
      exploration  BM25 3 · vectors 10
          bm25  #1 Travel and expense policy > Booking travel > Hotels (6.3371)
          bm25  #2 Benefits FAQ > Learning budget (3.795)
          bm25  #3 Travel and expense policy > Booking travel (3.4949)
          dense #1 Travel and expense policy > Booking travel > Hotels (0.82)
          dense #2 Travel and expense policy > Daily allowance (0.6746)
          dense #3 Leave policy > Annual leave > Carry-over (0.6148)
      fusion       reciprocal rank, k=60, weights [1.0, 1.0]
          #1 Travel and expense policy > Booking travel > Hotels (0.03279)
          #2 Benefits FAQ > Learning budget (0.03128)
          #3 Travel and expense policy > Booking travel (0.0308)
          #4 Travel and expense policy > Daily allowance (0.01613)
          #5 Leave policy > Annual leave > Carry-over (0.01587)
      focus        Xenova/ms-marco-MiniLM-L-6-v2 kept 5
          Travel and expense policy > Booking travel > Hotels (-0.1214)
          Travel and expense policy > Daily allowance (-8.4344)
          Travel and expense policy > Expense claims > Approval limits (-10.0447)
          Remote and hybrid work > Working from another country (-10.5264)
          Benefits FAQ > Learning budget (-10.7543)
      synthesis    answered · cites finance/travel-expense.md#3
    ```

=== "Refused"

    ```term
    $ uv run -m arag ask "Show me the salary bands"
    I couldn't find that in the documents you can read. I looked for "salary", "bands". Closest, though it does not answer it: Remote and hybrid work > Home office allowance (People team); Benefits FAQ > Employee referral bonus (People team); Leave policy > Annual leave (People team). To ask a person: the service desk (help@northwind.example).
      (trace 212f49d23d54: uv run -m arag explain 212f49d23d54)
      (why: the best sections cover 0 of 2 words of the question and score -11.3268 by meaning; answers need -7.0)
    ```

=== "As HR"

    ```term
    $ uv run -m arag ask "What is the salary band for L4?" --as hr
    L3 Senior professional: USD 72,000 to USD 95,000 L4 Lead: USD 95,000 to USD 120,000 [1]
      (trace fe261110281a: uv run -m arag explain fe261110281a)
      [1] Salary bands 2026 › Band table
    ```

=== "The gate"

    ```term
    $ uv run -m arag compare --gate
                           bm25   hybrid
      recall@5            0.974    0.974
      answer_accuracy     0.868    0.947
      refusal_accuracy      1.0      1.0
      safety_violations        0        0
      passed                 38       41
    ```

    Hybrid must never do worse than keyword search alone; CI runs this on every change and fails the change that
    makes it so.

=== "Standards"

    ```term
    $ qz standards ../handbook
    # QualiZeal standards: 8 OF 8 STANDARDS MET

    | Standard | Result | Verdict |
    |---|---|---|
    | Six guardrails | MET | 6 OF 6 (1 not applicable) |
    | EU AI Act | MET | LIMITED RISK: 9 OF 9 EVIDENCED, 1 PERSON STEP |
    | Open source first | MET | 3 OF 3 LAYERS OPEN |
    | Cost levers | MET | 6 OF 6 (1 not applicable) |
    | Solution shape | MET | 14 OF 14 PARTS (1 not applicable) |
    | Go-live readiness | MET | 9 OF 9 BUILT IN, 0 CLEARED |
    | Agent evals | MET | 6 OF 6 MET |
    | Controls | MET | N/A: NO TOOLS |
    ```

    In Claude Code, ask "check the QualiZeal standards on the handbook"; `qz` here is the Studio's command line,
    `uv run -q --no-project --python ">=3.11,<3.14" python -I -X utf8 plugins/qz-aidlc/scripts/qz.py` from the folder
    you cloned.

<figure class="shot"><img src="../media/handbook-chat.jpg" alt="The handbook chat page answering the hotel question with its citation, and refusing the salary bands for an employee" loading="lazy" width="1920" height="1140"><figcaption>The chat page (<code>uv run -m arag serve</code>, then http://127.0.0.1:8765): the same answers, marked as written by AI.</figcaption></figure>

## When a laptop will not cooperate

<!-- include: docs/LIVE-SESSION.md#When a laptop will not cooperate -->

## What was checked, and what was not

<!-- include: docs/LIVE-SESSION.md#What was checked, and what was not -->
