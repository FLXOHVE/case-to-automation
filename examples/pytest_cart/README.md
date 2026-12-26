# One test passed. Which one?

The reviewed selection requires free shipping **at the threshold**. The first command passes the wrong selector to real pytest. Both tests are valid, both run by themselves and neither is skipped. This is a selection error.

Use Python 3.10+ with pytest already installed. Start at the repository root. For the single-file distribution, replace `skills/case-to-automation/scripts/run_and_verify.py` with `case-to-automation.pyz verify`.

## 1. Run the wrong test

```sh
python skills/case-to-automation/scripts/run_and_verify.py --project examples/pytest_cart --source test_cart.py --output proof/wrong --expected-count 1 --expected-test test_cart::test_free_shipping_at_threshold -- "{python}" -m pytest -q test_cart.py::test_below_threshold "--junitxml={junit}"
```

Observed with this fixture and pytest 9.2.0

| Evidence | Value |
|---|---|
| Native pytest | 1 passed, exit 0 |
| Expected | `test_cart::test_free_shipping_at_threshold` |
| Reported | `test_cart::test_below_threshold` |
| Verifier | exit 1, requested ID missing, unexpected ID reported |

Open `examples/pytest_cart/proof/wrong/verification.html` and compare with `native.log`. A count-only check would accept the run.

![pytest reported one passing test. The expected shipping check is missing and the other test is identified](../../docs/pytest-selection.png)

## 2. Change only the selector and output folder

```sh
python skills/case-to-automation/scripts/run_and_verify.py --project examples/pytest_cart --source test_cart.py --output proof/right --expected-count 1 --expected-test test_cart::test_free_shipping_at_threshold -- "{python}" -m pytest -q test_cart.py::test_free_shipping_at_threshold "--junitxml={junit}"
```

Both processes should now return 0. See `examples/pytest_cart/proof/right/verification.html`. Use new output paths if repeating the commands. The tests deliberately use a standalone project. An enclosing pytest configuration or plugins may change the reported class name. Always compare exact names in a known previous run with the intended selection.

[Other runners and reviewed lists](../../docs/quickstart.md)
