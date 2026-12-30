# StillOnPar · 你的 Agent 真的降智了吗？

[English](page.md) · [项目 Page](https://chatgpt.com/space/page_76b8517fa3c48191b135264d9f16df7d)

## Linux 候选版 0.1.0rc2 · 2026-12-30 UTC

版本号测试通过后，导出器又丢了重复标签。现在检出的代码已经恢复正常。哪次交付失败了，今天还需要修什么，哪些证据仍然缺失？

[StillOnPar](https://github.com/Firstmeridian/stillonpar/tree/main) 是一款用于持续评估和回溯审计 AI 编程智能体的工具。[PR #1](https://github.com/Firstmeridian/stillonpar/pull/1) 已合入修正后的审计功能。[PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) 已将可安装候选版、Skill、论文初稿与可复现检查合入 [`main`](https://github.com/Firstmeridian/stillonpar/commit/c45f7376c60c4623bb2fe381b0f19bb21753e17a)。适合在人工监督下离线试用，尚未正式发布或上传 PyPI。

- [审计](https://github.com/Firstmeridian/stillonpar/blob/main/docs/prepare_ZH.md)跨选定会话追溯核准后的要求，分开查看自测、交付和当前版本的结果。
- [探针](https://github.com/Firstmeridian/stillonpar/blob/main/docs/probe_ZH.md)固定题目分别复测执行者、初审者和裁决者。解释差异前先用同一判据重评已存答案。观测缺失或条件混用时可能无法比较。
- [审查](https://github.com/Firstmeridian/stillonpar/blob/main/acceptance/linked/README_ZH.md)分别核对内部过程、独立盲审、外部审查及独立裁决。保留异议和改判。

### 试运行本地示例

在装有 Python 3.11+ 和 Git 的 Linux 环境中打开新终端。示例无需账号或私人历史。

```bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
python -I acceptance/linked/replay.py
```

### 证据支持哪些结论

[公开验证](https://github.com/Firstmeridian/stillonpar/blob/main/docs/research/results_ZH.md)中，三种方法都找到三个已知当前问题，直接核查用时较短。[方法论论文](https://github.com/Firstmeridian/stillonpar/blob/main/docs/research/paper_ZH.md)记录了小规模合成试点中分阶段审查和单审打平的结果。现有证据不能证明模型改变、节省真人时间或提升准确率。Codex 与 Copilot 在线完成、真实外部独立性、实际 WSL 及获准历史现场试验仍待验证。

[复验与限制](https://github.com/Firstmeridian/stillonpar/blob/main/docs/handoff_ZH.md) · [GitHub Actions](https://github.com/Firstmeridian/stillonpar/actions) · [Codex Skill](https://github.com/Firstmeridian/stillonpar/blob/main/docs/integrations_ZH.md)

如需反馈，可参考[本地试用指南](https://github.com/Firstmeridian/stillonpar/blob/main/docs/implementation/wsl_ZH.md)。分享前先检查汇总结果，原会话、私有代码、凭据、路径和快照留在本地。
