"""Build a portable Python zipapp using only checked-in runtime files."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/case-to-automation/scripts"
SAMPLE = ROOT / "examples/task_list"


def build(output: Path) -> None:
    members = {
        "__main__.py": ROOT / "tools/cli_entry.py",
        "demo.py": ROOT / "tools/demo.py",
        "report.py": ROOT / "tools/report.py",
        "run_handoff.py": SCRIPTS / "run_handoff.py",
        "run_and_verify.py": SCRIPTS / "run_and_verify.py",
        "draft_selection.py": SCRIPTS / "draft_selection.py",
        "LICENSE": ROOT / "LICENSE",
        **{"sample/" + name: SAMPLE / name for name in
           ("app.py", "run_tests.py", "cases.md", "review.json", "handoff.json")},
    }
    payload = {name: path.read_bytes().replace(b"\r\n", b"\n") for name, path in members.items()}
    payload["sample/__init__.py"] = b""
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x") as archive:
        for name, data in sorted(payload.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist/case-to-automation.pyz"))
    args = parser.parse_args()
    try:
        build(args.output)
    except OSError as exc:
        parser.exit(2, f"Cannot create archive: {exc}\n")
    print(args.output)
