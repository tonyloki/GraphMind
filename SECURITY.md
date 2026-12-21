# Security review

Use controlled data during evaluation. Report sensitive issues privately to the repository owner. Include the commit, affected operation and a synthetic reproduction. Keep tokens, private documents, provider responses and database URLs out of public issues.

## Controls exercised

- FastAPI validates signed, expiring workspace grants. Readers can query and manage their own conversations. Editors can upload, replace and re-index. Administrators control document deletion, membership, identity review and benchmark imports. Token issuance is a privileged CLI operation.
- PostgreSQL forces workspace row policies, including on new tables. Use a non-superuser without BYPASSRLS. SQL active-build checks follow vector and graph lookups. Tests used a second workspace with a different location and exercised revocation, user separation and withdrawal.
- The query path uses fixed Cypher with bound parameters, scoped links, a four-second read timeout, predicate and result caps and a four-hop limit. Uploaded text is data. Chat requests use no tools. The planner does not execute model-produced database commands.
- The API checks declared body length, file format and size. Uploads support TXT, DOCX, PDF and CSV up to 20,000,000 bytes. Malformed input, invalid report fields and rate limiting have regression tests. A process-local rolling counter tracks up to 4,096 workspace and actor pairs.
- Citations are rechecked against live SQL content, revision, build, offsets and digest. Stored conversation references are bounded. Source changes invalidate dependent histories. Previously downloaded data and client screenshots cannot be revoked.

## Risks and operating requirements

Require TLS and network isolation for services. The sample stack is for private development. Its Qdrant connection uses an internal service URL without an API key. Restrict database access and model egress, configure independent credentials, and keep the signing key away from browsers. Do not print expanded Compose configuration. Rotate compromised grants and keys.

The request counter is local to each process and subject to eviction. Enforce shared quotas, streamed byte limits, parser isolation, malware scanning and concurrency controls at deployment. Identity scans, posting lists and reconciliation consume memory proportional to data. Do not expose the development stack publicly.

False statements and injected text can influence extraction and model decisions. Separate model calls can share the same underlying bias. Use reviewed models and human review for consequential decisions. All passages sent to providers, raw evaluations, conversation storage and backups need retention and privacy policies. Avoid importing confidential case names into workspace-visible benchmark summaries.

This branch received functional security checks and package scans. It has no independent penetration test, production access review or disaster recovery certification. See the [verification report](docs/reports/TEST_AND_VERIFICATION_REPORT.md) for exclusions.
