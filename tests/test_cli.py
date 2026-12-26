"""Test the downloaded artifact from a project with no checkout on its import path."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


BUILD = Path(__file__).resolve().parents[1] / "tools/build_cli.py"


class ZipAppTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="case proof ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = self.root / "case-to-automation.pyz"
        self.invoke(BUILD, "--output", self.app)

    def invoke(self, *args, expected=0):
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", *map(str, args)]
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True,
                                encoding="utf-8", timeout=60)
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        return result.stdout

    def test_demo_and_reviewed_run_outside_checkout(self):
        summary = json.loads(self.invoke(self.app, "demo", "--output", "out", "--json"))
        self.assertTrue(summary["demo_verified"])
        self.assertEqual(6, len(summary["scenarios"]))
        self.assertTrue((self.root / "out/report.html").is_file())
        project = self.root / "out/synthetic-project"
        self.invoke(self.app, "prepare", "--handoff", project / "handoff.json", "--review", "new.json")
        decision = json.loads((self.root / "new.json").read_text(encoding="utf-8"))
        self.assertIs(False, decision["reviewed"])
        self.assertEqual(summary["handoff_sha256"], decision["handoff_sha256"])
        self.invoke(self.app, "run", "--project", project, "--handoff", "handoff.json",
                    "--review", "review.json", "--output", "verified", "--source", "run_tests.py",
                    "--", "{python}", "run_tests.py", "--scenario", "pass", "--junit", "{junit}")
        self.assertTrue((project / "verified/trace.json").exists())
        report = (project / "verified/verification.html").read_text(encoding="utf-8")
        self.assertIn("TASK-e62daab2a5e6f8a8", report)
        self.assertIn("O-SYNC", report)
        self.assertIn('href="trace.json"', report)
        ids = json.loads((project / "verified/verification.json").read_text(encoding="utf-8"))["expected_tests"]
        (project / "ids.json").write_text(json.dumps(ids), encoding="utf-8")
        rejection = json.loads(self.invoke(self.app, "verify", "--project", project, "--output", "rejected",
                               "--source", "run_tests.py", "--expected-file", "ids.json",
                               "--", "{python}", "run_tests.py", "--scenario", "zero", "--junit", "{junit}",
                               expected=1))
        self.assertIn("zero_reported_tests", rejection["reasons"])
        self.assertIn("missing ×1", (project / "rejected/verification.html").read_text(encoding="utf-8"))

    def test_build_reproducible_and_never_replaces_existing_archive(self):
        self.invoke(BUILD, "--output", "other.pyz")
        self.assertEqual(self.app.read_bytes(), (self.root / "other.pyz").read_bytes())
        self.invoke(BUILD, "--output", self.app, expected=2)
        self.invoke(self.app, "typo", expected=2)

    def test_baseline_requires_review_and_a_new_run(self):
        previous = self.root / "prior"
        previous.mkdir()
        xml = '<testsuite tests="1"><testcase classname="Cart" name="sum"/></testsuite>'
        for name in ["A.xml", "B.xml"]:
            (previous / name).write_text(xml, encoding="utf-8")
        selection = self.root / "selection.json"
        export = [self.app, "inventory", "--from-junit", previous, "--output", selection]
        self.invoke(*export)
        self.invoke(*export, expected=2)
        draft = json.loads(selection.read_text(encoding="utf-8"))
        self.assertIs(False, draft["reviewed"])
        self.assertEqual(["Cart::sum", "Cart::sum"], draft["tests"])
        code = ("from pathlib import Path\nimport sys\n"
                "for file in ('A.xml', 'B.xml'):\n"
                f"    (Path(sys.argv[1])/file).write_text({xml!r})\n")
        (self.root / "native.py").write_text(code, encoding="utf-8")
        command = [self.app, "verify", "--project", ".", "--expected-file", selection,
                   "--source", "native.py", "--output", "actual", "--junit-dir",
                   "--", "{python}", "native.py", "{junit_dir}"]
        self.invoke(*command, expected=2)
        self.assertFalse((self.root / "actual").exists())
        draft["reviewed"] = True
        selection.write_text(json.dumps(draft), encoding="utf-8")
        self.assertEqual("verified_passed", json.loads(self.invoke(*command))["status"])

    def test_unreliable_prior_data_does_not_produce_a_draft(self):
        report = self.root / "previous.xml"
        for data in ('<testsuite/>', '<testsuite tests="2"><testcase name="x"/></testsuite>',
                     '<testsuite><testcase name="x"><skipped/></testcase></testsuite>', '<broken'):
            report.write_text(data, encoding="utf-8")
            self.invoke(self.app, "inventory", "--from-junit", report, "--output", "draft.json", expected=2)
            self.assertFalse((self.root / "draft.json").exists())
