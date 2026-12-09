# Workflow profiles, gates and sensors

A one-line copy change and a regulated payments service should not go through the same stages. A workflow profile
says, for one kind of work, which stages a lane runs, how deep (run, light or skip), and which gates hold. The Studio
picks one from the request, shows it before the first stage, and the person can change it at any time.

Profiles apply to the delivery lanes and to the Studio's deck, bid, design, demo, office and spec lanes. The lanes
that answer a question or file something (general, Knowledge Fabric, report, mentor, project, publish, knowledge) run
no profile.

## The ten profiles

| Profile | For | Gates that hold | Plan in AWS AI-DLC |
|---|---|---|---|
| Express | A small, low-risk change: copy, a setting, a one-line fix | none beyond the two below | `express` |
| Bug fix | A known defect: understand it, a failing test first, the fix, a regression test | none beyond the two below | `bugfix` |
| Refactor | Better code with the same behaviour: the tests that pin it, the change, the same tests passing | design | `refactor` |
| Feature | A production feature: requirements, design, code, tests and the pipeline | requirements, design, test design | `feature` |
| Infrastructure | Environments, infrastructure as code, deployment foundations or cost work | design, security review | `infra` |
| Security patch | A CVE (Common Vulnerabilities and Exposures entry) or a focused vulnerability: the fix, its test and a security review | security review | `security-patch` |
| Proof of concept | Whether something can work, with the smallest useful build; every shortcut named | requirements | `poc` |
| MVP | A real first increment of a product, without running it in production yet | requirements, design, test design | `mvp` |
| Enterprise | Regulated or high-assurance work: every stage in full, every gate, and go-live signed off | requirements, design, test design, security review, go-live | `enterprise` |
| Workshop | A facilitated session or training: every stage shown lightly, the gates kept visible | requirements, design | `workshop` |

Two gates hold in every profile: a person merges (the guard refuses a merge by an agent), and in a project with a
gold set, the gold set passes before anything ships. No profile can drop them.

The full definition, stage by stage, is `plugins/qz-aidlc/policy/qz-workflows.json`. `qz workflow show feature`
prints one profile's plan for a lane.

## How one is picked

The Studio reads the request against each profile's cues: a profile named outright ("run this as an MVP") counts
most, a strong cue ("CVE-2026-1234", "a typo in the footer") next, a weak cue least. When the best match is clear, that
profile is used; when two are close, or nothing matches well, the Studio asks instead of guessing. A request with no
cue at all takes Feature in the deck, bid, design, demo, office and spec lanes; in a delivery lane the Studio asks.

The plan appears when the run starts, before the first stage: the profile, why it was picked, each stage with its
depth, and each gate with where it holds. To change it:

    qz workflow set enterprise --why "the client is regulated"

The guard asks the person first, so an agent cannot change the profile to slip past a gate. Stages already finished
stay finished, and approvals already given stay given.

    qz workflow pick "fix the timeout on the login page"     what it would pick, and why
    qz workflow plan                                          the current run's plan
    qz workflow check                                         the picker against its gold set of requests

The gold set of requests (`plugins/qz-aidlc/policy/qz-workflows-gold.jsonl`) holds requests with the profile each
should get, or a note that the Studio should ask. The AI CoE (Centre of Excellence) tunes the cues from it, never
from a single run, and CI fails if a request gets the wrong profile.

## Gates

| Gate | What | Holds before |
|---|---|---|
| Requirements | A person approves the requirements and their acceptance criteria | the first design or build stage |
| Design | A person approves the design | the first build stage |
| Test design | A person approves the test cases before they are automated | build and test |
| Security review | A security reviewer signs the change off | the CI pipeline, the deployment pipeline and the deployment |
| Go-live | `qz golive --gate` passes: the nine go-live gates, each signed by a named person | the deployment |
| Evals | The gold set passes (`qz eval run`), in a project that has one | the pipelines, the deployment and delivery |
| Merge | A person merges; the guard refuses a merge by an agent | merging |

A held gate stops the next stage: the stage tool, `qz stage`, and a jump or skip all refuse it and say which gate holds
and how to clear it.

    qz gate list                                         what holds, and what has been approved
    qz gate approve design --why "reviewed with the architect"

An approval counts only when it is in both the run's ledger and its audit chain, so editing one file does not open a
gate. The go-live and evals gates also run their check when they are approved, and stay shut if it fails.

In the Deliver lane, AWS AI-DLC runs its own gates. The Studio starts it with the matching plan (`/aidlc feature`, for
example) and leaves the gating to AWS's engine.

## Proof of what was approved

Each approval also records a receipt: the commit the work stood on, and the SHA-256 of each file the approval covers,
which is every file changed since the run began, committed or not (a deleted file is recorded as deleted). Each file
is hashed as git stores it, so an approval made where git writes CRLF to disk (Git for Windows) matches the commit
on any machine. The receipt goes to the audit chain on this machine and to `docs/reviews/receipts.jsonl`, which is committed with the
work. The guard refuses an agent's edit to that file.

    qz attest                         the last commit: each file it changed, approved as it landed or not
    qz attest <commit> --base main    a range, such as a pull request's commits
    qz attest --gate                  exit 1 unless every file is approved as it landed

Each file is approved (a receipt holds exactly the bytes that landed), changed after approval, not reviewed, or
untrusted (only a receipt that was altered names it). A teammate or CI can run it from the committed receipts alone.
What it rests on: the audit chain shows an edit, a deletion or a reorder of a line; a committed receipt carries its
own digest, so an edit that does not recompute it is refused. Neither shows who wrote a line. Who approved is the git
identity recorded at the approval, and who committed a receipt is in git's history.

## Sensors and the trace

Sensors are deterministic checks on what each stage made. No model is called; each says what it found and where.

| Sensor | What it checks |
|---|---|
| Trace | Each acceptance criterion reaches a design, code, a test case and a gold case, and a control when it touches money, personal data, access, approval or deletion |
| Sections | Each record has the sections its kind needs: requirements, test design, design and pull request (a team adds to them in `.qz/sensors.json`) |
| Claims | A statement under an evidence heading carries its source |
| Lint | The project's own lint and type checks, the ones `ship_check` runs |

    qz trace                     the matrix for every story, and its gaps
    qz trace --story PAY-12      one story
    qz sensors                   every sensor

Sensors are advisory. A team makes one block at a gate in `.qz/sensors.json`:

    {"block": {"trace": ["design"], "lint": ["merge"]}}

A blocking sensor that fails keeps its gate shut, and the refusal names what to fix.
