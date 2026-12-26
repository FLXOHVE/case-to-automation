"""Several reports must account for exactly the same reviewed test selection."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RUNNER = Path(__file__).resolve().parents[1] / "skills/case-to-automation/scripts/run_and_verify.py"

NATIVE = """
import sys
from pathlib import Path
root = Path(sys.argv[1])
for idx, xml in enumerate(sys.argv[2:]):
    (root / f'TEST-{idx}.xml').write_text(xml, encoding="utf-8")
"""


class SuiteTests(unittest.TestCase):
    def run_cli(self, ids, reports):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "native.py").write_text(NATIVE, encoding="utf-8")
            (project / "list.json").write_text(json.dumps(ids), encoding="utf-8")
            cmd = [sys.executable, str(RUNNER), "--project", str(project), "--output", "run",
                   "--source", "native.py", "--expected-file", "list.json", "--junit-dir",
                   "--", "{python}", "native.py", "{junit_dir}", *reports]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 2:
                self.assertFalse((project / "run").exists())
                return proc.returncode, proc.stderr
            data = json.loads((project / "run/verification.json").read_text(encoding="utf-8"))
            return proc.returncode, data

    def test_two_reports_with_similar_names_are_both_required(self):
        reports = [f'<testsuite tests="1"><testcase classname="{name}" name="x"/></testsuite>'
                   for name in ("A", "B")]
        code, data = self.run_cli(["B::x", "A::x"], reports)
        self.assertEqual(0, code)
        self.assertEqual("verified_passed", data["status"])
        self.assertEqual(sys.executable, data["command"][0])
        self.assertEqual(["suites/TEST-0.xml", "suites/TEST-1.xml"], data["reports"])
        self.assertIn("list.json", data["sources_before"])
        for invalid in (reports[:1], reports + reports, []):
            self.assertEqual(1, self.run_cli(["A::x", "B::x"], invalid)[0])

    def test_malformed_sibling_cannot_be_dropped_from_a_passing_run(self):
        valid = '<testsuite tests="1"><testcase name="x"/></testsuite>'
        code, data = self.run_cli(["x"], [valid, '<testsuite tests="1"/>'])
        self.assertEqual(1, code)
        self.assertIn("TEST-1.xml", data["reasons"][0])
        self.assertIn("mismatch", data["reasons"][0])

    def test_invalid_selection_is_rejected_without_execution(self):
        for invalid in ([""], [], {"id": "x"}, [None]):
            with self.subTest(invalid=invalid):
                self.assertEqual(2, self.run_cli(invalid, [])[0])

    def test_test_name_and_counter_syntax_cannot_be_empty_or_ambiguous(self):
        for xml in ('<testsuite><testcase name="  "/></testsuite>',
                    '<testsuite errors="-0"><testcase name="x"/></testsuite>',
                    '<testsuite skipped="0_0"><testcase name="x"/></testsuite>'):
            with self.subTest(xml=xml):
                self.assertEqual(1, self.run_cli(["x"], [xml])[0])
