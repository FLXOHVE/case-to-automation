# Case to Automation

**测试命令退出码是 0，你指定的用例真的跑了吗？**

运行项目原有的测试命令，按指定的测试 ID 和次数核对 JUnit XML，把用例、原生断言、执行结果串起来。

[English](README.md) · [接入示例](docs/quickstart.md) · [自动化 Skill](skills/case-to-automation/SKILL.md) · [上游用例设计](https://github.com/FLXOHVE/evidence-test-workbench)

## 一条命令，复现三种容易误判的成功

**[下载单文件工具](https://github.com/FLXOHVE/case-to-automation/releases/download/v0.2.0/case-to-automation.pyz)** · [下载离线演示](https://github.com/FLXOHVE/case-to-automation/releases/download/v0.2.0/AI-Test-Demo.zip) · [自动化 Skill](https://github.com/FLXOHVE/case-to-automation/releases/download/v0.2.0/case-to-automation.zip) · [版本和校验和](https://github.com/FLXOHVE/case-to-automation/releases/tag/v0.2.0)

只看效果，完整解压演示包后双击 `AI-Test-Demo/index.html`。要自己跑，在下载单文件工具的目录下使用 Python 3.10 或以上版本，无需第三方依赖、账号、模型或网络。

演示页里的判定可以点击。接入自己的项目后，每次运行都会在输出目录生成 `verification.html` 和 `verification.json`。前者列出缺失、多跑或跳过的测试，后者供 CI 读取。

```sh
python case-to-automation.pyz demo
```

**使用源码时**，在仓库根目录执行 `python tools/demo.py --output demo-output`，或用 `python tools/build_cli.py` 构建单文件工具。用 `verify`、`prepare`、`run` 子命令能接入自己的项目。

**已有上千条测试？** 用 `python case-to-automation.pyz inventory --from-junit prior-reports --output selection.json` 从上次干净的 XML 生成清单草稿。核对遗漏、改名和重复项后，把 `reviewed` 改为 `true`。下次独立执行时用 `--expected-file selection.json` 校验。草稿不能自己证明本次测试覆盖完整。

**只要求跑一条，pytest 也显示一条通过，还能错吗？** [动手试试](examples/pytest_cart/README.md)。要求验证满 50 免运费，却实际跑了 49 元收运费的测试。数量和退出码都对，核对 ID 才能发现错选。

打开 **`demo-output/report.html`**。点 **Trace** 看需求与测试的映射，点 **XML** 或 **Log** 核对原生证据。演示整体成功表示六种判定均符合预期。

![校验报告展示两个断言错误，以及跳过、零执行、总数矛盾三种进程成功但校验未通过的结果](docs/report.png)

示例使用已编写的 [unittest 代码](examples/task_list/run_tests.py) 和虚构应用。重点看 **leak**。任务已经出现在归档中，却还留在默认列表。只检查归档的脚本会漏掉这个问题。另三种场景中，跳过用例、零执行和报告总数矛盾都返回了 0，校验器逐一拒绝。

## 怎么用到自己的项目

- 已有测试时，用 [run_and_verify.py](skills/case-to-automation/scripts/run_and_verify.py) 传入项目目录、源文件、预期 ID 和框架原生命令。每次指定新输出目录。
- 遇到上千个测试或 Gradle 按类拆分的 XML，可用 `--expected-file` 加载已审查的 ID 清单，用 `--junit-dir` 核对多份新报告。
- 从上游用例开始时，先用 [Evidence Test Workbench](https://github.com/FLXOHVE/evidence-test-workbench) 生成草稿，再审查并建立[对应关系](examples/task_list/review.json)。预期改变会使原有映射失效。
- 编码代理可使用 [Skill](skills/case-to-automation/SKILL.md) 调查项目框架、准备数据、实现断言和收集证据。演示不调用模型。

[接入步骤](docs/quickstart.md) · [用例交接说明](skills/case-to-automation/references/handoff.md)

```sh
python -m unittest discover -s tests -v
python skills/case-to-automation/scripts/package_skill.py --output dist/case-to-automation.zip
```

`--` 后面的命令会在本机真实执行，请先检查目标与副作用。工具核对报告、退出码、测试 ID 和选定源文件。断言是否完整、环境是否正确仍需要独立检查。欢迎提供去掉个人路径、业务信息和凭据的最小 XML 样例。

[MIT 许可证](LICENSE) · [来源记录](SOURCE_PROVENANCE.json)
