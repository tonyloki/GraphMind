# GraphMind | Proposed implementation sequence

**Review gate open.** Task 0 includes design and research only. Begin engineering after architecture review. Sequence by demonstrable outcomes. Estimates depend on corpus, hardware and staffing.

## Decisions needed before engineering

| Decision | Proposed starting point | Why it matters |
|---|---|---|
| Access boundary | One visibility group per workspace | Document-level ACLs change graph linking, ranking statistics, publication and evaluation. |
| Workload | English text and digital PDF, explicit evidence chains up to three hops | Confirm formats, languages, maximum sizes, corpus growth, update frequency, concurrency and global-summary demand. |
| Data policy | Private originals, approved providers only, no persistent chat | Confirm identity issuer, region, retention, purge deadline, backup expiry and hosted model permissions. |
| Capacity and targets | Measure a representative pilot before committing to SLOs | Set cost ceiling, target latency, recovery time and recovery point, hardware, edition and license constraints. |
| Domain quality | Review initial ontology and label examples with domain experts | Agree what counts as a correct bridge, material conflict, abstention and meaningful graph gain. |

## Milestones and exit evidence

| Phase | Work and dependencies | Demonstration required to advance |
|---|---|---|
| 1. Foundation | After review, pin compatible runtime, drivers and images. Probe real configured models. Establish Compose, migrations, identity, two isolated workspaces, provider policies, CI and a small labeled fixture. | Rebuild from clean volumes. Prove default deny, transaction scope reset, real inference and safe failure on unavailable dependencies. |
| 2. Vector vertical slice | Build upload, isolated parsing, canonical text, jobs, publication, Qdrant, dense search, generation, citation verification and minimal web UI. Include replacement, re-index and purge now. | Upload real files, answer with clickable source spans, abstain on missing evidence, delete during an active query and replay failed jobs. Freeze V scores and run manifests. |
| 3. Lexical and ranking | Add active postings and statistics, fusion, cross-encoder and evaluation arms H and R. | Compare lexical rankings with a reference implementation, test term statistics after deletion and measure V/H/R on identical inputs. |
| 4. Graph construction | Add schema validation, extraction, resolution review, identity evidence, reversible links, manifests and Neo4j projection. Backfill a shadow profile. | Audit sampled triples to source, distinguish namesakes, rebuild from authority, delete one of two supports and verify the remaining assertion. |
| 5. Graph queries | Add constrained traversal, path-aware packing, derived-claim verification and path inspection through authorized citations. | Demonstrate a real cross-document bridge and missing-link abstention. Compare G with R. Keep graph opt-in pending evidence. |
| 6. Adaptive workflow | Add bounded LangGraph routing, dependency validation, conditional retries and explicit degradation. | Compare A with graph-disabled adaptive retrieval. Demonstrate budget stops, hostile input handling and outage behavior. |
| 7. Production gate | Run load, isolation, retention, recovery and quality suites. Add dashboards, alerts, operator procedures and staged rollout. | Approve measured thresholds, restore a backup with deletion replay, rehearse rollback, then canary by workspace and monitor regressions. |

## Rollout and rollback

Use versioned migrations with additive changes first. Build new projections in isolation and compare manifests against current generations. Switch workspace profiles only after parity checks. Keep prior compatible builds for a policy-limited rollback window except when deleted or superseded by source corrections. Roll back only to validated current source revisions under live policy. Otherwise rebuild. Never reactivate a withdrawn document. Feature flags can disable adaptive and graph routing while preserving explicit mode errors and the vector baseline.

Track oldest outbox event, active/derived count differences, stalled leases, graph fan-out, provider failures and purge age. On suspected isolation failure disable affected serving, preserve minimal audit evidence, review credentials and scope, reconcile projections and rerun isolation gates before restoring access.

## Review packet

Start with [architecture](SYSTEM_ARCHITECTURE.md) and [decisions](TECHNOLOGY_DECISIONS.md). Review [algorithms](TECHNICAL_SPECIFICATION.md), [storage](DATABASE_SCHEMA.md) and [HTTP contracts](API_SPECIFICATION.md) together. Agree on the [evaluation protocol](EVALUATION_STRATEGY.md) before tuning.
