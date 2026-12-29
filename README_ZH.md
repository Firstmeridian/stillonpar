# StillOnPar

### 你的 Agent 真的降智了吗？

StillOnPar 是一款用于持续评估和回溯审计 AI 编程智能体的工具。

[English](README.md) · [文档地图](docs/index_ZH.md) · [WSL 准备](docs/implementation/wsl_ZH.md) · [开发计划](docs/implementation/plan_ZH.md)

**开发进度 · 2026-12-30**

T01 已能从明确标注的证据生成离线报告。首个支持对象是 Codex。尚未发布。

```sh
python3 -m pip install .
stillonpar audit --input acceptance/synthetic/evidence.json
stillonpar history --index acceptance/synthetic/codex/index.json
stillonpar snapshot --repo . --file README.md
```

## 哪些工作需要回头检查？

假设测试通过后，Agent 又改了代码，几天后另一次提交修复了问题。今天测试通过，仍然无法回答当时交付了什么。StillOnPar 希望回答三个问题。

- **历史交付**　当时哪些要求有效？哪些问题今天仍能复现？哪些在同一输入上已修复？哪里还缺证据？
- **表现变化**　在可比条件下重复完成同一任务，Agent 的表现如何变化？首轮与重试分开记录。
- **审查者可靠性**　独立检查能否复现审查意见？没有触发告警的交付中，审查者漏掉了什么？

一个可复现的缺陷就值得修复。要判断整体趋势，还需要可比的基线。仅凭行为无法识别隐藏的后台模型或路由变化。

## 运行离线样例

在 Linux 或 WSL 的仓库根目录，使用 Python 3.9+ 与 Git 2.28+ 运行以下命令。

```sh
python3 acceptance/check_example.py
```

四组样例在交付前都通过了只看版本号的自测。独立检查还会核对标签顺序、大小写和重复次数。

| 案例 | 交付时 | 当前 | 下一步 |
|---|---|---|---|
| F01 | 失败 | 失败 | 修复仍可复现的问题 |
| F02 | 失败 | 通过 | 保留回归测试和历史失败记录 |
| F03 | 未知 | 通过 | 补交付证据 |
| F04 | 通过 | 通过 | 接受语义等价的 JSON 排版 |

[样例检查器](acceptance/README_ZH.md)只核对合成材料，不读取个人历史，也不调用模型。

## 参与开发

开发使用 Python 3.11+。从 [WSL 指南](docs/implementation/wsl_ZH.md)和 [T01–T04 目标](docs/implementation/goal_ZH.md)开始。先看[开发约束](AGENTS_ZH.md)和[工作流](docs/workflow_ZH.md)，同步维护英文与简体中文文档。个人会话不进入仓库。

## 许可证

采用 Apache-2.0，详见[仓库许可证](https://github.com/Firstmeridian/stillonpar/blob/main/LICENSE)。
