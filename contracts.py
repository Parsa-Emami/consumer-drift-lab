"""Compare a bounded, synthetic subset of OpenAPI 3.0 and Pact v3 JSON."""

import re
from collections import defaultdict


METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
SCALARS = {str: "string", int: "integer", bool: "boolean"}


def _require(condition):
    if not condition:
        raise ValueError("unsupported contract shape")


def _object(value, required, optional=()):
    _require(isinstance(value, dict) and required <= value.keys() <= required.union(optional))


def _name(value):
    _require(isinstance(value, str) and value.strip() and len(value) <= 256)
    return value


def _operation(method, path):
    _require(isinstance(method, str) and method.lower() in METHODS)
    _require(isinstance(path, str) and re.fullmatch(r"/[A-Za-z0-9._~/-]{0,255}", path))
    return f"{method.upper()} {path}"


def _response(response):
    _object(response, {"description"}, {"content"})
    _name(response["description"])
    if "content" not in response:
        return {}
    content = response["content"]
    _object(content, {"application/json"})
    media = content["application/json"]
    _object(media, {"schema"})
    schema = media["schema"]
    _object(schema, {"type", "properties"}, {"required"})
    properties, required = schema["properties"], schema.get("required", [])
    _require(schema["type"] == "object" and isinstance(properties, dict))
    _require(isinstance(required, list) and all(isinstance(field, str) for field in required))
    _require(len(required) == len(set(required)))
    _require(set(required) <= properties.keys() and ("required" not in schema or required))
    for field, spec in properties.items():
        _name(field)
        _object(spec, {"type"})
        _require(spec["type"] in SCALARS.values())
    return {field: properties[field]["type"] for field in required}


def _snapshot(document):
    _object(document, {"openapi", "info", "paths"})
    _require(re.fullmatch(r"3\.0\.[0-9]+", _name(document["openapi"])))
    info, paths = document["info"], document["paths"]
    _object(info, {"title", "version"})
    _require(isinstance(paths, dict))
    operations = {}
    for path, methods in paths.items():
        _require(isinstance(methods, dict) and methods and methods.keys() <= METHODS)
        for method, details in methods.items():
            _object(details, {"responses"}, {"operationId"})
            if "operationId" in details:
                _name(details["operationId"])
            responses = details["responses"]
            _require(isinstance(responses, dict) and responses)
            statuses = {}
            for status, response in responses.items():
                _require(re.fullmatch("[1-5][0-9]{2}", status))
                statuses[int(status)] = _response(response)
            operations[_operation(method, path)] = statuses
    return _name(info["title"]), _name(info["version"]), operations


def _interactions(pact, provider):
    _object(pact, {"metadata", "provider", "consumer", "interactions"})
    _object(pact["metadata"], {"pactSpecification"})
    spec = pact["metadata"]["pactSpecification"]
    _object(spec, {"version"})
    _require(spec["version"] == "3.0.0")
    _object(pact["provider"], {"name"})
    _object(pact["consumer"], {"name"})
    _require(pact["provider"]["name"] == provider)
    consumer = _name(pact["consumer"]["name"])
    items = pact["interactions"]
    _require(isinstance(items, list) and items)
    for item in items:
        _object(item, {"description", "request", "response"})
        _name(item["description"])
        request, response = item["request"], item["response"]
        _object(request, {"method", "path"})
        _object(response, {"status"}, {"body"})
        status = response["status"]
        _require(type(status) is int and 100 <= status <= 599)
        body = response.get("body", {})
        _require(isinstance(body, dict) and ("body" not in response or body))
        expected = {}
        for field, example in body.items():
            _require(type(example) in SCALARS)
            expected[_name(field)] = SCALARS[type(example)]
        yield consumer, _operation(request["method"], request["path"]), status, expected


def _changes(before, after):
    # Report the highest-level change only when a whole operation or status disappears.
    for operation, statuses in before.items():
        if operation not in after:
            yield (operation, 0, ""), {"change": "operation_removed"}
            continue
        for status, fields in statuses.items():
            candidate = after[operation].get(status)
            if candidate is None:
                yield (operation, status, ""), {"change": "status_removed"}
                continue
            for field, kind in fields.items():
                if field not in candidate:
                    yield (operation, status, field), {"change": "field_guarantee_lost", "from": kind}
                elif candidate[field] != kind:
                    yield (operation, status, field), {"change": "field_type_changed",
                                                      "from": kind, "to": candidate[field]}


def _location(operation, status, field):
    result = {"operation": operation}
    if status:
        result["status"] = status
    if field:
        result["field"] = field
    return result


def compare(baseline, candidate, pacts):
    provider, old_version, before = _snapshot(baseline)
    title, new_version, after = _snapshot(candidate)
    _require(provider == title and old_version != new_version)
    coverage, gaps = defaultdict(set), set()
    for pact in pacts:
        for consumer, operation, status, expected in _interactions(pact, provider):
            fields = before.get(operation, {}).get(status)
            if fields is None:
                gaps.add((consumer, operation, status, ""))
                continue
            coverage[operation, 0, ""].add(consumer)
            coverage[operation, status, ""].add(consumer)
            for field, kind in expected.items():
                if fields.get(field) == kind:
                    coverage[operation, status, field].add(consumer)
                else:
                    gaps.add((consumer, operation, status, field))

    findings, affected = [], set()
    for key, change in sorted(_changes(before, after)):
        details = {**_location(*key), **change}
        if not coverage[key]:
            findings.append({"code": "change_without_contract", **details})
        for consumer in sorted(coverage[key]):
            findings.append({"code": "consumer_affected", "consumer": consumer, **details})
            affected.add(consumer)
    for consumer, operation, status, field in sorted(gaps):
        findings.append({"code": "contract_without_baseline", "consumer": consumer,
                         **_location(operation, status, field)})
    release = {"report_version": 1, "provider": provider, "baseline": old_version,
               "candidate": new_version, "affected_consumers": sorted(affected),
               "missing_evidence": sum(f["code"] != "consumer_affected" for f in findings)}
    return findings, release
