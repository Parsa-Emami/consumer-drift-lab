# Architecture

The CLI accepts a local operation fixture or two OpenAPI snapshots and zero or more Pact files. The fixture evaluator retains its original operation matching. The [release report](cli.md#local-release-report) indexes consumer examples against the baseline, then checks each lost guarantee against that index. Both paths sort and deduplicate results. Findings are serialized as structured JSON on stdout. Exit status allows local scripts and CI to distinguish pass, findings and invalid input.

The repository uses synthetic fixtures at two boundaries. Unit tests call the evaluator, while process tests run the checked-in CLI. No product server or cloud service is required for these paths.

The [R07](../ROADMAP.md) prototype computes a limited diff in Python. Go, oasdiff, PostgreSQL and optional Cytoscape.js remain future options. [ADR 0001](adr/0001-local-evidence.md) records the offline boundary for the proof of concept.
