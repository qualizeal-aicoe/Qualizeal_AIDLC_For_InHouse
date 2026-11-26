# Layers

A composition, not a fork, on the same principle as our production AI-DLC packages: nothing in the AWS layer is edited
except one documented seam.

| Layer | What | Where |
|---|---|---|
| **[AWS]** | AWS AI-DLC's engine (awslabs/aidlc-workflows, MIT-0). A workspace runs the release the Studio pins, 2.11.5, installed by AWS's own installer after the Studio checks it against the pinned SHA-256. The Studio also carries the 2.10.0 runtime for Claude Code (release asset `aidlc-runtime-2.10.0.tar.gz`, SHA-256 `ce7c33cb…cef1` checked against the release's checksums), which `qz aidlc setup` lays out with no network | `plugins/qz-aidlc/policy/qz-aidlc-pin.json` (the pin) and `plugins/qz-aidlc/workspace-kit/` (the offline copy) |
| **[QZ seam]** | QualiZeal org guardrails appended to the `## Mandated` and `## Forbidden` sections of `aidlc/spaces/default/memory/org.md`, the org-level rule file AWS provides for this purpose, marked `QualiZeal org guardrails v0.1` | 8 bullet rules |
| **[QZ]** | The `qz-aidlc` Claude Code plugin: harness hooks, guard policy, audit chain, run ledger, report card, Knowledge Fabric, Bid and Demo lanes, conductor, sub-agents, brand pack, templates | `plugins/qz-aidlc/` (everything except `workspace-kit/`) |

Client-specific layers from the engagement this was first built in are not carried. See `docs/internal/PORT-NOTES.md` (internal).

## Moving to a newer AWS AI-DLC

`qz doctor` and a weekly CI job (`aidlc-upstream`) say when AWS ships a newer stable release, and what its notes change
for us. Moving the pin is one reviewed change:

1. Read the notes: `qz aidlc engine check` lists each change that touches what the Studio builds on.
2. Download the release's `checksums.txt`, `version.json`, `install.sh` and `install.ps1` into an empty folder, then
   `qz aidlc engine upgrade <version> --from <folder>`. It rewrites the pin only from files that match the release's
   own checksum list.
3. Update the AWS column of [docs/COMPARISON.md](docs/COMPARISON.md) to the new release after reviewing each row;
   `qz comparison` fails until then.
4. In each workspace, `qz aidlc engine install` runs AWS's installer and AWS's `aidlc config --harness claude`, then
   puts the QualiZeal guardrails back: the org lines above, and the 14 agents' QualiZeal names (only the
   `display_name` line changes; the engine finds agents by file name, which stays as AWS ships it). A workspace set up
   with a release newer than the pin is left on it, and still gets the guardrails.

To refresh the offline copy as well: replace `workspace-kit/` with the new release's `runtime/claude`, re-apply the
eight guardrail bullets, run `names.apply_roster("plugins/qz-aidlc/workspace-kit")`, and run the tests.
