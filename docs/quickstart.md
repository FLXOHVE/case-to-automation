# From a reviewed list to a reproducible run

Python 3.10 or later is enough for the example. Your real project also needs its usual runtime and dependencies. Run commands only in a project you trust. The verifier does not sandbox the child process.

### Carry a single file

Build once with `python tools/build_cli.py`. Copy `dist/case-to-automation.pyz` into a fresh directory. From there run `python case-to-automation.pyz demo` and open `demo-output/report.html`. This file contains the six synthetic cases and the same helpers used below. Replace `python path/to/run_and_verify.py` with `python case-to-automation.pyz verify`, or `python path/to/run_handoff.py` with `python case-to-automation.pyz`. Run `python case-to-automation.pyz verify --help` to inspect the native runner options.

## 1. Try the exact synthetic mapping

Start in the Case to Automation repository. A matching [draft](../examples/task_list/handoff.json), [review](../examples/task_list/review.json) and [tests](../examples/task_list/run_tests.py) are included. Use an unused output directory.

```sh
python tools/demo.py --output demo-output
```

The demo command tests the **verifier**. Its success includes five correctly rejected runs. To get an individual production-style exit code from one run, use the command below.

```sh
python skills/case-to-automation/scripts/run_handoff.py run --project examples/task_list --output runs/check-1 --handoff handoff.json --review review.json --source app.py --source run_tests.py -- "{python}" run_tests.py --scenario pass --junit "{junit}"
```

Change `pass` to `leak` and the output to `runs/check-2`. The process should return 1. The archive assertion in the log explains what was missed. `trace.json` connects the original case ID to the native method. The overall decision in `verification.json` takes precedence over any one passing row.

## 2. Connect the upstream example

Clone [Evidence Test Workbench](https://github.com/FLXOHVE/evidence-test-workbench) alongside this project. From that repository, use two commands.

```sh
python -m evidence_test_workbench demo --output demo-output
python ../case-to-automation/tools/demo.py --handoff demo-output/handoff.json --output build/proof
```

The example checks the draft against a separately maintained mapping. It never executes instructions in a requirement, JSON field, or mapping. Editing even one expected result invalidates the existing mapping. Deferred synchronization stays out of the pass count.

## 3. Review a new project

Copy the reviewed draft into your target project as `handoff.json`. Prepare an empty mapping at a fresh path. In the following command, replace the path to the helper with its actual location.

```sh
python path/to/run_handoff.py prepare --handoff handoff.json --review review.json
```

- Review each claim, prerequisite, action and expected outcome. Resolve generation issues and in-scope questions. Review deferred IDs separately.
- Implement or select native tests. Fill in the JSON arrays with exact JUnit IDs, for example `["CartTests::test_total"]`. These are the reporter's names, which may differ from CLI selectors.
- Inspect every assertion before setting `reviewed` to `true`. This is an explicit review record, not proof of reviewer identity or assertion quality.
- Run the adapter as in section 1 with your own command. Supply each selected source file with `--source`. Each native ID can only be counted once by the reviewed-case adapter. Where a runner emits indistinguishable duplicate names, give each parameter a stable name or use the standalone verifier with explicit multiplicities.

## 4. Use the verifier without a workbench

The [two-command pytest example](../examples/pytest_cart/README.md) shows a selection error that still gives a green native exit and the requested number of tests.

Use [run_and_verify.py](../skills/case-to-automation/scripts/run_and_verify.py). Provide a fresh output directory, one or more source files and either a count plus repeated `--expected-test` values or a reviewed `--expected-file`. A list can contain repeated IDs when that is the intended selection. Never generate the expected list from the same run being judged.

For a large suite, start from a **previous clean run**. Pass a single XML file or a folder of immediate XML files. The following command writes an unapproved selection, preserves duplicates and refuses to overwrite a file.

```sh
python skills/case-to-automation/scripts/draft_selection.py --from-junit ../shop/build/test-results/test --output ../shop/expected.json
```

Compare the draft with the intended scope and changes since that run. Add missing tests and check repeated IDs. Only then set `reviewed` to `true`. A prior run could itself have left tests out. The script rejects failed, malformed, skipped or empty baselines. You can also maintain a plain reviewed JSON array yourself. Run the following against a new selection of reports.

```json
["demo.CartTest::adds()", "demo.CartTest::removes()"]
```

The adapter replaces `{python}` in the executable position with the interpreter running the helper. This preserves the selected virtual environment on Windows. It replaces `{junit}` with the new report file or, in directory mode, `{junit_dir}` with a fresh directory. Always quote placeholders in shell commands.

### Gradle 8.8 · single root project

From a checkout next to a Gradle project called `shop`, use a reviewed list at `shop/expected.json`. Replace the sample names and source paths with yours. Pass paths to the wrapper and the init script relative to the **target project**, where the child command runs.

```sh
python skills/case-to-automation/scripts/run_and_verify.py --project ../shop --output build/proof-1 --source src/test/java/demo/CartTest.java --expected-file expected.json --junit-dir -- ./gradlew --init-script ../case-to-automation/examples/gradle/reports.gradle "-PcaseEvidenceDir={junit_dir}" test --rerun
```

On Windows, use `./gradlew.bat`. The [init script](../examples/gradle/reports.gradle) redirects only the root project's `test` task. The verifier reads all immediate `*.xml` files in the new directory. Nested report directories are outside this adapter's scope. Use separate runs for subprojects. A malformed sibling report rejects the entire run.

In a local Windows run, the verifier checked 1,209 expected IDs in 49 AutoMine reports and 37 in two AutoFight reports. The selections came from a previous run plus reviewed additions. Those checks establish the executed selection and source consistency for the files supplied. They do not measure the correctness of game behavior.

## 5. Interpret the result

Open `verification.html` in the run directory. The top verdict covers the entire invocation. A passing row can coexist with a rejected run, for example if the process returned an error. Reports with contradictory totals are discarded as a unit, so the displayed counts include only accepted evidence. The JSON file retains the rejection reason. With a reviewed mapping the page also lists case IDs and deferred scope.

| Exit | Meaning |
|---|---|
| 0 | Every requested test was reported as passed, with matching evidence |
| 1 | The run failed verification. See the reasons in `verification.json` |
| 2 | The command or review could not be prepared |

When a suite declares a `tests` total, it must equal the count of all descendant test cases including skipped ones. Every level is checked independently. Missing totals are allowed. Unknown statuses, skipped tests, zero executions, nonzero exits, changed selected sources and missing or unexpected IDs all prevent a verified pass.

Use the agent skill only if you want help adapting your tests. The scripts can be used independently. Before sharing any run, remove private filenames, credentials, source excerpts and logs.
