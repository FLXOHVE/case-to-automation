"""Run a reviewed native test command and verify this run's JUnit evidence.

Requires Python3.10+ stdlib, plus the target project's own test environment.
This is an optional JUnit adapter, not a business assertion engine or sandbox.
Commands execute only when explicitly supplied after --. Inspect target/side
effects first; a skill/tool invocation does not expand task authorization.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from html import escape
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import quote
import xml.etree.ElementTree as ET


def contained(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Path outside selected project: {path}")
    return resolved


def fingerprints(project: Path, files: list[str]) -> dict[str, str]:
    # A temp directory may use a Windows short name while resolve() expands
    # its children. Use one canonical root for containment and relative keys.
    project = project.resolve()
    result = {}
    for name in files:
        path = contained(project, project / name)
        if not path.is_file():
            raise ValueError(f"Test source not found: {path}")
        result[path.relative_to(project).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


SELECTION_SCHEMA = "case-to-automation/selection/v1"


def unique_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"Duplicate JSON key: {key}")
        value[key] = item
    return value


def read_selection(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    if isinstance(data, dict):
        if data.get("schema") != SELECTION_SCHEMA or data.get("reviewed") is not True:
            raise ValueError("Selection pending review. Compare the IDs against the intended test scope")
        data = data.get("tests")
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array of JUnit IDs or a reviewed v1 selection")
    return data


def read_junit(path: Path) -> list[dict]:
    """Read actual testcase elements; suite totals alone cannot prove execution."""
    def tag(node):
        return node.tag.rsplit("}", 1)[-1]

    root = ET.parse(path).getroot()
    if tag(root) not in {"testsuites", "testsuite"}:
        raise ValueError("Not a JUnit testsuite/testsuites document")
    tests, case_statuses = [], {}
    for case in root.iter():
        if tag(case) != "testcase":
            continue
        events = [tag(child) for child in case]
        attrs = case.attrib
        name, classname = attrs.get("name", ""), attrs.get("classname", "")
        if not name.strip():
            raise ValueError("JUnit testcase has no name")
        native_status = attrs.get("status", "").strip().lower()
        native_result = attrs.get("result", "").strip().lower()
        if "error" in events or "error" in {native_status, native_result}:
            status = "error"
        elif "failure" in events or {native_status, native_result} & {"fail", "failed", "failure"}:
            status = "failed"
        elif "skipped" in events or native_status in {"notrun", "disabled", "skipped"} or native_result in {"suppressed", "skipped"}:
            status = "skipped"
        elif native_status not in {"", "run", "passed", "success", "completed"} or native_result not in {"", "completed", "passed", "success"}:
            status = "unknown"
        else:
            status = "passed"
        tests.append({"id": f"{classname}::{name}" if classname else name,
                      "classname": classname, "name": name, "status": status})
        case_statuses[id(case)] = status
    # Suite setup/teardown failures may sit outside testcase elements. Do not
    # adopt green cases while silently discarding those failures or omissions.
    for suite in root.iter():
        if tag(suite) not in {"testsuite", "testsuites"}:
            continue
        suite_events = {tag(child) for child in suite} & {"error", "failure", "skipped"}
        if suite_events:
            raise ValueError("Suite-level result outside testcases: " + ", ".join(sorted(suite_events)))
        descendant_counts = Counter(case_statuses[id(case)] for case in suite.iter() if tag(case) == "testcase")
        # The caller's selection and the reporter's accounting are independent.
        # Count leaf cases once, even when both a parent and child declare totals.
        def counter_value(key):
            raw = suite.attrib[key].strip()
            if not raw.isascii() or not raw.isdecimal():
                raise ValueError(f"Invalid suite {key} counter")
            return int(raw)

        if "tests" in suite.attrib:
            declared = counter_value("tests")
            actual = sum(descendant_counts.values())
            if declared != actual:
                raise ValueError(f"Suite tests mismatch: declared={declared}, actual={actual}")
        for counter, status in (("errors", "error"), ("failures", "failed"), ("skipped", "skipped"), ("disabled", "skipped")):
            if counter not in suite.attrib:
                continue
            declared = counter_value(counter)
            if declared > descendant_counts[status]:
                raise ValueError(f"Unaccounted suite {counter}: {declared}")
    return tests


def assess(returncode: int, tests: list[dict], expected_count: int,
           expected_tests: list[str], *, timed_out: bool = False,
           sources_changed: bool = False, report_error: str = "") -> dict:
    reasons = []
    if timed_out:
        reasons.append("native_command_timed_out")
    if returncode != 0:
        reasons.append(f"native_exit_code={returncode}")
    if report_error:
        reasons.append("junit_report_unavailable: " + report_error)
    if not tests:
        reasons.append("zero_reported_tests")
    if len(tests) != expected_count:
        reasons.append(f"test_count_mismatch: expected={expected_count}, actual={len(tests)}")
    actual_ids = {test["id"] for test in tests}
    if not expected_tests:
        reasons.append("expected_test_ids_not_declared")
    missing = sorted(set(expected_tests) - actual_ids)
    if missing:
        reasons.append("selected_tests_missing: " + ", ".join(missing))
    unexpected = sorted(actual_ids - set(expected_tests))
    if unexpected:
        reasons.append("unexpected_tests: " + ", ".join(unexpected))
    if expected_tests and Counter(test["id"] for test in tests) != Counter(expected_tests):
        reasons.append("selected_test_occurrences_differ")
    for status in ("failed", "error", "skipped", "unknown"):
        count = sum(test["status"] == status for test in tests)
        if count:
            reasons.append(f"{status}_tests={count}")
    if sources_changed:
        reasons.append("selected_sources_changed_during_run")
    return {"status": "verified_passed" if not reasons else "not_passed", "reasons": reasons,
            "counts": {"total": len(tests), **{status: sum(t["status"] == status for t in tests)
                      for status in ("passed", "failed", "error", "skipped", "unknown")}}}


def render_result(record: dict, trace: dict | None = None) -> str:
    """Read-only view of one run. Keep the verdict independent of rendering."""
    ok = record["status"] == "verified_passed"
    counts = record["counts"]
    expected = Counter(record["expected_tests"])
    actual = Counter(t["id"] for t in record["tests"])
    unmatched, accepted = [], []
    bindings = {}
    if trace:
        for case in trace["cases"]:
            for test in case["native_results"]:
                bindings[test] = case["case_id"]

    def row(name, status):
        caption = f'<small>{escape(bindings[name])}</small>' if name in bindings else ""
        return f'<li><b>{escape(status)}</b><div>{escape(name)}{caption}</div></li>'

    for name, number in (expected - actual).items():
        unmatched.append(row(name, f"missing ×{number}"))
    for test in record["tests"]:
        name, status = test["id"], test["status"]
        if name not in expected:
            status = "unexpected · " + status
        elif actual[name] > expected[name]:
            status = "extra occurrences · " + status
        (accepted if status == "passed" else unmatched).append(row(name, status))

    title = "Selection verified" if ok else "Verification failed"
    notes = "".join(f'<p>{escape(reason)}</p>' for reason in record["reasons"])
    links = ['<a href="verification.json">Full JSON</a>', '<a href="native.log">Native log</a>']
    if trace:
        links.append('<a href="trace.json">Case trace</a>')
        if trace["deferred_ids"]:
            notes += '<p>Outside this run · ' + escape(", ".join(trace["deferred_ids"])) + '</p>'
    reports = "".join(f'<p><a href="{quote(name)}">{escape(name)}</a></p>'
                      for name in record.get("reports", ()))
    return """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Case to Automation · Native evidence</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#132f36;font:16px/1.5 system-ui,sans-serif}
main{max-width:960px;width:93vw;margin:2rem auto;overflow-wrap:anywhere;border-top:5px solid #086861}
header,article,details{margin:16px 0;padding:18px;border-radius:10px;border:1px solid #d4dedc;background:#fff}
h1{font-size:clamp(26px,5vw,42px);letter-spacing:-.04em;line-height:1.1;margin:14px 0}
p{margin:8px 0}summary{cursor:pointer;font-weight:650}a,summary,.pass b,.pass h1{color:#086861}
.reject b,.reject h1{color:#9c3214}ul{list-style:none;padding:0;margin:0}
li{display:flex;gap:12px;align-items:baseline;border-top:1px solid #e4ebe8;padding:10px 0}
li b{flex:0 0 24%}small,footer{display:block;color:#4b6269}footer{font-size:14px}
</style>""" + f"""<main><header class="{'pass' if ok else 'reject'}">Case to Automation · Native exit {record['returncode']}
<h1>{title}</h1><p>{record['expected_count']} expected · {counts['total']} reported · {counts['passed']} passed
 · {counts['failed']} failed · {counts['skipped']} skipped · {counts['error']} errors · {counts['unknown']} unknown</p>
{notes}<nav>{' · '.join(links)}</nav></header>
{('<article class="reject"><ul>' + ''.join(unmatched) + '</ul></article>') if unmatched else ''}
<details class="pass"><summary>Expected entries that passed ({len(accepted)})</summary><ul>{''.join(accepted)}</ul></details>
{('<details><summary>JUnit reports</summary>' + reports + '</details>') if reports else ''}
<footer>Check assertion coverage separately. Inspect local logs and paths before sharing.</footer></main></html>"""


def execute(project: Path, output: Path, command: list[str], *, source_files: list[str],
            expected_count: int, expected_tests: list[str], timeout: float = 300,
            expected_sources: dict[str, str] | None = None, junit_dir: bool = False) -> dict:
    project = project.resolve()
    if not project.is_dir():
        raise ValueError("Project directory does not exist")
    output = contained(project, output)
    if output == project or not command or not source_files:
        raise ValueError("Provide a new run subdirectory, test source files and native command")
    if (expected_count < 1 or not isinstance(expected_tests, list) or len(expected_tests) != expected_count
            or not all(isinstance(t, str) and t.strip() for t in expected_tests)
            or not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("Provide every expected JUnit test ID (repeat occurrences); their count and timeout must be positive")
    before = fingerprints(project, source_files)
    if expected_sources is not None and before != expected_sources:
        raise ValueError("Selected sources changed after case review was loaded")
    # A new directory prevents old green evidence from being adopted accidentally.
    output.mkdir(parents=True, exist_ok=False)
    junit = output / ("suites" if junit_dir else "junit.xml")
    if junit_dir:
        junit.mkdir()
    placeholder = "{junit_dir}" if junit_dir else "{junit}"
    argv = [part.replace(placeholder, str(junit)).replace("{output_dir}", str(output)) for part in command]
    # Windows executable lookup can otherwise pick the base Python outside a venv.
    if argv[0] == "{python}":
        argv[0] = sys.executable
    record = {"command": argv, "cwd": str(project), "sources_before": before,
              "expected_count": expected_count, "expected_tests": expected_tests,
              "junit": str(junit), "stdout_log": str(output / "native.log"),
              "started_at_epoch": time.time(), "timeout_s": timeout}
    timed_out, start_error, returncode = False, "", -1
    started = time.monotonic()
    try:
        with (output / "native.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(argv, cwd=project, stdout=log, stderr=subprocess.STDOUT,
                                       shell=False)
            try:
                returncode = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                returncode = process.wait(timeout=10)
    except OSError as exc:
        start_error = f"{type(exc).__name__}: {exc}"
    tests, report_error = [], start_error
    try:
        if junit.is_symlink() or contained(output, junit) != junit:
            raise ValueError("Expected regular local JUnit evidence in this run directory")
        reports = sorted(junit.glob("*.xml")) if junit_dir else [junit]
        if not reports:
            raise ValueError("No JUnit XML files in the fresh reports directory")
        inspected = []
        for report in reports:
            if not report.is_file() or report.is_symlink() or contained(output, report) != report:
                raise ValueError(f"Expected a regular JUnit XML file: {report.name}")
            try:
                inspected.extend(read_junit(report))
            except (ET.ParseError, ValueError) as exc:
                raise ValueError(f"{report.name}: {exc}") from exc
        tests = inspected
        record["reports"] = [f.relative_to(output).as_posix() for f in reports]
    except (OSError, ET.ParseError, ValueError) as exc:
        report_error = "; ".join(filter(None, [report_error, f"{type(exc).__name__}: {exc}"]))
    try:
        after = fingerprints(project, source_files)
    except (OSError, ValueError) as exc:
        after = {"error": str(exc)}
    record.update(assess(returncode, tests, expected_count, expected_tests, timed_out=timed_out,
                         sources_changed=before != after, report_error=report_error))
    record.update(returncode=returncode, timed_out=timed_out, duration_s=time.monotonic()-started,
                  sources_after=after, tests=tests,
                  scope="Native test execution evidence; business assertions and cleanup semantics require source review")
    if timed_out:
        record["recovery_note"] = "Native process stopped; verify any child processes/external effects using project recovery rules before retrying."
    (output / "verification.json").write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (output / "verification.html").write_text(render_result(record), encoding="utf-8")
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New run directory inside project; never overwritten")
    parser.add_argument("--source", action="append", required=True, help="Selected source path relative to project; repeat as needed")
    parser.add_argument("--expected-count", type=int, help="Required with --expected-test")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--expected-test", action="append", help="Every exact JUnit classname::name (or name without classname); repeat for each selected test")
    selection.add_argument("--expected-file", type=Path, help="Reviewed ID list or v1 selection relative to project")
    parser.add_argument("--junit-dir", action="store_true", help="Read all *.xml files directly in a fresh {junit_dir} directory")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("command", nargs=argparse.REMAINDER, help="After -- use {python} for this interpreter, {junit} for the fresh XML path")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    output = args.output if args.output.is_absolute() else args.project / args.output
    try:
        snapshot = None
        if args.expected_file is not None:
            root = args.project.resolve()
            ids_file = contained(root, root / args.expected_file)
            args.source.append(ids_file.relative_to(root).as_posix())
            snapshot = fingerprints(root, args.source)
            args.expected_test = read_selection(ids_file)
            if args.expected_count is None:
                args.expected_count = len(args.expected_test)
        if args.expected_count is None:
            parser.error("Provide --expected-count with --expected-test")
        result = execute(args.project, output, command, source_files=args.source,
                         expected_count=args.expected_count, expected_tests=args.expected_test, timeout=args.timeout,
                         expected_sources=snapshot, junit_dir=args.junit_dir)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Run verification could not start: {exc}\n")
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "reasons": result["reasons"], "evidence": str(output.resolve() / "verification.json")}, ensure_ascii=False))
    return 0 if result["status"] == "verified_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
