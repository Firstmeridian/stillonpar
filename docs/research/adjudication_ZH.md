# 审查者能否增加证据？两项交付的可行性试验

[English](adjudication.md) · [方法论文第 6 节](paper_ZH.md) · [审查流程](../panel_ZH.md)

本试验用两份原创 Python 短例演练四臂方案。它能暴露比较流程失效或有害裁决，无法证明方法有效、审查者独立、人类表现或留出仓库上的效果。案例和声明的标签均属开发材料。无需服务商凭据。[试验工具](../../tools/adjudication_trial.py)不调用模型，也不执行所给代码。

## 冻结设计

[清单](../../acceptance/adjudication/plan.json)绑定评分工具、两份交付、预先编写的匿名候选、独立合成观察、单独的参照映射和全部八份提示正文。规范化方案摘要为 `e20f0647db70e7a2caeba961a917cde35a128b619c639ab899d77b5ecc03d1f2`。工具对按键排序的紧凑 JSON 计算 SHA-256，脚本按原始字节计算。改动脚本、案例、标签或提示时，应另设有日期的试验版本。复验请使用冻结版本的干净检出。

| 试验臂 | 信息与操作 |
|---|---|
| D | 每项交付中按条款、测试与字段完全一致进行分组。保留全部原始 ID。所有真伪判断均暂缓。 |
| P | 对照[观察值](../../acceptance/adjudication/checks.json)逐项检查违反要求的指控。版本、规则、条款、测试和字段均须精确匹配且唯一。带类型的 JSON 相等则驳回该指控，不同则按提议严重性确认，其他情况保留未决。 |
| G3 | 首轮只看要求与交付。封存笔记后才展示匿名清单和观察值。在原会话中完成最终判断。 |
| S | 一名独立审查者在两轮中均能看到同一份候选清单与观察值。第一轮同样只提交笔记。 |

[案例集](../../acceptance/adjudication/subjects.json)涵盖库存调拨和公告板。程序观察与参照裁决分开编写，模拟导入的检查结果。程序臂只比较所给值，不能代为验证采集过程。[协调人参照](../../acceptance/adjudication/reference.json)合并重复指控，列出两项真实问题、三项错误指控、一项未知和一项初审候选集漏掉的问题。这些是作者设置的对照，没有独立人类评分。

使用种子 `20261229`，将种子、交付标记和 ID 拼接后按其哈希值排序，以固定候选顺序。类似地对种子、交付标记和试验臂排序，决定每份交付首先运行哪个模型臂。依次运行 A-G3、A-S、B-S、B-G3。A 和 B 的题材均不同于 P01–P03。即使审查者在笔记中发现其他问题，也不能改动初始候选清单。

## 运行或复验

在仓库根目录为已保留的回复计分，或新建一次试验。空运行也会记录两个模型臂缺席。

```sh
python3 tools/adjudication_trial.py score acceptance/adjudication
work="$(mktemp -d)"
run="$work/study"
python3 tools/adjudication_trial.py prepare "$run"
cat "$run/prompts/A-G3-1.json"
```

每次试验使用新的会话，隔离仓库、文件、工具、先前审查和答案。仅发送所打印的 JSON。协调人保管其他材料，把未经修改的回复保存为本地文件，例如 `$work/first.txt`。两个模型臂使用相同的声明模型与设置。已知用量时如实填写。以下示例假定操作人已设置 `MODEL`、`SETTINGS`、`SECONDS1` 和 `SECONDS2`。模型标签缺失时填 `unknown`，可选数值未测量时省略对应参数。

```sh
python3 tools/adjudication_trial.py record "$run" A-G3 1 --session stock-g \
  --model "$MODEL" --settings "$SETTINGS" --elapsed "$SECONDS1" < "$work/first.txt"
cat "$run/prompts/A-G3-2.json"
# 第二份 JSON 发给原审查者，回复原样保存为 second.txt。
python3 tools/adjudication_trial.py record "$run" A-G3 2 --session stock-g \
  --model "$MODEL" --settings "$SETTINGS" --elapsed "$SECONDS2" < "$work/second.txt"
python3 tools/adjudication_trial.py score "$run" > "$work/report.json"
```

其余试验使用各自的会话别名重复上述步骤。第一轮返回包 ID 和引用交付行号的简短笔记。第二轮返回本轮 ID，按每条原始候选给出 ID、判断、来源和理由。提示中给出确切的紧凑 JSON 格式。L/M/H/K 分别表示以低、中、高、极高严重性确认。X 表示驳回，? 表示请求证据，! 表示冲突。驳回和降级须有反证。评分器检查来源 ID 与至少五个字符的非空理由。请独立阅读理由并核查相关性。文本检查无法证明推理正确。

每份交付的每个模型臂最多两次请求，共计 24,000 个输入 token（计入复用上下文）、4,000 个输出 token 和 600 秒。逐次记录调用。测得时使用 `--input-tokens`、`--output-tokens`、`--elapsed`（秒）、`--review-minutes` 和 `--charge-usd`。另记准备时间。调用失败用 `--status timeout`、`declined` 或 `error`，违反工具限制时加 `--tools-used`。通过标准输入提供原始回复，无回复时用 `</dev/null`。不得用重试结果替代。

每条回执在 `responses/` 中新建文件。回执绑定提示、首次原始回复、测量值和适用的前一条回执。初始回复通过校验后才会生成第二份提示文件。保留整个运行目录，另记传递或隔离偏差。仅可复制经检查的合成回执用于公开复验。摘要核查内容一致性，不认证身份，也不能证明审查者实际看到了什么。

## 解读结果

冻结的对照包含七条候选记录和六项独立主张。D 给出六项待处理内容，没有误合并，六项均暂缓。P 确认一项真实问题、驳回两项错误指控，暂缓三项（含未知项）。其 Q 为 3/5。这些是可确定复现的合成结果。服务商与人类的准确性需另外评估。

- `q` 以**所有**已知主张为分母，统计正确确认与驳回。`coverage` 用同一分母统计已判断的已知主张。若无已判断项，`conditional_error` 为 null。`q_bounds` 将已判断的未知项先全部计错、再全部计对，合并时分母始终包含全部六项。
- 重复意见裁决不一致、缺答、理由无效、补证请求或规则冲突都算未决。缺失回复、复用会话、条件变化、使用工具及已观察到超预算均不得分。`missing_rows` 和 `unsupported` 按原始条数统计。真伪与严重性指标按独立参照单元统计。`missed` 包含未被确认的真实主张。`missed_by_initial` 另计没有候选的已知问题。
- 严重问题误驳与严重性低估分开统计。误降要求初始最高严重性达到或超过参照，最终却低于参照。每例都应复盘。禁止自动降低优先级。
- `matched_metering` 要求回复完整、已知的模型与设置标签一致、token 数和时间均有测量。它无法核实来源或实际隔离。缺失的测量保留 null。没有独立计量时，只报告描述性发现。即使本试验数据完整，也不能用于论文的验证性检验。

用 `python3 -m unittest discover -s tests -p test_adjudication_trial.py -v` 检查材料隔离、过期观察、缺席、错误回复、严重性变化、时长、token 限额与复验完整性。
