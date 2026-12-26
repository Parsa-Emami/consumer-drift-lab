import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from engine import evaluate

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples"


def cli(fixture):
    return subprocess.run([sys.executable, str(ROOT / "check.py"), str(fixture)],
                          capture_output=True, text=True, timeout=10, check=False)


class EngineTests(unittest.TestCase):
    def test_pass_fixture(self):
        fixture = FIXTURES / "pass.json"
        self.assertEqual(evaluate(json.loads(fixture.read_text()), fixture), [])

    def test_finding_fixture(self):
        fixture = FIXTURES / "finding.json"
        codes = {item["code"] for item in evaluate(json.loads(fixture.read_text()), fixture)}
        self.assertIn("consumer_affected", codes)

    def test_refuses_malformed_operation_sets_even_without_removals(self):
        for bad in ("GET /orders", {}, [None], [" "], [False]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    evaluate({"removed_operations": bad, "consumers": {}}, None)
                with self.assertRaises(ValueError):
                    evaluate({"removed_operations": [], "consumers": {"web": bad}}, None)

    def test_affected_and_uncovered_operations_are_distinct_and_stable(self):
        data = {"removed_operations": ["GET /a", "GET /b", "GET /a"],
                "consumers": {"web": ["GET /a", "GET /a"], "api": ["GET /a"]}}
        self.assertEqual(evaluate(data, None), [
            {"code": "consumer_affected", "consumer": "api", "operation": "GET /a"},
            {"code": "consumer_affected", "consumer": "web", "operation": "GET /a"},
            {"code": "removed_operation_without_contract", "operation": "GET /b"},
        ])


class CliTests(unittest.TestCase):
    def test_reports_pass(self):
        result = cli(FIXTURES / "pass.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"status": "ok", "findings": []})

    def test_reports_findings(self):
        result = cli(FIXTURES / "finding.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "findings")
        self.assertIn("consumer_affected", {item["code"] for item in report["findings"]})

    def test_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "invalid.json"
            fixture.write_text('{"duplicate": 1, "duplicate": 2}')
            result = cli(fixture)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"status": "invalid_input", "findings": []})

    def test_string_contract_cannot_be_treated_as_characters(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contract.json"
            path.write_text(json.dumps({"removed_operations": ["GET /orders"],
                                        "consumers": {"web": "GET /orders"}}))
            result = cli(path)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout), {"status": "invalid_input", "findings": []})
