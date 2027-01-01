# 文档地图

[English](index.md) · [StillOnPar](../README_ZH.md)

先读[首次使用](getting-started_ZH.md)、[示例与命令索引](examples_ZH.md)、[配置](configuration_ZH.md)和[架构](architecture_ZH.md)。独立复核可用 [WSL 指南](implementation/wsl_ZH.md)和[审计复验](implementation/goal_ZH.md)。范围见[候选版计划](implementation/plan_ZH.md)。

当前候选版的范围、证据和恢复入口见[交接](handoff_ZH.md)。外部 Page 由项目所有者维护。[可选的双语补充稿](page_ZH.md)介绍供复核的 RC3。

## 需要查阅和更新的文档

| 需要回答的问题 | 主记录 | 何时更新 |
|---|---|---|
| 如何运行审计和解读结果？ | [使用说明](usage_ZH.md) · [示例报告](../acceptance/example.txt) | 输入、命令选项、输出或限制变化 |
| 如何从保存的历史开始？ | [证据准备](prepare_ZH.md) | 来源支持、核准、Git 选择或观察值导入变化 |
| 怎样测量退化？ | [固定复测](probe_ZH.md) · [抽样与随访](sampling_ZH.md) | 任务、基线、比较、评分或抽样规则变化 |
| 怎样邀请或评估审查者？ | [审查流程](panel_ZH.md) · [Skill 与适配器](integrations_ZH.md) | 材料、权限、职责、异议或兼容性变化 |
| 项目叫什么？ | [命名决议](decisions/0001-name_ZH.md) | 决议变化时新建后继决议，并标注承接关系 |
| 做什么，怎样验收？ | [产品需求](spec_ZH.md) | 产品范围、约束、验收条件变化 |
| 证据如何解释？ | [证据与架构](evidence_ZH.md) · [版本绑定](decisions/0002-candidate_ZH.md) · [交付时点](decisions/0003-cutoff_ZH.md) · [比较计划](decisions/0004-comparison_ZH.md) | 格式、状态、判据、权限或适配行为变化 |
| 开发顺序和投入如何安排？ | [开发计划](implementation/plan_ZH.md) | 调整依赖、取舍、估算或里程碑 |
| 怎样准备本地仓库？ | [WSL Ubuntu 环境准备](implementation/wsl_ZH.md) | 前置条件、准备命令或本地检查变化 |
| 怎样独立复验候选版？ | [Codex CLI 目标](implementation/goal_ZH.md) | 目标范围、任务顺序、必需的检查或停止条件变化 |
| T01 具体要做什么？ | [第一项任务](implementation/first-task_ZH.md) | 首项变更或验收完成。保留原始目标 |
| 如何开发和交接？ | [工作流](workflow_ZH.md) · [开发约束译本](../AGENTS_ZH.md) | 工作习惯或硬约束变化 |
| 任务真实进度与问题在哪里？ | [开发记录](records_ZH.md) | 每次交接、缺陷、争议与验证结果 |
| 如何判断研究有用？ | [研究与验证](research/validation_ZH.md) · [样例](../acceptance/README_ZH.md) | 假设、对照、题库或测量口径变化 |
| 用户可见什么？ | [项目说明](../README_ZH.md) · [更新日志](../CHANGELOG_ZH.md) | 可用行为及实际发布发生变化 |

## 双语同步

同一主题只维护一份主记录，分中英文两版。每个英文 `*.md` 文件都配有简体中文 `*_ZH.md` 文件。两版互相链接，相关文档优先链接到同一语言的版本。两版同步更新，确保样例、状态、命令和证据一致。项目根目录的 [AGENTS.md](../AGENTS.md) 是唯一生效的指令文件，[中文译本](../AGENTS_ZH.md)供查阅。

项目 Page 用于双语浏览、查看示例和讨论，仓库文档保留与代码版本一起核验的细节。

代码位于 [src/stillonpar](../src/stillonpar/)，另有[打包配置](../pyproject.toml)、[测试](../tests/)和 [wheel 验证脚本](../tools/verify.py)。wheel 包含 [Codex Skill](integrations_ZH.md)。替换安装前请核对[升级行为](implementation/upgrade_ZH.md)。

## 研究初稿

[方法论文](research/paper_ZH.md)定义实验单元、错误成本及候选意见裁决对照，明确区分证据截止点与后续计划。

请结合[裁决试验](research/adjudication_ZH.md)、[预先登记的留出方案](research/holdout_ZH.md)和[结果](research/results_ZH.md)阅读。保留的首次测量和后续重放回答不同问题。
