# Contributing to GraphMind

Use a feature branch. Start with the [setup guide](docs/setup.md) and read the [architecture](ARCHITECTURE.md). Keep generated credentials, private documents, model caches and local databases out of version control.

Install requirements-test.txt with uv in the active Python 3.12 environment. Run the following from the repository root.

```sh
python -m pytest -q --tb=short
npm --prefix web run build
python -m benchmarks.report
```

Use dedicated empty workspaces for integration tests. See [verification](reports/test-and-verification-report.md) for service requirements. Include failure cases, changes to evidence or authorization, and reproduction commands in pull requests. Do not tune against frozen evaluation labels. Preserve raw records and attribution when publishing comparisons. Report sensitive issues privately as described in [security](docs/security.md).
