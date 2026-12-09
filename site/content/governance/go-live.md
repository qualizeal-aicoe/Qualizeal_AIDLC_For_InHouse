# Go-live readiness

The nine things an enterprise checks before an AI system goes live are built into every starter when it is created.
Built in is not the same as cleared: before production, a named person signs each gate, and the gate refuses the
release until they have.

## On a real project

The [Refund Desk](../playbooks/fullstack-demo.md), right after it was created:

```term
$ python3 .claude/qz/scripts/qz.py golive
# Go-live gates: 9 OF 9 BUILT IN, 0 CLEARED
```

It prints the gates as a table, ready for a pull request or a document:

| # | Gate | Built in | Why | Answers | Signed | Cleared |
|---|---|---|---|---|---|---|
| 1 | Single sign-on | BUILT IN | checks the identity provider's tokens (issuer, audience, keys) or a trusted proxy's headers | needs mode; provider | - | no |
| 2 | Roles | BUILT IN | roles or groups decide what each caller reaches, in code | needs mapping | - | no |
| 3 | Data residency | BUILT IN | only listed hosts are called (3 in the record, each with a region to confirm) | needs regions | - | no |
| 4 | Personal data | BUILT IN | personal data is masked in the named code | complete | - | no |
| 5 | Audit log | BUILT IN | who, what and when, each line chained by SHA-256, with a check | needs destination; retention_days | - | no |
| 6 | Network isolation | BUILT IN | listed hosts only; the image runs as a user, and CI runs it with no network | needs ingress; egress | - | no |
| 7 | Vendor review | BUILT IN | uv.lock pins every dependency (the SBOM's source) and CI scans them | needs questionnaire; evidence | - | no |
| 8 | Data processing | BUILT IN | 3 endpoint(s), each with its purpose and processor: the sub-processor list writes itself | needs status; reference | - | no |
| 9 | Penetration test | BUILT IN | 10 attack cases over LLM01, LLM02, LLM06, LLM07, run in CI | needs tester; report | - | no |

```term
$ python3 .claude/qz/scripts/qz.py golive --gate; echo "exit $?"
# Go-live gates: 9 OF 9 BUILT IN, 0 CLEARED
…
- Built in. 9 gate(s) wait for the client's answers or a person's sign-off before production (`qz golive --gate`).
exit 1
```

"Answers" is what the client still has to tell you, gate by gate. The production pipeline runs `qz golive --gate`,
which fails until every gate is answered and signed.

<!-- include: docs/GO-LIVE.md -->
