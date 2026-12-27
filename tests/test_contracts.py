import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from contracts import compare


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples" / "baseline.json"
NEXT = ROOT / "examples" / "candidate.json"
WEB = ROOT / "examples" / "web.pact.json"


def schema(document):
    response = document["paths"]["/orders"]["get"]["responses"]["200"]
    return response["content"]["application/json"]["schema"]


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.before, self.after, self.web = [json.loads(path.read_bytes()) for path in (BASE, NEXT, WEB)]
        self.unchanged = deepcopy(self.before)
        self.unchanged["info"]["version"] = "1.1.0"

    def test_removed_operation_takes_precedence_and_is_method_specific(self):
        self.after["paths"]["/orders"]["post"] = self.after["paths"]["/orders"].pop("get")
        findings, release = compare(self.before, self.after, [self.web])
        self.assertEqual(findings, [{"code": "consumer_affected", "change": "operation_removed",
                                     "operation": "GET /orders", "consumer": "web"}])
        self.assertEqual(release["missing_evidence"], 0)

    def test_coverage_is_specific_to_status_and_field(self):
        mobile = deepcopy(self.web)
        mobile["consumer"]["name"] = "mobile"
        mobile["interactions"][0]["response"] = {"status": 404}
        admin = deepcopy(self.web)
        admin["consumer"]["name"] = "admin"
        admin["interactions"][0]["response"]["body"] = {"active": True}
        pacts = [mobile, self.web, admin]
        findings, release = compare(self.before, self.after, pacts)
        self.assertEqual([(f["consumer"], f["status"]) for f in findings],
                         [("web", 200), ("mobile", 404)])
        self.assertEqual(release["affected_consumers"], ["mobile", "web"])
        self.assertEqual(release["missing_evidence"], 0)
        self.assertEqual(compare(self.before, self.after, [admin, self.web, mobile, mobile]),
                         (findings, release))

    def test_required_field_becoming_optional_is_a_lost_guarantee(self):
        schema(self.unchanged)["required"].remove("id")
        findings, _ = compare(self.before, self.unchanged, [self.web])
        self.assertEqual(findings, [{"code": "consumer_affected", "change": "field_guarantee_lost",
                                     "consumer": "web", "operation": "GET /orders",
                                     "status": 200, "field": "id", "from": "integer"}])

    def test_new_operation_status_and_field_do_not_trigger_old_consumers(self):
        self.unchanged["paths"]["/new"] = {"get": {"responses": {"204": {"description": "Done"}}}}
        self.unchanged["paths"]["/orders"]["get"]["responses"]["201"] = {"description": "Created"}
        schema(self.unchanged)["properties"]["extra"] = {"type": "string"}
        schema(self.unchanged)["required"].append("extra")
        findings, release = compare(self.before, self.unchanged, [self.web])
        self.assertEqual(findings, [])
        self.assertEqual(release["affected_consumers"], [])

    def test_stale_or_mistyped_contract_never_supplies_field_evidence(self):
        for method, path, status, body in [
            ("POST", "/orders", 200, {"id": 1}), ("GET", "/orders/", 200, {"id": 1}),
            ("GET", "/orders", 201, {"id": 1}), ("GET", "/orders", 200, {"id": True}),
            ("GET", "/orders", 200, {"different": 1}),
        ]:
            with self.subTest(method=method, path=path, status=status, body=body):
                interaction = self.web["interactions"][0]
                interaction["request"] = {"method": method, "path": path}
                interaction["response"] = {"status": status, "body": body}
                findings, release = compare(self.before, self.after, [self.web])
                self.assertEqual([f["code"] for f in findings],
                                 ["change_without_contract"] * 2 + ["contract_without_baseline"])
                self.assertEqual(release["affected_consumers"], [])
                self.assertEqual(release["missing_evidence"], 3)

    def test_rejects_unknown_shapes_and_ambiguous_documents(self):
        for edit in [
            lambda d: d.update(openapi="3.1.0"),
            lambda d: d["info"].update(title="other"),
            lambda d: d["info"].update(version="1.0.0"),
            lambda d: d["paths"].update({"/{id}": d["paths"]["/orders"]}),
            lambda d: d["paths"]["/orders"]["get"]["responses"].update(default={"description": "x"}),
            lambda d: schema(d).update(required=["id", "id"]),
            lambda d: schema(d).update(required=["unknown"]),
            lambda d: schema(d)["properties"].update(id={"type": "integer", "minimum": 1}),
            lambda d: schema(d).update({"$ref": "./other.json"}),
        ]:
            candidate = deepcopy(self.after)
            edit(candidate)
            with self.assertRaises(ValueError):
                compare(self.before, candidate, [self.web])

    def test_rejects_unsupported_pacts_even_without_changes(self):
        for edit in [
            lambda p: p["provider"].update(name="other"),
            lambda p: p["metadata"]["pactSpecification"].update(version="4.0"),
            lambda p: p.update(interactions="GET /orders"),
            lambda p: p["interactions"][0]["response"].update(status=True),
            lambda p: p["interactions"][0]["response"].update(body={"id": []}),
            lambda p: p["interactions"][0]["response"].update(matchingRules={}),
        ]:
            pact = deepcopy(self.web)
            edit(pact)
            with self.assertRaises(ValueError):
                compare(self.before, self.unchanged, [pact])


class ContractCliTests(unittest.TestCase):
    def run_cli(self, code, *args):
        result = subprocess.run([sys.executable, str(ROOT / "check.py"), *map(str, args)],
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_release_report_separates_confirmed_changes_from_missing_evidence(self):
        args = [BASE, "--candidate", NEXT, "--pact", WEB]
        report = self.run_cli(1, *args)
        self.assertEqual(report, self.run_cli(1, *args, "--pact", WEB))
        self.assertEqual(report["status"], "findings")
        self.assertEqual(report["release"], {"report_version": 1, "provider": "orders",
                                             "baseline": "1.0.0", "candidate": "2.0.0",
                                             "affected_consumers": ["web"], "missing_evidence": 1})
        self.assertEqual(report["findings"], [
            {"code": "consumer_affected", "consumer": "web", "operation": "GET /orders",
             "status": 200, "field": "id", "from": "integer", "to": "string",
             "change": "field_type_changed"},
            {"code": "change_without_contract", "operation": "GET /orders",
             "status": 404, "change": "status_removed"},
        ])

    def test_without_pacts_every_change_lacks_coverage(self):
        report = self.run_cli(1, BASE, "--candidate", NEXT)
        self.assertEqual(report["release"]["affected_consumers"], [])
        self.assertEqual(report["release"]["missing_evidence"], 2)

    def test_unchanged_and_invalid_inputs_have_distinct_results(self):
        invalid = {"status": "invalid_input", "findings": []}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "other.json"
            path.write_bytes(BASE.read_bytes().replace(b"1.0.0", b"1.0.1"))
            report = self.run_cli(0, BASE, "--candidate", path, "--pact", WEB)
            self.assertEqual((report["status"], report["findings"]), ("ok", []))
            for contents in (WEB.read_bytes().replace(b'"id": 42', b'"id": 42, "id": 43'),
                             b" " * (2 * 1024 * 1024 - WEB.stat().st_size) + WEB.read_bytes(),
                             b"\xff", b"{}"):
                path.write_bytes(contents)
                self.assertEqual(self.run_cli(2, BASE, "--candidate", NEXT, "--pact", WEB,
                                              "--pact", path), invalid)
        self.assertEqual(self.run_cli(2, BASE, "--pact", WEB), invalid)
