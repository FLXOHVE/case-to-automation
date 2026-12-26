# 从待审用例到本次执行

`scripts/run_handoff.py` 读取上游编译器输出的 `evidence-test-workbench/handoff/v1` 草稿。输入仅提供数据。实际命令必须由操作者在 `--` 后明确指定。

1. 人工核对用例 ID、来源、准备条件、每一步的可观察结果，以及未解决事项。生成问题、范围内缺口和开放问题必须先处理。延期项可保留，但要出现在评审映射里。
2. 在项目目录执行 `python path/to/run_handoff.py prepare --handoff handoff.json --review review.json`。它仅创建新的待审映射，不覆盖旧映射。
3. 为 `tests` 下每个用例 ID 填入一个或多个真实 JUnit 标识，如 `["CartTest::total"]`。不能把同一个原生测试重复算给多个用例。参数化重复名称需要先在报告中区分。检查所有断言和范围后才将 `reviewed` 设为 `true`。
4. 执行 `python path/to/run_handoff.py run --project . --handoff handoff.json --review review.json --source tests/test_cart.py --output build/check-1 -- "{python}" -m pytest tests/test_cart.py "--junitxml={junit}"`。命令参数按本项目实际情况替换。多 XML 报告可指定 `--junit-dir` 后让运行器写入 `{junit_dir}`。
5. 先核对 `verification.json` 的整轮结论，再读 `trace.json` 的逐条映射。原生条目通过仍可能因退出码、报告矛盾或源码变化导致整轮失败。延期项未执行。

草稿摘要覆盖整个 JSON 内容，使用排序键、紧凑分隔符和 UTF-8。仅调整缩进或对象键顺序不会使映射失效。步骤、预期、来源或延期项有变化时，必须重新检查并生成新映射。摘要用于提示内容变化，不验证评审人身份。

`--source` 可重复指定，至少列出实际测试源码。输入草稿与映射必须位于所选项目目录内，也会被核对是否发生变化。请在共享任何证据前清理路径、业务原文和日志中的敏感内容。

仅核对已知测试范围时，允许使用[清单工具](../scripts/draft_selection.py)读取上一次独立成功运行产生的 XML。使用 `--from-junit 上次报告目录 --output selection.json` 生成清单草稿，按预期范围复核后再标为已审。用 [run_and_verify.py](../scripts/run_and_verify.py) 的 `--expected-file` 参数核验新运行。清单只关联原生 ID，无法代替上述业务预期审查。
