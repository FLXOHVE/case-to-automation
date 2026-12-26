"""Entry point embedded as __main__.py by build_cli.py."""
from importlib import resources
from pathlib import Path
import sys
import tempfile


USAGE = """Usage: python case-to-automation.pyz <command> [options]

  demo      Run six synthetic outcomes locally and generate an HTML report
  inventory Draft an unreviewed list of test IDs from a previous JUnit run
  verify    Check an explicit native test selection against fresh JUnit XML
  prepare   Prepare an unapproved case-to-test review from a v1 handoff
  run       Verify a reviewed mapping and write the case trace

Run any command with --help for its arguments. Only use trusted native commands.
"""


def main():
    if sys.version_info < (3, 10):
        print("Python 3.10 or newer is required.", file=sys.stderr)
        return 2
    if len(sys.argv) < 2 or sys.argv[1] in {"--help", "-h"}:
        print(USAGE)
        return 0
    command = sys.argv.pop(1)
    if command == "demo":
        import demo
        with tempfile.TemporaryDirectory() as folder:
            source = resources.files("sample")
            for name in ("app.py", "run_tests.py", "cases.md", "handoff.json", "review.json"):
                (Path(folder) / name).write_bytes((source / name).read_bytes())
            return demo.main(fixture=Path(folder))
    if command == "verify":
        import run_and_verify
        return run_and_verify.main()
    if command == "inventory":
        import draft_selection
        return draft_selection.main()
    if command in {"prepare", "run"}:
        import run_handoff
        return run_handoff.main([command, *sys.argv[1:]])
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
