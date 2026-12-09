# Small models in the Studio

The Studio decides most things with rules: which lane and tool a request needs, what a message sent in the middle of
a run does to the work, which fields a tester's notes hold. Small models can help where the rules are unsure, and
1.8.0 lets a project use one there, on three conditions. The model is pinned, so everyone runs the same one. It is
measured against the rules on the task's gold set before anyone turns it on. And it is asked only where the rules are
unsure, so it can never overrule a rule that was sure.

No model needs a GPU. The decision model runs in the Studio's own process on a laptop's CPU. The others run behind an
endpoint the team owns (SIE, or any server that speaks the same API), named in `.qz/config.json` or the kit's
settings, so no text leaves the client's network.

## What is pinned

`policy/qz-models.json` names each model at a revision, with its licence and, for the one the Studio downloads, the
size and hash of every file. `qz models list` shows them; `qz stack --studio` lists them as one layer.

| Model | For | Runs | Licence |
|---|---|---|---|
| laya-multilingual (onnx-community) | typed decisions: the mid-run label, the route | in-process, ONNX Runtime on the CPU (1.3 GB) | Apache-2.0 |
| GLiNER2.5-Decide (fastino) | typed decisions | behind SIE | Apache-2.0 |
| GLiNER2, GLiNER2.5 (fastino) | extraction: glossary terms, test-case fields | behind SIE | Apache-2.0 |
| Qwen3Guard-Gen 0.6B, Granite Guardian HAP 125M | content safety in the Python agent starters | behind the team's endpoint | Apache-2.0 |
| LightOnOCR-3, MinerU2.5-Pro | reading scanned pages in the RAG kits | behind the team's endpoint | Apache-2.0 |
| bge-small-en-v1.5, ms-marco-MiniLM-L-6 | the hybrid kit's embedder and reranker | on the CPU through fastembed, or on the cluster | MIT, Apache-2.0 |

`qz models pull laya-multilingual` prints where it would come from, its revision, licence and size; with `--yes` (the
guard asks first) it downloads from huggingface.co, or from the team's mirror (`QZ_MODELS_MIRROR`, laid out the same
way), into `~/.qz/models/`, and checks every file against its hash before the model is used.

## How a model is measured

    qz models measure midrun --backend laya
    qz models measure route --backend laya
    qz models measure glossary --backend sie --url http://sie.internal:8080 --model fastino/gliner2-base-v1

Each runs the task's gold set three ways: the rules alone, the model alone, and the model only where the rules are
unsure (the mid-run rules would ask, the router found no route, the extraction rules found nothing). Only the third
can be turned on, so it is the one the gate judges: `qz models enable <task> <backend>` refuses unless it labels more
right than the rules and is never confidently wrong more often than they are, for the same revision. A new pin means
measuring again. Below the 0.8 confidence floor the model's answer counts as unsure too, and the Studio asks a person.

## The numbers, measured here

laya-multilingual at revision 46b77bbf5642, on a two-core Linux machine with no GPU, 24 November 2026:

| Task | Cases | Rules alone | Model alone | Model where the rules are unsure | Time a case |
|---|---|---|---|---|---|
| Mid-run label | 24 | 21 right, 3 asked, 0 wrong | 6 right, 14 asked, 4 wrong | 22 right, 1 asked, 1 wrong | 346 ms |
| Route | 59 | 59 right, 0 asked, 0 wrong | 12 right, 34 asked, 13 wrong | 58 right, 0 asked, 1 wrong | 786 ms |

It stays off for both. Where the mid-run rules asked, laya was right once ("Add the audit log too, like we agreed
yesterday.") and confidently wrong once (it read "The button should be blue." as a cancel, at 0.94); a person asked is
better than a wrong label. Its
card reports about 35% accuracy on typed decisions with no examples, and these narrow labels are where hand-tuned
cues do well. Loading takes about 3.4 s, so where a team does want a decision model in the prompt hook, an endpoint
that keeps it loaded is the better place.

GLiNER2, GLiNER2.5-Decide, the safety models, the document models and a retrieval cluster were not measured here:
they run behind an endpoint, and there was none. The commands above measure them on a team's own endpoint, and the
numbers are the team's to keep. For extraction, the rules alone find 7 of the 10 glossary terms in the gold set with
none wrong, and 35 of 41 test-case fields with 1 wrong (`qz extract check`); that is the bar a model has to clear.

## The other three measurements

- **Safety, in a Python agent starter**: with `AGENT_SAFETY_URL` set, `python -m agent.safety measure` runs
  `evals/safety.jsonl` through the rule filters alone and with the model, and counts what each caught, missed and
  stopped by mistake. Keep the model only when it catches more with no more false alarms.
- **Retrieval on a cluster, in the hybrid kit**: `uv run -m arag compare --cluster --gate` embeds every section again
  through the cluster, in a copy of the index, and runs the golden questions both ways, the vectors alone included.
  Switch `[dense] embedder` (and `[rerank] reranker`) to `http` only when it passes.
- **Scanned pages, in either RAG kit**: `uv run -m arag parsecheck --engine tesseract --gate` (or `--engine vision`)
  reads the sample scan, or 10 to 20 of the client's own pages with `--pdf` and `--truth`, and fails on any error that
  changes an answer: a number missing or read differently, a lost negation, table headers out of order, a row whose
  cells moved. Tesseract reads the sample with no such error.
