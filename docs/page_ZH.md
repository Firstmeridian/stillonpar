# StillOnPar · Did Your Agent Regress?

[English](page.md) · [项目 Page](https://chatgpt.com/space/page_76b8517fa3c48191b135264d9f16df7d)

## 供 Page 维护者选用的 RC3 增补稿 · 2027-01-02 UTC

[StillOnPar](https://github.com/Firstmeridian/stillonpar/tree/main) 用于持续评估和回溯审计 AI 编程智能体。[0.1.0rc2 基线](https://github.com/Firstmeridian/stillonpar/blob/main/README_ZH.md) 位于 `main`。[0.1.0rc3](https://github.com/Firstmeridian/stillonpar/tree/dev/rc3-evidence-reliability) 是单独提请复核的 Linux 候选版，见 [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4)。两者均未在 PyPI 发布。

智能体的测试通过了，交付的导出器却有问题。你后来撤回了一条要求。交付时究竟满足当时有效的约定吗？

- [Audit](usage_ZH.md) 分开核对自测版本、声明交付和当前证据。经证实发生在交付后的撤回不会抹掉历史失败。若答复时间冲突，另一会话的新增要求须有独立证据证明在先。
- [Probe](probe_ZH.md) 跟踪固定任务。采集前登记比较方案，另行冻结基线。事后挑选的比较只用于探索。
- [三组审查](architecture_ZH.md) 区分内部过程核查、内外独立盲审和裁决。G3 先保存独立判断，再在原会话接收匿名意见和反证。原始意见和更正都保留。

### 试用候选版

使用 Linux 新目录、带 venv 的 Python 3.11+、Bash 和 Git。如果切换分支失败请停止。示例无需账号、模型或个人历史。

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
python -I acceptance/linked/replay.py
~~~

[工作示例](examples_ZH.md)包含中英文离线 HTML 报告。报告和证据请留在本地。只有单独获准的 G2 包可以交给外部审查者。

[公开留出实验](research/results_ZH.md)未见提速，小规模[裁决试验](research/adjudication_ZH.md)与单审打平。真人节时、真实独立服务商和真实 WSL 使用仍需补证。[验证与限制](handoff_ZH.md) · [论文](research/paper_ZH.md) · [Actions](https://github.com/Firstmeridian/stillonpar/actions)

转载时请选用[候选分支](https://github.com/Firstmeridian/stillonpar/tree/dev/rc3-evidence-reliability/docs)中的文件链接。外部 Page 由持有人维护，此文件仅记录建议增补的内容。
