"""Bind a reviewed draft to named native tests. No commands are read from JSON."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import run_and_verify as verifier


def read(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=verifier.unique_keys)
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object")
    return obj


def ids(rows, label):
    if not isinstance(rows, list):
        raise ValueError(f"Expected a list of {label}")
    result = []
    for row in rows:
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"Missing {label} ID")
        result.append(key)
    if len(set(result)) != len(result):
        raise ValueError(f"Duplicate {label} ID")
    return result


def template(draft):
    if draft.get("schema") != "evidence-test-workbench/handoff/v1" or draft.get("status") != "draft":
        raise ValueError("Expected a v1 draft handoff")
    if not isinstance(draft.get("target"), dict) or draft.get("phase") not in ("core", "coupling"):
        raise ValueError("Expected a target and phase in the handoff")
    for key in ("generation_issues", "gaps", "questions"):
        if draft.get(key) != []:
            raise ValueError(f"Resolve in-scope {key} before binding tests")
    case_ids = ids(draft.get("cases"), "case")
    if not case_ids:
        raise ValueError("No draft cases")
    claims = set(ids(draft.get("claims"), "claim"))
    if any(c.get("semantic_status") != "confirmed" for c in draft["claims"]):
        raise ValueError("Unconfirmed source claim in handoff")
    for case in draft["cases"]:
        if not isinstance(case.get("title"), str) or not case["title"].strip():
            raise ValueError(f"Missing case title for {case['id']}")
        prep = case.get("preconditions")
        if not isinstance(prep, list) or any(
            not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                                 for k in ("setup", "state")) for row in prep
        ):
            raise ValueError(f"Incomplete preconditions for {case['id']}")
        keys = case.get("claim_ids")
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k in claims for k in keys):
            raise ValueError(f"Missing source claim for {case['id']}")
        steps = case.get("steps")
        if not isinstance(steps, list) or not steps:
            raise ValueError(f"Missing steps for {case['id']}")
        for step in steps:
            if not isinstance(step, dict) or not all(isinstance(step.get(k), str) and step[k].strip()
                                                      for k in ("action", "expected")):
                raise ValueError(f"Incomplete step for {case['id']}")
            exact = step.get("exact_text_claim_ids", [])
            if not isinstance(exact, list) or not all(isinstance(k, str) and k in claims for k in exact):
                raise ValueError(f"Missing exact-text claim for {case['id']}")
    encoded = json.dumps(draft, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"schema": "case-to-automation/review/v1",
            "handoff_sha256": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "reviewed": False,
            "deferred_ids": ids(draft.get("deferred"), "deferred"),
            "tests": {key: [] for key in case_ids}}


def bind(draft, review):
    skeleton = template(draft)
    for key in ("schema", "handoff_sha256", "deferred_ids"):
        if review.get(key) != skeleton[key]:
            raise ValueError(f"Review mismatch for {key}. Re-check the draft before running")
    if review.get("reviewed") is not True:
        raise ValueError("Review pending. Inspect the case steps, assertions and deferred scope")
    mapping = review.get("tests")
    if not isinstance(mapping, dict) or set(mapping) != set(skeleton["tests"]):
        raise ValueError("Review must map exactly the incoming case IDs")
    expected = []
    for case_id in skeleton["tests"]:
        tests = mapping[case_id]
        if not isinstance(tests, list) or not tests or not all(isinstance(t, str) and t.strip() for t in tests):
            raise ValueError(f"Missing native test IDs for {case_id}")
        expected.extend(tests)
    if len(expected) != len(set(expected)):
        raise ValueError("Each native test ID must be unique in this adapter")
    return expected


def run(project, output, handoff, review, sources, command, timeout=300, *, junit_dir=False):
    project = Path(project).resolve()
    handoff = verifier.contained(project, project / handoff)
    review = verifier.contained(project, project / review)
    output = verifier.contained(project, project / output)
    files = list(sources) + [handoff.relative_to(project).as_posix(), review.relative_to(project).as_posix()]
    if not sources:
        raise ValueError("Provide native test source files")
    before = verifier.fingerprints(project, files)
    draft, decision = read(handoff), read(review)
    expected = bind(draft, decision)
    record = verifier.execute(project, output, command, source_files=files, expected_count=len(expected),
                              expected_tests=expected, timeout=timeout, expected_sources=before, junit_dir=junit_dir)
    seen = {}
    for test in record["tests"]:
        key = test["id"]
        seen[key] = "duplicate" if key in seen else test["status"]
    rows = []
    for case in draft["cases"]:
        tests = decision["tests"][case["id"]]
        claims = list(case["claim_ids"])
        for step in case["steps"]:
            claims.extend(step.get("exact_text_claim_ids", []))
        rows.append({"case_id": case["id"], "title": case["title"], "claims": list(dict.fromkeys(claims)),
                     "native_results": {t: seen.get(t, "missing") for t in tests}})
    trace = {"handoff_sha256": decision["handoff_sha256"], "run_status": record["status"],
             "deferred_ids": decision["deferred_ids"], "cases": rows}
    (output / "trace.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "verification.html").write_text(verifier.render_result(record, trace), encoding="utf-8")
    return record, trace


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    prep = sub.add_parser("prepare", help="Write an unapproved mapping for review")
    prep.add_argument("--handoff", required=True, type=Path)
    prep.add_argument("--review", required=True, type=Path)
    go = sub.add_parser("run", help="All file arguments are relative to the selected project")
    go.add_argument("--project", type=Path, required=True)
    go.add_argument("--handoff", required=True)
    go.add_argument("--review", required=True)
    go.add_argument("--output", required=True)
    go.add_argument("--source", required=True, action="append")
    go.add_argument("--timeout", type=float, default=300)
    go.add_argument("--junit-dir", action="store_true", help="Read *.xml reports directly inside {junit_dir}")
    go.add_argument("command", nargs=argparse.REMAINDER)
    args = cli.parse_args(argv)
    try:
        if args.action == "prepare":
            data = template(read(args.handoff))
            with args.review.open("x", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
            print("Review pending. Fill each test ID and inspect the associated assertions.")
            return 0
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        result, _ = run(args.project, args.output, args.handoff, args.review, args.source, command, args.timeout,
                        junit_dir=args.junit_dir)
        print(json.dumps({"status": result["status"], "counts": result["counts"], "reasons": result["reasons"]}))
        return 0 if result["status"] == "verified_passed" else 1
    except (ValueError, OSError) as exc:
        print(f"Cannot verify handoff: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
