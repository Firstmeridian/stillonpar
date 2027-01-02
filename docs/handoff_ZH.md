# StillOnPar 0.1.0rc3 · 候选版交接

[English](handoff.md) · [安装](../README_ZH.md) · [日志](records_ZH.md) · [Page 增补稿](page_ZH.md) · [验收条件](implementation/plan_ZH.md)

**证据可靠性与现场验证** · `dev/rc3-evidence-reliability` 从 `main` 的 [0.1.0rc2 · 2207f08](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9) 起步。参阅[封存的 RC2 交接](https://github.com/Firstmeridian/stillonpar/blob/2207f08693554f1297b8aa446c8047422c365ae9/docs/handoff_ZH.md)。请在 [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) 查看验收报告并核对被测提交。RC3 尚未获准合并、上传 PyPI、正式发布或打标签。

**最终复核 · 2027-01-02** · 此分支包含 [PR #5](https://github.com/Firstmeridian/stillonpar/pull/5) 在 `d47c495` 提交的双语指南与四张图。[原始反例](records_ZH.md#rc3-独立复核)与[修正记录](records_ZH.md#rc3-证据修正)分别保留。`e39d975` 的运行代码和测试分别对应 Git 树 `4f656e7cbda6a0a669ab9f1776e9c18c4f2f9f69`（`src`）和 `4d44b87efca432b7592544b363d15ba062008ca4`（`tests`）。请在 PR #4 核对含最终文档的提交、wheel 摘要及六项 Actions 检查。若试过同版本旧构建，请[重新安装](implementation/upgrade_ZH.md)。

## 需要核验的内容

| 工作包 | 复验入口 | 结果覆盖范围 |
|---|---|---|
| 01、10 | [安装 wheel、源码包、只读源码](workflow_ZH.md)与[升级](implementation/upgrade_ZH.md) | Linux CLI、两份 Skill 文件、原始评分、四个历史构建和旧审查账本。追加新事件前请保留副本。 |
| 02 | [时点决议](decisions/0003-cutoff_ZH.md)与[审计](usage_ZH.md) | 1.5 秒提出的获准条款、5 秒答复、6 秒交付，8 秒撤回仍保留交付时条款。顺序未知不能证明撤回已生效。D 和 N 分别检查。 |
| 03 | [比较决议](decisions/0004-comparison_ZH.md)、[复测](probe_ZH.md)和[抽样](sampling_ZH.md) | 事后挑选的基线仅用于描述。先登记方案，另行冻结。把信号关联到交付前，核查首次尝试、评分和确认。 |
| 04、06 | [审查组](panel_ZH.md)和[关联回放](../acceptance/linked/README_ZH.md) | 读取 0500 目录下仅属主可读的 0400 账本。保留异议和暂定结论。独立会话无法证明权限、服务商或工具各自独立。 |
| 05、06 | [证据准备](prepare_ZH.md)、[WSL](implementation/wsl_ZH.md) 和[客户端](integrations_ZH.md) | 只读选定文件。用合成历史测试客户端版本和发现机制。区分真实客户端行为和模拟的模型响应。 |
| 07、08 | [新手入口](getting-started_ZH.md)、[图示](architecture_ZH.md)、[示例](examples_ZH.md)和[报告设置](configuration_ZH.md) | 双语离线 HTML 摘要复用 CLI 判定。复验需另存原始 JSON 和输入。 |
| 09 | [论文](research/paper_ZH.md)、[公开结果](research/results_ZH.md)、[裁决](research/adjudication_ZH.md)和[引文](research/validation_ZH.md) | 回放保留未提速和打平的结果。虚构随访对照不能证明现场预测价值。 |

## 复现与续接

按 [README 分支选择](../README_ZH.md)准备包含历史提交的新完整检出。编辑前记录精确提交号和各树标识。下列步骤使用可写的一次性检出。只有准备工具时需要软件包索引。另需系统 Git、Node.js 和时区数据。浏览器检查与只读源码复验是[工作流](workflow_ZH.md)中的独立步骤。

~~~bash
git status --short --branch
git rev-parse HEAD HEAD:src HEAD:tests
work="$(mktemp -d)"
python3 -m venv "$work/verify"
source "$work/verify/bin/activate"
python -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel build tzdata
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -I -B tools/verify.py
python -I -B tools/upgrade_trial.py
python -m pip install --no-build-isolation --no-deps .
python -m pip check
stillonpar audit --input acceptance/synthetic/evidence.json
python -I -B acceptance/linked/replay.py
python -I -B tools/verify_studies.py
python -I -B tools/rework_trial.py
python -I -B tools/wsl_trial.py --installed > "$work/field.json"
python -I -B tools/wsl_trial.py --check "$work/field.json"
~~~

预期 FIX、RECOVER、NOT_REPRODUCED、PASS 各一项。对 `acceptance/adjudication` 和 `acceptance/rc3-adjudication` 分别单独执行 `python -I tools/verify_studies.py --check-metering DIRECTORY`，预期退出码 **1** 且资格为假。两次对照都没有完整的预算计量。实测修订见[验证日志](records_ZH.md)。代码或数据再变化就要重跑。

### 保留证据

保留首次失败输入和可安全复现的最小样例，记录版本、预期与实测判断。用一次性副本验证改动。保留历史协议、评分版本和原环境以便回退。新账本可能包含旧版无法读取的事件。不要覆盖定制 Skill、执行会话命令或回退被审计项目。

### 尚需补充的证据

- 执行[本地 WSL 目标](implementation/goal_ZH.md)，将获准历史与同范围的真人独立检查比较。经授权回传前只审阅脱敏汇总。
- 只在获准的主机与账号上核验真实模型行为、费用和工具隔离。内部材料保密。真实独立 G2 和原会话在线复核仍需验证。
- [ListCove](research/results_ZH.md) 动态行为保留未验，等待单独授权。还需独立项目家族、无命中批次、未报警样本和完整随访。目前证据支持有人监督的离线试用。稳定发布需另行决定。
