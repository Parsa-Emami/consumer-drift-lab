# ConsumerDriftLab

Map API changes to affected consumers using recorded contract usage.

**Status** Local proof of concept. See the [roadmap](ROADMAP.md) for product acceptance criteria and release status.

## Overview

API owners need to identify the specific consumers impacted by an incompatible change before releasing it.

## Quickstart

Requires Python 3.11 or later. Use a system Python installation. The core uses only its standard library and reads local files.


```sh
git clone https://github.com/Parsa-Emami/consumer-drift-lab.git
cd consumer-drift-lab
python3 check.py examples/pass.json
python3 check.py examples/finding.json
python3 -m unittest discover -s tests -v
```

The finding fixture deliberately exits with status 1 and reports `consumer_affected`.

To compare two local OpenAPI snapshots against a synthetic Pact, run the following command.

```sh
python3 check.py examples/baseline.json --candidate examples/candidate.json --pact examples/web.pact.json
```

The example exits with status 1. The `web` consumer expects an integer `id` in the 200 response, but the candidate declares a string. The removed 404 response has no matching Pact, so its consumer impact is unknown. See the [supported JSON subset](docs/cli.md#local-release-report).

- [CLI contract and examples](docs/cli.md)
- [Architecture](docs/architecture.md) and [threat model](docs/threat-model.md)
- [Project rules](RULES.md), [roadmap](ROADMAP.md), and [contributing](CONTRIBUTING.md)
- [Security reporting](SECURITY.md) and [license](LICENSE)
- [Published documentation](https://parsa-emami.github.io/consumer-drift-lab/)
