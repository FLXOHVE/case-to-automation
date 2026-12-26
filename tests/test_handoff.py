"""End-to-end tests of the versioned mapping and its rejection paths."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/case-to-automation/scripts"
sys.path.insert(0, str(SCRIPTS))
import run_handoff as adapter
sys.path.pop(0)
FIXTURE = ROOT / "examples/task_list"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.draft = adapter.read(FIXTURE / "handoff.json")
        self.review = adapter.read(FIXTURE / "review.json")

    def test_prepare_cannot_approve_cases_or_overwrite_a_review(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "review.json"
            cmd = [sys.executable, str(SCRIPTS / "run_handoff.py"), "prepare", "--handoff",
                   str(FIXTURE / "handoff.json"), "--review", str(path)]
            subprocess.run(cmd, capture_output=True, check=True)
            template = adapter.read(path)
            self.assertEqual(self.review["handoff_sha256"], template["handoff_sha256"])
            self.assertFalse(template["reviewed"])
            self.assertTrue(all(not methods for methods in template["tests"].values()))
            with self.assertRaisesRegex(ValueError, "pending"):
                adapter.bind(self.draft, template)
            self.assertNotEqual(0, subprocess.run(cmd, capture_output=True).returncode)

    def test_review_pins_content_even_if_ids_are_unchanged(self):
        self.assertEqual(4, len(adapter.bind(self.draft, self.review)))
        self.draft["cases"][-1]["steps"][-1]["expected"] = "Different acceptance criterion"
        with self.assertRaisesRegex(ValueError, "handoff_sha256"):
            adapter.bind(self.draft, self.review)

    def test_invalid_case_details_stop_before_approval_or_execution(self):
        for key, value in [("title", "   "), ("title", None), ("preconditions", [{}])]:
            data = deepcopy(self.draft)
            data["cases"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapter.template(data)

    def test_dropped_extras_and_ambiguous_mapping_are_rejected(self):
        first, second = list(self.review["tests"])[:2]
        for mode in ("dropped", "extra", "empty", "duplicate", "deferred", "string"):
            review = deepcopy(self.review)
            ids = review["tests"]
            if mode == "dropped":
                del ids[first]
            elif mode == "extra":
                ids["not-requested"] = ["x"]
            elif mode == "empty":
                ids[first] = []
            elif mode == "duplicate":
                ids[second] = ids[first]
            elif mode == "deferred":
                review["deferred_ids"] = []
            else:
                review["reviewed"] = "true"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                adapter.bind(self.draft, review)

    def test_unresolved_claims_issues_and_gaps_fail_before_execution(self):
        for key in ("generation_issues", "gaps", "questions"):
            data = deepcopy(self.draft)
            data[key] = [{"id": "needs-review"}]
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapter.template(data)
        self.draft["claims"][0]["semantic_status"] = "unconfirmed"
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            adapter.template(self.draft)

    def test_invalid_review_never_starts_a_process(self):
        with tempfile.TemporaryDirectory() as d, patch.object(adapter.verifier, "execute") as execute:
            project = Path(d)
            shutil.copyfile(FIXTURE / "handoff.json", project / "input.json")
            (project / "review.json").write_text('{"reviewed": false, "reviewed": true}', encoding="utf-8")
            (project / "test.py").write_text("pass", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                adapter.run(project, "out", "input.json", "review.json", ["test.py"], ["unused"])
            execute.assert_not_called()
            self.assertFalse((project / "out").exists())

    def test_run_cli_handles_paths_with_spaces_and_outputs_trace(self):
        with tempfile.TemporaryDirectory() as d:
            project = Path(d) / "native project"
            shutil.copytree(FIXTURE, project)
            command = [sys.executable, str(SCRIPTS / "run_handoff.py"), "run",
                       "--project", str(project), "--handoff", "handoff.json", "--review", "review.json",
                       "--output", "verification", "--source", "run_tests.py", "--source", "app.py",
                       "--", sys.executable, "run_tests.py", "--scenario", "pass", "--junit", "{junit}"]
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(0, run.returncode, run.stderr)
            self.assertEqual("verified_passed", json.loads(run.stdout)["status"])
            trace = adapter.read(project / "verification/trace.json")
            self.assertEqual(4, len(trace["cases"]))
            self.assertEqual(["O-SYNC"], trace["deferred_ids"])
            self.assertEqual(self.review["handoff_sha256"], trace["handoff_sha256"])

    def test_equivalent_project_paths_give_the_same_source_keys(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            project = root / "test project"
            project.mkdir()
            (project / "test.py").write_text("test", encoding="utf-8")
            (root / "other.py").write_text("other", encoding="utf-8")
            # Exercise two spellings of the same directory without requiring
            # Windows short names or elevated permissions to create a link.
            alias = project / ".." / project.name
            expected = adapter.verifier.fingerprints(project, ["test.py"])
            self.assertEqual({"test.py"}, set(expected))
            self.assertEqual(expected, adapter.verifier.fingerprints(alias, ["test.py"]))
            with self.assertRaisesRegex(ValueError, "outside selected project"):
                adapter.verifier.fingerprints(alias, ["../other.py"])

    def test_selected_sources_cannot_change_before_the_native_command(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "test.py"
            source.write_text("first", encoding="utf-8")
            expected = adapter.verifier.fingerprints(root, ["test.py"])
            source.write_text("second", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sources changed"):
                adapter.verifier.execute(root, root / "out", ["unused"], source_files=["test.py"],
                                         expected_count=1, expected_tests=["x"], expected_sources=expected)
            self.assertFalse((root / "out").exists())
