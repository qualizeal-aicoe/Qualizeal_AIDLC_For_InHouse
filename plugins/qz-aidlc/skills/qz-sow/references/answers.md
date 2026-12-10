# answers.json · what the person told you, and what you filled in from the knowledge

`W/answers.json`, read by prep and build. Write only what was said or found; note the source in `"from"`.

```json
{
  "client": "Kestrel Freight Inc.",
  "model": "Fixed",
  "msa_date": "March 3, 2025",
  "logo": "/mnt/user-data/uploads/kestrel-logo.png",
  "standards": "default",
  "escalation": [
    {"level": "Level I", "name": "Maya Rao", "designation": "Delivery Head", "contact": "maya.rao@qualizeal.com / +1 555 0100"},
    {"level": "Level II", "name": "Daniel Ortiz", "designation": "Client Partner", "contact": "To be confirmed"},
    {"level": "Level III", "name": "Priya Nair", "designation": "Business Unit Head", "contact": "priya.nair@qualizeal.com"}
  ],
  "decisions": {"managed-operations": "the deck's $2,000 per month, said by the person"},
  "from": {"escalation": "the deck, slide 9, and the team's standards file", "msa_date": "the person"}
}
```

| Key | Meaning |
|---|---|
| `client` | The client's legal name as it should appear |
| `model` | `"Fixed"` or `"T&M"` |
| `msa_date` | The MSA's date, or `"none"` when there is no MSA yet |
| `logo` | Path to the client's own logo, or `"none"` when the person said to go without |
| `standards` | `"default"` (the template's values), or the person's own values as an object |
| `escalation` | Three levels; `contact` may be `"To be confirmed"` only when the person said so |
| `decisions` | One entry per conflict prep listed (its id), with what was chosen and by whom |
| `template` | Path to a newer template the person attached |
| `only_one_source` | `true` when the person says there is only a document or only a deck |
