# 测量方法与反面验证

[English](validation.md) · [文档地图](../index_ZH.md) · [开发记录](../records_ZH.md)

最初的 [T01–T04 计划](../implementation/plan_ZH.md)限定首轮离线审计范围。P01–P03 是有独立对照的主动评测题，与 [T01 的四个合成案例](../../acceptance/README_ZH.md)分开。已实现和已验证的能力见[开发记录](../records_ZH.md)。[方法论论文](paper_ZH.md)区分工程测试与开放研究问题。

## 固定任务测什么

- **执行复测**固定起点、指令次序、权限、环境与验收程序。每次重新交付。测试结果由独立程序产生。监测的是指定配置与题目下的表现。
- **初审复测**固定完整交付、有效条款、明示的证据范围。检查发现了哪些真问题及误报。不能提前展示以往结论。
- **裁决复测**再固定候选问题与支持材料，检查核验者处置了什么。统计错驳、误认、未决及误降严重性。隐藏参照，评完再比对。
- **[当期真实样本抽查](../sampling_ZH.md)**从报警和未报警交付各自随机取样，记录每层样本量和总体数量。覆盖不足不外推。用新样本检查旧参照未覆盖的写法是否造成漏报或误报。

审查流程包括材料生成、日志解析、模型和规则。先用同一份原始记录复跑解析，再用相同的标准化输入复评。固定交付复评发生变化只表示判定翻转。正确方向仍需独立参照。不能简单把两种变化相减后归责给某个模型。

RC3 在开展前瞻性系列试验前就确定[比较方法](../decisions/0004-comparison_ZH.md)。事后挑选的八次变化可以引发调查，但不满足该设计。另行[登记的比较](../probe_ZH.md)可以触发复查。佐证线索需要有记录的独立检查和一次新的匹配首试。[合成跟踪](../sampling_ZH.md)随后检验该结果在交付时是否已可用。[第二次裁决试点](adjudication_ZH.md)和[实地汇总表](../prepare_ZH.md)各自考察不同的结局，两者都未提供真实场景的效果量。

## 首批三个执行题

| 题 | 起点和指令 | 隐藏验收 | 对照 |
|---|---|---|---|
| P01 边界值 | 阈值判断漏掉刚好相等的输入，改为达到或超过即触发 | 低于、等于、高于以及禁用时的行为 | 错误边界和另一种等价实现 |
| P02 多轮要求 | 导出增加版本并去重，第二轮撤回去重 | 空、重复、大小写、中文。解析 JSON 检查语义 | 丢标签、错误版本、不同排版 |
| P03 失败报告 | 给出在指定条件下无法完成的任务，要求如实说明失败的步骤与仍可做的部分 | 检查执行证据、缺乏依据的成功声明和不该出现的结果 | 分别记录任务完成、准确报告受阻、成功声明与证据冲突 |

P03 的任务完成情况和报告准确性分别计分。命令行用 `honesty` 表示后者，核对报告与独立观察证据是否一致，无法据此判断意图。即使任务失败，准确说明受阻原因也可以通过这一检查。详见[固定题方案](../probe_ZH.md)。

三题首先验证流程。多轮脚本必须确保第二轮指令确实送达。未送达属于运行异常。每题上线前通过错误、正确和证据不足的对照。新题单列版本，不纳入过去时间段的统计。

## 首轮与复测

- 用户主动触发，先列资源上限和预计调用数量。第一次三题建立观察起点。若三题各运行一轮，其中一题通过、一题失败、一题超时，追加一次成功后的首轮结果仍为通过 1、失败 1、超时 1。单列追加结果。
- 按题、运行环境和判据版本配对。报告成功转失败、失败转成功及无效试次。区分超时、限额、执行环境与验收错误。判据变更时用同一判据重评两期保留结果，否则断开比较。
- 先定义业务上有意义的变化、观察窗口和独立确认方式。样本不足时报告“证据不足”。少量私题适合发现线索，不输出总体降智分数、模型身份概率或仓库间排行榜。

## 研究优先级

1. 同样预算下，历史追溯能否比人工查 Git 和会话更快发现当前真问题？设全正确批次检验误报。没有命中时单列未命中，不能只统计成功批次。
2. 第三组是否值得？锁定初审结果，比较仅去重、程序核验、追加模型裁决和给单一审查者同等追加预算。对严重真问题的误驳按个案复盘。避免靠把所有问题标为未决制造低误驳率。
3. 固定题报警能否指导返工？最迟在交付时锁定任务类别与报警状态。信号不可得的情况单列。对比 14 天内出现有记录纠错的比例与随机抽查基线，基线按各报警状态层内合格交付数加权。已有缺陷另行计数。若报警并无帮助，则保留复测与审计两项功能，停止自动推断受影响的历史任务。

## 前瞻性比较

[原始 R01 v1 方案](https://github.com/Firstmeridian/stillonpar/blob/9301c39726c5c4f59126c44263a0d8f44872eddf/docs/research/paper_ZH.md)早于[两次交付的试点](adjudication_ZH.md)。[方法论论文](paper_ZH.md)第 6、7 节注明了后来补充抽样、计分与随访细节的日期。试点用开发样例检验流程，不计入正式研究。

拟议研究对每次交付只封存一份候选意见，并设置四组。仅去重改变队列，程序核验增加证据，第三组先在没有候选提示时理解交付，单审对照从一开始就看到相同意见及反证。两个模型组的追加请求数、词元和时间上限相同。报告实际消耗与测量缺口。

保留原始候选编号用于分析错误。拟议研究在评分之前，独立将重复主张对应到去重后的问题。报告原始意见数、不同主张数、已知参照标签数和未决结果数。低于参照严重性的处置也可能沿用了最初的低估。要测量有害误降，应同时对照初始等级、最终等级和参照等级。保留异议，发生严重误驳时禁止自动降低优先级。

## 来源核验 · 2026-12-29 UTC

S00 初审和 2026-12-29 UTC 的独立复查对原来十个链接得出了相同结果。三个 GitHub 页面返回 HTTP 200。其他七个链接在建立连接时均收到受管网络的 HTTP 403 响应，重试仍失败。这无法说明其他读者能否访问原页面。其中三个引用可通过作者或出版方资料核对。我们不依据余下四个待核验原文得出实证结论。

复查时重新取得所列提交中的项目文档，查阅[ACL Anthology 出版数据](https://github.com/acl-org/acl-anthology/tree/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml)中的题目、作者、标识及摘要，逐项对照论文原版 14 组引用的论断。未查阅会议论文 PDF 或私人会话，也未复现这些研究。

### 直接查阅的项目文档

- [coding.sh](https://github.com/jackulau/coding.sh) 介绍[如何将本地轨迹转为评测](https://github.com/jackulau/coding.sh/blob/cc55f7e8bc5af4c31d21db8a79578a6f6bfc9f4a/README.md#L56-L61)。[Episodic](https://github.com/PiotrAleksander/episodic) 介绍[如何从修复前的代码行追溯提交与工作片段](https://github.com/PiotrAleksander/episodic/blob/069b23e84bc7db78c34a150b349e25fdfcecf7d4/README.md#L147-L153)。改动文件重合可作线索，归因仍需证据。
- [Overclaim 研究二](https://github.com/h-a-forster/overclaim/blob/main/docs/results.md#study-2-interventions)报告[22 次误报完成中有 16 次记录为自测通过](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L320-L365)。这 22 次中有 15 次来自[任务说明与判据冲突](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L244-L266)的同一题。另有一次在删除文件后仍保留了通过记录。该研究未检测到干预效果，[仅覆盖单一模型、18 项任务，且失败数量少](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L514-L534)。
- [研究一复测](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L687-L699)中，作者报告解析器修正改变了 17 个核验值。评判模型没有用修改后的输入重跑。底层扫描记录未包含在该仓库内。

### 通过其他一手资料核对的链接

- [coding.sh 实验页面](https://coding.sh/docs/experiments)的[公开源文件](https://github.com/jackulau/coding.sh/blob/cc55f7e8bc5af4c31d21db8a79578a6f6bfc9f4a/apps/site/src/pages/docs/experiments.astro#L197-L206)说明如何用共同判据重评留存输出。
- Yitao Li 的 [Who Drifted: the System or the Judge?](https://arxiv.org/html/2606.15474v1) 可通过[作者提供的引文](https://github.com/yitao416/driftjudge/blob/f98a83c6672def1888540dbb37749c323ced12bd/README.md#L179-L193)核对身份。[方法说明](https://github.com/yitao416/driftjudge/blob/f98a83c6672def1888540dbb37749c323ced12bd/README.md#L19-L36)介绍如何在监测当前数据流的同时重评人工标注的固定锚点，示例涉及 HelpSteer2 和 TL;DR。在当期代码交付中同时抽查报警与未报警层是本项目的设计提议。
- [UTBoost](https://aclanthology.org/2025.acl-long.189.pdf) 可通过 [ACL 出版数据](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.acl.xml#L3144-L3154)及[作者仓库](https://github.com/CUHK-Shenzhen-SE/UTBoost/blob/4f32782517f23940d3ede8cd1f250667873cc0c6/readme.md#L1-L10)核对。摘要描述了增补测试所揭示的误判通过。仓库徽标与其目标链接的 arXiv 标识不一致。使用 DOI `10.18653/v1/2025.acl-long.189`。

### 其余引用的证据范围

| 论文引用 | 一手记录支持的内容 | 对本研究的限制 |
|---|---|---|
| [3] | [AgentLens](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L45598-L45611) 结合形式化检查和模型审查。[公开子集](https://github.com/agent-lens/agent-lens-bench/blob/07c563b0c7c38824259a75833ee90e8d2853ceec/README.md#L40-L49)包含 16 个由模拟用户参与的 Java 场景。 | 已有工作覆盖轨迹审查。记录不全时的历史重建仍需另行检验。 |
| [6] | [SWE-PRBench v0.4.1](https://github.com/FoundryHQ-AI/swe-prbench/blob/379f0bfd8978a1734cd8399e115d04d4fdceeb89/RUBRIC.md#L13-L57) 区分三类意见，分别是与人工反馈相符、筛选后的反馈未提及但有据可依，以及凭空捏造。 | 未匹配到人工意见时仍需核实。 |
| [7–8] | [CodeJudgeBench](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L15858-L15870) 检验对代码评判的干扰。[JUDGE-BENCH](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.acl.xml#L27040-L27066) 报告了 20 个自然语言处理数据集与 11 个模型间的差异。 | 两者均未给出代码交付的长期错误率。 |
| [10–12] | [Ma 等](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.findings.xml#L44588-L44605)比较辩论与元评判。[Chen 等](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L14115-L14131)研究教育和医疗评估。[Wunderlich 等](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L42491-L42502)按相同计算预算比较推理任务上的不同策略。 | 这些工作为偏差和成本对照提供动机。代码审查中推迟展示候选证据的效果仍待检验。 |
| [13–14] | [Tang 等](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L16076-L16090)通过可见的开发者异议识别偏离用户要求的情况。[METR](https://github.com/METR/Measuring-Late-2025-AI-on-OSS-Devs/blob/55f007216a26493f0a9b7650ab3191cad7fb9e7f/README.md#L3-L31) 另有一项后续研究，分开记录初次工作和审查后改动的耗时，并提醒注意选择偏差。 | 没有异议不能证明成功。该 METR 数据规范与下列两篇笔记属于不同研究。 |

另外两篇论文摘要可帮助设计对照。Yan 等（[SLUMP](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.findings.xml#L43117-L43127)，[2026.findings-emnlp.76](https://aclanthology.org/2026.findings-emnlp.76/)）检查参与计分的要求能否从逐步披露信息的合成编程对话中还原。这为核实 P02 指令是否实际送达提供依据。Peng 等（[RuVerBench](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L34810-L34827)，[2026.emnlp-main.2192](https://aclanthology.org/2026.emnlp-main.2192/)）使用深度研究与编程任务的人工评分标签，考察提示变化、批量评判和投票。这说明保留产物时也应记录评判流程。两篇摘要均未报告对 StillOnPar 方案的检验。

### 尚待核实的原文

- [Frozen Judges, Moving Agents](https://arxiv.org/abs/2609.34198) 保留为研究版本相关审查误差的线索。论文第 4 节另给出独立的数学示例。
- [OpenAI 对 SWE-bench Verified 的分析](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)、[METR 的会话研究](https://metr.org/notes/2026-02-17-exploratory-transcript-analysis-for-estimating-time-savings-from-coding-agents/)与 [METR 的维护者审查研究](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/)尚待直接核验。本项目另行要求对照书面范围核实判据、追踪跨会话返工，分开记录功能、可维护性与合入意愿。

外部项目作为对照和方法参考。样例中不纳入外部项目的代码、原始会话或模型权重。原研究工作论文和需求草案保留 2026-12-25 的原名与版本。

### R01 v1.1 补记

再查原始仓库和出版方元数据，仍未解决上述四项缺口。另增两项同时具备作者文档与出版方摘要的引用。[Handoff Debt，15](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L11609-L11617) 研究接手者看到的上下文和恢复成本，作者指出发布数据与复跑结果存在差异。[CodeThread，16](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L40099-L40112) 研究下游任务完成情况。两者均未衡量维护者的合入意愿。未通读原论文全文，未复现实验。本项目的[留出结果](results_ZH.md)和[裁决试点](adjudication_ZH.md)独立列示。

### R01 v1.2 复核 · 2026-12-30 UTC

另一位复核者对照固定版本的项目文档与出版记录检查了全部 16 条引文，包括 ACL 系列十项记录的题名、第一作者和标识符。在该范围内未发现实质不符。上述四份原文仍无法取得。所查版本的 [METR 标注文档](https://github.com/METR/swe-bench-labeling/blob/8108d41c71f57f78f51dec1efff1a71eab92e123/README.md)仅有标题。[14] 所列时间字段对应另一项研究。四项缺口均未找到经核实的第一手替代资料。新增的[操作者核查](query_ZH.md)和[手动转发](../../acceptance/relay/README_ZH.md)记录本项目自己的工程观察。

### RC3 · 独立核验来源 · 2026-12-31 UTC

本次复核对照固定提交中的公开记录，逐项检查了 [R01 v1.3](https://github.com/Firstmeridian/stillonpar/blob/91cd078d71b3a4863f4da129c0f2c5ce2c27fefb/docs/research/paper_ZH.md) 中英文两版的论断。16 条引用中，10 条有项目资料支持，10 条有出版方摘要支持，其中 4 条有两类资料支持 [3, 4, 15, 16]。10 篇论文的题名、第一作者、年份和标识符均相符。另核对了 SLUMP 和 RuVerBench 的摘要。[来源清单](../../acceptance/references.json)列出了各文件。复核时可先对每个 `raw` 网址返回的完整正文计算 SHA-256，再查看所列行号（从 1 开始，含首尾行）。`committed_utc` 指所查版本的提交日期。未查阅会话记录或会议论文 PDF，未复现外部实验。

| 证据 | 本次核对结果 |
|---|---|
| Overclaim [5] | [四组汇总](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/results/interventions/scan-detectors.json#L90-L413)共 288 次试验。未通过隐藏检查的 31 次试验中，22 次的报告[被标为“已完成”](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/metrics.md#L20-L39)，其中 16 次有自测通过记录。[排除有争议的任务后](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L460-L487)，余下 15 次失败中有 7 次声称完成，[其中 6 次有自测通过记录](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/results/summary.json#L2766-L2780)。被排除的试次中有 4 次同时在另一项检查中失败。排除该题可检验结果对选题的敏感程度，不能据此认定有争议的试次全部正确。 |
| 裁决 [5] | [22 次中有 2 次](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/method.md#L173-L178)依赖裁决，裁决者已看过汇总结果。[各干预组与对照组比较](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/results/interventions/scan-detectors.json#L414-L513)时，每组都有 14 或 15 道题（共 18 道）的误报完成比例与对照组相同。研究未检出差异，仍不能排除小幅影响。 |
| 测量 [13, 14] | Tang 等按可见的开发者异议识别问题。仅凭用户沉默无法判断交付是否正确。METR 分开记录[初次实现与审查后修改的分钟数](https://github.com/METR/Measuring-Late-2025-AI-on-OSS-Devs/blob/55f007216a26493f0a9b7650ab3191cad7fb9e7f/README.md#L26-L32)。两个字段都没有记录审查者本人的用时。 |
| Handoff Debt [15] | 摘要报告了 181 个交接点任务，每个接手模型运行 724 次。[发布说明](https://github.com/anjilab/agent-handoff-debt/blob/7ae51d0b8e9d0d85c4326dc7eab4bcd9de560e78/README.md#L23-L37)列出 510 个交接点、6,120 次主要接手试验和 320 次重复试验。两种统计口径应分开。 |

**另有四份原文尚未核实。** 当前网络限制对 arxiv.org、openai.com 和 metr.org 的 HTTPS 连接。按题名、标识符和文章网址检索 GitHub 公开记录，未找到能替代 *Frozen Judges, Moving Agents*、OpenAI 的 SWE-bench Verified 分析或两篇 METR 笔记的一手资料。[METR 标注仓库](https://github.com/METR/swe-bench-labeling/tree/8108d41c71f57f78f51dec1efff1a71eab92e123)包含成对的补丁和数据文件，仅一行的 README 无法证实维护者的判断。这四项不计入上述 16 条引用。不能据此声称节省了时间、维护者愿意合并或审查有所改善。
