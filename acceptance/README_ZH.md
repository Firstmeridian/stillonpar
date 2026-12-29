# StillOnPar 离线验收样例

[English](README.md)

这组材料只校验四个合成案例能否产生约定的观察结果。它不调用 StillOnPar、Codex 或模型，也没有检验产品的需求提取、交付关联或审查能力。

在解压后的项目根目录执行以下命令。需要 Python 3.9+ 和 Git 2.28+，无需额外安装 Python 包。

```sh
python3 acceptance/check_example.py
```

也可从任意目录用脚本的绝对路径运行。程序在系统临时目录为每个案例新建独立 Git 仓库，禁用全局和系统 Git 配置及钩子，只执行随附脚本生成的导出器，退出时清理。无需联网、账号或现有仓库。请勿将它改作运行外部仓库代码的沙箱。

## 如何读结果

`synthetic/input.json` 是人工编写的案例配方，数字指向脚本里的导出器写法。两轮要求按 U1、U2 生效。U2 只撤回去重，因此最终应同时满足整数 `version=1` 和 `tags=["a","a","B"]`。独立检查逐个读取 Git 快照并运行导出器，解析 JSON 后比较版本与完整数组。字段顺序和缩进不影响判定。

B 是任务开始前的版本，缺少版本号。对它运行新条件得到 FAIL 仅说明起点差异。T 是自测时的版本，T_self 只检查版本号。另一次独立检查 T 恰好也通过完整条件。两者都不能证明交付 D 符合要求。N 是当前版本。

| 案例 | 交付 D | 当前 N | 解释 |
| --- | --- | --- | --- |
| F01 | FAIL | FAIL | T 后又加入去重，结果为 `["a","B"]`。N 与 D 同一提交，当前仍失败。 |
| F02 | FAIL | PASS | D 同样丢失重复标签，后续 N 恢复了重复项。该输入已修复，保留历史失败记录。 |
| F03 | UNKNOWN | PASS | 此库只有 B、T、N，没有交付提交或映射。T 与 N 都通过，历史仍未知。 |
| F04 | PASS | PASS | D 交换字段顺序并使用两格缩进。N 与 D 同一提交，语义正确。 |

每行列出阶段、提交短号、独立结果和原始 JSON 的转义表示。所有观察完成后才读取 `expected/observations.json`，一致时末行显示 `4 synthetic cases matched. No product was tested.` 并以 0 退出。结果不符或运行出错均返回非零。

配方是示例数据，未模拟 Codex 原始记录格式。要求由人预先转写为检查条件，未自动解析两轮文本。未来接入产品时只向待测流程提供获准的案例证据，隔离样例生成脚本、检查输入及预期结果。单个输入无法证明所有输入均正确，也无法说明服务能力是否发生变化。

## 提供给第一项产品测试的输入

`synthetic/evidence.json` 含原始 JSON 输出、快照 ID、自测检查范围及按生效顺序转写的条款。它不含历史和当前的验收结论，不依赖已清理的临时仓库。可用 `python3 acceptance/check_example.py --emit-evidence /tmp/stillonpar-example.json` 在一条全新路径复算。已存在的输出文件不会被覆盖。使用其他 Git 对象格式时先对比语义和同一仓库内的版本关系。

给待测程序的输入只有单独拷贝的 evidence.json。预期结果由外部测试驱动读取。产品实现不得导入检查器或根据案例编号、提交号和导出字符串的排版做出判断。

## T02 · 合成的两页 Codex 历史

[样例索引](synthetic/codex/index.json) · [较新的一页](synthetic/codex/page-1.json) · [较早的一页](synthetic/codex/page-2.json)

索引是 StillOnPar 自定义的测试清单。两页都是人工构造的 Codex App Server `thread/turns/list` 返回体，省略 JSON-RPC 外层。两组请求参数和返回体都已按准备环境中 `codex-cli 0.172.0-alpha.2` 生成的 `v2/ThreadTurnsListParams.json` 和 `v2/ThreadTurnsListResponse.json` 通过 Draft 7 结构校验。可用 `codex app-server generate-json-schema --out DIR` 将协议生成到新目录。详见 [App Server 官方文档](https://developers.openai.com/codex/app-server/)。样例没有使用个人数据，也不能证明在线兼容性、特定磁盘日志格式或任意文本语义的支持程度。

按从新到旧顺序读页，再按时间恢复回合顺序，保持回合内条目的原顺序。U1 要求去重，U2 撤回去重。版本号自测之后还有文件变更和完成声明。按 Asia/Taipei 时区，第二个回合从 2026 年 12 月 28 日 23:59:40 跨到 12 月 29 日 00:01:10。仅为测试日期窗口，显式把这次声明的交付时间标注为该回合结束时刻。回合结束本身不能证明发生了交付、对应哪个提交或交付时通过了测试。

分别在临时副本中保留下一页游标却移除较早页、改成摘要视图、重复同一页、加入未知条目。检查缺口提示或去重是否正确。不得执行记录里的命令。到 T04 再单独提供版本映射与独立观察值，不可从样例名称或时间戳臆测。

## T03–T04 · 从 Git 到报告

运行 `python3 acceptance/demo.py NEW_DIRECTORY --language python`，或将语言改为 `javascript`。目录必须尚不存在。脚本仅运行自身生成的合成导出器，并比对 Git 中的源码。五个场景共享同一对合成回合作为模板，分别演示仍失败、当前通过、交付丢失、未交付和语义等价。不能据此统计真实交付的失败率。参见[使用步骤](../docs/usage_ZH.md)和[实际输出](example.txt)。
