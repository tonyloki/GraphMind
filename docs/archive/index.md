# Historical documentation

Preserved for comparison. Follow the [current guide](../README.md) for new installations.

[Back to the project](../../README.md)

[Current architecture and HTTP contract](../../ARCHITECTURE.md) | [Deployment](../deployment.md) | [Troubleshooting](../troubleshooting.md) | [Security](../security.md)

## Run and configure

| Guide | What you'll find |
|---|---|
| [Running GraphMind](guides/running-graphmind.md) | Windows setup, Docker Compose, workspace access, tests, and evaluation |
| [Environment configuration](../configuration.md) | Generated settings, provider keys, model selection, and secret handling |

The running API exposes its [OpenAPI explorer](http://127.0.0.1:8000/docs) when the local server is up.

## Implementation and evidence

Start here to see what the application currently supports and which integrations have been tested.

| Report | What it covers |
|---|---|
| [Implementation audit](../../reports/implementation-audit.md) | Findings, changes, and release assessment |
| [Feature matrix](../../reports/features.md) | Status, source files, verification results, and gaps for each feature |
| [Test and verification report](reports/TEST_AND_VERIFICATION_REPORT.md) | Execution environments, measured results, limitations, and reproduction steps |
| [Remaining work](../../reports/release-gates.md) | Priorities and acceptance criteria for the next release |

See [advanced evaluation](reports/EVALUATION_REPORT.md) and [stage notes](reports/stages.md). Lowercase hyphenated audit reports preserve the pre-upgrade record.

The [benchmark fixture](../../examples/benchmark.jsonl) corresponds to two runs of the same five questions. Compare [the original results](reports/benchmarks/before-direct-fix.jsonl) with [the results after the citation fix](reports/benchmarks/benchmark.jsonl).

## Architecture and design

These documents describe the target architecture from the original design review. Use the [feature matrix](../../reports/features.md) to check which proposals have shipped.

| Document | Subject |
|---|---|
| [System architecture](architecture/system-architecture.md) | Service boundaries, diagrams, and document lifecycle |
| [Technical specification](architecture/technical-specification.md) | Ingestion, retrieval, graph construction, and verification |
| [Database schema](architecture/database-schema.md) | Proposed records, indexes, and provenance constraints |
| [API specification](architecture/api-specification.md) | Proposed HTTP endpoints, permissions, and response formats |
| [Technology decisions](architecture/technology-decisions.md) | Research sources and engineering tradeoffs |
| [Evaluation strategy](architecture/evaluation-strategy.md) | Baselines, metrics, and experimental controls |
| [Original implementation roadmap](architecture/implementation-roadmap.md) | Initial sequencing and milestone criteria |
