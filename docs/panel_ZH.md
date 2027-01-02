# 独立审查与裁决

[English](panel.md) · [证据约定](evidence_ZH.md) · [审计](usage_ZH.md) · [研究对照](research/validation_ZH.md)

用 `stillonpar review` 固定一项交付及其有效要求，收集独立意见，再对发现逐项质询。离线命令只生成本地 JSON 文件，不执行被审代码、重放记录中的命令、联系服务商、修改交付或降低其优先级。

## 复现完整示例

安装完成后，在项目根目录执行以下命令。选用检出目录之外的空白私有目录。

```sh
work="$(mktemp -d)"
python3 acceptance/panel_demo.py "$work/run" > "$work/report.json"
stillonpar review report --store "$work/run/store" --reference "$work/run/ref.json"
```

[演示程序](../acceptance/panel_demo.py)提供虚构回复，仅对自带的[合成案例](../acceptance/panel_case.json)自动确认。案例中确实少了一个重复值。外部审查者还误认为数组不能作为合法 JSON。第三组误驳了严重的数量错误，随后维护者提出异议，第三组改判。报告保留两条原始发现、两次驳回、一次异议和一次更正。检查 `dissent`、`reliability.initial.G2.false_alarms` 和 `reliability.adjudication.serious_dismissals`，应各有一项或计数为一。这只验证记录处理，不能估计人类或智能体的准确率。

如需[安装后的端到端回放](../acceptance/linked/README_ZH.md)，运行 `python3 -I acceptance/linked/replay.py`。它会重建一次合成审计，并核验使用该材料的四个独立会话。外部席位由本地会话代行。

## 从核准的审计开始

在[证据准备示例](prepare_ZH.md)第 3 步结束后的临时目录中继续。实际使用时，仅选择获准的输入。以下命令把有效要求和明确指定的**文件内容**复制到新的私有草稿中。使用被审检出之外的 Linux 文件系统。切勿分发这份草稿。

```bash
selection=(--audit ready.json --entry handoff --repo "$repo" --index "$index" --file archive.py)
stillonpar review prepare "${selection[@]}" --out linked.json
```

尚无观察时可以用 `approved.json` 替换 `ready.json`。需有已确认的最终答复、确切的 D 映射、唯一获准的交付 ID，以及没有待定项和冲突的有效要求。版本可以尚未检查。起始版本 B 可以未知。草稿使用更正后的映射和撤回后的要求。不会用 T、N 或当前工作树替代 D。路径按字面选择，重复 `--file` 最多指定 32 个 UTF-8 普通文件，单个文件上限 256 KiB，每个版本合计上限 1 MiB。使用经过验证的快照时，重复 `--snapshot` 指定本地文件，只使用其中工作层的文本。

在本地查看 `linked.json`，保持 `source` 和所有 C、F 别名不变。映射只给操作人使用。`case` 初始没有内部事件，禁止外发，**所有核准项均为 false**。

1. 对照原始证据核验 B、D 内容、有效要求和措辞。为 `needs_wording` 列出的空白条款补写文字。人工判据或识别出敏感值的条款会留空，仍需检查其他内容是否私密或可识别。JSON null 表示该字段必须存在且值为 null。可截取含有非空白字符的原文连续片段缩短文件，缺失的一侧保留 null。修改措辞或节选后，在 `case.limitations` 中追加说明。排除敏感内容。没有能安全表达改动的片段时，停止或使用另行核验的手工案例。
2. 复核可公开的别名、版本、权限和再分发许可。即便只有交付编号和文件内容也可能识别项目。内部过程只补充获准片段。核准后将各条款、文件及案例的 `approved` 设为 true。未单独授权外发时 `allow_external` 保持 false。任何评审包都不带 `source`。
3. 重复选择参数，在本地初始化。保持 `case.rules` 不变。对原来非空且改写过的每条要求，核对含义不变后按实际别名给 `review init` 追加 `--reword C2` 等参数。核对草稿回执、新建回执及后续 `review report` 给操作人显示的 `audit_binding`。各审查者只接收限定范围的材料和本职责的指令。

```bash
store="$work/linked-round"
stillonpar review init "${selection[@]}" --input linked.json --store "$store"
stillonpar review preview --store "$store" --role G1B --format json
```

初始化时重新审计，将固定的所有轮次、核准信息、所选文本、条款覆盖和版本与私有草稿核对。来源绑定标识这些输入，另有材料 ID 覆盖所选公开别名和最终措辞。摘录或改写时，须追加一条独立的限制说明，写清改动。仅改变原说明的大小写、空白或句末标点不够。请人工核对含义。本地绑定能发现意外变化，不能证明作者身份、披露权限或脱敏表述的含义。冻结后仍应保密。没有获准片段时将 G1A 记为缺席。

## 手工选择材料

参照样例新建 `review-case-1` JSON 文件。操作人管理文件与服务权限。原始会话、私人快照和隐藏参照答案留在材料之外。仅操作获准的本地副本。批准前逐项检查代码、要求、路径、检查说明和注释的保密及再分发权限。除非已单独获准向第二组传递材料，否则将 `allow_external` 设为 `false`。

| 字段 | 含义 |
|---|---|
| `delivery`、`version` | 可公开的别名与完整的 40 或 64 位小写 Git 对象 ID，或 `sha256:` 快照 ID。回顾历史交付时，先用 `stillonpar versions` 获得确切的 D，再与被审案例核对。D 缺失时保留未知。程序拒绝全零占位符。 |
| `requirements`、`rules` | 有效要求与裁决规则的版本别名。用 ASCII 字母或数字开头，允许点、连字符和下划线，最多 96 个字符。 |
| `approved`、`clauses` | 仅在人工核对文字后，将案例和每条入选要求的批准字段设为 JSON 布尔值 `true`。为每项有效要求给出 `id` 和脱敏的 `text`，反映修订与撤回。智能体摘要不能代替用户批准。 |
| `files` | 显式给出项目相对文件名 `name`、起始文本 `before`、交付文本 `delivered` 与 `approved`。一侧不可得时用 null，并在 `limitations` 中注明删除、新增或证据丢失。不会按路径读取文件。仅放入人工复核过的片段，并使用稳定别名。 |
| `checks`、`limitations` | 可公开字符串数组，说明获准检查、遗漏条款、上下文缺口、环境差异与删改。检查说明不授予执行权限。 |
| `process` | 仅供内部使用的人工选取片段。每项含别名 `id`、类型 `kind`（`instruction`、`tool`、`claim`、`correction` 或 `context`）、`text` 和明确的 `approved`。没有可用记录时给空数组并记录 G1A 缺席。 |
| `private_markers` | 可选，仅保存在本地的独特合成排除标记列表。公共材料、候选复述和盲审回复若命中标记，会被阻止，匹配不区分大小写。对已受污染的审查，记录错误并调查原因。严禁填入真实凭据。 |

交付 ID 由操作人提供。审查包绑定声明版本和实际脱敏内容，不能证明片段确实来自该版本。应先核验原文件并私下保存来源映射。条款、文件、许可、规则或脱敏内容发生变化时，新建一轮，保留原轮次以便比较。

协调程序检查公共材料、匿名复述和盲审回复中是否有照搬的过程片段或排除标记，还会统一大小写、字符宽度和空白后再比对。较短的过程片段可能只有占据整个字段时才能识别。请使用独特的合成标记并人工核查预览内容。改写、翻译或摘抄部分原文都可能漏检。

## 分别收集四份初始回复

| 职责 | 可见内容 | 必填信息 |
|---|---|---|
| G1A | 获准的过程片段与公共材料，仅限内部 | 核查声明、指令、工具和更正。为每条已查要求在 `process_checks` 中列出已读事件 ID、状态与理由。状态用 `supported`、`contradicted`、`conflict` 或 `uncovered`。 |
| G1B | 仅公共材料，内部盲审 | 依据有效要求检查起始状态与交付。 |
| G2 | 同一份公共材料，外部盲审 | 记录独立发现与实际检查范围。只有这个包可交给外部。 |
| G3 | 仅公共材料，首次独立理解 | 在看到其他意见前，为每项已查要求填写 `understanding` 中的独立理解和观察。保留自行发现的其他问题。 |

所有审查者都不应访问记录目录、操作人报告、其他回复、答案、未来修复或原始仓库。为每位初审者提供单独会话，且只能访问本人的包。使用独立权限边界，检查文件、网络、记忆、工具和继承的指令。仅新开进程不足以证明盲审成立。无法限制访问时，将包留在本地，改用人工审查或记录缺席。

```sh
store="$work/review"
stillonpar review init --store "$store" --input "$work/case.json"
stillonpar review preview --store "$store" --role G1B --format json
# 检查每个字段，再粘贴本次预览明确给出的 ID。
stillonpar review export --store "$store" --role G1B --confirm "$ID" --out "$work/G1B.json"
```

对其他获准职责重复预览和导出。导出只写入新的私有文件，不发送任何内容。使用支持属主权限与文件锁的本地私有文件系统，例如 WSL 中 Linux 用户主目录所在的文件系统。G1A 始终限内部使用。G2 外发包包括有效要求、获准的代码和明确的限制。不得发送包所在的整个目录。

审查者仅返回包中的 `response` 对象，保存为单独的 JSON 文件。保持 `format`、`packet` 和 `role` 不变。填写唯一会话别名、服务商、声明模型和工具。模型或工具信息缺失时用 `unknown`。分别为上下文、权限、模型和工具填写 `isolated`、`shared` 或 `unknown`。拒绝复用初审会话别名或盲审时明确共用上下文。模型或工具标签相同会在 `comparisons` 中列出。标签不同不能证明独立。程序只能核查本地流程次序和材料清单。

`inspected` 是清单，只保留材料列出的已查编号和文件名。G1A 在 `inspected.process` 中列出已查阅的事件编号。其他所有角色均保持 `inspected.process` 为 `[]`，包括 G3-check。审查方法填写在 `summary` 中。[试验记录](../acceptance/relay/README_ZH.md)展示了发现正确但无法接纳的原因。

为每个初审会话使用不同的 ASCII 别名。新导入的回复不得使用 `N.A.`、`not_available`、`not_collected`、`NIL`、全零 UUID 等占位符。比较时忽略大小写，同一 UUID 的紧凑写法和带连字符的写法代表同一会话。普通别名中的标点仍有区分作用。

比较服务商、模型和工具时，`comparisons` 忽略大小写和首尾空白。`unknown`、`N/A`、`未知` 等缺失值的比较结果为 `unknown`。确实没有使用工具时，将 `tools` 填为 `none`。模型填为 `none` 时仍视为未知。报告保留原始回复及其摘要。

只有检查完整份清单，且已对每个文件逐条核查所有要求，才使用 `complete`。否则将 `status` 设为 `partial`，从 `inspected` 与对应逐条记录中移除未检查项。填写非空的 `summary`。

部分检查时，加上 `inspected.pairs`，列出对各文件实际检查的条款，包括没有发现问题的组合。以下示例只对 `queue.py` 检查长度，只对 `output.py` 检查格式，两项检查均不覆盖另一个文件。

```json
{"clauses":["length","format"],"files":["queue.py","output.py"],"process":[],
 "pairs":[{"clause":"length","file":"queue.py"},{"clause":"format","file":"output.py"}]}
```

每个组合只列一次，条款和文件均须在已检查清单内。空数组表示未检查任何代码组合。若提供组合清单，所有发现及 G3 的确认、驳回和重复裁决都必须限于列出的组合。候选未经检查时，应请求补证或说明冲突。

每条发现须指明清单内的条款、文件、严重性（`low`、`medium`、`high` 或 `critical`）、主张、证据和复现步骤。以下是 `findings` 中的一条。

```json
{"clause":"length","file":"queue.py","severity":"high","claim":"Second copy missing","evidence":"Array has length one","reproduce":"Count elements in the emitted array"}
```

```sh
stillonpar review import --store "$store" --input "$work/G1B-result.json"
# 仅在该职责无法回应时使用。
stillonpar review absent --store "$store" --role G2 --status declined --reason "No authorized transfer"
stillonpar review report --store "$store" --format json
```

每个职责只接受一次原始回复或明确缺席记录。缺席状态可选 `absent`、`declined`、`timeout`、`error` 或 `unparseable`。格式错误的输入会被拒绝，另行记录其状态。尚未填写时显示 `missing`。上述情形均不能表示通过。重试请新建轮次。操作人可随时查看私有报告。文本报告列出 G1A 的过程核查、理由与引用事件，以及 G3 的初始理解与观察。

即使没有参照，`coverage` 也会按职责列出公共条款与文件组合的已查数 `checked_pairs` 和总数 `total_pairs`。没有回复或明确缺席时，覆盖信息为 null。按完整检查或明确列出的组合计算时，`basis` 分别为 `complete` 或 `declared_pairs`。部分检查未列出组合时，只统计有发现（`findings_only`）或有实质性复核裁决（`decisions_only`）的不同组合。仅请求补证或声明冲突不足以证明已检查。请一并查看四个维度的隔离声明。

## 质询发现

先收集 G1A、G1B 和 G2 的回复或明确缺席记录，并完成 G3 的独立理解。如果初审没有候选意见，注明复核不可用及原因。G3 独立发现的问题单独保留。仅涉及过程的观察留在 G1A 的过程核查中，不纳入代码候选清单。

在私有报告中查看 `followup.stage`。若为 `blocked`，可查看受阻原因。若为 `ready_for_slate`，可以起草复述。若为 `issued`，应在 G3 原会话中使用已冻结的复核包。若为 `recorded`，请到 `roles.G3-check` 查看保存的回复或缺席情况。`candidate_count` 不含 G3 自行发现的问题，后者另计入 `independent_count`。已记录回复的轮次仍可能有待解决的问题。

```sh
stillonpar review draft --store "$store" --kind slate --out "$work/slate.json"
# 编辑私有草稿，再检查第三组复核材料。
stillonpar review preview --store "$store" --role G3-check --slate "$work/slate.json"
stillonpar review export --store "$store" --role G3-check --slate "$work/slate.json" \
  --confirm "$FOLLOWUP_ID" --out "$work/G3-check.json"
stillonpar review import --store "$store" --input "$work/G3-check-result.json"
```

草稿只有匿名 ID 和空白字段。按 ID 在本地报告中匹配原意见。用 `claim`、`evidence` 和 `reproduce` 中性复述全部候选。把可用反证以字符串列表填入 `counterevidence`。移除角色名称、私人引文及可识别身份的元数据。程序会检查这四个字段中的会话别名，包括 UUID 的紧凑、带连字符、带花括号和 URN 写法，均不区分大小写。

核对语义后逐条将 `approved` 设为 true。只要一项无法脱敏，就不能导出这份清单。复核包从原始记录继承各条款、文件和严重性。导出后复述内容冻结。仅在 G3 已完成独立理解的原会话中继续复核，会话别名、服务商、模型和工具均须与首次回复完全一致。

每个候选返回一条裁决。确认用 `confirm` 并给出严重性，驳回用 `dismiss`，重复用 `duplicate` 并通过 `duplicate_of` 指向同条款下已确认的候选，需补证用 `request`，规则不兼容用 `conflict`。说明理由并引用证据。驳回与降级均须明确提供反证，包括通过重复链接导致的降级。严重性或重复链接不适用时填 null。补证和冲突可将证据留空。票数不影响结论。

将后续核查、异议和更正单独追加。演示会生成完整的 `appeal.json` 示例。用自己的报告中的材料摘要和候选 ID 替换示例值。

```json
{"format":"review-note-1","author":"owner","material":"sha256:REPLACE","decision":{"id":"REPLACE","outcome":"confirm","severity":"high","reason":"The current clause overrides the earlier draft","evidence":"Two required, one returned","counterevidence":["Earlier draft used one"],"duplicate_of":null}}
```

```sh
stillonpar review append --store "$store" --input "$work/appeal.json"
stillonpar review report --store "$store" --format json
stillonpar review revoke --store "$store"
```

第三组更正时，同样使用追加命令，输入 `review-amendment-1` 对象。复制本地意见格式，更改格式标识，将 `author` 设为已准备的会话别名。从首次 G3-check 回复复制 `packet`，再将 `latest_adjudication` 中该候选的摘要填入 `supersedes`。演示会生成 `G3-correction.json`。一般意见不能修改这条明确绑定的第三组记录。首次裁决仍然作为可靠性统计依据。第三组用绑定的更正回答自己之前的补证请求时，原请求保留在历史记录中，不再计为反对意见。其他人提出的质疑、不相容的判定和历史证据缺口仍然保留。

更正不能扩大已封存的复核范围。确认、驳回和重复链接两端都必须在原检查范围内。部分复核没有明确列出组合时，仅实质性处置可说明检查过相应组合。请求补证或声明冲突不足以确定覆盖范围。新增检查材料请另开一轮或单独保留本地意见。旧记录中越过检查范围的更正仍然可见，标有 `legacy_gaps`，需要人工复核。

追加意见若低于此前的最高严重性，须提供反证，包括重复项从已确认发现继承的严重性。G3 更正中的重复链接只能指向冻结清单内的候选。本地追加的重复链接必须指向已确认且无争议的发现。后续若有人质疑目标，或目标存在历史证据缺口，关联的重复项也会重新列入待复核范围。新追加的重复链接不得指向这些目标。驳回不会抹除原始发现。文本报告对首次裁决和追加意见均列出确认的严重性或重复目标、理由及所给证据。`dissent` 保留互不相容的处置，`unresolved` 包含争议项、未裁决项与待补证项。

仅在允许外发时使用撤销命令。撤销后不能再发出 G2 包或由适配器校验，已有本地报告仍保留。已外发副本无法追回。

## 评估可靠性

所有审查者均不应看到独立标签。查看各方结论前先固定预期缺陷和正确对照。由独立核查者将收到的候选与参照匹配。在人工标注前后分别执行以下命令。

```sh
stillonpar review draft --store "$store" --kind reference --out "$work/ref.json"
# 在本地私下补齐参照文件。
stillonpar review report --store "$store" --reference "$work/ref.json" --format json
```

填写草稿的 `version` 和 `source`，有依据时才确认 `independent: true`。`issues` 列出问题 ID、条款、文件、严重性和证据，`clean` 列出条款、文件和证据。每个候选标签用 `id` 关联 `match`（问题 ID、`false_alarm` 或 `unknown`），并在 `basis` 中说明依据。参见生成的 `run/ref.json`。没有参照时，可靠性为 null。

初审命中和漏报按已查条款与文件组合内的不同已知问题计数。在 `reliability.initial` 中，已提供组合清单的审查，其 `coverage` 为 `declared_pairs`。未提供清单时，完整审查覆盖所有组合（`complete`），部分审查仅计入有发现的组合（`findings_only`）。旧回复同样适用。其他组合缺少检查证据，其问题和正确对照分别计入 `not_inspected` 和 `clean_not_inspected`。匹配存疑的记录单列。误报按候选记录计数。正确对照按组合计数。

裁决逐候选统计误驳、严重误驳（高或极高）、误认、相对参照的严重性误降、误判重复与未决。误判重复若掩盖已知问题，也计入误驳。各计数可重叠。缺少标签的记录仍然可见。人工更正后仍可衡量首次裁决。首次明确驳回时未决数可以为零，即便之后有人提出异议。请看 `latest_adjudication` 中 G3 的最后决定，并用 `unresolved` 找出需要本地复核的问题，其中仍包括裁决反转后保留的分歧。不计算总体分数。

默认的 `review-reference-1` 使用 `panel-accuracy-3` 评分，每项问题只绑定一条要求和一个文件。重复链接任一端的标签为 `unknown`，或两端均为 `false_alarm` 时，按未决计。两条误报可能重复提出同一条错误异议，也可能是不同的异议。仅凭标签无法区分。确认误报仍计为误认。

### 同一问题出现在多个文件中

同一问题可能在两个文件中都有合理的报告位置。请先由独立标注者核实数据流。若要使用 `panel-accuracy-4`，将本地草稿的 `format` 改为 `review-reference-2`。对**每项**问题，用非空 `locations` 数组替换原本直接放在问题对象中的 `file` 和 `evidence`。普通问题填写一个位置即可。参照文件的其余字段不变。问题数组中的一项可以这样填写。

```json
{"id":"length","clause":"A","severity":"high","locations":[
  {"file":"items.py","evidence":"The function always returns [1]."},
  {"file":"entry.py","evidence":"The caller prints that list without adding the second item."}
]}
```

两条发现若证据充分，均匹配同一问题 ID。评分器核实各位置在范围内、属于同一要求且没有列入正确对照，无法自行认定等价。命中任一列明位置，对该审查者只计一次命中。没有命中时，必须查过**全部**列明位置且这些位置均无不确定的匹配，才计漏报。否则记为未检或不确定。相同要求下不同 ID 仍是不同问题。无法核实联系时标为 `unknown`。裁决仍按候选意见逐项统计。不同参照或评分版本的报告需分开解读。

用同一账本和可选参照运行 `review report --format html`，生成[本地摘要](configuration_ZH.md)。展开发现，对照原判和后续变更。同一项可以同时命中异议和未决两种筛选。私有 JSON 保留具体说明。

## 存储及局限

Linux 普通用户可查看仅属主可访问的只读审查记录（目录权限 `0500`，其中 `ledger.jsonl` 权限 `0400`）。查看报告、预览、生成草稿和 G2 适配器校验均以只读方式打开记录文件并持有共享锁。请把草稿写到可写位置的新文件中。导出、导入、登记缺席、追加意见和撤销授权需要可写的记录文件，追加完成前一直持有独占锁。只读源码检出副本验证的是另一种情况。

记录文件为空、写入不完整或校验失败时，读取和写入都会停止。请保留损坏的副本，另取可信备份核实后再继续。命令不会更改文件权限或修复记录。

仅属主可访问的 `ledger.jsonl` 保留案例、事件时间、回执、导入回复、冻结清单和追加意见。每条记录含前一条记录的摘要。将最新的 `ledger_head` 单独保存，可用于识别尾部被截去的情况。摘要核查内容一致性，不认证签名人，也不能防止有写权限者整体替换历史。根据保留策略妥善保护或移除记录目录、导出和备份。丢失证据可能导致无法复验。

新轮次使用第 6 版协议。即使缺少检查或观察，也要说明判断依据。`N/A`、`TBD`、`未采集` 等占位符不能充当规则、摘要、理由、观察、反证或参照。若输出恰为 `null`，可写“观测到的 JSON 值为 null”。所选源文件保留原文。请求补证或报告冲突时，可将 `evidence` 留空，在 `reason` 里解释缺口。没有反证时用空数组。驳回或降低严重性仍需具体反证。程序识别常见缺漏，内容是否充分须由审查者核实。

第 1 至 5 版回放时保留原说明与材料包 ID。第 5 版在第 4 版检查清单和重复项说明的基础上补充会话别名、未知审查者信息和共享上下文的处理办法。没有协议版本字段的记录按第 1 版回放。交付 ID 全零的旧轮次保留原始回复，标记 `version_gap`，所有发现均列为未决。如需评分、发包或新增意见，应先用确切版本新建轮次。

没有获准摘录时，过程列表留空。字面值要写清上下文，例如“工具返回了字面值 N/A”。`N/A, TBD` 之类的占位符列表不能充当反证或参照版本。程序只识别常见形式，证据内容和独立性仍须人工核验。

曾通过当时校验的旧记录，在过程证据、缺席理由、材料、回复或候选清单缺少实质内容时可能显示 `evidence_gaps`。保留旧记录和未决发现，评分或共享前另开一轮。原协议 6 已拒绝的无效记录仍然无效。后续 G3 改判中若检出占位符或复制的内部过程文本，报告会在 `legacy_gaps` 中说明。相关发现和依赖它的重复项维持未决，首次评分保留。

旧版 G3 复核指令即便要求使用唯一别名，也应沿用原会话别名。回放不会改写记录。初审会话别名缺失或复用会标记在 `legacy_gaps` 和 `evidence_gaps` 中。遇到这种缺口，或在共享材料、盲审回复中检出内部文字时，所有发现保持未决，不能继续共享、裁决或评分。请保留原轮次并另开新轮次。

`legacy_gaps` 中的候选 ID 标记审查者角色或别名泄露，以及依据不足的更正，例如降低重复项继承的严重性却缺少反证，或重复链接超出冻结清单。这些候选仍为未决。透露身份的清单不能再次发出。若清单泄露角色或别名，仍可用有效参照评估首次审查，`reliability.adjudication` 保持为 null。

程序拒绝未知字段及部分私人路径、凭据赋值和 Codex 会话片段。文本筛查无法保证彻底脱敏、复述不改变语义或实际隔离成立。仅通过复核的 G2 包可对外传递。报告、原始回复和草稿均应保密。

外发授权仅限 G2。只有 G2 尚未记录回复或缺席时，`stillonpar.panel.group2_preview(store)` 才会提供已确认的 G2 包。发送前通过[适配器接口](integrations_ZH.md)重新核验授权。预览与本地导出均不会发送内容。不得发送报告、私有记录目录、G1A 过程材料、G3 清单或参照。

在替换任何审查者元数据前调用 `screen_group2(store, raw)`。程序拒绝未知的元数据字段和格式不符的隔离声明。若有上下文声明，其值必须为 `unknown` 或 `isolated`。若明确共用上下文或会话与已收录的初审会话相同，应停止处理。保留权限、模型或工具共用的声明。未提供会话时可以分配本地别名，但这不能证明会话隔离。人工导入前用 `validate_group2(store, result)` 在本地校验回复。真实服务商行为需另行实测。
