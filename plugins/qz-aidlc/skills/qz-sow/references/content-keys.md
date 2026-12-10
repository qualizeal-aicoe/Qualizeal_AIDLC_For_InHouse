# content.json · the SOW, as data

A full example for an invented client is `examples/kestrel/content.json`; build it to see every key in place.

| Key | What it fills |
|---|---|
| `client`, `title`, `prepared_by`, `date`, `sow_number` (`DDMMYYYY_v1.0`), `effective_date`, `msa_date`, `term`, `application` | The cover and the opening paragraph |
| `overview` {`summary`, `service`, `cost`, `resources`} | 1 Engagement Overview |
| `in_scope` [], `out_of_scope` [] | 2.1 and 2.2 |
| `approach_heading`, `approach` [] | Section 3's title (the template says "Testing Approach") and 3.1 |
| `phases` [{`phase`, `activities`, `deliverables`}] | The phase table |
| `milestones` {`rows`: [{`phase`, `months`: [1, 2]}]} | 3.2, drawn as shaded bars; the table widens past five months |
| `team` [{`role`, `responsibilities`}] | 3.3 |
| `loading` [{`role`, `location`, `months`: [0.5, 1, 1]}] | 3.4 with monthly totals (work priced by phase) |
| `escalation_text` [], `escalation` [{`level`, `name`, `designation`, `contact`}] | 3.5; a `\n` in `contact` breaks the line |
| `extra_sections` [{`title`, `bullets`, `table`: {`columns`, `rows`}, `into`}] | New sections before section 4; `into: "<existing Heading 2>"` adds to that section instead |
| `commercial_model` (`"Fixed"` or `"T&M"`), `fixed_services` [{`service`, `location`, `total`}], `fixed_total` | 4.1; a `total` may be text ("$2,000 per month") |
| `payment_terms` [], `cost_escalation` [] | 4.2 and 4.3 |
| `assumptions` [{`title`, `items`}], `dependencies` [] | 5.1 and 5.2 |
| `replace` {old: new} | Any other template wording, word for word |
| `platform_clause` | `"omit"` (the default) leaves out the template's platform paragraph |

`client_logo` is set by build from `answers.json`; `toc_pages` is set by build from a rendered copy. Refer to a
section by number and name ("section 3.6, Service Levels"): build fails a number that points nowhere.
