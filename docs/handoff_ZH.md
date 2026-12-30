# StillOnPar 0.1.0rc2 · 候选版交接

[English](handoff.md) · [开始使用](../README_ZH.md) · [完整记录](records_ZH.md) · [Page 更新稿](page_ZH.md) · [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2)

**状态 · 2026-12-30 UTC**　候选版已合入 `main`，适合在 Linux 上由人监督开展离线审计和可复现实验。在线模型适配器仍属实验功能。暂缓稳定发布、服务商比较及自动重新分派历史任务。

## 确认构建版本

交接起点为 `f75057c615e389b98d41b676ebb3e8369d0db0e3`。[PR #1](https://github.com/Firstmeridian/stillonpar/pull/1) 合入修正后的审计功能。[PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) 将候选版合入 [`c45f737`](https://github.com/Firstmeridian/stillonpar/commit/c45f7376c60c4623bb2fe381b0f19bb21753e17a)。[PR 分支头](https://github.com/Firstmeridian/stillonpar/actions/runs/52784973867)和[合并提交](https://github.com/Firstmeridian/stillonpar/actions/runs/52791507274)各有五个 Linux 作业通过。合并后的干净检出通过 444 项测试、34 对文档检查、四个隔离审计和两组回放。

后续只读样例和 Skill 打包修正沿用 `0.1.0rc2`。本次构建的标识如下。请记录 `git rev-parse HEAD`，将新结果绑定到实际检出的提交。表中标识覆盖包源码、测试和构建输入，详见[复验记录](records_ZH.md)。

| 修正后的对象 | 标识 |
|---|---|
| 包源码树 | `3c613026342ef92643922c7d368d3e7a8ce7e7d0` |
| 测试树 | `da82a7938890ef1313b314a19ce59700543f681b` |
| [构建输入摘要](implementation/upgrade_ZH.md) | `85ab8db467db004cd891d459db84e76c558a261b419ed2728409ca4dc44b0707` |

## 逐项复查

| 范围 | 已实现及实测 | 尚存限制 |
|---|---|---|
| S00 · T01–T04 | 干净基线 60 项测试、16 对文档、四个隔离案例。新增反例涉及数字精度、Git 状态、截止时间和归因。修正分支合并前通过 72 项测试。[失败与修复](records_ZH.md) | 丢失的未提交交付仍为未知。旧快照不能证明未记录的索引状态。 |
| S01 | Linux [CI](../.github/workflows/) 覆盖 Python 3.11–3.15、Node 24、真实 Git、时区检查、干净安装、离线 wheel 测试和源码包重建 | 工具准备可能下载依赖，未声明系统级断网。 |
| S02 | [准备](prepare_ZH.md)选定会话、撤回、人工核准、Git 校正和观察。真实本地 Codex App Server 0.172.0-alpha.2 使用合成数据。Linux 三个任务调用 23 次，六处版本映射缺一处，草稿校正两次 | 未取得获准的私人历史、真人节省时间或真实 WSL 实测。测试所用旧记录不支持逐项分页。 |
| T05 | [探针](probe_ZH.md)覆盖九种任务与职责编排、首次尝试、重试、重评及配对窗口。[近期工作抽样](sampling_ZH.md)区分报警和对照。真实客户端与本地合成回复验证续接及拒绝过期回执 | 在线 CLI 未完成，出现错误或超时。不能推断整个平台退化，长期预测价值未知。 |
| T06 | [四个职责](panel_ZH.md)、[关联审查](../acceptance/linked/README_ZH.md)、手工与 API 边界、[Skill](integrations_ZH.md) 安装和本地发现。原意见、覆盖范围、异议和更正都能回放 | 真实独立 G2 与在线 Copilot 完成情况未验证。权限共用，包隔离不能证明模型或工具独立。 |
| R01 | [双语论文](research/paper_ZH.md)和[试点](research/adjudication_ZH.md)。两个模型组各正确处置五项已知主张、一项保持未知。程序核验解决三项。未观察到分阶段裁决的优势 | 仅两份合成交付，用量记录不完整。30 个项目家族比较、因果结论和四个无法直连的原始链接仍待验证。 |
| T07 | [公开留出](research/results_ZH.md)、[原始输入](research/query_ZH.md)、三条升级路径、九次安装及 25 个写入读取组合。校正后的 X 中各方法前五项均有三个真命中，未见提速 | 没有真人对照。ListCove 两个版本各有四项静态通过、两项未知。运行行为、导出及备份未验证。 |

## 复现与续接

使用包含历史提交的完整干净检出。在空虚拟环境里联网安装先决工具。验证本身使用随附输入。Git、Node 及系统要求见 [WSL 准备](implementation/wsl_ZH.md)。

```bash
git status --short --branch
git rev-parse HEAD HEAD:src HEAD:tests
work="$(mktemp -d)"
python3 -m venv "$work/verify"
source "$work/verify/bin/activate"
python -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel build tzdata
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python tools/verify.py
python -I tools/upgrade_trial.py
python -m pip install --no-build-isolation --no-deps .
python -m pip check
stillonpar audit --input acceptance/synthetic/evidence.json
python -I acceptance/linked/replay.py
python -I tools/verify_studies.py
python -I tools/wsl_trial.py
```

选用隔离检出，或将虚拟环境放在项目以外。审计预期各有一项 FIX、RECOVER、NOT_REPRODUCED 和 PASS。单独执行 `python -I tools/verify_studies.py --check-metering acceptance/adjudication` 应以退出码 **1** 结束，eligible 为 false。计量不足的试点须保留资格缺口。[升级指南](implementation/upgrade_ZH.md)列出跨版本交换流程。[独立复验目标](implementation/goal_ZH.md)涵盖两种编程语言的示例。

### 检查失败时

保留提交、工具版本、最小可分享复现、预期与实际判断。对安装后的候选版运行相关测试。修正可证实的问题，重新执行全量验证后再追加证据。已冻结的评估方案按原规则评分。输入校正或新增指标另作注明日期的补充。

原件私下保管。升级前备份账本，保留旧环境。用一次性副本做兼容检查。如需回退，重新启用旧环境和它原有的副本，另存较新的事件。不要强迫旧版读取新版记录、覆盖定制 Skill、执行会话中的命令或回退被审计项目。

### 后续值得收集的证据

1. 在获准的 WSL 主机上对预选副本执行[本地练习](prepare_ZH.md)。回传前先审查汇总结果。私人消息、源码、路径和凭据留在当地。
2. 使用单独获准的账号和主机核验 Codex 及 Copilot 在线完成、会话连续性、权限、可用工具及实际成本。每个客户端版本都应重查发现机制。模拟结果保持明确标注。
3. 在新的项目家族上用独立真人操作者和封存参照重做等预算比较，纳入无命中批次与未报警样本。没有可证实的收益前，仅自动执行可复现核查，有歧义时交给人复核。

候选版不含 PyPI 上传、发布标签或正式发布。
