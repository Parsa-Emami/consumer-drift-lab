# CLI contract

Run `python3 check.py <fixture.json>` from the repository or pass the absolute path to `check.py`. Inputs are UTF-8 JSON objects up to 2 MiB. The [passing fixture](../examples/pass.json) and [finding fixture](../examples/finding.json) define the current project inputs. This is a pre-1.0 interface.

| Exit | JSON status | Meaning |
| --- | --- | --- |
| 0 | ok | No findings |
| 1 | findings | One or more observations need review |
| 2 | invalid_input | Input could not be evaluated |

The output contains a `findings` array. The negative fixture demonstrates `consumer_affected`.

Use a JSON object for `consumers`. Each non-blank name maps to an array of non-blank operation strings. Use the same array shape for `removed_operations`. Repeated entries count once per consumer and matching is exact.

Run `python3 scripts/benchmark.py` for 100 measured evaluator invocations against the checked-in negative fixture after one warm-up. Results are machine-specific. See R12 before comparing performance across systems.

## Local release report

```sh
python3 check.py examples/baseline.json --candidate examples/candidate.json --pact examples/web.pact.json
```

Supply the baseline first and repeat `--pact` for additional consumers. Omitting all Pacts leaves every detected change without coverage. Without `--candidate`, the original fixture contract applies and `--pact` is invalid. The combined UTF-8 JSON input limit is 2 MiB. Duplicate keys, malformed input and unsupported shapes return exit 2 without partial results.

### Supported synthetic inputs

Use the three example files as templates. Only the following fields and shapes are supported.

- **OpenAPI** — Each snapshot has `openapi` set to 3.0.x, `info` with the same provider `title` and distinct nonblank `version`, and a `paths` object. The order of arguments determines the direction of comparison.
- **Operations** — Paths begin with a slash and contain only ASCII letters, digits, slashes, periods, underscores, hyphens and tildes. Use lowercase HTTP methods in OpenAPI. Each operation has optional `operationId` and nonempty `responses` keyed by exact status codes 100–599.
- **Responses** — Supply a description. Optional `content` contains only `application/json` with an inline object `schema`, flat `properties` and optional `required` list. Property declarations contain only `type` set to `string`, `integer` or `boolean`.
- **Pact** — Use [Pact JSON](../examples/web.pact.json) with `metadata.pactSpecification.version` equal to `3.0.0`, a consumer name, a provider name equal to the API title and one or more interactions. Each has a description, a request method and literal path, and a response with an integer status. An optional nonempty response body maps field names to scalar examples of the supported types.

Names, descriptions, versions and paths are limited to 256 characters. References, path templates, wildcard statuses, query parameters, headers, nested bodies and matching rules are outside this subset. The tool never contacts a provider or Pact broker.

### Interpreting results

The comparison tracks lost guarantees. Removing an operation supersedes its status and field changes. Removing a status supersedes its field changes. For surviving responses, the comparison reports required fields becoming optional or disappearing, and changes to their scalar types. Added fields, added statuses and added operations alone do not trigger findings.

| Finding | Interpretation |
| --- | --- |
| `consumer_affected` | A baseline interaction uses the changed operation and status. Field findings additionally require an example matching the baseline required field and type. |
| `change_without_contract` | No supplied interaction covers the specific change. |
| `contract_without_baseline` | A Pact refers to an absent baseline operation or status, or expects a field or type the baseline does not guarantee. |

HTTP methods are compared in uppercase. Paths and names match exactly. The comparison checks example types, without comparing literal values or running a Pact verifier. A finding describes contract evidence and cannot establish an actual runtime failure.

The version 1 `release` object records the provider, baseline and candidate versions, the sorted affected consumers and the number of missing-evidence findings. Repeated interactions for the same consumer and change count once. Any finding, including a coverage gap, returns exit 1. Exit 0 means no change or gap within this subset. Keep the input files with the report to reproduce the result.
