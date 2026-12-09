# A knowledge assistant

The RAG lane builds an assistant that answers from a company's own documents, cites the section it used, and refuses
when the documents do not say or the person asking may not read them. It starts from one of two tested kits, never
from an empty folder, and every change is gated on golden questions.

## Pick the kit

| | `vectorless-rag` | `advanced-rag` (hybrid) |
|---|---|---|
| How it searches | A tree of headings and SQLite full-text search (BM25) | BM25 and dense vectors over only what the asker may read, fused by reciprocal rank, then reranked by a cross-encoder |
| What it needs | Nothing to install beyond Python | Two small open models, about 150 MB, run on the CPU (ONNX); still no vector database |
| Pick it when | The documents are well structured, and for a live build or a demo one stage at a time | People ask in their own words, documents run long, or you need a trace of every answer and portable knowledge cores |
| On the sample handbook | 35 of 40 golden questions with keyword search, 40 with outline navigation | 41 of 43, against 38 for keyword search alone |

## Your documents, step by step

<div class="steps" markdown="1">

### Create the project

```text
/qz-aidlc:qz-rag adapt hybrid ./handbook
```

or, from the folder you cloned: `qz build new advanced-rag ../handbook --name "Handbook Assistant"`. It comes with a
sample handbook, its golden questions, a chat page and its tests, so it answers on the first run.

### Put your documents in, with who may read each

Point `[corpus]` in `arag.toml` at your documents, and give every file in the manifest an owner, a version, a status
and its readers. Files, a Confluence space or a GitHub repository's documents come in read-only with
`uv run -m arag fetch` (tokens from the environment only); web pages come through the allow-listed crawler
(`crawl --dry-run`, then `crawl`). Card and ID numbers are masked before anything is indexed.

### Write the golden questions

Thirty or more, from real questions: answers, refusals, restricted documents, paraphrases, and at least one planted
instruction that must be ignored. They live in `evals/golden.jsonl`.

### Index, calibrate, gate

```sh
uv run -m arag ingest
uv run -m arag calibrate          # then set [rerank] min_score from what it shows
uv run -m arag eval --gate
uv run -m arag compare --gate     # hybrid must never do worse than keyword search alone
```

### Diagnose from the trace, not by guessing

A wrong answer is read from its trace: `uv run -m arag explain <id>` shows what keyword search and the vectors each
found, how they were fused, what the reranker kept, and which section was cited.

### Serve it

`uv run -m arag serve` serves the chat page on http://127.0.0.1:8765, marked as written by AI. The kit is also an MCP
tool for Claude Code (`ask_knowledge`), and Dify can use it as external knowledge: [n8n and Dify](workflow-builders.md).

</div>

!!! success "What you should see"
    <figure class="shot"><img src="../media/handbook-chat-cache.jpg" alt="The handbook chat page: HR asks for the L4 salary band and gets it with its source; the repeat question is answered from the cache" loading="lazy" width="1920" height="1140"><figcaption>HR asks for a salary band and gets it with its source. The same question again comes from the cache: no search, no model call. An employee asking the same thing is refused.</figcaption></figure>

!!! note "LlamaIndex instead of the kit's own search"
    Teams that already work with LlamaIndex can switch the hybrid kit to it: `uv sync --extra llamaindex`, set
    `strategy = "llamaindex"` in `arag.toml`, then `uv run -m arag ingest`. Its index holds the same sections, and who
    may read each is part of the query, as on the kit's own path. `uv run -m arag compare --with llamaindex` puts it
    beside the others. On the sample handbook it answered 41 of 43, the same as the kit's own hybrid on every measure,
    so it is an option, not the default: it adds 44 packages.

!!! warning "If it fails"
    - **The models cannot download** (a company proxy): set `embedder = "hash"` under `[dense]` and
      `reranker = "overlap"` under `[rerank]`, then ingest again. Everything runs offline, less well; ask in the
      documents' own words.
    - **`compare --gate` fails**: the hybrid answers fewer golden questions than keyword search alone on your
      documents. Read the traces of the questions it lost before changing any weight; never lower the gate.
    - **A refusal you did not expect**: run `explain` on it. Usually the reader of that document is not the role
      asking, which is the access control doing its job.

## A live build, one story at a time

The vectorless kit can be built live in front of an audience, stage by stage, each stage a story with its own tests:
[Build RAG live, story by story](vectorless-live-build.md).
