def operation_set(operations):
    if not isinstance(operations, list) or any(
        not isinstance(item, str) or not item.strip() for item in operations
    ):
        raise ValueError("operations must be an array of non-blank strings")
    return set(operations)


def evaluate(data, fixture_path):
    removed = operation_set(data["removed_operations"])
    consumers = data["consumers"]
    if not isinstance(consumers, dict):
        raise ValueError("consumers must be an object")
    covered = set()
    findings = []
    for consumer, entries in sorted(consumers.items()):
        if not isinstance(consumer, str) or not consumer.strip():
            raise ValueError("consumer names must be non-blank strings")
        operations = operation_set(entries)
        covered.update(operations)
        for operation in sorted(removed.intersection(operations)):
            findings.append({"code": "consumer_affected", "consumer": consumer, "operation": operation})
    for operation in sorted(removed - covered):
        findings.append({"code": "removed_operation_without_contract", "operation": operation})
    return findings
