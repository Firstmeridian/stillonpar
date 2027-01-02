# 复核一次历史交付

[English](usage.md) · [安装](../README_ZH.md) · [实际输出](../acceptance/example.txt) · [证据约定](evidence_ZH.md)

单值选项只填写一次。如果后一个选项会覆盖前一个值，CLI 将在读写证据前停止。多个会话可重复使用 `--index`。用[证据准备流程](prepare_ZH.md)合并规则、核准条目与分开的观察结果。命令只接收一份 `review-1` 时，把所有相关条目放在同一文档中。

## 从合成案例开始

按 README 安装 CLI。在 StillOnPar 仓库根目录开始，全程使用同一个 shell。进入临时示例目录前先保存仓库路径。将语言改为 `--language javascript` 即可用 Node.js 生成同一组场景。

```bash
checkout="$PWD"
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/sample" --language python
cd "$work/sample"
stillonpar history --index codex/index.json --format json
stillonpar history --index codex/index.json --links review.json --include-text
stillonpar versions --repo repo --input review.json
stillonpar audit --repo repo --index codex/index.json --input review.json \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei --format json
```

对照 `review.json` 和导出的两页记录。在 catalog 案例中，作者只测了版本号，之后再次修改导出器。R3 要求保留两个相同标签，独立观察却只看到了一个。删掉这一项的 D 映射，历史结论将变为未知，N 的失败仍可指导修复。试验变体时请只修改临时副本。

示例脚本先核对 Git 中的字节，再运行自身预置的合成程序采集观察值。审计程序不启动这些程序。它核对本地对象标识并比较提供的记录，结论的可靠性仍取决于观察值的采集者和采集方式。

## 审计命令

首次审计可跟随[准备指南](prepare_ZH.md)。`prepare` 列出所选会话、拟定条款、要求人工核准并导入独立观察。下文的手工约定也适用于已有记录。

| 命令 | 必要输入 | 行为 |
|---|---|---|
| `history` | 一个或多个 `--index` 路径 | 整理回合顺序并列出缺口。添加 `--links review.json` 可查看显式交付声明。 |
| `versions` | `--repo` 和 `--input review.json` | 核对版本、区间和修订。可重复使用 `--snapshot FILE` 指定允许读取的快照文件。 |
| `snapshot` | `--repo` 及一个或多个 `--file` 路径 | 预览选定范围。只有同时指定 `--confirm` 与 `--out` 才会保存。 |
| `audit` | `--input`，若为 `review-1` 还需 `--index` 和 `--repo` | 按建议优先级生成报告。可重复指定 `--index` 选取多个线程，或重复指定 `--snapshot` 选取多个快照。 |

全部命令都支持 `--format text`（默认）或 `--format json`。用 [`audit --format html`](configuration_ZH.md) 生成自包含的私有摘要。退出码 0 表示操作完成，仍可能发现问题。2 表示输入或用法错误，1 表示程序内部失败。做决定前检查报告计数。所有命令均不编辑被审来源，不回退代码。

## 准备证据

### 1. 选择分页导出

以[示例索引](../acceptance/synthetic/codex/index.json)为模板。这是 StillOnPar 为已保存的 [Codex App Server](https://developers.openai.com/codex/app-server/) `thread/turns/list` 返回体定义的封装。每页单独保存在索引同目录文件中，省略 JSON-RPC 外层。每个线程和排序方向使用一个索引。保留实际来源版本、线程 ID、游标和请求、返回中的 `itemsView`。需要时添加 `archived` 布尔值或 `branch` 分支标识。只使用明确选择且已脱敏的本地副本。

本地 App Server 使用 Codex CLI `0.172.0-alpha.2` 和 `0.180.0`，对旧格式合成记录及新录制的合成分页会话做了检查。历史格式不同，[来源覆盖](prepare_ZH.md)也会不同。其他客户端版本会提示差异。试验性 rollout 适配器允许每个 `--index` 指定一个带 `session_meta` 头的未压缩 `.jsonl` 文件。请先看[来源限制](prepare_ZH.md)。审计不登录账号、不自动扫描历史，仅有命令记录的 `history.jsonl` 不足以审计。同一记录重复出现时保留各来源位置，内容不同的修订单独提示。未知、截断或只有摘要的内容会限制验收覆盖。默认不显示原文或命令正文。`--include-text` 仅供已经脱敏的导出使用，简单的显示过滤无法保证移除所有敏感材料。

### 2. 标注工作与核准要求

生成的 `review.json` 是完整的可编辑样例。顶层为 `{"format":"review-1","entries":[...]}`。每项对应一个已声明的事件。事件 ID 重复会报错。

| 字段 | 含义 |
|---|---|
| `id`、`task`、`kind` | 唯一事件 ID、稳定任务 ID 与类型。类型可为 `delivery`、`candidate`、`not_delivered`、`cancelled` 或 `interrupted`。返工复用任务 ID。只有显式交付计入交付数。 |
| `at` | 填写带时区偏移的时间，例如 `2026-12-29T00:01:10.123456+08:00`，UTC 可用 `Z`。时区偏移的小时和分钟须在有效范围内，精度最高到微秒。映射更正也采用相同检查。按 `--timezone`（默认 UTC）从 `--since` 当日开始，到 `--until` 当日之前结束。关联的早期要求和后续工作保留为上下文。 |
| `turns` 与 `source` | 辅助回合按开始时间排列，使用 `{id, thread, turn}`。会话重叠时交付回合可能开始得更早。若缺少回合结束时间，须明确提供交付时点。有完整的最终回复，且时间在辅助回合开始后、交付时点以内，即可证明重叠。辅助回合的开始时间只精确到秒时，可用可靠的结束时间或有时间记录的完整事件来限定开始时间的上界。不能用最终回复推算其他条目的时间。每个 `id` 只在本项内充当别名。必要时用历史 JSON 中的 `branch` 或 `revision` 区分歧义。列表应以 `source` 指向的回合结束。仅时间相近时只能列为候选。 |
| `requirements` | 人工转写的条款，含 ID、`from` 别名、可选的后续撤回别名 `until`、`field`、`check`、`value` 及 `approved`。先核对来源、撤回记录及其生效时点，再将 `approved` 设置为 JSON 布尔值 true。 |
| `test` | 可选的 `{source, item, assertion}` 标明历史命令与声明的覆盖范围。退出码无法替代独立检查。 |
| `versions` | 分别标注 B、T、D、N。各版本按下节方式填写。 |
| `corrections` | 按时间追加 `{stage, ref, at, reason}` 更正映射。报告保留前后映射。保留原文件以便溯源。 |
| `observations` | D、N 各自接受 `{version, checker, environment, output_json}`。填写带版本的检查器说明、实际运行环境和字符串形式的原始 JSON 输出。版本必须与生效映射完全一致。用 `not_run` 等占位值代替检查器或环境时，该阶段没有可用观察。独立存在的条款冲突仍可显示。填准备好的模板时，若信息不全，先将三个结果字段都保留为 null。 |

以下是一条已核准的要求。

```json
{"id":"R3","from":"U2","approved":true,"field":"tags","check":"sequence_equals","value":["a","a","B"]}
```

判据针对字面顶层字段，比较整数（`integer_equals`）、有序 JSON 数组（`sequence_equals`）或指定类型的 JSON 值（`json_equals`）。显式 `null` 要求字段存在，省略预期的 `value` 无效。类型须准确一致，对象忽略键顺序，数组保留顺序、大小写与重复次数。未知判据、缺失或未核准的指令形成证据缺口。对同一字段的矛盾要求会被标记，其他字段上已确认的失败仍有效。D 和 N 都使用交付时的有效要求。若当前规范已改变，请另外按现行要求进行一次明确标识的检查并保留两份报告。

精简的 `example-1` [观察文件](../acceptance/synthetic/evidence.json)含预先转写的回合、要求和案例，使用给定版本标识，不访问 Git。`review-1` 增加了人工核准、来源关联、版本核对和证据出处。

#### 核对撤回时点

即使在交付后才撤回，也应保留 `until`。撤回所在回合属于独立上下文，来源回合缺少结束时间时也无需证明撤回与有时间记录的答复重叠。将撤回所在回合列在最后的 `source` 引用之前，即使该回合在交付后才开始。使用 `prepare draft` 时，用 `--turn` 逐一选择回合，并用 `--at` 指定实际交付时点。审计会核实完整的用户消息及先后顺序。一个别名指向整个回合，仅凭别名在列表中靠后不能认定指令发生得更晚。

假设原始要求为 `items=3`，第 5 秒收到答复，第 6 秒声明交付。

| 撤回时点 | 对核验的影响 |
|---|---|
| 第 5.5 秒 | 已核准的撤回在交付时生效。报告会注明此次撤回晚于答复。这不能证明智能体看过撤回消息。答复后提出的新要求留待确认。 |
| 另一会话的第 6 秒，或时间区间跨越第 6 秒 | 顺序不明，核准前应补充证据。 |
| 第 8 秒 | D 和 N 都继续按历史条款验收。D 观测为 2 时判为失败。若 N 为 2，建议 `FIX`。若 N 为 3，则为 `NOT_REPRODUCED`。 |

在审计 JSON 和核准预览中，`withdrawal_cutoff` 标识[判定规则](decisions/0003-cutoff_ZH.md) `declaration-1`。每条 `withdrawal_evidence` 记录注明条款及别名、状态 `status`（`active`、`withdrawn` 或 `pending`）和撤回时点。分别查看 `at_delivery`（相对于交付）和 `relative_to_response`（相对于答复），取值均为 `before`、`after` 或 `uncertain`。来自其他回合的新要求与带时间戳的答复同一时刻或时间区间重叠时，不能据此判定失败。证据不完整或顺序不明时需复核。保留原始文件。若旧核准需要更新，请重新检查原草稿，重复核准与观测采集。

### 3. 绑定版本

精确提交用 `{"kind":"commit","id":"FULL_OBJECT_ID"}`，祖先区间用 `{"kind":"range","start":"FULL_ID","end":"FULL_ID"}`，证据缺口用 `{"kind":"unknown","reason":"lost workspace edits"}`。将占位符换成本地不可变对象的完整 ID。区间、含未保存改动的提交、缺失的提交对象或不可核验的快照，都无法给出精确版本。这里核对的是提交身份。部分克隆可能存在该提交，但缺少被引用的目录树或文件对象。请在与该提交一致的完整检出上获取独立观察值，文件缺失时记录证据缺口。N 是指定的复查版本，不自动取今天的 HEAD。

如需保留未提交内容，先预览。核对范围后，在第二条命令前把 `ID` 设为预览返回的完整 `sha256:...` 标识。

```bash
stillonpar snapshot --repo repo --file catalog.py --format json
stillonpar snapshot --repo repo --file catalog.py --confirm "$ID" --out capture.json
stillonpar versions --repo repo --input review.json --snapshot capture.json
```

使用这份快照时，在对应阶段填写 `{"kind":"snapshot","id":"sha256:..."}`，另行提供与之绑定的观察值，并传入 `--snapshot capture.json`。示例初始文件中尚无快照映射。审计程序忽略映射中内嵌的文件路径。

保存内容包括所选文件路径、基准 Git blob 标识、暂存和工作区文件字节。私有快照保存在仓库外，用完后可自行删除。若预览已过期或两次扫描结果不同，保存会取消。两次扫描无法原子冻结整个文件系统。仅支持已有提交的普通 Git 仓库和选定的常规文件。快照不支持关联 worktree、split index、计划添加占位项、符号链接、子模块或冲突项。所选索引项若标记为 `skip-worktree` 或 `assume-unchanged`，命令会拒绝采集，需另行核实状态。早期快照没有记录这两个标记。范围外文件均未验证。

## 解读结论

`stillonpar-report-1` 分开呈现事实与建议。`FIX` 表示当前存在反例。`NOT_REPRODUCED` 表示保留历史失败，同一案例在复查时通过。`RECOVER` 提示补证，`CONFLICT` 要求先解决判据矛盾，`NOT_DELIVERED` 单独列出未交付的情形。`PASS` 只对本次输入成立。版本明确但没有独立检查时可标为 `UNCHECKED`，证据缺失或无法信任时为 `UNKNOWN`。未交付任务不适用当前检查。即使某条通过，也应查看总体和各项证据缺口。

报告可能包含参与比较的值、标识符、文件名和填写的理由。分享前请检查。不估计服务级质量或推断模型路由。[固定复测](probe_ZH.md)与[独立审查](panel_ZH.md)需单独运行。

已声明的交付在声明时须有可用的完整答复（最终答复或未标阶段），仅有进度说明无法定位 D。若完成时间只精确到秒，最晚可能完成的时刻也不能晚于交付。对缺少完成时间的条目，请结合实际交付核实[列出的回合终点](prepare_ZH.md)。终点缺失、矛盾或晚于交付时需补证。完整时间线仍保留。不支持解析时数值会悄然改变的 JSON 小数。

跨会话要求有争议时，一起核对 `active`、`pending` 和 `delivery_confirmed`。答复时间不可信时，D 可能无法归属，但已核准且能证明早于来源轮的要求仍可在 N 判为失败。若同一轮匹配多份修订，查看 `timing_candidates`，查明实际分支和修订后再固定。候选副本只提供共同的时间约束，不能提供 D 的归属、自测或核准文本。保留旧核准供对照，修正证据后[重新准备](prepare_ZH.md)。

## 无会话记录时比较指定观测

`example-1` 可用于转录后的约定，包括不归因于任何智能体的公开规范。把每份带日期的来源用短别名列入 `turns`，另存来源映射。此格式的 `commit` 是用户提供的版本标识。请使用可区分且可追溯的标识。即使存在输出，`unknown`、`not_collected`、`N/A` 和全零对象 ID 等占位值都不能支持判定。审计不核实该版本是否存在，也不证明是谁交付。需要核对 Git 与 Codex 历史时用一份含多条记录的 `review-1`。

```json
{"format":"example-1","turns":[{"id":"policy-v1"}],
 "requirements":[{"id":"public-only","from":"policy-v1","field":"hidden","check":"json_equals","value":true}],
 "cases":[{"id":"draft","snapshots":{"D":{"commit":"v1","output_json":"{\"hidden\":false}"},
                                     "N":{"commit":"v2","output_json":"{\"hidden\":true}"}}}]}
```

保存为 `policy.json`。运行 `stillonpar audit --input policy.json --input "$checkout/acceptance/synthetic/evidence.json" --format json`。重复输入各用各自条款，案例 ID 不得重复。合并报告优先列当前失败项。此处草稿为历史失败、N 已修复。用到 `json_equals` 时报告标为 `field-checks-2`，其他比较保留 `field-checks-1`。用 `stillonpar --version` 核对安装版本。
