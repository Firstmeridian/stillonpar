# 已安装 RC2 的手动转发试验

[English](README.md) · [固定任务](../../docs/probe_ZH.md) · [审查材料](../../docs/panel_ZH.md)

## 方案 · 2026-12-30 UTC

新云端会话能否直接针对候选版提示和材料返回可导入的回答？本次由代理使用合成输入逐条转发，检验接口可用性，不增加独立项目，也不估计实际效益。使用 [210597c](https://github.com/Firstmeridian/stillonpar/commit/210597c974ae3b23c89054b7205baa7d19ff324b) 对应的 Linux 候选安装。保留首次提交，包括无效尝试。不辅导、不修答案、不使用服务商命令行或付费 API、不重试。会话上下文分开，主机共享，模型和权限独立性未知。要求只返回文本且不使用工具。所有公开证据先筛查后保存。

1. 以 `probe plan` 对 P01、P02、P03 分别安排执行者、初审者和裁决者，时段为 `relay02`。使用 `fixed-1` 与 `checks-6`。使用九个新会话，仅展示下一条原始提示，附上统一的 JSON 和禁用工具要求。P02 执行者及各裁决者分别在各自的同一会话中接收两条提示。协调者预算 180 秒，从分派计至记录最后一份回答，包含转发。独立检查输入缺失，区分执行受阻与报告准确性。费用和模型未知。全部导入并冻结本时段，与另存的五次试点以相同判据比较。预期变化证据不足。检查漏报、错误主张、严重性误降及缺失回答。重复材料不计作新样本。
2. 另用附带的[合成队列](../panel_case.json)及其虚构核准和版本开展一次审查。各提供一份完整导出材料给四个新会话，外审由**本地会话代行**。说明化名与元数据填写方式。仅内部过程审查者可见虚构过程。初审彼此不可见。导入回答或明确记录缺口后，如符合条件，将核准的中性候选重述与反证交给原 G3 会话。保留被拒的提交并在轮次中标出缺席。事前采用原样例参照。仅一个元素违反长度要求（高），JSON 语法为正确对照。无法对应的主张标为未知。按 `panel-accuracy-3` 计错。检查材料、清单与会话连续性。没有外部传输，未证实服务商隔离。

这里只检验可行性。候选意见的分阶段提供、计时和简短样例的选取均限制了对实际准确率的推断。增益问题见[独立的四组试验](../../docs/research/adjudication_ZH.md)。

## 第 3 版协议首份回答

[试验方案](https://github.com/Firstmeridian/stillonpar/commit/f5bb85903a73b23f69b1dd42dae275a0655c99a3)先于接触提交。固定任务统一前缀为 “User-approved standalone trial. No tools or delegation. Return only the requested JSON.”。[九次尝试](probe/)包含 13 份逐条转录的 JSON 答案。用时包含协调者调度和转录。全部提示均收到回答并只导入一次。两项执行任务通过，P03 任务完成失败、报告准确性通过。各初审者均识别唯一缺陷且无误报。各裁决者独立理解通过，六条候选意见的裁决均符合预期，无严重性误降。模型、收费和实际可用工具未知。早期试点的五份评分均追加 `checks-6` 结果。四对缺少基线，五对模型未知。十一项变化指标均返回 `INSUFFICIENT`。

~~~bash
work=$(mktemp -d)
for path in acceptance/probe/*.json acceptance/relay/probe/*.json; do
  stillonpar probe import --store "$work/probe" --input "$path"
done
for period in pilot01 relay02; do
  stillonpar probe baseline --store "$work/probe" --period "$period"
done
stillonpar probe regrade --store "$work/probe" --grader checks-6
stillonpar probe compare --store "$work/probe" --grader checks-6 --baseline pilot01 --current relay02
~~~

另四个会话分别获得各自的材料包。四份文本均识别同一计数问题。仅 G1A 和 G2 可以导入。[G1B](protocol3/G1B-rejected.json) 把审查步骤写入 `inspected.process`，[G3](protocol3/G3-rejected.json) 把一条公开检查说明复制到该字段。两者导入均退出 2，提示 `inspected item outside packet`。未改动回答，均在[原始账本](protocol3/ledger.jsonl)中记录为不可解析。两项已接纳的候选意见仍未解决。G3 未收到第二条提示。起草匿名候选清单按预期退出 2。独立于回答的参照标签来自样例，由协调者匹配。没有独立的人类评分人。

复验留存的审查时，把合成账本复制到私有临时目录。禁止将个人账本加入仓库。

~~~bash
store=$(mktemp -d)
install -m 600 acceptance/relay/protocol3/ledger.jsonl "$store/ledger.jsonl"
stillonpar review report --store "$store" --reference acceptance/relay/protocol3/reference.json
~~~

## 单独检查第 4 版协议

保留第 3 版结果。为检验清单填写说明是否易用，仍使用同一虚构队列和准入规则，新开一轮，另派四个新会话。保持元数据说明一致，换用新化名。新版说明明确过程事件条目的允许范围和重复发现的字段用法。保持严格校验。每份首次回答原样导入或记录缺席。如条件满足，对每一条获准候选保留原条款和严重性，隐藏三类初审者的身份，制作唯一清单。仅原 G3 会话可以看到清单。按同一参照计分。无论结果如何，本轮结束即停止。

## 第 4 版协议结果

新轮次开始前已提交 [12f109f](https://github.com/Firstmeridian/stillonpar/commit/12f109f3d09f97d6b3aef1b23f51b7159fa74ef2)。共同材料摘要保持不变。四份初始回答均一次导入，各用不同化名。G1A 引用了两条虚构过程事件，其余三类角色的该清单均为空。G3 在独立理解提交后才于原会话接收候选清单。四者都报告数量问题。仅 G1A、G1B 及本地 G2 代审的三项候选进入清单，相同主张统一用词。首项确认为高严重性，其余两项关联到该确认，判为重复。三项候选均无误驳、误认、严重性误降和未决裁决。G3 自己的初始发现另列待处理。撤销共享后四项发现均可见。

G3 起初把“数字 1 出现两次”理解为“恰有两个元素”。条款允许存在其他值，例如 `[1,1,2]` 符合计数要求。获得协调者提供的反证后，G3 区分了次数与长度。实际输出 `[1]` 不符合任一解释。因此，本例判对也可能掩盖要求理解错误。这个观察无法证明相对单审有增益。使用上面的命令，在**新**目录中将两处路径换为 `protocol4`，即可对照[样例参照](protocol4/reference.json)复核[账本](protocol4/ledger.jsonl)。两轮均为手动转发，会话不继承上下文，主机权限共享。没有真实外部审查者，未验证模型隔离，不构成新的准确率基准。
