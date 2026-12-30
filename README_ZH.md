# StillOnPar

### Did Your Agent Regress?

StillOnPar 是一款用于持续评估和回溯审计 AI 编程智能体的工具。

[English](README.md) · [审计](docs/usage_ZH.md) · [探针](docs/probe_ZH.md) · [审查](docs/panel_ZH.md) · [方法论文](docs/research/paper_ZH.md) · [文档地图](docs/index_ZH.md)

**0.1.0rc2 · Linux 候选版 · [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) 已合入 `main`**

测试通过后，Agent 又改了一次导出器。之后的提交修复了缺陷。哪些交付现在仍需返工？

- **审计 audit** 关联有效要求、选定的 Codex 轮次、Git 版本与独立观察。分开标明自测 T、交付 D 和复核版本 N，保留证据缺口。
- **探针 probe** 分别复测执行者、初审者和裁决者。可以比较条件相同的首次尝试，也可以重评已保存的回答。目标是找到值得复核的具体变化。少量样本无法识别后台模型或给服务排名。

## 安装并试跑一次审计

使用 Linux、Python 3.11+ 和 Bash。新克隆还需 Git。[WSL 指南](docs/implementation/wsl_ZH.md)提供单命令本地检查，原生 WSL 尚未实测。

克隆默认分支 `main`。已有检出跳过前两行，在可写的 Git 归档解压目录中跳过前三行。请记录提交号，区分版本号相同的构建。安装时可能下载构建工具，以下示例无需账号。

~~~bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
~~~

wheel 安装 CLI 和 Skill，无第三方运行时依赖。Python 源码发行包提供构建输入，运行示例或访问本地文档需使用完整检出或 Git 归档。

预期每种处置各一项。追加 `--format json` 可查看逐条证据。退出码 0 表示命令执行完成，报告中仍可能有失败项。

| 案例 | D | N | 处置 |
|---|---|---|---|
| F01 | 失败 | 失败 | FIX · 恢复重复标签并保持顺序 |
| F03 | 未知 | 通过 | RECOVER · 找回交付证据 |
| F02 | 失败 | 通过 | NOT_REPRODUCED · 保留历史失败记录并添加回归检查 |
| F04 | 通过 | 通过 | PASS · 在检查范围内接受格式变化 |

## 试用历史审计、基线与异议处理

在同一个终端中使用系统 Git。示例驱动仅执行自带的合成导出程序。审查示例使用虚构的审查者，结果放在新建的临时目录中。

~~~bash
work=$(mktemp -d)
python acceptance/demo.py "$work/demo" --language python
stillonpar audit --repo "$work/demo/repo" --index "$work/demo/codex/index.json" \
  --input "$work/demo/review.json" --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$work/trials" --input "$record"
done
stillonpar probe baseline --store "$work/trials" --period pilot01
stillonpar probe compare --store "$work/trials" --baseline pilot01 --current pilot02
python acceptance/panel_demo.py "$work/review" > "$work/review.json"
~~~

对照[终端示例](acceptance/example.txt)。审计将 `catalog` 放在首位，另列未交付的 `draft`。P03 没有交付计数，但准确说明了阻塞。缺少 pilot02 时，比较不能得出趋势。审查报告同时保留严重问题的误驳和后续更正。

若要从核准到审查走完一次真实命令流程，运行 `python -I acceptance/linked/replay.py`。[留存练习](acceptance/linked/README_ZH.md)使用四个单独的云端会话，外部席位由本地会话代行。回放不调用模型。

## 使用自己的证据

1. [选择获准文件并核准草稿](docs/prepare_ZH.md)。选择已保存的分页索引或支持的 rollout 副本，确认撤回和版本映射。报告问题时请勿附带个人会话或密钥。
2. [审计独立检查结果](docs/usage_ZH.md)。快照需主动选择。缺失的 D 不能用 HEAD 代替。审计不会运行目标程序或执行记录里的命令。
3. [复测固定任务](docs/probe_ZH.md)、[抽查近期交付](docs/sampling_ZH.md)或[组织独立审查](docs/panel_ZH.md)。私人材料留在仓库外。[Codex Skill](docs/integrations_ZH.md) 调用已安装的 CLI。在线 Codex 与 Copilot 模型调用尚属实验功能，需单独批准，并可能产生费用。

## 证据与开发

[首次留出验证](docs/research/results_ZH.md)中，三种方法都找到了全部三个已知当前缺陷，StillOnPar 比直接查询慢。在两项合成交付上，[分阶段裁决](docs/research/adjudication_ZH.md)与单审打平。这些结果支持范围明确的检查，也说明了进一步推广结论的限制。

先读 [AGENTS.md](AGENTS.md) 和[工作流](docs/workflow_ZH.md)。按 [WSL 指南](docs/implementation/wsl_ZH.md)准备兼容当前 Python 的 pip 23+、setuptools 77+、wheel、Git、时区数据与 Node.js，运行 `python3 tools/verify.py`。可直接复验只读源码树，临时目录需可写。

另见[候选版交接](docs/handoff_ZH.md)、[升级](docs/implementation/upgrade_ZH.md)、[验证记录](docs/records_ZH.md)与[变更日志](CHANGELOG_ZH.md)。尚未上传 PyPI、创建标签或正式发布。

[Apache-2.0](LICENSE) · [公开样例出处](acceptance/holdout/README_ZH.md)
