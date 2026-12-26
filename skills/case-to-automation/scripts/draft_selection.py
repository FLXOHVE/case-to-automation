"""List prior JUnit IDs for review. This command never runs tests or approves a list."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from run_and_verify import read_junit, SELECTION_SCHEMA


def inventory(source: Path) -> dict:
    if source.is_symlink():
        raise ValueError("Select a regular file or directory")
    files = sorted(source.glob("*.xml")) if source.is_dir() else [source]
    if not files:
        raise ValueError("No XML files found in the selected directory")
    names = []
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular report: {path.name}")
        try:
            tests = read_junit(path)
        except (ValueError, ET.ParseError) as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
        for test in tests:
            if test["status"] != "passed":
                raise ValueError(f"Resolve {test['status']} test {test['id']} before using this baseline")
            names.append(test["id"])
    if not names:
        raise ValueError("Previous report contains no tests")
    return {"schema": SELECTION_SCHEMA, "reviewed": False, "tests": sorted(names)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-junit", type=Path, required=True, help="Earlier report or flat directory of XML reports")
    parser.add_argument("--output", type=Path, required=True, help="New JSON review file")
    args = parser.parse_args()
    try:
        data = inventory(args.from_junit)
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(data, out, indent=2, ensure_ascii=False)
            out.write("\n")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Cannot prepare selection: {exc}\n")
    print(f"Drafted {len(data['tests'])} entries. Check missing, renamed and repeated IDs before marking reviewed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
