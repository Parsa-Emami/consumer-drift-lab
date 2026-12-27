# Threat model

**Asset** Integrity of the evidence processed by ConsumerDriftLab and confidentiality of any input retained by the operator.

| Boundary | Failure mode | Current control |
| --- | --- | --- |
| File to CLI | Oversized, malformed or ambiguous JSON | Size limit, rejects duplicate keys and handles invalid input without echoing raw input |
| Contract to comparison | Remote references, unsupported matchers or stale examples distort coverage | Explicit local paths, a strictly limited JSON vocabulary, provider identity and baseline evidence checks |
| Evaluator to report | Identifiers or evidence accidentally disclosed | Use synthetic fixtures, inspect output before sharing and keep results outside Git |
| GitHub Actions | Untrusted contributions or dependency drift | Read-only PR jobs, full-SHA action pins and no mandatory product secrets |
| Build to release | Substituted or incomplete artifacts | SHA-256 manifest, signed provenance and signed SBOM attestations in release workflow |

The comparison never resolves references, replays requests or contacts a broker. Reports include provider and consumer names, versions, operations, response statuses and field names. Keep these identifiers synthetic.

Run with synthetic data and ordinary user permissions. The prototype assumes the local fixture directory is controlled by its operator. Inputs provide observations and can omit evidence or misstate what happened; validation results do not establish provenance of input records. Real data connectors require a separate boundary review.

[R11 and the release checklist](../ROADMAP.md) track acceptance beyond these controls.
