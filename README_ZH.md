# StillOnPar

### Did Your Agent Regress?

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents.

StillOnPar 用于持续评估和回溯审计 AI 编程智能体。

[English](README.md) · [首次使用](docs/getting-started_ZH.md) · [工作示例](docs/examples_ZH.md) · [配置](docs/configuration_ZH.md) · [架构](docs/architecture_ZH.md) · [文档索引](docs/index_ZH.md)

**0.1.0rc3 · Evidence Reliability & Field Validation · 证据可靠性与现场验证**
Linux 候选版位于 `dev/rc3-evidence-reliability`，可在 [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) 复核。起点为 `main` 上的 [0.1.0rc2，2207f08](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9)。尚未发布。

智能体说测试通过了，导出器却丢了一个重复标签。当时测的是哪一版？交付时是否有问题？今天还会复现吗？

- **[Audit 历史审计](docs/usage_ZH.md)** 将要求与核准的会话、自测、交付及当前观察关联起来。也可离线比较一份简短的转录约定。
- **[Probe 固定复测](docs/probe_ZH.md)** 分别复测执行者、初审者或裁决者。事先登记比较方案，追查具体变化，不推断隐藏模型身份。
- **[三组审查](docs/panel_ZH.md)** 用来处理有争议的交付。G1A 核查过程。G1B 和 G2 各自在看不到他人意见的情况下检查同一份核准材料。G3 先保存独立初判，再核查匿名意见和反证。异议与每次改判都可追溯。两种模式也可脱离审查组单独使用。

## 生成首份本地报告

在新目录使用 Linux、Bash、Git 和带 venv 的 Python 3.11+。任一命令失败时先停止。克隆和安装构建工具可能需要联网。CLI 无第三方运行时依赖。这个示例无需账号、个人历史或模型。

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

应看到 `0.1.0rc3` 及四个案例。`FIX` 指向当前失败，`RECOVER` 提示补证，`NOT_REPRODUCED` 表示历史失败但这次复查通过，`PASS` 限于已测范围。退出码 0 表示报告生成成功。

~~~bash
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json --format html > "$work/audit.html"
printf '%s\n' "$work/audit.html"
~~~

在浏览器中打开打印出的文件。按行动筛选，展开案例，对照 D 和 N。文件可离线使用，默认使用本地别名。所有报告都按私人材料保管。示例需要源码检出。wheel 包含 CLI 和双语 [Codex Skill](docs/integrations_ZH.md)。

## 按任务选择入口

| 目标 | 从这里开始 |
|---|---|
| 复查已有交付 | [选会话、核准条款和导入观测](docs/prepare_ZH.md) |
| 跟踪一条异议到 G3 | [回放案例](acceptance/linked/README_ZH.md) · [审查协议](docs/panel_ZH.md) |
| 跟踪变化或后续返工 | [固定复测](docs/probe_ZH.md) · [抽查近期交付](docs/sampling_ZH.md) |
| 验证安装产物 | [WSL 和 Linux](docs/implementation/wsl_ZH.md) · [升级](docs/implementation/upgrade_ZH.md) · [交接](docs/handoff_ZH.md) |

证据保存在目标仓库外。审计不执行会话命令或目标代码。在线 Codex 和 Copilot 适配仍属试验性集成。只允许将明确获准的 G2 包用于外审。真实 WSL 使用、真人节时和在线服务准确率均未验证。

## 目前学到了什么

[公开留出实验](docs/research/results_ZH.md)的三种方法都发现了三个已知的当前问题，直接查询更快。小规模[裁决试验](docs/research/adjudication_ZH.md)中，三组审查与单审准确率打平。[论文](docs/research/paper_ZH.md)分开说明实测结果和待验证的设计。

参与开发请先读 [AGENTS.md](AGENTS.md) 和[工作流](docs/workflow_ZH.md)。备好兼容的 pip 23+、setuptools 77+、wheel、Git、时区数据和 Node.js，运行 `python3 tools/verify.py`。另见[验证记录](docs/records_ZH.md)、[变更日志](CHANGELOG_ZH.md)、[许可](LICENSE)和[样例来源](acceptance/holdout/README_ZH.md)。
