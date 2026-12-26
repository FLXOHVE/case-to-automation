# Case to Automation

**Your test command exited 0. Did it run the tests you asked for?**

Run your existing test framework, compare the JUnit XML with an explicit list of tests, and trace each reviewed case to its result. Works locally with Python 3.10+ and the target project's own runner.

[中文](README.zh-CN.md) · [Use on your project](docs/quickstart.md) · [Agent skill](skills/case-to-automation/SKILL.md) · [Upstream case design](https://github.com/FLXOHVE/evidence-test-workbench) · [CI](https://github.com/FLXOHVE/case-to-automation/actions)

## See three misleading green exits

Run this in a checkout. The example needs no installation, model, account or network.

```sh
python tools/demo.py --output demo-output
```

Open **`demo-output/report.html`**. Click any verdict to see the single-run report, or open **Trace**, **XML** or **Log** to inspect the evidence. The demo itself succeeds only when all six decisions match expectations.

**Prefer a single file?** Build with `python tools/build_cli.py` or use the CLI artifact from a matching [CI run](https://github.com/FLXOHVE/case-to-automation/actions). Copy `case-to-automation.pyz` into a fresh folder and run `python case-to-automation.pyz demo` there. The same file supports `verify`, `prepare` and `run`.

![Local report showing a passing run, two real assertion failures and three rejected runs with exit code zero](docs/report.png)

The example runs prewritten [unittest cases](examples/task_list/run_tests.py) against a fictional application. In the **leak** scenario, the task reaches its archive but remains on the default list. A test checking only the archive would miss this bug. Read the [reviewed mapping](examples/task_list/review.json) and the [source excerpts](examples/task_list/handoff.json).

## Verify your own tests

**Can a run with exactly one passing test still be wrong?** [Try the real pytest example](examples/pytest_cart/README.md). The requested test checks free shipping at 50. The selected test checks a subtotal of 49. Both the count and exit code look correct. The IDs reveal the mix-up.

For example, for a pytest suite that already runs locally, replace the file, test name and exact JUnit ID with yours.

```sh
python skills/case-to-automation/scripts/run_and_verify.py --project . --output evidence/run-1 --source tests/test_cart.py --expected-count 1 --expected-test tests.test_cart::test_total -- "{python}" -m pytest tests/test_cart.py::test_total "--junitxml={junit}"
```

Use a fresh output path for each run. A successful verification requires the expected IDs and occurrences, a successful native exit, fresh reports, no skips or errors, consistent declared totals and unchanged selected source files. Open `verification.html` for the decision and affected IDs. Use `verification.json` for the full machine-readable record.

- **Many tests or XML reports?** Run `python case-to-automation.pyz inventory --from-junit prior-reports --output selection.json` on a previous clean run. Review the list against the intended tests, then pass it to `--expected-file` on a fresh run. See the [Gradle example](examples/gradle/reports.gradle).
- **Starting from requirements?** Export a draft from [Evidence Test Workbench](https://github.com/FLXOHVE/evidence-test-workbench), review it and bind case IDs to native tests. Changed expected behavior invalidates the old review.
- **Using a coding agent?** Install [the skill](skills/case-to-automation/SKILL.md) in your agent's skill folder. It guides framework discovery, fixture setup, implementation and verification.

[Full walkthrough](docs/quickstart.md) · [Review protocol](skills/case-to-automation/references/handoff.md)

## Trust and limits

Commands after `--` run on your machine. Review the target, side effects and cleanup first. The helper does not sandbox the runner. It checks reported execution evidence. A passing test can still assert the wrong behavior, and arbitrary reports can be misleading. Keep the reports and source review together.

```sh
python -m unittest discover -s tests -v
python skills/case-to-automation/scripts/package_skill.py --output dist/case-to-automation.zip
```

Found a false pass or a valid report we reject? Share a minimal anonymized XML example, expected IDs and the runner version. Remove local paths, secrets and real customer data before posting.

[MIT license](LICENSE) · [Source provenance](SOURCE_PROVENANCE.json)
