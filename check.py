import argparse
import json
from pathlib import Path

from contracts import compare
from engine import evaluate


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def read_inputs(paths):
    remaining = 2 * 1024 * 1024
    for path in paths:
        with path.open("rb") as stream:
            raw = stream.read(remaining + 1)
        remaining -= len(raw)
        if remaining < 0:
            raise ValueError("inputs exceed size limit")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        yield data


def main():
    parser = argparse.ArgumentParser(description="Map API changes to affected consumers using recorded contract usage.")
    parser.add_argument("fixture", type=Path, help="legacy fixture or baseline OpenAPI JSON")
    parser.add_argument("--candidate", type=Path, help="candidate OpenAPI JSON")
    parser.add_argument("--pact", type=Path, action="append", default=[], help="Pact v3 JSON (repeatable)")
    options = parser.parse_args()
    try:
        extra = {}
        if options.candidate is None:
            if options.pact:
                raise ValueError("Pact inputs require a candidate")
            fixture, = read_inputs([options.fixture])
            findings = evaluate(fixture, options.fixture)
        else:
            inputs = read_inputs([options.fixture, options.candidate, *options.pact])
            baseline, candidate = next(inputs), next(inputs)
            findings, release = compare(baseline, candidate, inputs)
            extra["release"] = release
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print(json.dumps({"status": "invalid_input", "findings": []}))
        return 2
    status = "findings" if findings else "ok"
    print(json.dumps({"status": status, "findings": findings, **extra}, sort_keys=True))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
