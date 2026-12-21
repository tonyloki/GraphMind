# Feature completion matrix

| Capability | Implementation status | Evidence | Remaining limitations |
|---|---|---|---|
| Multi-hop reasoning | Operational for explicit facts and bounded lexical plans | test_zplanner, native three-link question and controlled benchmark | Complex syntax, repeated predicates, synonyms, multiple valid paths and interval reasoning |
| Entity resolution | Persistent review, read-time canonical IDs and rollback | test_identity_review and test_resolution_signals | Review ranking lacks statistical calibration. Type, historical identity and alias detection are incomplete |
| Verification | Exact span and path checks, separate model call and per-claim status | test_claim_verification, stale source tests and native model turns | Sentence boundaries can contain multiple propositions. Semantic judgments need independent assessment |
| Conversations | Persistent owner-bound threads, summaries and bounded follow-ups | test_thread, test_plural_followups and fresh-process PostgreSQL read | Explicit ID lists and narrow temporal syntax. No unverified streaming |
| Evaluation | Three native modes, five earlier local modes, imported dashboard and judge adapter | 510 native and 840 earlier local rows, SQL label verification, five Ragas metric results on one dev row | No human label sign-off or held-out Ragas scores |
| Frontend | Connected history, reviews, sources, trace and saved comparisons | Next production build and Chrome workflow | No exhaustive keyboard, screen-reader or mobile-device audit |
| Recovery | Durable leases, active-build filtering and offline projection repair | Missing Qdrant and Neo4j build repaired, lost lease and withdrawal checked | No distributed transaction, failover drill or full content checksum reconciliation |
| Deployment | Native services tested | PostgreSQL, Neo4j, Qdrant, local model and Chrome | Compose and production-scale validation outstanding |

See [verification](test-and-verification-report.md) for commands and [remaining work](release-gates.md) for release gates.
