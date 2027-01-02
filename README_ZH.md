# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

**你的 Agent 真的降智了吗？** StillOnPar 用于持续评估 AI 编程智能体，回溯它过去交付的工作。

[English](README.md) · [快速开始](#在本地跑一次审计) · [工作示例](docs/examples_ZH.md) · [架构](docs/architecture_ZH.md) · [配置](docs/configuration_ZH.md) · [文档索引](docs/index_ZH.md)

**Linux 候选版 0.1.0rc3** 正在 [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) 中接受审查。下方安装命令会切换到候选分支。它基于 `main` 上的 [0.1.0rc2](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9)，两个版本都尚未发布。

智能体说测试通过了，用户却说导出的文件少了一个标签。你今天重新导出，结果又是对的。**用户当时拿到的究竟是哪一版？**

![合成案例 F02。自测只检查版本号，交付版丢了第二个 a，当前版本已保留两个 a。](docs/images/audit-f02_ZH.svg)

在[样例 F02](acceptance/synthetic/evidence.json) 中，智能体测完版本号，又改了导出逻辑。交付时，`["a", "a", "B"]` 变成了 `["a", "B"]`。后来有人修好了这个问题。StillOnPar 会保留当时的失败记录，建议补一条防止重复标签丢失的回归测试。

## 一个证据核心，两种工作模式

- **[Audit 历史审计](docs/usage_ZH.md)** 帮你判断哪些交付还需要修。先用 [Prepare 准备证据](docs/prepare_ZH.md)，选定 Codex 会话片段，核准交付时有效的要求，核对 Git 快照。分别检查交付版 **D** 和当前版 **N**。如果找不到交付版，即使今天通过了检查，当时的结果也仍是未知。
- **[Probe 固定任务复测](docs/probe_ZH.md)** 帮你追查哪个环节的表现变了。给执行者同一道题，给审查者同一份代码，给裁决者同一组有争议的主张。采集前先登记比较方案，下一期开始前锁定基线。即使重试成功，也保留第一次的结果。

两种模式共用本地证据和带版本的检查规则，可以单独运行。仅凭表现变化，无法判断服务端实际使用了哪个模型。

## 三组审查，四种职责

交付有争议时，可以请四个角色各自检查一遍。先核准大家都能看的材料，包括生效的要求、起点 **B** 和交付版 **D** 的代码片段。

![第一组的 G1A 额外读取过程片段，G1B 与第二组 G2 分别盲审。第三组 G3 先保存独立判断，再回到同一会话核查匿名主张和反证。](docs/images/review-groups_ZH.svg)

回到丢标签的例子，**G1A** 能查到当时究竟测了什么。**G1B** 和 **G2** 看不到执行者的解释，可以各自从代码中发现重复项丢失。只有 **G2** 的材料包可以外发，且须另行核准。

**G3** 在看到初审意见前，先记录自己的判断。初审者提交报告或登记缺席后，由操作者核对匿名主张和反证。**G3-check** 回到原会话逐项裁决。三份报告可能说的是同一个缺陷，裁决者可以确认一项、关联两项重复报告。[审查记录](docs/panel_ZH.md)会保留原始发现、异议和每次改判。

## 在本地跑一次审计

在 Linux 新目录里使用 Bash、Git 和带 `venv` 的 Python 3.11+。某一步失败就先停下来。克隆仓库和安装构建工具可能需要联网。CLI 没有第三方运行时依赖，这个示例无需账号、模型或个人会话。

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

确认版本为 `0.1.0rc3`，再看四个案例各自的处理建议。退出码 0 表示审计命令运行成功，交付是否通过要看每项结果。

| 案例 | 交付版 D | 当前版 N | 处理建议 | 下一步 |
|---|---|---|---|---|
| F01 | FAIL | FAIL | `FIX` | 修复导出逻辑，按原顺序保留重复项。 |
| F03 | UNKNOWN | PASS | `RECOVER` | 找回交付快照或核实版本映射。 |
| F02 | FAIL | PASS | `NOT_REPRODUCED` | 为当时的失败补一条回归测试。 |
| F04 | PASS | PASS | `PASS` | 在检查范围内接受这次格式变化。 |

### 离线查看报告

在同一个终端生成双语摘要。用浏览器打开打印出的路径，切换到中文，按 `NOT_REPRODUCED` 筛选并展开结果。HTML 默认显示别名。请将报告留在本地，保留原始输入和 JSON 以便复核。

~~~bash
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

### 继续试用审查和复测

- **[回放四个角色的审查](acceptance/linked/README_ZH.md)**。在同一个终端运行 `python -I -B acceptance/linked/replay.py`。它会核对已保存的答复。示例中的外审由本地会话代行。
- **[比较两个时期](docs/examples_ZH.md)**。仓库里的第二期 `pilot02` 故意留空，预期结果是 `INSUFFICIENT`。缺少一次答题记录，不能据此判断智能体的能力下降了。
- **[使用自己的证据](docs/getting-started_ZH.md)**。可通过 CLI 或 [Codex Skill](docs/integrations_ZH.md) 操作。请把核准的副本放在项目之外。审计仅读取选定材料，不会运行目标项目或重放会话里的命令。

## 目前的实验说明了什么？

[公开样本对照](docs/research/results_ZH.md)中，三种方法都找到了相同的三个当前问题，直接查询更快。[两次小规模裁决试验](docs/research/adjudication_ZH.md)中，分阶段裁决与单次审查的准确率打平。人工节时、真实 WSL 使用和跨服务商独立审查仍待验证。

如果一条新要求似乎和早先的答复相矛盾，先[核对时间线](docs/decisions/0003-cutoff_ZH.md)。时间戳冲突时，要求可能仍待确认。[现场汇总](docs/prepare_ZH.md)的计数即使自洽，原始观察也可能有误。详见[独立复核与修正记录](docs/records_ZH.md#rc3-独立复核)和[方法论文](docs/research/paper_ZH.md)。

[贡献指南](AGENTS_ZH.md) · [验证流程](docs/workflow_ZH.md) · [WSL](docs/implementation/wsl_ZH.md) · [升级](docs/implementation/upgrade_ZH.md) · [交接](docs/handoff_ZH.md) · [更新日志](CHANGELOG_ZH.md) · [样例来源](acceptance/holdout/README_ZH.md) · [Apache-2.0](LICENSE)
