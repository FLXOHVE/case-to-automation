"""Run a reviewed local example against six independent native outcomes."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from zipimport import zipimporter

ROOT = Path(__file__).resolve().parents[1]
if isinstance(__loader__, zipimporter):
    import report
    import run_handoff
    import run_and_verify as verifier
else:
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "skills/case-to-automation/scripts")]
    try:
        import report
        import run_handoff
        import run_and_verify as verifier
    finally:
        del sys.path[:2]

# Exit code, verified pass/failure/skip counts and the specific rejection evidence.
EXPECTED = {
    "pass": (0, 4, 0, 0, None),
    "leak": (1, 3, 1, 0, "failed_tests=1"),
    "fail": (1, 3, 1, 0, "failed_tests=1"),
    "skip": (0, 3, 0, 1, "skipped_tests=1"),
    "zero": (0, 0, 0, 0, "zero_reported_tests"),
    "totals": (0, 0, 0, 0, "Suite tests mismatch: declared=5, actual=4"),
}


def run_demo(output, handoff=None, *, fixture=None):
    output = Path(output).resolve()
    fixture = fixture or ROOT / "examples/task_list"
    draft = Path(handoff) if handoff else fixture / "handoff.json"
    run_handoff.bind(run_handoff.read(draft), run_handoff.read(fixture / "review.json"))
    output.mkdir(parents=True, exist_ok=False)
    project = output / "synthetic-project"
    project.mkdir()
    for name in ("app.py", "run_tests.py", "cases.md", "review.json"):
        shutil.copyfile(fixture / name, project / name)
    shutil.copyfile(draft, project / "handoff.json")
    scenarios = {}
    for scenario, (code, passed, failed, skipped, reason) in EXPECTED.items():
        command = [sys.executable, "-X", "utf8", "run_tests.py", "--scenario", scenario, "--junit", "{junit}"]
        record, trace = run_handoff.run(project, Path("runs") / scenario, "handoff.json", "review.json",
                                        ["app.py", "run_tests.py", "cases.md"], command, timeout=30)
        verdict = "not_passed" if reason else "verified_passed"
        counts = {"total": passed + failed + skipped, "passed": passed, "failed": failed,
                  "skipped": skipped, "error": 0, "unknown": 0}
        matched = (record["status"] == verdict and record["returncode"] == code and record["counts"] == counts
                   and not record["timed_out"] and record["sources_before"] == record["sources_after"]
                   and (not reason or any(reason in r for r in record["reasons"])))
        if scenario in ("leak", "fail", "skip"):
            target = "TaskListTests::test_complete_and_archive"
            status = "skipped" if scenario == "skip" else "failed"
            matched = matched and any(t["id"] == target and t["status"] == status for t in record["tests"])
        scenarios[scenario] = {"expected_verdict": verdict, "actual_verdict": record["status"],
                               "counts": record["counts"], "native_exit_code": record["returncode"],
                               "reasons": record["reasons"], "verdict_matches": matched,
                               "trace": f"synthetic-project/runs/{scenario}/trace.json"}
    summary = {"scope": "Synthetic unittest example with prewritten assertions and intentional failures",
               "handoff_sha256": trace["handoff_sha256"], "deferred_ids": trace["deferred_ids"],
               "scenarios": scenarios, "demo_verified": all(row["verdict_matches"] for row in scenarios.values())}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (output / "report.html").write_text(report.render(summary, output), encoding="utf-8")
    return summary


def main(*, fixture=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("demo-output"))
    parser.add_argument("--handoff", type=Path, help="Optional fresh export of the matching workbench demo")
    parser.add_argument("--json", action="store_true", help="Print the full summary")
    args = parser.parse_args()
    try:
        summary = run_demo(args.output, args.handoff, fixture=fixture)
    except (OSError, ValueError) as exc:
        print(f"Demo failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print("Scenario   Exit    Verification       Evidence")
        for name, row in summary["scenarios"].items():
            expected = EXPECTED[name][4]
            evidence = expected if expected and row["verdict_matches"] else ", ".join(row["reasons"])
            if not evidence:
                evidence = "4/4 passed" if row["verdict_matches"] else "unexpected result"
            print(f"{name:<10} {row['native_exit_code']:<7} {row['actual_verdict']:<18} {evidence}")
        print(f"Deferred: {', '.join(summary['deferred_ids'])}. Open {args.output / 'report.html'}")
        print("All expected verdicts matched." if summary["demo_verified"] else "Unexpected verification result.")
    return 0 if summary["demo_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
