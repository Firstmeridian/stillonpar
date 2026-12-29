# ADR-0001 · StillOnPar 项目命名与定位

[English](0001-name.md) · [文档地图](../index_ZH.md) · [开发记录](../records_ZH.md)

**已决定 · 2026-12-30**

## 名称与含义

正式项目名称为 **StillOnPar**，取代前期研究暂名 Agent Audit。过去的论文和实验保留原题名与版本，便于追溯。新产物使用本决议。

*Still on par* 在这里询问“是否仍然保持着原有水平”。比较对象是有记录、具有可比性的工作表现。即使没有可比基线，仍要独立核查交付是否满足当时有效的要求。

## 正式描述

StillOnPar 是一款用于持续评估和回溯审计 AI 编程智能体的工具。

英文宣传标题为 **Did Your Agent Regress?**，中文宣传标题为 **你的 Agent 真的降智了吗？**

## 项目边界

StillOnPar 是独立、通用的开源项目，首先支持 Codex。核心不依赖特定的智能体、模型或运行框架，便于将来接入其他适配器。

三个研究方向为能力退化检测、历史交付审计、审查者可靠性评估。持续固定任务复测服务于执行者和审查者两类研究。分别记录可观察事实、可能的影响因素和实际模型身份证据，防止把质量变化写成已发生后台路由切换。

## 命名约定

| 用途 | 约定 |
|---|---|
| 正式名称 | StillOnPar |
| 英文宣传标题 | Did Your Agent Regress? |
| 中文宣传标题 | 你的 Agent 真的降智了吗？ |
| GitHub 仓库 | `Firstmeridian/stillonpar` |
| PyPI 发布名 | `stillonpar` |
| Python 导入名 | `stillonpar` |
| CLI 命令 | `stillonpar` |
| Codex Skill | `stillonpar` |
| 环境变量前缀 | `STILLONPAR_` |

公开仓库已建立，主分支为 `main`。初始提交 `dbcd804` 只包含 Apache-2.0 许可证文件（`LICENSE`）。包名、CLI 与 Skill 名称为项目内部约定。PyPI 名称可用性及首次实际发布仍需另行核实。其他实现层命名留到开发阶段。

名称或定位发生变化时，另建后继决议说明原因，并在两份决议中标注承接关系。
