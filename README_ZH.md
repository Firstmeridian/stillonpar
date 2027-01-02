# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

**你的 Agent 真的降智了吗？** StillOnPar 帮你复查 AI 编程智能体过去的交付，也能用固定任务跟踪执行者和审查者的表现。

[English](README.md) · [本地试跑](#在本地跑一次审计) · [三组审查](#三组审查四种职责) · [固定复测](#报警多了就能说明智能体退步了吗) · [方法论文](docs/research/paper_ZH.md) · [文档](docs/index_ZH.md)

**Linux · Python 3.11+**　[0.1.0rc3](https://github.com/Firstmeridian/stillonpar/pull/4) 正在审查，`main` 仍为 [0.1.0rc2](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9)。两个版本均未正式发布。

智能体说测试通过了。用户却说导出的文件少了一个标签。你今天重新导出，结果又是对的。**当时到底交付了什么？**

在[合成案例 F02](acceptance/synthetic/evidence.json) 中，用户起初要求去重，随后撤回了这条要求，明确要保留标签的顺序、重复项和大小写。智能体只测了版本号，又改了一次导出逻辑。

![F02 的四个版本。自测只检查版本号，交付版丢了第二个 a，当前版已保留两个 a。](docs/images/audit-f02_ZH.svg)

交付时，`["a", "a", "B"]` 变成了 `["a", "B"]`。后来有人修好了。**现在要补的是一条覆盖重复标签的回归测试。** 这次交付仍记为失败。

## 一个证据核心，两种工作模式

| 你想弄清什么 | 从哪里开始 |
|---|---|
| 上周交付的代码，哪些还得修？ | **[Audit 历史审计](docs/usage_ZH.md)** 逐项对照当时有效的要求，分别核查交付版 **D** 和当前版 **N**。无需提前采集基线。 |
| 这周做同样的事，表现变差了吗？ | **[Probe 固定复测](docs/probe_ZH.md)** 固定任务、待审代码或争议主张，跨期比较同一职责的表现。 |

两种模式共用[版本、证据和判定规则](docs/architecture_ZH.md)，可独立运行。对某项交付有争议时，可以再请[三组审查者](#三组审查四种职责)复核。一次失败不能说明整体能力下降，表现变化也无法证明服务端更换了模型。

## 在本地跑一次审计

第一次走图中的 **A**，直接读仓库提供的四个案例。无需账号、模型或私人会话。

![A 直接读取 evidence.json。B 从选定的 Codex 记录和 Git 版本开始，核准要求与版本映射并导入独立结果。两条路径都能生成终端、JSON 或 HTML 报告。](docs/images/audit-flow_ZH.svg)

在 Linux 新目录里使用 Bash、Git 和带 `venv` 的 Python 3.11+。克隆和安装构建工具可能需要联网。CLI 没有第三方运行时依赖。请逐步执行，遇错即停。旧构建也可能显示 `0.1.0rc3`，请使用新环境并记下提交号。

~~~bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git switch dev/rc3-evidence-reliability
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
~~~

确认版本为 `0.1.0rc3`。退出码 0 只代表审计命令成功执行。先看每项结果开头的处理建议。

| 案例 | HTML 编号 | 交付 D | 当前 N | 建议 | 下一步 |
|---|---|---|---|---|---|
| F01 | 01 | FAIL | FAIL | `FIX` | 修复重复标签丢失的问题。 |
| F03 | 02 | UNKNOWN | PASS | `RECOVER` | 找回交付快照，或核实版本映射。 |
| F02 | 03 | FAIL | PASS | `NOT_REPRODUCED` | 保留历史失败，补回归测试。 |
| F04 | 04 | PASS | PASS | `PASS` | 在已检查的范围内接受格式变化。 |

### 在离线报告中找到 F02

在同一个终端保存 JSON 和双语 HTML。用浏览器打开打印出的文件，切换到中文，按 `NOT_REPRODUCED` 筛选并展开结果。

~~~bash
umask 077
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format json > "$work/audit.json"
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

**为什么是“案例 03”？** 默认 HTML 按 JSON 的结果顺序分配本地编号。F02 在这次输出中排第三。去重要求 R2 已撤回，所以第二条生效检查 C2 对应 R3。对照两行结果，就能看出版本号一直正确，标签只在交付时出错。

![本例的编号对照。R1 对应 C1，两版均通过。R3 对应 C2，标签序列在 D 失败，在 N 通过。](docs/images/report-f02_ZH.svg)

### 换成自己的工作记录

走图中的 **B**。用 [Prepare](docs/prepare_ZH.md) 选择获准的 Codex 记录副本，核对生效要求和 Git 版本，再导入独立检查结果。只有输入历史的 `history.jsonl` 不够。缺少 D 时，今天的成功无法补齐当时的证据。

审计不会运行被审项目，也不会重放会话中的命令。请把原始材料、JSON 和报告保存在仓库外的私有目录，便于复核。[首次使用](docs/getting-started_ZH.md) · [工作示例](docs/examples_ZH.md) · [配置](docs/configuration_ZH.md) · [Codex Skill](docs/integrations_ZH.md)

## 三组审查，四种职责

如果三个人都报告“丢了一个标签”，到底有几个问题？先让四个角色各自阅读同一份核准材料，包括生效要求、起点 **B** 和交付版 **D** 的代码片段。

![第一组 G1A 另看过程记录，G1B 与第二组 G2 分别盲审。第三组 G3 封存独立判断后，在原会话核对匿名主张和反证。](docs/images/review-groups_ZH.svg)

**G1A** 可以查清自测覆盖了什么。**G1B** 与 **G2** 分别盲审，独立核对导出逻辑。只有 **G2** 的材料包可以外发，且须另行核准。

**G3** 先记录自己的判断。初审意见或缺席登记齐全后，操作者核对匿名主张与反证，再交给原会话中的 **G3-check** 逐项裁决。[审查记录](docs/panel_ZH.md)保留原始发现、异议和改判。

在同一终端[回放一次关联审查](acceptance/linked/README_ZH.md)。脚本会运行自带的合成导出器并核对已保存的答复，无需联系审查者。

~~~bash
python -I -B acceptance/linked/replay.py
~~~

三条初审意见指向同一缺陷。裁决确认一项，另两项标为重复。G3 自己初读时的发现仍单列为未决。这次回放由本地会话代行外审，尚未验证跨服务商独立性。

## 报警多了，就能说明智能体退步了吗？

[方法论文 v1.5](docs/research/paper_ZH.md) 第 4.1 节给出一个假设例子。每期 100 份交付中都有 20 份存在缺陷，审查者每期都检出其中 16 份。只要对其余 80 份的误报率从 5% 升到 15%，报警就会从 20 次增至 28 次。

![假设示例。两期均命中 16 次，误报从 4 次上升到 12 次，真实缺陷数保持不变。](docs/images/reviewer-drift_ZH.svg)

要区分两种变化，给执行者同一道题，给审查者同一份代码，给裁决者同一组争议主张。再从当期[报警和未报警的交付中抽样](docs/sampling_ZH.md)，以免固定旧样本漏掉新问题。

做[前瞻性比较](docs/probe_ZH.md)时，先登记方案，在第二期采集前锁定基线，保留首次尝试。[仓库练习](docs/examples_ZH.md)故意将第二期 `pilot02` 留空，预期结果是 `INSUFFICIENT`。缺失记录不能当作失败。

### 目前有哪些实证？

- **同一份错误材料会误导所有人。** [一次取数错误](docs/research/query_ZH.md)让 OCaml 路径用上了 Rails 规则。三种方法都给出同一误报。复核时要同时核对提交、路径和文件内容。
- **第三组的收益仍待检验。** 两次[合成裁决试点](docs/research/adjudication_ZH.md)中，分阶段裁决与单审对已知主张分别打平，均为 5/5 和 9/9。每轮双方各留一项未决。排除第二轮转录有误的样本后，只剩五项不实主张，无法检验误驳真问题的风险。
- **速度和人工成本要分开看。** [公开样本对照](docs/research/results_ZH.md)中，三种方法都找到三个当前问题，直接查询更快。真实 WSL 工作量和人工节时仍待实测。

[论文全文](docs/research/paper_ZH.md) · [验证方案](docs/research/validation_ZH.md) · [RC3 反例与修正](docs/records_ZH.md#rc3-证据修正)

## 参与开发

[贡献指南](AGENTS_ZH.md) · [验证流程](docs/workflow_ZH.md) · [WSL](docs/implementation/wsl_ZH.md) · [升级](docs/implementation/upgrade_ZH.md) · [交接](docs/handoff_ZH.md)

[更新日志](CHANGELOG_ZH.md) · [样例来源](acceptance/holdout/README_ZH.md) · [Apache-2.0](LICENSE)
