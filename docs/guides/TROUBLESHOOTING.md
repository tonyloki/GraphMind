# Troubleshooting

| Symptom | Check and response |
|---|---|
| 401, 403 or 404 | Check the workspace UUID, issuer, expiration and active membership. Ask the issuer to rotate a revoked grant. Thread access is limited to its owner |
| 409 during a turn | Reload the conversation and source list. A concurrent mutation changed its version or workspace epoch |
| 413 or 429 | Supply Content-Length. Use smaller requests or wait for the per-process rolling minute to clear |
| Worker retries | Inspect job state and error code, model cache, credentials, free memory and database connectivity. Retryable jobs wait 15 seconds. A running lease becomes reclaimable after an hour. Three attempts or invalid input can terminate a job |
| Queries unavailable after upgrade | Align model profiles and re-index every incompatible document. Confirm that API and worker use the same database and workspace settings |
| Abstention | Inspect the detected predicates, direction, missing bridge evidence and active revisions. Review ambiguous names. A model disagreement can also suppress a conclusion |
| Missing conversation | Check account and workspace. Source changes intentionally clear dependent turns and summaries |
| Judge fails | Check schema output support, context size and timeout. Keep failed rows, then rerun one named metric into a separate output file |

## Offline repair

Drain jobs, stop API writers and workers, take a backup and set WORKSPACES to the intended UUIDs only. Run `python -m graphmind.reconcile` to compare active SQL chunk keys with Qdrant and Neo4j. Investigate missing and orphan counts. Run `python -m graphmind.reconcile --repair` to remove affected projection builds and repopulate active chunks. Repeat the read-only scan and smoke test before reopening traffic.

Repair is restartable by repeating the scan. It can temporarily remove valid neighbors. It does not detect malformed vectors, wrong edge contents under valid IDs or damaged SQL postings. Re-index from original sources in those cases. Large workspaces need a maintenance window and enough memory for a full scan.
