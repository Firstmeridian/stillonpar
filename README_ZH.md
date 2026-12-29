# StillOnPar

### 你的 Agent 真的降智了吗？

StillOnPar 是一款用于持续评估和回溯审计 AI 编程智能体的工具。

[English](README.md) · [准备证据](docs/prepare_ZH.md) · [使用指南](docs/usage_ZH.md) · [审查](docs/panel_ZH.md) · [开发文档](docs/index_ZH.md) · [WSL](docs/implementation/wsl_ZH.md) · [更新日志](CHANGELOG_ZH.md)

**离线审计预览 · 0.1.0.dev0 · 尚未发布**

自测通过后，Agent 又修改了导出逻辑，后续提交修复了其中一个问题。现在还有哪些交付需要处理？

StillOnPar 关联人已核准的要求、保存的 Codex 回合、Git 版本和独立收集的观察值，分别检查交付版本 **D** 和复查版本 **N**。缺少交付证据时，早先的自测版本 **T** 和今天的检出内容都不能替代 D。

## 在仓库中试用

开发环境使用 Linux 或 WSL、Python 3.11+ 和 venv。安装时可能需要下载构建工具。CLI 没有第三方运行依赖。第一个例子只需本地 JSON 文件。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar audit --input acceptance/synthetic/evidence.json
```

完整示例需要系统安装的 Git。示例脚本会建立新的临时仓库，只运行自身生成的合成导出代码。审计程序只读取指定证据，不运行被审项目、不回放历史命令、不扫描个人会话、不调用模型。

```bash
work="$(mktemp -d)"
python acceptance/demo.py "$work/example" --language python
cd "$work/example"
stillonpar history --index codex/index.json --links review.json
stillonpar versions --repo repo --input review.json
stillonpar audit --repo repo --index codex/index.json --input review.json \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
cd -
```

| 样例 | 交付 D | 复查 N | 建议 |
|---|---|---|---|
| catalog | 失败 | 失败 | 恢复标签重复项，保持原始顺序 |
| inventory | 未知 | 通过 | 补齐交付时未提交的工作区证据 |
| draft | 未交付 | 不适用 | 单独检查未完成任务 |
| archive | 失败 | 通过 | 保留历史失败及回归用例 |
| newsletter | 通过 | 通过 | 本例接受等价的排版变化 |

查看[实际终端输出](acceptance/example.txt)。追加 `--format json` 可核对逐条结论、证据缺口和映射更正。运行 `stillonpar snapshot --repo . --file README.md` 可只读预览选定文件的未提交状态。

## 可以得出什么结论？

前四个里程碑支持离线审计显式准备的证据。[使用指南](docs/usage_ZH.md)说明分页格式、人工核准、版本映射与支持的判据。缺少观察记录不能证明存在缺陷，个别样例通过也不能证明整体可靠。

用[固定复测](docs/probe_ZH.md)重放五次合成题答复，比较匹配试次。Codex CLI 适配仍为试验性。不提供服务整体估计或后台模型识别。

## 参与开发

阅读 [AGENTS.md](AGENTS.md)（[中文](AGENTS_ZH.md)）与[工作流](docs/workflow_ZH.md)。准备 pip 23+、setuptools 77+、wheel、Git、IANA 时区数据及 Node.js，运行 `python3 tools/verify.py`。该命令会构建并安装干净的本地 wheel，再对安装产物运行测试。每次修改同步维护两种语言。请勿提交个人导出。

[Apache-2.0](LICENSE)
